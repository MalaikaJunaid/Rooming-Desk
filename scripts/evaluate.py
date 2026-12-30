"""Offline experiments using exclusively supplied adjudicated event records."""

import argparse
import json
import platform
import time
from pathlib import Path

import numpy as np
from rapidfuzz.fuzz import ratio
from scipy.optimize import linear_sum_assignment
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from rooming.assign import assign
from rooming.config import ALIASES, GAP, MIN_SCORE, REF_WEIGHT, STRONG, VERSION
from rooming.hospitality import annotate
from rooming.models import Options
from rooming.normalize import parse
from rooming.operations import utc
from rooming.score import Scores, baseline, gap

SCENARIOS = (
    "clean",
    "mixed",
    "stress",
    "no_ids",
    "duplicates",
    "arabic",
    "missing",
    "bad_ids",
    "revision",
    "multi",
    "imbalance",
)
ABLATIONS = (
    "exact",
    "fuzzy",
    "full",
    "no_tfidf",
    "no_references",
    "no_dates",
    "no_assignment",
    "no_abstention",
    "no_initial_warning",
)


def load_events(data):
    splits = {k: [] for k in ("train", "validation", "test")}
    seen = {}
    for e in data:
        split = e["split"]
        if split not in splits or e["scenario"] not in SCENARIOS or type(e["shared"]) is not bool:
            raise ValueError("Check split, scenario and shared flag.")

        def claim(kind, value):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Missing adjudication key.")
            k = kind, value.strip().casefold()
            if seen.setdefault(k, split) != split:
                raise ValueError("Event, identity or booking crosses splits.")

        claim("event", e["event"])
        a, h = [], []
        labels = {}
        for side, bucket in [("agency", a), ("hotel", h)]:
            if not 1 <= len(e[side]) <= 300:
                raise ValueError("Use 1–300 rows on each side.")
            for i, entry in enumerate(e[side]):
                for field in ("person", "booking"):
                    claim(field, entry[field])
                booking = entry["booking"].strip().casefold()
                if (side, booking) in labels or set(entry["fields"]) - set(ALIASES):
                    raise ValueError("Repeated booking or unsupported field.")
                row = parse(
                    f"{side[0].upper()}:JSON:{i}", entry["fields"], Options(shared=e["shared"])
                )
                labels[side, booking] = (row.id, entry["person"].strip().casefold())
                bucket.append(row)
        truth = {}
        for (side, key), (rid, person) in labels.items():
            if side == "agency" and ("hotel", key) in labels:
                hid, owner = labels["hotel", key]
                if person != owner:
                    raise ValueError("Inconsistent adjudication.")
                truth[rid] = hid
        splits[split].append((annotate(a), annotate(h), truth, e["shared"], e["scenario"]))
    if not all(splits.values()):
        raise ValueError("Supply train, validation and test events.")
    return splits


def features(s, truth, hard=False):
    x = []
    y = []
    indexes = []
    for i, a in enumerate(s.a):
        candidates = np.flatnonzero(~s.foreign[i])
        if hard:
            ranked = sorted(candidates, key=lambda j: -s.name[i, j])
            candidates = [
                j for pos, j in enumerate(ranked) if pos < 12 or truth.get(a.id) == s.h[j].id
            ]
        for j in candidates:
            h = s.h[j]
            x.append(
                [
                    s.name[i, j],
                    ratio(a.name.split()[-1], h.name.split()[-1]) / 100,
                    int(a.name[0] == h.name[0]),
                    s.token[i, j],
                    abs((a.arrival - h.arrival).days),
                    abs((a.departure - h.departure).days),
                    int(s.room[i, j]),
                    int(s.boost[i, j]),
                    abs(a.nights - h.nights),
                    sum(not val for val in (a.room, h.room, a.ref, h.ref, a.rooms, h.rooms)),
                ]
            )
            y.append(int(truth.get(a.id) == h.id))
            indexes.append((i, j))
    return np.array(x), np.array(y), indexes


def train_sets(split, hard):
    pairs = [features(Scores(a, h, shared), truth, hard) for a, h, truth, shared, _ in split]
    usable = [(x, y) for x, y, _ in pairs if len(x)]
    if not usable:
        raise ValueError("No training candidates.")
    x, y = map(np.concatenate, zip(*usable))
    if len(set(y)) < 2:
        raise ValueError("Each learning split needs positive and negative examples.")
    return x, y


def fit(splits):
    x, y = train_sets(splits["train"], True)
    vx, vy = train_sets(splits["validation"], False)
    models = dict(
        logistic=make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
        forest=RandomForestClassifier(n_estimators=100, random_state=11, n_jobs=1),
        boost=HistGradientBoostingClassifier(random_state=11, early_stopping=False),
    )
    fitted = {}
    for label, model in models.items():
        model.fit(x, y)
        calibration = LogisticRegression().fit(model.predict_proba(vx)[:, 1:2], vy)
        fitted[label] = (model, calibration)
    return fitted


