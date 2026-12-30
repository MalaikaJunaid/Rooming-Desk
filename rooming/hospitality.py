"""Optional accommodation rules. Money is stored as integer minor units."""

import re
from collections import defaultdict
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation


def text(raw, key):
    value = raw.get(key)
    return str(value).strip() if value is not None else ""


def minor(v):
    if not v:
        return None
    if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", v):
        raise ValueError("Use a non-negative total with up to two decimals")
    return int(Decimal(v) * 100)


def financials(raw, errors, warnings):
    currency = text(raw, "currency").upper()
    amount = extras = None
    if text(raw, "total") or text(raw, "extras"):
        if currency not in {"AED", "USD", "EUR", "GBP", "SAR", "PKR", "QAR"}:
            warnings.append("Check charges · unsupported or missing currency")
            currency = ""
        for k in ("total", "extras"):
            try:
                val = minor(text(raw, k))
                if k == "total":
                    amount = val
                else:
                    extras = val
            except (InvalidOperation, ValueError):
                warnings.append(
                    f"Check charges · {k} requires a positive amount or zero with up to two decimals"
                )
        if amount is not None and extras is not None and extras > amount:
            warnings.append("Check charges · extras exceed inclusive total")
            amount = None
    return currency, amount, extras


def annotate(rows):
    # A departure and a check-in on the same date do not overlap.
    grouped = defaultdict(list)
    for r in rows:
        if not r.errors and r.unit:
            grouped[r.hotel.casefold(), r.unit.casefold()].append(r)
    conflicts = set()
    for group in grouped.values():
        active = []
        for row in sorted(group, key=lambda x: x.arrival):
            active = [x for x in active if x.departure > row.arrival]
            if active:
                conflicts.add(row.id)
                conflicts.update(x.id for x in active)
            active.append(row)
    return [
        replace(r, warnings=r.warnings + ("Room allocated twice for overlapping dates",))
        if r.id in conflicts
        else r
        for r in rows
    ]


@dataclass(frozen=True)
class Charges:
    currency: str = ""
    delta: int | None = None
    extra_delta: int | None = None
    issues: tuple[str, ...] = ()


def compare_money(a, h):
    if not a or not h or all(x is None for x in (a.amount, h.amount, a.extras, h.extras)):
        return Charges()
    if not a.currency or a.currency != h.currency:
        return Charges(issues=("Charges cannot be compared · verify currencies",))
    issues = []
    delta = extra = None
    if a.amount is None or h.amount is None:
        issues.append("Missing booking total")
    else:
        delta = h.amount - a.amount
        if delta:
            issues.append("Higher hotel total" if delta > 0 else "Lower hotel total")
    if h.extras is not None and a.extras is not None:
        extra = h.extras - a.extras
        if extra > 0:
            issues.append("Additional charges")
    elif h.extras:
        issues.append("Extras need approval · agency amount unknown")
    elif a.extras:
        issues.append("Missing hotel extras breakdown")
    return Charges(a.currency, delta, extra, tuple(issues))


def property_key(r):
    return r.hotel.strip().casefold()


def compatible(a, h):
    return property_key(a) == property_key(h)
