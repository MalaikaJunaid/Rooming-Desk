"""Compare verified booking IDs within a property across hotel revisions."""

from collections import Counter
from dataclasses import asdict, dataclass
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .models import Row
from .reconcile import compare
from .service import Run

REVISION_STATUSES = (
    "Changed confirmed",
    "New issue",
    "Outstanding",
    "Review",
    "Resolved",
    "Invalid",
    "Unchanged clean",
)


@dataclass(frozen=True)
class RevisionItem:
    key: str
    guest: str
    hotel: str
    agency_id: str | None
    v1_hotel_id: str | None
    v2_hotel_id: str | None
    shared_ref: str
    link_method: str
    v1_confirmed: bool
    v1_disposition: str
    previous_issues: tuple[str, ...]
    current_issues: tuple[str, ...]
    resolved_issues: tuple[str, ...]
    new_issues: tuple[str, ...]
    hotel_changes: tuple[str, ...]
    status: str
    summary: str


@dataclass(frozen=True)
class RevisionMetrics:
    total_records: int
    original_discrepancies: int
    resolved: int
    outstanding: int
    new_issues: int
    changed_confirmed: int
    review_needed: int
    invalid: int
    unchanged_clean: int
    resolution_pct: float | None
    ready_for_arrivals: bool


@dataclass(frozen=True)
class RevisionReport:
    v1_run_id: str
    items: list[RevisionItem]
    metrics: RevisionMetrics
    practice: bool = False

    def to_dict(self) -> dict:
        return {
            "v1_run_id": self.v1_run_id,
            "metrics": asdict(self.metrics),
            "items": [asdict(item) for item in self.items],
        }


def _hotel_diff(old: Row | None, new: Row | None) -> list[str]:
    if not old and not new:
        return []
    if old and not new:
        return ["Hotel row removed in V2"]
    if not old and new:
        return ["Hotel row added in V2"]
    changes = []
    if old.arrival != new.arrival:
        changes.append(f"Arrival {old.arrival} → {new.arrival}")
    if old.departure != new.departure:
        changes.append(f"Checkout {old.departure} → {new.departure}")
    if old.nights != new.nights:
        changes.append(f"Nights {old.nights} → {new.nights}")
    if (old.room or old.raw.get("room_type")) != (new.room or new.raw.get("room_type")):
        o_r = old.room or old.raw.get("room_type") or "—"
        n_r = new.room or new.raw.get("room_type") or "—"
        changes.append(f"Room {o_r} → {n_r}")
    if old.rooms != new.rooms:
        changes.append(f"Rooms {old.rooms} → {new.rooms}")
    if old.unit != new.unit:
        changes.append(f"Room no. {old.unit or '—'} → {new.unit or '—'}")
    if old.amount != new.amount or old.currency != new.currency:
        o_m = f"{old.currency} {old.amount / 100:.2f}" if old.amount is not None else "—"
        n_m = f"{new.currency} {new.amount / 100:.2f}" if new.amount is not None else "—"
        changes.append(f"Total {o_m} → {n_m}")
    if old.extras != new.extras:
        o_e = f"{old.currency} {old.extras / 100:.2f}" if old.extras is not None else "—"
        n_e = f"{new.currency} {new.extras / 100:.2f}" if new.extras is not None else "—"
        changes.append(f"Extras {o_e} → {n_e}")
    return changes


def identity(row, shared, local):
    if not row:
        return None
    if shared and row.ref and isinstance(row.raw.get("shared_ref"), str):
        return (row.hotel.casefold(), "shared", row.ref)
    value = row.raw.get("local_ref")
    if local and isinstance(value, str) and value.strip() not in ("", "—", "-"):
        return (row.hotel.casefold(), "local", value.strip())
    return None


def issue_key(text):
    if text.startswith("Hotel checkout"):
        return "checkout"
    if text.startswith("Duration"):
        return "duration"
    return text


def revised_run(previous, rows, opts):
    from dataclasses import replace

    agency = [
        replace(r, warnings=tuple(w for w in r.warnings if "allocated twice" not in w))
        for r in previous.rows.values()
        if r.id.startswith("A:")
    ]
    hotel = [replace(r, id=r.id.replace("H2:", "H:", 1)) for r in rows]
    return Run(
        agency,
        hotel,
        opts,
        dict(options={"policy": previous.rules}, previous_run=previous.review.run_id),
    )


