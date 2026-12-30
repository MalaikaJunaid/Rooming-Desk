"""Reproduce training and measure the same frozen weights on each available device."""

import argparse
import importlib.metadata as pkg
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from corpus import events, fingerprint, partition, prepare
from matcher import FEATURES, MODEL, ORDER, REV, VERSION

ROOT = Path(__file__).resolve().parent
ENV = {
    **os.environ,
    "PYTHONUTF8": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1",
    "TOKENIZERS_PARALLELISM": "false",
    "USE_TF": "0",
    "USE_FLAX": "0",
}


def worker(name, *args, **kwargs):
    return subprocess.run(
        [sys.executable, str(ROOT / name), *map(str, args)],
        check=True,
        env=ENV,
        **kwargs,
    )


def truth_counts(hits, batches):
    if len(hits) != len(batches):
        raise ValueError("Missing predictions")
    records = []
    for indices, (A, E, y, mode) in zip(hits, batches):
        h = np.zeros_like(y)
        for i, j in indices:
            if h[i].any() or h[:, j].any():
                raise ValueError("One-to-one violation")
            h[i, j] = True
        absent = ~y.any(axis=1)
        records.append(
            [
                int((h & y).sum()),
                int((h & ~y).sum()),
                int((~h & y).sum()),
                int(h[absent].sum()),
                int(absent.sum()),
                len(A),
            ]
        )
    return np.array(records)


def summarize(records, cost):
    tp, fp, fn, bad_abs, absent, n = map(int, records.sum(axis=0))
    return dict(
        tp=tp,
        fp=fp,
        fn=fn,
        precision=tp / (tp + fp) if tp + fp else None,
        recall=tp / (tp + fn),
        f1=2 * tp / (2 * tp + fp + fn),
        coverage=(tp + fp) / n,
        loss=cost * fp + fn,
        queries=n,
        absent_fp=bad_abs,
        absent=absent,
        absent_rate=bad_abs / absent,
    )


def bootstrap(a, b, strata):
    rng = np.random.default_rng(4104)
    ix = np.hstack([rng.choice(ids, (2000, len(ids))) for ids in strata.values()])

    def f1(x):
        tp, fp, fn = x[ix, :3].sum(1).T
        return 2 * tp / (2 * tp + fp + fn)

    delta = f1(a) - f1(b)
    return [float(v) for v in np.quantile(delta, [0.025, 0.975])]