def evaluate_one(event, method, models):
    a, h, truth, shared, _ = event
    start = time.perf_counter()
    if method == "no_references":
        shared = False
    s = Scores(a, h, shared)
    pred = {}
    calibration = None
    if s.values.size:
        values = s.values.copy()
        if method == "fuzzy":
            values = s.token
        if method in ("no_dates", "no_tfidf"):
            lexical = (
                s.name
                if method == "no_dates"
                else np.where(s.translated, s.name, (0.45 * s.token + 0.25 * s.direct) / 0.7)
            )
            dates = int(method != "no_dates")
            base = (0.7 * lexical + dates * (0.15 * s.arrival + 0.10 * s.stay) + 0.05 * s.room) / (
                0.7 + dates * 0.25 + 0.05 * s.known
            )
            values = np.where(s.boost, REF_WEIGHT + (1 - REF_WEIGHT) * base, base)
        if method in models:
            x, y, idx = features(s, truth)
            if len(x):
                model, cal = models[method]
                raw = model.predict_proba(x)[:, 1:2]
                probs = cal.predict_proba(raw)[:, 1]
                calibration = dict(
                    n=len(y),
                    raw_brier=float(np.mean((raw[:, 0] - y) ** 2)),
                    brier=float(np.mean((probs - y) ** 2)),
                )
                values = np.zeros_like(values)
                for ij, p in zip(idx, probs):
                    values[ij] = p
        s.values = values
        s.eligible = np.where(s.block, -1.0, values)
        s.ga = gap(s.eligible)
        s.gh = gap(s.eligible.T).T
        if method == "exact":
            for p in {r.hotel.casefold() for r in a}:
                pairs = baseline(
                    [r for r in s.a if r.hotel.casefold() == p],
                    [r for r in s.h if r.hotel.casefold() == p],
                )
                pred.update({k: v for k, v in pairs.items() if not s.block[s.ai[k], s.hi[v]]})
        elif method == "no_assignment":
            for i, line in enumerate(s.eligible):
                if line.max() > MIN_SCORE:
                    pred[s.a[i].id] = s.h[line.argmax()].id
        elif method == "no_abstention":
            ii, jj = linear_sum_assignment(s.eligible, maximize=True)
            pred = {s.a[i].id: s.h[j].id for i, j in zip(ii, jj) if not s.block[i, j]}
        else:
            pred = assign(s, {}, set())
    elapsed = round(1000 * (time.perf_counter() - start), 3)
    strong = {}
    for aid, hid in pred.items():
        ev = s.evidence(aid, hid)
        if ev.strong or (
            method == "no_initial_warning"
            and ev.score >= STRONG
            and set(ev.flags) == {"Initial mismatch"}
        ):
            strong[aid] = hid
    tp = sum(truth.get(k) == v for k, v in pred.items())

    def div(n, d):
        return n / d if d else None

    return dict(
        correct=tp,
        proposed=len(pred),
        true=len(truth),
        precision=div(tp, len(pred)),
        recall=div(tp, len(truth)),
        f1=div(2 * tp, len(pred) + len(truth)),
        false_links=len(pred) - tp,
        reused=len(pred) - len(set(pred.values())),
        abstentions=len(s.a) - len(pred),
        invalid=len(a) + len(h) - len(s.a) - len(s.h),
        coverage=div(len(pred), len(a)),
        strong=len(strong),
        strong_precision=div(sum(truth.get(k) == v for k, v in strong.items()), len(strong)),
        manual_rows=len(a) - len(strong),
        inference_ms=elapsed,
        calibration=calibration,
    )


def benchmark(data):
    splits = load_events(data)
    with threadpool_limits(limits=1):
        models = fit(splits)
        results = []
        for e in splits["test"]:
            results.append(
                dict(
                    scenario=e[4],
                    agency=len(e[0]),
                    hotel=len(e[1]),
                    methods={m: evaluate_one(e, m, models) for m in (*ABLATIONS, *models)},
                )
            )
    return dict(
        version=VERSION,
        utc=utc(),
        python=platform.python_version(),
        platform=platform.system(),
        thresholds=[MIN_SCORE, STRONG, GAP],
        split_events={k: len(v) for k, v in splits.items()},
        missing_scenarios=sorted(set(SCENARIOS) - {e[4] for e in splits["test"]}),
        results=results,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("labels", type=Path)
    p.add_argument("--out", type=Path, default=Path("evaluation"))
    args = p.parse_args()
    result = benchmark(json.loads(args.labels.read_text(encoding="utf-8-sig")))
    args.out.mkdir(exist_ok=True, parents=True)
    dest = args.out / f"results-{VERSION}-{time.time_ns()}.json"
    with dest.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, allow_nan=False)
    print(dest)


if __name__ == "__main__":
    main()