def compare_revisions(run, v2_rows, shared=False, opts=None, local=False, candidate=None):
    """Only one-to-one verified identifiers compare bookings across revisions."""
    candidate = candidate or revised_run(run, v2_rows, opts or run.opts)
    old = run.items()
    new = [r for r in candidate.rows.values() if r.id.startswith("H:")]

    def key(r):
        return identity(r, shared, local)

    old_counts = Counter(key(x.h) for x in old if x.h)
    agency_counts = Counter(identity(x.a, shared, False) for x in old if x.a)
    counts = Counter(map(key, new))
    pool = {key(h): h for h in new if key(h) and counts[key(h)] == 1}
    seen = set()
    items = []
    for x in old:
        a, h = x.a, x.h
        k = key(h) if h else identity(a, shared, False)
        match = (
            pool.get(k)
            if k
            and (
                (h and old_counts[k] == 1)
                or (not h and not old_counts[k] and agency_counts[k] == 1)
            )
            else None
        )
        if match:
            seen.add(match.id)
        method = ("Property + verified " + k[1] + " ID") if match else "Verify manually"
        confirmed = x.bucket == "Confirmed"
        changes = _hotel_diff(h, match) if match else []
        prior = list(dict.fromkeys(x.issues))
        current = []
        resolved = []
        added = []
        if (
            match
            and h
            and any(
                getattr(h, k) not in ("", None) and getattr(match, k) in ("", None)
                for k in ("room", "rooms", "unit", "amount", "extras", "currency")
            )
        ):
            changes.append("Previously supplied booking details missing")
        if match and h and match.name != h.name:
            changes.append("Guest spelling or identity changed")
        if match and h and match.ref != h.ref:
            changes.append("External reference changed")
        if (
            match
            and h
            and str(h.raw.get("local_ref") or "") != str(match.raw.get("local_ref") or "")
        ):
            changes.append("Hotel reference changed")
        if x.bucket == "Invalid" or (match and match.errors):
            status = "Invalid"
            current = list(match.errors if match and match.errors else prior)
        elif not match:
            status = "Review"
            current = ["Missing or ambiguous revised identifier"]
        elif not a:
            status = "Outstanding"
            current = ["Hotel only"]
        else:
            evidence = candidate.scores.evidence(a.id, match.id)
            current = list(dict.fromkeys(compare(a, match)[0] + list(evidence.flags)))
            risky = (
                bool(evidence.flags)
                or not confirmed
                or any("identity" in c or "reference" in c for c in changes)
            )
            risky = risky or "Previously supplied booking details missing" in changes
            if not risky:
                resolved = [z for z in prior if issue_key(z) not in set(map(issue_key, current))]
                added = [z for z in current if issue_key(z) not in set(map(issue_key, prior))]
            if risky:
                status = "Review"
            elif added:
                status = "New issue"
            elif current:
                status = "Outstanding"
            elif resolved:
                status = "Resolved"
            elif changes:
                status = "Changed confirmed"
            else:
                status = "Unchanged clean"
        row = a or h
        items.append(
            RevisionItem(
                row.id,
                row.guest,
                row.hotel,
                a.id if a else None,
                h.id if h else None,
                match.id if match else None,
                row.ref,
                method,
                confirmed,
                x.status,
                tuple(prior),
                tuple(current),
                tuple(resolved),
                tuple(added),
                tuple(changes),
                status,
                " · ".join(current)
                or ("Verify the corrected stay" if changes else "Details agree"),
            )
        )
    for h in new:
        if h.id in seen:
            continue
        problems = h.errors or ("Additional or unverified hotel row",)
        items.append(
            RevisionItem(
                "V2:" + h.id,
                h.guest,
                h.hotel,
                None,
                None,
                h.id,
                h.ref,
                "Verify manually",
                False,
                "",
                (),
                tuple(problems),
                (),
                tuple(problems),
                (),
                "Invalid" if h.errors else "New issue",
                " · ".join(problems),
            )
        )
    stats = Counter(x.status for x in items)
    original = sum(len(x.previous_issues) for x in items)
    resolved = sum(len(x.resolved_issues) for x in items)
    added = sum(len(x.new_issues) for x in items)
    changed = sum(bool(x.hotel_changes) and x.v1_confirmed for x in items)
    metrics = RevisionMetrics(
        len(items),
        original,
        resolved,
        original - resolved,
        added,
        changed,
        stats["Review"],
        stats["Invalid"],
        stats["Unchanged clean"],
        round(100 * resolved / original, 1) if original else None,
        bool(items) and stats["Unchanged clean"] == len(items),
    )
    return RevisionReport(run.review.run_id, items, metrics, bool(run.preset.get("sandbox")))


