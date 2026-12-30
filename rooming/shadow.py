"""Opt-in, session-local evaluation. No mutation of the operational Run."""

import json
import re
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

import numpy as np

from . import pg_model as pg
from .assign import assign
from .models import Options
from .normalize import parse
from .service import Run

MARGIN = 0.05
CHOICES = ("Same stay", "Different stay", "Unsure", "Clear")
VERSION = "5.0.0"


def example():
    """Isolated fictional cases for exercising the actual comparison code."""

    def side(prefix, names):
        return [
            parse(
                f"{prefix}:practice:{i}",
                dict(guest_name=n, arrival="2027-01-03", nights=2, rooms=1),
                Options(),
            )
            for i, n in enumerate(names)
        ]

    return Run(
        side("A", ["سعيد", "محمد", "ريم", "مريم", "فاطمة علي", "Layla", "Hana", "نور Ali"]),
        side("H", ["Reem", "Said", "Mohammed", "Mariam", "Mariam", "Fatima Ali", "ليلى", "Hana"]),
        Options(),
    )


def detect(name):
    """Use normalized Desk tokens. Keep token boundaries and reject mixed forms."""
    parts = name.split()
    if 1 <= len(parts) <= 4:
        for kind, pat in (("ar", "[ء-يپچژگکڤی]{2,20}"), ("en", "[a-z]{2,20}")):
            if all(re.fullmatch(pat, t) for t in parts):
                return kind, [pg.norm(t) for t in parts]
    return "", []


def groups(scores):
    a, h = [[detect(r.name) for r in side] for side in (scores.a, scores.h)]
    for lang, other in (("ar", "en"), ("en", "ar")):
        for count in range(1, 5):
            left = [i for i, (k, t) in enumerate(a) if k == lang and len(t) == count]
            right = [j for j, (k, t) in enumerate(h) if k == other and len(t) == count]
            if not left or not right:
                continue
            valid = ~scores.block[np.ix_(left, right)]
            if valid.any():
                yield left, right, valid, lang, [a[i][1] for i in left], [h[j][1] for j in right]


def evaluate(run, batches, model, cut):
    scores = run.scores
    desk = assign(scores, {}, set())
    records = []
    for left, right, valid, lang, a, h in batches:
        arabic, latin = (a, h) if lang == "ar" else (h, a)
        # Only compare aligned positions. A weak token vetoes a multi-part suggestion.
        layers = []
        for ar, en in zip(zip(*arabic), zip(*latin), strict=True):
            if model is None:
                p = pg.phonetic(ar, en)
                layers.append((p, p, None, None, None))
            else:
                layers.append(model.features(ar, en))
        raw = np.minimum.reduce([layer[0] for layer in layers])
        matrix = np.where(valid, raw if lang == "ar" else raw.T, -1)
        proposed = pg.propose(matrix, cut)
        for i, ai in enumerate(left):
            if not valid[i].any():
                continue
            aid = scores.a[ai].id
            desk_id = desk.get(aid)
            j = int(matrix[i].argmax())
            hj = right[j]
            best = float(matrix[i, j])
            competitor = max(
                np.delete(matrix[i], j).max(initial=-1), np.delete(matrix[:, j], i).max(initial=-1)
            )
            gap = float(best - competitor) if competitor >= 0 else None
            if best <= cut:
                reason = "Below cutoff"
            elif gap is not None and gap < MARGIN:
                reason = "Ambiguous"
            elif not proposed[i, j]:
                reason = "Contested"
            else:
                reason = "Proposed"
            suggestion = hj if reason == "Proposed" else None
            x, y = (i, j) if lang == "ar" else (j, i)
            tokens = []
            for k, (v, p, g, length, generated) in enumerate(layers):
                tokens.append(
                    dict(
                        ar=arabic[x][k],
                        en=latin[y][k],
                        generated=generated[x] if generated else None,
                        phonetic=float(p[x, y]),
                        gru=float(g[x, y]) if g is not None else None,
                        length=float(length[x, y]) if length is not None else None,
                        score=float(v[x, y]),
                    )
                )
            baseline = scores.hi.get(desk_id)
            comparable = (
                baseline is None or baseline in right and bool(valid[i, right.index(baseline)])
            )
            records.append(
                dict(
                    i=ai,
                    desk=baseline,
                    candidate=hj,
                    shadow=suggestion,
                    scope="Single" if len(tokens) == 1 else "Multi",
                    status=reason,
                    different=(baseline != suggestion) if comparable else None,
                    desk_score=float(scores.values[ai, hj]),
                    score=best,
                    gap=gap,
                    reference=scores.evidence(aid, scores.h[hj].id).reference,
                    tokens=tokens,
                )
            )
    return sorted(records, key=lambda r: r["i"])


