"""Local reconciliation CLI."""

import argparse
import json
import sys
from pathlib import Path

from .config import BYTES, ROOMS, VERSION
from .events import event, initial
from .export import corrections, workbook
from .ingest import read
from .mapping import convert, suggest
from .models import Options
from .presets import load_checkpoint, parse_preset
from .reconcile import totals
from .revisions import compare_revisions, export_revision


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m rooming.cli",
        description="Reconcile an agency rooming list with one to three hotel confirmation files.",
    )
    p.add_argument(
        "--checkpoint", help="Open a trusted local JSON checkpoint in place of source files."
    )
    p.add_argument("--property", help="Limit correction workbook to this property.")
    p.add_argument("--agency", help="Path to agency CSV or XLSX file.")
    p.add_argument(
        "--hotel",
        default=[],
        action="append",
        help="Path to a hotel confirmation CSV or XLSX file (repeat up to 3 times).",
    )
    p.add_argument(
        "--shared", action="store_true", help="Treat shared_ref as comparable across files."
    )
    p.add_argument("--one-room", action="store_true", help="Default blank room counts to 1.")
    p.add_argument(
        "--date-format",
        choices=("ISO", "DMY", "MDY"),
        default="ISO",
        help="Numeric date convention applied when no preset is supplied.",
    )
    p.add_argument(
        "--hotel-name",
        action="append",
        default=[],
        help="Property label for each --hotel file (required for multi-hotel files without a hotel column).",
    )
    p.add_argument("--preset", help="Optional mapping preset JSON exported from Rooming Desk.")
    p.add_argument("--out", help="Output path for the review XLSX workbook.")
    p.add_argument("--corrections", help="Optional path for requested-corrections XLSX.")
    p.add_argument("--json", dest="json_out", help="Optional path for JSON summary report.")
    p.add_argument(
        "--hotel-v2",
        help="Optional revised hotel CSV/XLSX for Revision Review (V1 vs V2).",
    )
    p.add_argument(
        "--revision-out",
        help="Optional XLSX output path for Revision Review workbook.",
    )
    p.add_argument(
        "--confirm-strong",
        action="store_true",
        help="Auto-confirm unflagged strong links before export.",
    )
    p.add_argument(
        "--reviewer", default="CLI Batch", help="Reviewer label used when --confirm-strong is set."
    )
    p.add_argument("--version", action="version", version=f"Rooming Desk {VERSION}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.checkpoint and (args.agency or args.hotel or args.confirm_strong or args.preset):
        print("Use checkpoint or source inputs separately.", file=sys.stderr)
        return 2
    if args.corrections and not args.checkpoint:
        print("Export corrections from a reviewed --checkpoint.", file=sys.stderr)
        return 2
    if not args.checkpoint and (not args.agency or not 1 <= len(args.hotel) <= 3):
        print("Error: supply between 1 and 3 --hotel files.", file=sys.stderr)
        return 2
    paths = (
        [Path(args.checkpoint)]
        if args.checkpoint
        else [Path(args.agency), *(Path(h) for h in args.hotel)]
    )
    outputs = [
        Path(v).resolve()
        for v in (args.out, args.json_out, args.corrections, args.revision_out)
        if v
    ]
    if len(set(outputs)) != len(outputs) or any(path.exists() for path in outputs):
        print("Use new and distinct output paths.", file=sys.stderr)
        return 2
    for path in paths:
        if not path.is_file():
            print(f"Error: file not found: {path}", file=sys.stderr)
            return 2
    try:
        if args.checkpoint:
            if paths[0].stat().st_size > 8_000_000:
                raise ValueError("Checkpoint exceeds 8 MB.")
            run, cfg, _ = load_checkpoint(paths[0].read_bytes())
        else:
            if any(path.stat().st_size > BYTES for path in paths):
                raise ValueError("Input exceeds 2 MB.")
            files = [(path.name, path.read_bytes()) for path in paths]
            tabs, cfg = initial(files)
            if args.preset:
                cfg = parse_preset(Path(args.preset).read_bytes(), tabs)
            else:
                cfg["shared"] = bool(args.shared)
                cfg["one_room"] = bool(args.one_room)
                cfg["codes"] = ROOMS.copy()
                for src in cfg["sources"]:
                    src["date"] = args.date_format
            for i, label in enumerate(args.hotel_name, start=1):
                if i < len(cfg["sources"]):
                    cfg["sources"][i]["hotel"] = label
            run = event(tabs, cfg)
            if args.confirm_strong and run.review.strong_candidates():
                run.review.act(
                    "Confirm strong",
                    reason="Confirmed via headless CLI (--confirm-strong)",
                    reviewer=args.reviewer,
                )
        items = run.items()
        summary = totals(items)
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(workbook(run))
        if args.corrections:
            corr_path = Path(args.corrections)
            corr_path.parent.mkdir(parents=True, exist_ok=True)
            corr_path.write_bytes(corrections(run, args.property))
        if args.json_out:
            json_path = Path(args.json_out)
            json_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "version": VERSION,
                "run_id": run.review.run_id,
                "counts": summary,
                "records": [
                    {
                        "agency_id": x.a.id if x.a else None,
                        "hotel_id": x.h.id if x.h else None,
                        "bucket": x.bucket,
                        "score": round(x.evidence.score, 5) if x.evidence else None,
                        "strong": x.evidence.strong if x.evidence else False,
                        "issues": x.issues,
                        "room_night_delta": x.delta,
                    }
                    for x in items
                ],
            }
            json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        if args.hotel_v2:
            v2_path = Path(args.hotel_v2)
            if not v2_path.is_file():
                print(f"Error: file not found: {v2_path}", file=sys.stderr)
                return 2
            if v2_path.stat().st_size > BYTES:
                raise ValueError("Input exceeds 2 MB.")
            v2_tab = read(v2_path.name, v2_path.read_bytes())
            v2_opts = Options(
                shared=run.opts.shared,
                one_room=run.opts.one_room,
                codes=run.opts.codes,
                currency=run.opts.currency,
                dates=(args.date_format, args.date_format),
            )
            v2_rows = convert(v2_tab, "H", [x[0] for x in suggest(v2_tab)], v2_opts)
            rev = compare_revisions(run, v2_rows, shared=run.opts.shared, opts=v2_opts)
            if args.revision_out:
                rev_path = Path(args.revision_out)
                rev_path.parent.mkdir(parents=True, exist_ok=True)
                rev_path.write_bytes(export_revision(rev))
            rm = rev.metrics
            pct = f"{rm.resolution_pct:.1f}%" if rm.resolution_pct is not None else "N/A"
            print(
                f"Revision Review | Original: {rm.original_discrepancies} | "
                f"Resolved: {rm.resolved} | Outstanding: {rm.outstanding} | "
                f"New: {rm.new_issues} | Changed confirmed: {rm.changed_confirmed} | "
                f"Review: {rm.review_needed} | Resolution: {pct} | "
                f"Ready: {'YES' if rm.ready_for_arrivals else 'NO'}"
            )
        print(
            f"Rooming Desk {VERSION} | Run {run.review.run_id[:8]} | "
            f"Agency: {summary['Agency']} | Hotel: {summary['Hotel']} | "
            f"Confirmed: {summary['Confirmed']} | Pending: {summary['Pending']} | "
            f"Open issues: {summary['Open issues']} | Invalid: {summary['Invalid']}"
        )
        return 0
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