def promote(previous, candidate, report, reviewer):
    from .operations import track

    if previous.review.run_id != report.v1_run_id:
        raise ValueError("Compare this revision again.")
    for item in report.items:
        if item.status == "Unchanged clean" and item.v1_confirmed:
            candidate.review.act(
                "Confirm link",
                item.agency_id,
                item.v2_hotel_id,
                "Verified unchanged from " + report.v1_run_id,
                reviewer,
            )
    candidate.preset["revision_individual"] = True
    candidate.scores.batch = False
    candidate.review.history.clear()
    candidate.review.audit = previous.review.audit + candidate.review.audit
    candidate.timeline = previous.timeline + candidate.timeline
    if report.metrics.resolved:
        track(
            candidate,
            "Corrected differences rechecked",
            resolved=report.metrics.resolved,
            outstanding=report.metrics.outstanding,
        )
    track(
        candidate,
        "Revision opened",
        resolved=report.metrics.resolved,
        outstanding=report.metrics.outstanding,
        changed=report.metrics.changed_confirmed,
    )
    return candidate


def export_revision(report: RevisionReport) -> bytes:
    """Export Revision Review comparison as a formula-safe XLSX workbook."""
    book = Workbook()
    book.remove(book.active)

    def add_sheet(title: str, headers: list[str]):
        ws = book.create_sheet(title)
        ws.append(headers)
        ws.freeze_panes = "A2"
        return ws

    m = report.metrics
    summary = add_sheet("Summary", ["Measure", "Result"])
    if report.practice:
        summary.append(["Synthetic practice", "Training only. Do not use for arrivals."])
    summary.append(["V1 Run ID", report.v1_run_id])
    summary.append(
        ["Ready for arrivals", "YES" if m.ready_for_arrivals else "NO — action required"]
    )
    summary.append(["Total records checked", m.total_records])
    summary.append(["Original discrepancies", m.original_discrepancies])
    summary.append(["Resolved discrepancies", m.resolved])
    summary.append(["Remaining discrepancies", m.outstanding])
    summary.append(["Newly introduced discrepancies", m.new_issues])
    summary.append(["Changed confirmed bookings", m.changed_confirmed])
    summary.append(["Requires identity review", m.review_needed])
    summary.append(["Invalid rows", m.invalid])
    summary.append(["Unchanged clean", m.unchanged_clean])
    summary.append(
        ["Resolution %", f"{m.resolution_pct:.1f}%" if m.resolution_pct is not None else "N/A"]
    )

    detail = add_sheet(
        "Revision Review",
        [
            "Status",
            "Guest",
            "Hotel",
            "Shared ID",
            "Agency ID",
            "V1 Hotel ID",
            "V2 Hotel ID",
            "Link Method",
            "V1 Confirmed",
            "V1 Disposition",
            "Previous issues",
            "Current issues",
            "Resolved issues",
            "New issues",
            "Hotel V1→V2 changes",
            "Summary",
        ],
    )
    for item in report.items:
        detail.append(
            [
                item.status,
                item.guest,
                item.hotel,
                item.shared_ref,
                item.agency_id or "",
                item.v1_hotel_id or "",
                item.v2_hotel_id or "",
                item.link_method,
                "Yes" if item.v1_confirmed else "No",
                item.v1_disposition,
                " | ".join(item.previous_issues),
                " | ".join(item.current_issues),
                " | ".join(item.resolved_issues),
                " | ".join(item.new_issues),
                " | ".join(item.hotel_changes),
                item.summary,
            ]
        )

    for ws in book:
        ws.auto_filter.ref = ws.dimensions
        ws.row_dimensions[1].height = 25
        for col in ws.columns:
            width = 14
            for cell in col:
                if isinstance(cell.value, str):
                    cell.value = ILLEGAL_CHARACTERS_RE.sub("", cell.value)
                    cell.data_type = "s"
                    cell.number_format = "@"
                width = max(width, len(str(cell.value or "")) + 4)
                if cell.row == 1:
                    cell.fill = PatternFill("solid", fgColor="185844")
                    cell.font = Font(color="F2EBDD", bold=True)
                    cell.alignment = Alignment(vertical="center")
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(width, 65)

    buf = BytesIO()
    book.save(buf)
    return buf.getvalue()
