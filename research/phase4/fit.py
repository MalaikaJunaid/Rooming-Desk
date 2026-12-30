"""Fit all heads on shared features, select validation policies, then freeze."""

import json
import sys
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from corpus import DATA_SHA, PRIOR, SEED, events, fingerprint, partition
from matcher import (
    CHECKSUMS,
    FEATURES,
    ORDER,
    VERSION,
    character,
    checked,
    desk,
    digest,
    initialize_device,
    length_ratio,
    load_tfidf,
    matrix,
    phonetic,
    propose,
    roman,
    routed,
    score,
)
from neural import GRU, Mini

GRID = [
    0,
    0.02,
    0.05,
    0.1,
    0.15,
    0.2,
    0.25,
    0.3,
    0.35,
    0.4,
    0.45,
    0.5,
    0.55,
    0.6,
    0.65,
    0.7,
    0.72,
    0.75,
    0.8,
    0.825,
    0.85,
    0.875,
    0.9,
    0.925,
    0.95,
    0.975,
    0.99,
    1.0,
]
COST = 5
GATE = dict(
    precision=0.98,
    recall=0.90,
    max_absent_rate=0.03,
    max_p95_ms=50,
    max_peak_rss_mib=1024,
)


def fit(cache, dest, profile, device):
    initialize_device(device)
    parts = partition(cache, profile == "quick")
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), dtype=np.float32)
    vec.fit([roman(s) for pair in parts["train"] for s in pair])
    (dest / "tfidf.json").write_text(
        json.dumps(
            dict(
                vocabulary={k: int(v) for k, v in vec.vocabulary_.items()},
                idf=vec.idf_.tolist(),
            )
        )
    )
    restored = load_tfidf(dest / "tfidf.json")
    gru = GRU(
        dest / "gru.safetensors",
        json.loads((dest / "alphabet.json").read_text()),
        device,
    )
    folder = cache / "MiniLM"
    for f in CHECKSUMS:
        checked(folder, f, CHECKSUMS)
    mini = Mini(folder, device)

    def features(A, E):
        ch = character(A, E, restored)
        assert np.allclose(ch, character(A, E, vec), atol=1e-6)
        return dict(
            P=phonetic(A, E),
            C=ch,
            L=length_ratio(A, E),
            G=gru(A, E),
            A=desk(A, E),
            M=mini(A, E),
        )

    stack = [(features(A, E), y) for A, E, y, _ in events(parts["stack"], 4101)]
    heads = {}
    for k in ["PC", "PG", "CG", "Light", "Full"]:
        x = np.vstack([matrix(row, k) for row, y in stack]).reshape(-1, len(FEATURES[k]) + 1)
        y = np.vstack([y for row, y in stack]).ravel().astype(int)
        fit_model = make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED)
        )
        fit_model.fit(x, y)
        norm, lin = fit_model.steps[0][1], fit_model.steps[1][1]
        w = lin.coef_[0] / norm.scale_
        heads[k] = dict(w=w.tolist(), b=float(lin.intercept_[0] - w @ norm.mean_))
        exported = np.vstack([score(row, k, heads) for row, _ in stack]).ravel()
        assert np.allclose(exported, fit_model.predict_proba(x)[:, 1], atol=1e-8)
    vals = []
    for A, E, y, _ in events(parts["validation"], 4102):
        cached = features(A, E)
        vals.append(
            (
                {key: routed(A, E, key, heads, lambda k, ix: cached[k][ix]) for key in ORDER},
                y,
            )
        )
    grid = {}
    selected = {}
    for k in ORDER:
        rows = []
        for cut in GRID:
            tp = fp = fn = absent = no_pair = 0
            for scores, y in vals:
                h = propose(scores[k], cut)
                correct = int((h & y).sum())
                tp += correct
                fp += int(h.sum()) - correct
                fn += int(y.sum()) - correct
                absent += int(h[~y.any(axis=1)].sum())
                no_pair += int((~y.any(axis=1)).sum())
            rows.append(
                dict(
                    cut=cut,
                    tp=tp,
                    fp=fp,
                    fn=fn,
                    loss=COST * fp + fn,
                    precision=tp / (tp + fp) if tp + fp else None,
                    recall=tp / (tp + fn),
                    absent_rate=absent / no_pair,
                )
            )
        grid[k] = rows
        selected[k] = min(rows, key=lambda r: (r["loss"], r["fp"], -r["tp"], -r["cut"]))
    # Prefer a cheaper graph when validation loss is within 10% of the best feasible value.
    feasible = [
        k
        for k in ORDER
        if (selected[k]["precision"] or 0) >= GATE["precision"]
        and selected[k]["recall"] >= GATE["recall"]
        and selected[k]["absent_rate"] <= GATE["max_absent_rate"]
    ]
    ranking = ["Phonetic", "PC", "PG", "CG", "Adaptive", "Light", "Cascade", "Full"]
    allowed = feasible or ORDER
    best = min(selected[k]["loss"] for k in allowed)
    candidate = next(k for k in ranking if k in allowed and selected[k]["loss"] <= 1.10 * best)
    policy = dict(
        version=VERSION,
        heads=heads,
        cutoffs={k: r["cut"] for k, r in selected.items()},
        candidate=candidate,
        validation_pass=bool(feasible),
        gate=GATE,
        fp_cost=COST,
        profile=profile,
        research_only=True,
        phase3=PRIOR,
        split=fingerprint(parts),
        corpus=DATA_SHA,
    )
    (dest / "policy.json").write_text(json.dumps(policy, indent=2, allow_nan=False))
    (dest / "manifest.json").write_text(
        json.dumps(
            dict(
                version=VERSION,
                sha256={
                    f: digest(dest / f)
                    for f in [
                        "policy.json",
                        "alphabet.json",
                        "tfidf.json",
                        "gru.safetensors",
                    ]
                },
            ),
            indent=2,
        )
    )
    (dest / "validation.json").write_text(
        json.dumps(dict(selection=selected, grid=grid, feasible=feasible))
    )
    print(
        "Validation choice",
        candidate,
        selected[candidate],
        "eligible",
        feasible,
        flush=True,
    )


if __name__ == "__main__":
    fit(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
