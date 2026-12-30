from dataclasses import dataclass

from .config import MIN_SCORE
from .hospitality import compare_money
from .models import Evidence, Row


@dataclass
class Item:
    a: Row | None
    h: Row | None
    bucket: str
    issues: list[str]
    status: str = "Open"
    note: str = ""
    evidence: Evidence | None = None
    delta: int | None = None

    @property
    def key(self):
        return (self.a or self.h).id

    @property
    def outstanding(self):
        return bool(self.issues) and self.status in ("Open", "Correction requested")

    @property
    def label(self):
        return (self.a or self.h).guest


def compare(a, h):
    issues = []
    if a.arrival != h.arrival:
        issues.append("Arrival changed")
    if a.departure != h.departure:
        n = (h.departure - a.departure).days
        issues.append(
            f"Hotel checkout is {abs(n)} night{'s' if abs(n) > 1 else ''} {'earlier' if n < 0 else 'later'}"
        )
    if a.nights != h.nights:
        if issues:
            issues[-1] += f" ({a.nights} → {h.nights} nights)"
        else:
            issues.append(f"Duration changed from {a.nights} to {h.nights} nights")
    if a.room and h.room and a.room != h.room:
        issues.append("Room type changed")
    if a.rooms and h.rooms and a.rooms != h.rooms:
        issues.append("Room count changed")
    if a.unit and h.unit and a.unit.casefold() != h.unit.casefold():
        issues.append("Room number changed")
    issues.extend(compare_money(a, h).issues)
    delta = h.rooms * h.nights - a.rooms * a.nights if h.rooms and a.rooms else None
    return issues, delta


def reconcile(run) -> list[Item]:
    review = run.review
    d = review.state
    links = d.locked | review.pending
    used = set(links.values())
    out = []
    for row in run.rows.values():
        if row.id in used:
            continue
        left = row.id.startswith("A:")
        a, h = (row, None) if left else (None, row)
        warnings = list(run.scores.warnings[row.id])
        if row.errors:
            out.append(Item(a, h, "Invalid", list(row.errors) + warnings))
        elif row.id in links:
            h = run.rows[links[row.id]]
            ev = run.scores.evidence(a.id, h.id)
            issues, delta = compare(a, h)
            bucket = "Confirmed" if a.id in d.locked else "Pending"
            status, note = d.disposition.get(a.id, ("Open", ""))
            out.append(Item(a, h, bucket, issues + list(ev.flags), status, note, ev, delta))
        else:
            if left:
                contested = (
                    any(run.scores.eligible[run.scores.ai[row.id], :] > MIN_SCORE)
                    if run.scores.h
                    else False
                )
            else:
                contested = (
                    any(run.scores.eligible[:, run.scores.hi[row.id]] > MIN_SCORE)
                    if run.scores.a
                    else False
                )
            issue = (
                "Competing candidates"
                if contested
                else ("Missing confirmation" if left else "Hotel only")
            )
            out.append(Item(a, h, "Agency Only" if left else "Hotel Only", [issue] + warnings))

    def order(x):
        rank = (
            0
            if x.status == "Correction requested"
            else 1
            if x.outstanding and x.delta is not None and x.delta < 0
            else 2
            if x.outstanding
            else 3
            if x.bucket == "Pending"
            else 4
        )
        return (rank, x.key in d.deferred, str((x.a or x.h).arrival), x.key)

    return sorted(out, key=order)


def totals(items):
    vals = [x.delta for x in items if x.bucket == "Confirmed" and x.delta is not None]
    return {
        "Agency": sum(x.a is not None for x in items),
        "Hotel": sum(x.h is not None for x in items),
        "Confirmed": sum(x.bucket == "Confirmed" for x in items),
        "Open issues": sum(len(x.issues) for x in items if x.outstanding),
        "Pending": sum(x.bucket == "Pending" for x in items),
        "Corrections": sum(x.status == "Correction requested" for x in items),
        "Agency only": sum(x.bucket == "Agency Only" for x in items),
        "Hotel only": sum(x.bucket == "Hotel Only" for x in items),
        "Invalid": sum(x.bucket == "Invalid" for x in items),
        "Confirmed room-night change": sum(vals) if vals else None,
        "Comparable pairs": len(vals),
    }
