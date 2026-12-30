"""Policy validation, handover decisions and aggregate-only operational diagnostics."""

import json
import logging
import sys
from collections import Counter
from datetime import UTC, datetime

from .hospitality import compare_money

log = logging.getLogger("rooming")
if not log.handlers:
    log.setLevel(logging.INFO)
    log.addHandler(logging.StreamHandler(sys.stderr))
    log.propagate = False


def policy(cfg):
    p = cfg.get("policy", {})
    if not isinstance(p, dict) or set(p) - {"currency", "threshold", "approval"}:
        raise ValueError("Check profile settings.")
    currency = p.get("currency", "")
    threshold = p.get("threshold", 92)
    approval = p.get("approval", "batch")
    if (
        currency not in ("", "AED", "USD", "EUR", "GBP", "SAR", "PKR", "QAR")
        or type(threshold) is not int
        or not 92 <= threshold <= 100
        or approval not in ("individual", "batch")
    ):
        raise ValueError("Choose a supported currency, approval rule and threshold from 92 to 100.")
    return dict(currency=currency, threshold=threshold, approval=approval)


def utc():
    return datetime.now(UTC).isoformat()


def track(run, stage, **numbers):
    entry = dict(
        run=run.review.run_id,
        utc=utc(),
        stage=stage,
        **{k: v for k, v in numbers.items() if type(v) in (int, float)},
    )
    run.timeline.append(entry)
    log.info(json.dumps(entry))


def overview(run):
    rows = run.items()
    critical = sum(
        x.outstanding
        and (
            x.bucket in ("Invalid", "Agency Only")
            or any(
                w in i.lower()
                for w in (
                    "arrival",
                    "checkout",
                    "duration",
                    "allocated twice",
                    "room count",
                    "conflicting shared",
                )
                for i in x.issues
            )
        )
        for x in rows
    )
    waiting = sum(x.bucket != "Confirmed" or x.outstanding for x in rows)
    open_count = sum(x.outstanding for x in rows)
    ready = bool(rows) and not waiting
    detail = Counter()
    amounts = Counter()
    for x in rows:
        if x.outstanding or x.bucket != "Confirmed":
            detail[
                {
                    "Invalid": "Repair invalid rows",
                    "Agency Only": "Locate missing confirmations",
                    "Hotel Only": "Check unexpected stays",
                    "Pending": "Verify proposed links",
                }.get(
                    x.bucket,
                    "Follow up with hotel"
                    if x.status == "Correction requested"
                    else "Decide on linked discrepancies",
                )
            ] += 1
        m = compare_money(x.a, x.h)
        if m.delta is not None:
            amounts[x.bucket + " · " + m.currency] += m.delta
    return dict(
        status="Ready for handover"
        if ready
        else "Critical discrepancies outstanding"
        if critical
        else "Review required",
        ready=ready,
        critical=critical,
        waiting=waiting,
        open=open_count,
        resolved=sum(x.status == "Resolved" for x in rows),
        accepted=sum(x.status == "Accepted difference" for x in rows),
        actions=dict(detail),
        money=dict(amounts),
        invalid_pct=round(
            100 * sum(bool(r.errors) for r in run.rows.values()) / max(1, len(run.rows)), 1
        ),
        abstention_pct=round(
            100
            * (len(run.scores.a) - len(run.review.pending) - len(run.review.state.locked))
            / max(1, len(run.scores.a)),
            1,
        ),
        override_pct=round(
            100
            * sum(bool(a.get("override")) for a in run.review.audit)
            / max(1, sum(a.get("action") == "Confirm link" for a in run.review.audit)),
            1,
        ),
        overrides=sum(bool(a.get("override")) for a in run.review.audit),
        failures=sum(t.get("failures", 0) for t in run.timeline),
        timings=run.timings,
    )


def explain(x):
    if not x.evidence:
        return "Check both lists before linking."
    e = x.evidence
    bits = [
        e.reference,
        "names agree after normalization" if x.a.name == x.h.name else "name spellings differ",
        "same check-in" if x.a.arrival == x.h.arrival else "check-in changed",
        "same length of stay" if x.a.nights == x.h.nights else "stay length changed",
    ]
    if e.room is not None:
        bits.append("equivalent room category" if e.room else "room category changed")
    bits.append("close alternative" if min(e.gaps) < 0.08 else "clear margin on both sides")
    if e.flags:
        bits.append("verify " + ", ".join(e.flags))
    return " · ".join(bits) + "."
