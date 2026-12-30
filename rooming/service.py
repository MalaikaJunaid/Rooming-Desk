from dataclasses import asdict
from time import perf_counter

from .config import LIMIT
from .hospitality import annotate
from .mapping import convert
from .models import Options, Row
from .operations import policy, track
from .reconcile import reconcile
from .review import Review
from .score import Scores


class Run:
    def __init__(self, a: list[Row], h: list[Row], opts: Options, preset=None):
        a, h = annotate(a), annotate(h)
        self.rows = {r.id: r for r in a + h}
        if max(len(a), len(h)) > LIMIT or len(self.rows) != len(a) + len(h):
            raise ValueError("Row limit or duplicate internal ID.")
        self.preset = preset or asdict(opts)
        self.opts = opts
        self.rules = policy(self.preset.get("options", {}))
        start = perf_counter()
        self.scores = Scores(a, h, opts.shared)
        self.scores.threshold = self.rules["threshold"] / 100
        self.scores.batch = self.rules["approval"] == "batch" and not self.preset.get(
            "revision_individual"
        )
        mid = perf_counter()
        self.review = Review(self.scores)
        self.timings = dict(
            scoring=round((mid - start) * 1000, 2),
            assignment=round((perf_counter() - mid) * 1000, 2),
        )
        self.timeline = []
        track(self, "Imported", agency=len(a), hotel=len(h))
        track(self, "Matched", **self.timings)

    def items(self):
        return reconcile(self)


def build(tables, keys, opts):
    a, h = [convert(t, s, k, opts) for t, s, k in zip(tables, "AH", keys, strict=True)]
    return Run(
        a,
        h,
        opts,
        dict(
            options=asdict(opts),
            columns=keys,
            sheets=[t.sheet for t in tables],
            source_headers=[t.headers for t in tables],
        ),
    )