def benchmark(cache, dest, out, devices, repeats):
    p = json.loads((dest / "policy.json").read_text())
    selection = json.loads((dest / "validation.json").read_text())["selection"]
    parts = partition(cache, p["profile"] == "quick")
    if fingerprint(parts) != p["split"]:
        raise ValueError("Split changed.")
    test = events(parts["test"], 4103)
    warmup = events(parts["validation"], 4102)[0]
    strata = {
        k: np.array([j for j, x in enumerate(test) if x[-1] == k])
        for k in ("Random", "Similar spellings")
    }
    payload = json.dumps(dict(warmup=warmup[:2], tests=[z[:2] for z in test]))
    rows = []
    bykey = {}
    predictions = {}
    comparisons = {}
    for device in devices:
        for method in ORDER:
            if device == "cuda" and "G" not in FEATURES[method]:
                continue
            print(f"Measuring {method} on {device}", flush=True)
            result = worker(
                "worker.py",
                time.time(),
                dest,
                cache,
                method,
                device,
                repeats,
                input=payload,
                stdout=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            got = json.loads(result.stdout.strip().splitlines()[-1])
            record = truth_counts(got["hits"], test)
            predictions[device, method] = got["hits"]
            bykey[device, method] = record
            row = dict(
                **got["metrics"],
                **summarize(record, p["fp_cost"]),
                cutoff=p["cutoffs"][method],
                scenarios={
                    name: summarize(record[ids], p["fp_cost"]) for name, ids in strata.items()
                },
            )
            if device == "cuda":
                row["changed_batches_vs_cpu"] = sum(
                    x != y for x, y in zip(got["hits"], predictions["cpu", method])
                )
            rows.append(row)
            print(
                f"  F1 {row['f1']:.4f}   FP {row['fp']}   median {row['p50_ms']:.2f} ms",
                flush=True,
            )
    for method in ORDER:
        diff = bootstrap(bykey["cpu", method], bykey["cpu", "Full"], strata)
        comparisons[method] = dict(
            delta_f1=rows[ORDER.index(method)]["f1"] - rows[ORDER.index("Full")]["f1"],
            interval=diff,
        )
    key = p["candidate"]
    choice = rows[ORDER.index(key)]
    gate = p["gate"]
    checks = dict(
        study=p["profile"] == "study",
        validation=p["validation_pass"],
        precision=(choice["precision"] or 0) >= gate["precision"],
        recall=choice["recall"] >= gate["recall"],
        absence=choice["absent_rate"] <= gate["max_absent_rate"],
        latency=choice["p95_ms"] <= gate["max_p95_ms"],
        memory=choice["peak_rss_mib"] <= gate["max_peak_rss_mib"],
    )
    versions = {
        name: pkg.version(name)
        for name in [
            "numpy",
            "scipy",
            "scikit-learn",
            "rapidfuzz",
            "torch",
            "transformers",
            "safetensors",
            "psutil",
        ]
    }
    report = dict(
        version=VERSION,
        profile=p["profile"],
        time_utc=datetime.now(timezone.utc).isoformat(),
        python=platform.python_version(),
        platform=platform.system() + " " + platform.machine(),
        versions=versions,
        devices=devices,
        model_manifest=json.loads((dest / "manifest.json").read_text()),
        split=p["split"],
        phase3=p["phase3"],
        source="moha/ANETAC",
        source_sha256=p["corpus"],
        encoder=MODEL,
        encoder_revision=REV,
        evidence="One-token transliteration. Constructed batches, no guest records. Research only.",
        phase3_overlap_in_fresh_partitions=0,
        partitions={k: len(v) for k, v in parts.items()},
        test_batches=len(test),
        train=json.loads((dest / "training.json").read_text()),
        repeats=repeats,
        fp_cost=p["fp_cost"],
        validation=selection,
        candidate=key,
        gate=gate,
        checks=checks,
        outcome="ELIGIBLE FOR SHADOW TEST ONLY" if all(checks.values()) else "HOLD",
        cpu_f1_delta_vs_full=comparisons,
        results=rows,
    )
    if "cuda" in devices:
        report["gpu_name"] = subprocess.run(
            [sys.executable, "-c", "import torch;print(torch.cuda.get_device_name(0))"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, allow_nan=False)
    print(key, report["outcome"], checks, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("cache"))
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    parser.add_argument("--profile", choices=["study", "quick"], default="study")
    parser.add_argument("--device", choices=["auto", "cpu"], default="auto")
    parser.add_argument(
        "--replay", type=Path, help="Directory with already frozen research model files"
    )
    parser.add_argument("--repeats", type=int, default=2)
    opts = parser.parse_args()
    if not 1 <= opts.repeats <= 10:
        parser.error("Use 1–10 repeats")
    cuda = (
        opts.device == "auto"
        and subprocess.run(
            [
                sys.executable,
                "-c",
                "import torch,sys;sys.exit(0 if torch.cuda.is_available() else 1)",
            ],
            env=ENV,
        ).returncode
        == 0
    )
    devices = ["cpu", "cuda"] if cuda else ["cpu"]
    out = opts.out
    out.mkdir(parents=True, exist_ok=False)
    cache = opts.cache
    if opts.replay:
        prepare(cache)
        dest = opts.replay
    else:
        dest = out / "model"
        dest.mkdir()
        for task in ("train_gru.py", "fit.py"):
            worker(task, cache, dest, opts.profile, devices[-1])
    benchmark(cache, dest, out / "report.json", devices, opts.repeats)


if __name__ == "__main__":
    main()
