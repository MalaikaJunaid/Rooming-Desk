"""Benchmark in a fresh interpreter. The worker receives names only, never truth."""

import json
import sys
import threading
import time
from pathlib import Path

import psutil

start = float(sys.argv[1])
dest, cache = map(Path, sys.argv[2:4])
method, device = sys.argv[4:6]
repeats = int(sys.argv[6])
request = json.load(sys.stdin)
warmup, tests = request["warmup"], request["tests"]
process = psutil.Process()
peak = [0]
stop = threading.Event()


def sample():
    peak[0] = max(peak[0], process.memory_info().rss)


def monitor():
    while not stop.wait(0.01):
        sample()


thread = threading.Thread(target=monitor, daemon=True)
thread.start()
# Include import costs in the cold-start measurement.
import numpy as np  # noqa: E402

from matcher import CHECKSUMS, FEATURES, Engine, requirements  # noqa: E402

if device == "cuda":
    import torch

    torch.cuda.reset_peak_memory_stats()

    def sync():
        torch.cuda.synchronize()
else:

    def sync():
        pass


def infer(A, E):
    sync()
    t = time.perf_counter()
    hit, route = engine.predict(A, E)
    sync()
    return hit, route, (time.perf_counter() - t) * 1000


engine = Engine(dest, cache, method, device, strict=True)
assert not engine.degraded
infer(*warmup)
cold = (time.time() - start) * 1000
for _ in range(2):
    infer(*warmup)
sample()
resident = process.memory_info().rss
timings = []
hits = []
routes = []
for i in range(repeats):
    for j, (A, E) in enumerate(tests):
        hit, route, elapsed = infer(A, E)
        timings.append(elapsed)
        idx = np.argwhere(hit).tolist()
        if not i:
            hits.append(idx)
            routes.append(route)
        elif idx != hits[j] or route != routes[j]:
            raise RuntimeError("Changed outcome on repeated inputs.")
sample()
stop.set()
thread.join()
artifacts = sum((dest / f).stat().st_size for f in requirements(method) + ["manifest.json"])
if "M" in FEATURES[method]:
    artifacts += sum((cache / "MiniLM" / f).stat().st_size for f in CHECKSUMS)
n = sum(len(x[0]) for x in tests)
metrics = dict(
    method=method,
    device=device,
    artifact_bytes=artifacts,
    peak_rss_mib=peak[0] / 2**20,
    warm_rss_mib=resident / 2**20,
    cold_ms=cold,
    observations=len(timings),
    gpu_peak_allocated_mib=torch.cuda.max_memory_allocated() / 2**20 if device == "cuda" else None,
    queries_per_second=n * repeats * 1000 / sum(timings),
    **{"p" + str(p) + "_ms": float(np.percentile(timings, p)) for p in (50, 95, 99)},
)
for name, k in [("gru", "G"), ("minilm", "M")]:
    metrics[name + "_rows"] = sum(r[k] for r in routes)
    metrics[name + "_batches"] = sum(r[k] > 0 for r in routes)
print(json.dumps(dict(metrics=metrics, hits=hits), allow_nan=False))