def compare(run, folder=pg.ROOT):
    start = perf_counter()
    method, cut, rows, warning = "Review only", None, [], ""
    try:
        batches = list(groups(run.scores))
        if not batches:
            method = "No eligible pairs"
        else:
            policy = pg.policy(folder)
            try:
                model = pg.Model(folder)
                rows = evaluate(run, batches, model, model.cut)
                method, cut = "PG", model.cut
            except Exception:
                # Discard the entire neural pass. Never mix methods inside a report.
                fallback = policy["cutoffs"]["Phonetic"]
                rows = evaluate(run, batches, None, fallback)
                method, cut = "Phonetic", fallback
                warning = (
                    "The neural model failed verification or inference. Showing phonetics only."
                )
    except Exception:
        warning = "Comparison unavailable. Check the study files. The review queue is unchanged."
    elapsed = (perf_counter() - start) * 1000
    return dict(
        id=uuid4().hex,
        run=run.review.run_id,
        at=datetime.now(UTC).isoformat(),
        version=pg.VERSION,
        wrapper=VERSION,
        method=method,
        cut=cut,
        margin=MARGIN,
        warning=warning,
        ms=round(elapsed, 2),
        rows=rows,
        feedback={},
        total=sum(r.id.startswith("A:") for r in run.rows.values()),
    )


def feedback(report, snapshot, i, choice):
    if (
        snapshot != report["id"]
        or type(i) is not int
        or choice not in CHOICES
        or not any(r["i"] == i for r in report["rows"])
    ):
        raise ValueError("Reopen the current comparison and select a valid candidate.")
    if choice == "Clear":
        report["feedback"].pop(i, None)
    else:
        report["feedback"][i] = choice


def dashboard(run, report, history, demo=False, export=False):
    if report["run"] != run.review.run_id:
        raise ValueError("Run a fresh comparison for this review.")
    scores, state = run.scores, run.review.state
    result = {k: v for k, v in report.items() if k not in ("run", "feedback", "rows")}
    result.update(demo=demo, history=history, rows=[], labels="Unverified operator evidence")
    for row in report["rows"]:
        x = row.copy()
        agency = scores.a[x["i"]]
        locked = scores.hi.get(state.locked.get(agency.id))
        rejected = [scores.hi[k] for k in run.review.rejected_for(agency.id)]
        x.update(locked=locked, rejected=rejected, feedback=report["feedback"].get(x["i"]))
        if export:
            x["tokens"] = [
                {k: t[k] for k in ("phonetic", "gru", "length", "score")} for t in x["tokens"]
            ]
        else:
            x.update(
                agency=agency.guest,
                hotel=scores.h[x["candidate"]].guest,
                desk_name=scores.h[x["desk"]].guest if x["desk"] is not None else None,
            )
        result["rows"].append(x)
    return result


def handle(state, message):
    run = state.get("run")
    demo = run is None
    if demo:
        if state.get("tables") or message.get("run"):
            raise ValueError("Finish comparing the files first.")
        if "lab_example" not in state:
            state["lab_example"] = example()
        run = state["lab_example"]
    elif message.get("run") != run.review.run_id:
        raise ValueError("Reopen the current review.")
    action = message["action"]
    if action == "labRun":
        prior = state.get("lab_report")
        report = compare(run)
        report["demo"] = demo
        report["source"] = (
            "fictional" if demo else "sandbox" if run.preset.get("sandbox") else "local"
        )
        report["model_sha256"] = pg.HASHES["gru.safetensors"] if report["method"] == "PG" else None
        if prior and prior["run"] == report["run"]:
            # Retain ratings only if the exact same pair is still on screen.
            old = {(x["i"], x["candidate"]): prior["feedback"].get(x["i"]) for x in prior["rows"]}
            report["feedback"] = {
                x["i"]: old[x["i"], x["candidate"]]
                for x in report["rows"]
                if old.get((x["i"], x["candidate"]))
            }
        state["lab_report"] = report
        hist = state.setdefault("lab_history", [])
        hist.append({k: report[k] for k in ("method", "ms", "at")})
        del hist[:-50]
        return
    report = state.get("lab_report")
    if not report or report["run"] != run.review.run_id or report["id"] != message.get("snapshot"):
        raise ValueError("This comparison changed. Reopen the lab.")
    if action == "labFeedback":
        feedback(report, message["snapshot"], message["index"], message["choice"])
    elif action == "labExport":
        return json.dumps(
            dashboard(run, report, state["lab_history"], demo, True), indent=2, allow_nan=False
        ).encode()


def current(state):
    report = state.get("lab_report")
    if not report:
        return None
    run = state.get("run") or state.get("lab_example")
    if (
        run is None
        or report["run"] != run.review.run_id
        or report["demo"] != (state.get("run") is None)
    ):
        return None
    return dashboard(run, report, state["lab_history"], report["demo"])


def clear(state):
    for key in ("lab_report", "lab_history", "lab_example"):
        state.pop(key, None)
