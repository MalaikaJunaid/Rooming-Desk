"""Mapping preset validation and local review checkpoint serialization.

Presets contain schema configuration only (no guest records).
Checkpoints serialize full local review state and are ALWAYS revalidated
and recomputed server-side on resume (never trusting client scores/totals).
"""

import json
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256

from .assign import assign
from .config import ALIASES, LIMIT, VERSION
from .models import Options, Table
from .normalize import parse
from .operations import policy, track
from .review import Decisions
from .service import Run

PRESET_LIMIT = 65_536
CHECKPOINT_LIMIT = 8_000_000
VALID_DATES = ("ISO", "DMY", "MDY")
VALID_FIELDS = set(ALIASES) | {"Ignore"}
VALID_DISPOSITIONS = ("Accepted difference", "Correction requested", "Resolved", "Open")
PRESET_KEYS = {"shared", "one_room", "codes", "columns"}


def schema_id(headers):
    return sha256(json.dumps(headers, ensure_ascii=False).encode()).hexdigest()


def validate_codes(codes) -> dict[str, str]:
    if not isinstance(codes, dict) or len(codes) > 60:
        raise ValueError("Room codes must be an object with at most 60 entries.")
    clean = {}
    seen = set()
    for k, v in codes.items():
        if not isinstance(k, str) or not isinstance(v, str):
            raise ValueError("Room codes and labels must be text.")
        ks, vs = k.strip(), v.strip()
        if not ks or not vs or len(ks) > 64 or len(vs) > 64:
            raise ValueError("Room codes and labels must be 1 to 64 characters.")
        if ks.upper() in seen:
            raise ValueError(f"Duplicate room code: {ks}.")
        seen.add(ks.upper())
        clean[ks] = vs
    return clean


def export_preset(cfg: dict) -> str:
    """Return a JSON mapping preset containing zero guest data."""
    payload = {
        "policy": policy(cfg),
        "shared": bool(cfg["shared"]),
        "one_room": bool(cfg["one_room"]),
        "codes": validate_codes(cfg["codes"]),
        "columns": [{"keys": list(src["keys"]), "date": src["date"]} for src in cfg["sources"]],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def parse_preset(raw: bytes | str, tables: list[Table]) -> dict:
    """Validate and apply a mapping preset onto the loaded tables.

    Rejects unknown keys (preventing accidental guest-data payloads),
    oversized files, invalid fields, bad date conventions, and mismatched
    file/column counts.
    """
    if isinstance(raw, bytes):
        if len(raw) > PRESET_LIMIT:
            raise ValueError("Preset file exceeds 64 KB.")
        text = raw.decode("utf-8-sig")
    else:
        if len(raw.encode("utf-8")) > PRESET_LIMIT:
            raise ValueError("Preset file exceeds 64 KB.")
        text = raw
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError("Preset is not valid JSON.") from exc
    if not isinstance(data, dict):
        raise ValueError("Preset must be a JSON object.")
    extra = set(data) - PRESET_KEYS - {"policy"}
    if extra:
        raise ValueError(f"Preset contains unsupported keys: {', '.join(sorted(extra))}.")
    missing = PRESET_KEYS - set(data)
    if missing:
        raise ValueError(f"Preset is missing keys: {', '.join(sorted(missing))}.")
    if not isinstance(data["shared"], bool) or not isinstance(data["one_room"], bool):
        raise ValueError("Preset flags 'shared' and 'one_room' must be booleans.")
    codes = validate_codes(data["codes"])
    cols = data["columns"]
    if not isinstance(cols, list) or len(cols) != len(tables):
        raise ValueError(
            f"Preset expects {len(cols) if isinstance(cols, list) else '?'} files, "
            f"but {len(tables)} are loaded."
        )
    sources = []
    for i, (entry, t) in enumerate(zip(cols, tables)):
        if not isinstance(entry, dict) or set(entry) not in (
            {"keys", "date"},
            {"keys", "date", "schema"},
        ):
            raise ValueError(f"Preset entry {i + 1} must contain only 'keys' and 'date'.")
        if "schema" in entry and entry["schema"] != schema_id(t.headers):
            raise ValueError(
                "Column order or headers changed. Review new mappings and save a new preset."
            )
        date_fmt = entry["date"]
        keys = entry["keys"]
        if date_fmt not in VALID_DATES:
            raise ValueError(f"Unsupported date format in preset entry {i + 1}: {date_fmt}.")
        if not isinstance(keys, list) or len(keys) != len(t.headers):
            raise ValueError(
                f"Preset entry {i + 1} has {len(keys) if isinstance(keys, list) else '?'} columns, "
                f"but {t.filename} has {len(t.headers)}."
            )
        if any(not isinstance(k, str) or k not in VALID_FIELDS for k in keys):
            raise ValueError(f"Preset entry {i + 1} contains an unknown destination field.")
        sources.append(dict(sheet=t.sheet, date=date_fmt, hotel="", keys=list(keys), checked=False))
    return dict(
        policy=policy(data),
        shared=data["shared"],
        one_room=data["one_room"],
        codes=codes,
        sources=sources,
    )


def export_checkpoint(run: Run, cfg: dict | None = None, mode: str = "local") -> bytes:
    """Serialize a local review session so operators can resume after closing a browser."""
    d = run.review.state
    rows_out = [{"id": r.id, "raw": r.raw} for r in run.rows.values()]
    payload = {
        "schema": "rooming-desk-checkpoint/v1",
        "version": VERSION,
        "saved_utc": datetime.now(UTC).isoformat(),
        "run_id": run.review.run_id,
        "mode": "local",
        "timeline": run.timeline,
        "options": asdict(run.opts),
        "cfg": cfg,
        "preset": run.preset,
        "rows": rows_out,
        "decisions": {
            "locked": dict(d.locked),
            "rejected": sorted([list(p) for p in d.rejected]),
            "disposition": {k: list(v) for k, v in d.disposition.items()},
            "deferred": sorted(d.deferred),
        },
        "audit": list(run.review.audit),
    }
    encoded = json.dumps(payload, default=str, ensure_ascii=False, indent=2).encode("utf-8")
    if len(encoded) > CHECKPOINT_LIMIT:
        raise ValueError("Checkpoint exceeds 8 MB limit.")
    return encoded


def _row_date_locale(rid: str, cfg: dict | None, default_dates: tuple[str, str]) -> str:
    if cfg and isinstance(cfg.get("sources"), list):
        sources = cfg["sources"]
        if rid.startswith("A:") and sources:
            loc = sources[0].get("date", "ISO")
            return loc if loc in VALID_DATES else "ISO"
        if rid.startswith("H:"):
            parts = rid.split(":")
            if len(parts) >= 4 and parts[1].isdigit():
                idx = int(parts[1])
                if 0 < idx < len(sources):
                    loc = sources[idx].get("date", "ISO")
                    return loc if loc in VALID_DATES else "ISO"
            elif len(sources) > 1:
                loc = sources[1].get("date", "ISO")
                return loc if loc in VALID_DATES else "ISO"
    return default_dates[int(rid.startswith("H:"))]


def load_checkpoint(raw: bytes | str) -> tuple[Run, dict | None, str]:
    """Rebuild and validate a Run and Decisions from a saved checkpoint JSON."""
    if isinstance(raw, str):
        raw_bytes = raw.encode("utf-8")
    else:
        raw_bytes = raw
    if len(raw_bytes) > CHECKPOINT_LIMIT:
        raise ValueError("Checkpoint exceeds 8 MB limit.")
    try:
        data = json.loads(raw_bytes.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Checkpoint file is not valid UTF-8 JSON.") from exc
    if not isinstance(data, dict) or data.get("schema") != "rooming-desk-checkpoint/v1":
        raise ValueError("Unsupported checkpoint format.")
    raw_opts = data.get("options")
    if not isinstance(raw_opts, dict):
        raise ValueError("Checkpoint options are missing.")
    codes = validate_codes(raw_opts.get("codes", {}))
    default_dates = raw_opts.get("dates", ["ISO", "ISO"])
    if (
        not isinstance(default_dates, (list, tuple))
        or len(default_dates) != 2
        or any(x not in VALID_DATES for x in default_dates)
    ):
        default_dates = ("ISO", "ISO")
    else:
        default_dates = (default_dates[0], default_dates[1])
    opts = Options(
        shared=bool(raw_opts.get("shared", False)),
        one_room=bool(raw_opts.get("one_room", False)),
        codes=codes,
        dates=default_dates,
    )
    cfg = data.get("cfg")
    if cfg is not None and not isinstance(cfg, dict):
        raise ValueError("Checkpoint configuration is invalid.")
    if data.get("mode") != "local":
        raise ValueError("Only local file checkpoints are supported.")
    opts.currency = policy(cfg or {"policy": {"currency": raw_opts.get("currency", "")}})[
        "currency"
    ]
    entries = data.get("rows")
    if not isinstance(entries, list) or len(entries) > LIMIT * 2:
        raise ValueError("Checkpoint row list is invalid or exceeds limits.")
    seen_ids = set()
    agency_rows, hotel_rows = [], []
    for entry in entries:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("id"), str)
            or not isinstance(entry.get("raw"), dict)
        ):
            raise ValueError("Checkpoint contains a malformed row entry.")
        rid = entry["id"]
        if rid in seen_ids or not (rid.startswith("A:") or rid.startswith("H:")):
            raise ValueError("Checkpoint contains duplicate or invalid row IDs.")
        if (
            not rid.rsplit(":", 1)[-1].isdigit()
            or len(rid) > 120
            or set(entry["raw"]) - set(ALIASES)
            or any(
                v is not None and (type(v) not in (str, float, int, bool) or len(str(v)) > 512)
                for v in entry["raw"].values()
            )
        ):
            raise ValueError("Invalid checkpoint cells.")
        seen_ids.add(rid)
        loc = _row_date_locale(rid, cfg, default_dates)
        row_opts = Options(opts.shared, opts.one_room, codes, (loc, loc), opts.currency)
        values = entry["raw"]
        for field in ("arrival", "departure"):
            if isinstance(values.get(field), str) and values[field].endswith(" 00:00:00"):
                values[field] = values[field][:10]
        parsed = parse(rid, values, row_opts)
        (agency_rows if rid.startswith("A:") else hotel_rows).append(parsed)
    if not agency_rows or not hotel_rows:
        raise ValueError("Both sides are required.")
    preset = data.get("preset") or asdict(opts)
    if not isinstance(preset, dict) or not isinstance(preset.get("options", {}), dict):
        raise ValueError("Invalid checkpoint mapping.")
    if cfg is not None and (
        not isinstance(cfg.get("sources"), list) or not isinstance(cfg.get("codes"), dict)
    ):
        raise ValueError("Invalid source settings.")
    run = Run(agency_rows, hotel_rows, opts, preset=preset)
    run_id = data.get("run_id")
    if (
        isinstance(run_id, str)
        and len(run_id) == 32
        and all(c in "0123456789abcdef" for c in run_id)
    ):
        run.review.run_id = run_id

    dec = data.get("decisions") or {}
    if not isinstance(dec, dict):
        raise ValueError("Checkpoint decisions are invalid.")
    sc = run.scores
    locked = {}
    used_h = set()
    raw_locked = dec.get("locked") or {}
    if not isinstance(raw_locked, dict):
        raise ValueError("Checkpoint locked links are invalid.")
    for aid, hid in raw_locked.items():
        if aid not in sc.ai or hid not in sc.hi:
            raise ValueError(f"Checkpoint references unknown confirmed pair: {aid} / {hid}.")
        if sc.foreign[sc.ai[aid], sc.hi[hid]]:
            raise ValueError("Checkpoint contains a cross-property link.")
        if hid in used_h:
            raise ValueError("Checkpoint assigns one hotel row to multiple agency rows.")
        locked[aid] = hid
        used_h.add(hid)

    rejected = set()
    raw_rejected = dec.get("rejected") or []
    if not isinstance(raw_rejected, list):
        raise ValueError("Checkpoint rejected pairs are invalid.")
    for pair in raw_rejected:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("Checkpoint contains a malformed rejected pair.")
        aid, hid = pair
        if aid not in sc.ai or hid not in sc.hi:
            raise ValueError(f"Checkpoint references unknown rejected pair: {aid} / {hid}.")
        if locked.get(aid) == hid:
            raise ValueError("Rejected link is locked.")
        rejected.add((aid, hid))

    disposition = {}
    raw_disp = dec.get("disposition") or {}
    if not isinstance(raw_disp, dict):
        raise ValueError("Checkpoint dispositions are invalid.")
    for aid, val in raw_disp.items():
        if aid not in locked:
            raise ValueError(f"Checkpoint has a disposition for unconfirmed row {aid}.")
        if (
            not isinstance(val, list)
            or len(val) != 2
            or val[0] not in VALID_DISPOSITIONS
            or not isinstance(val[1], str)
            or len(val[1]) > 512
        ):
            raise ValueError(f"Checkpoint contains invalid disposition for {aid}.")
        disposition[aid] = (val[0], val[1])

    deferred = set()
    raw_def = dec.get("deferred") or []
    if not isinstance(raw_def, list):
        raise ValueError("Checkpoint deferred rows are invalid.")
    for aid in raw_def:
        if aid not in sc.ai:
            raise ValueError(f"Checkpoint references unknown deferred row {aid}.")
        if aid not in locked:
            deferred.add(aid)

    run.review.state = Decisions(
        locked=locked, rejected=rejected, disposition=disposition, deferred=deferred
    )
    run.review.pending = assign(sc, locked, rejected)
    raw_audit = data.get("audit") or []
    if not isinstance(raw_audit, list) or len(raw_audit) > 10_000:
        raise ValueError("Checkpoint audit trail is invalid or too large.")
    if any(
        not isinstance(e, dict)
        or any(
            not isinstance(e.get(k), str)
            for k in ("utc", "action", "reviewer", "reason", "agency", "hotel")
        )
        for e in raw_audit
    ):
        raise ValueError("Invalid activity history.")
    run.review.audit = raw_audit
    if "timeline" in data:
        history = data["timeline"]
        if not isinstance(history, list) or any(
            not isinstance(e, dict)
            or not isinstance(e.get("stage"), str)
            or not isinstance(e.get("utc"), str)
            or type(e.get("failures", 0)) is not int
            for e in history
        ):
            raise ValueError("Invalid processing history.")
        run.timeline = history
    track(run, "Resumed")
    return run, cfg, "local"
