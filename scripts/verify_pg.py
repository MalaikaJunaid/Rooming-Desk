"""Optional offline replay in an isolated Phase 4 research environment."""

import json
import sys
from pathlib import Path
from time import perf_counter

import numpy as np

from rooming.pg_model import Model, propose


def main(phase4, cache):
    # Point this at your trusted Phase 4 source tree, never arbitrary submissions.
    sys.path.insert(0, str(phase4.resolve()))
    import corpus
    import matcher
    import neural

    parts = corpus.partition(cache)
    batches = corpus.events(parts["test"], 4103)
    ref = matcher.Engine(phase4 / "model", method="PG", strict=True)
    model = Model()
    latencies = []
    counts = np.zeros(3, dtype=int)
    for a, e, y, _ in batches:
        t = perf_counter()
        v, p, g, length, generated = model.features(a, e)
        proposed = propose(v, model.cut)
        latencies.append(1000 * (perf_counter() - t))
        expected = ref.gru.net.generate(neural.tensorize(a, ref.gru.av, "cpu"))
        assert generated == expected
        reference = matcher.score(
            {"P": matcher.phonetic(a, e), "G": ref.gru(a, e), "L": matcher.length_ratio(a, e)},
            "PG",
            ref.heads,
        )
        np.testing.assert_allclose(v, reference, rtol=1e-12, atol=1e-12)
        assert np.array_equal(proposed, ref.predict(a, e)[0])
        counts += [(proposed & y).sum(), (proposed & ~y).sum(), (~proposed & y).sum()]
    assert counts.tolist() == [1126, 9, 74]
    print(
        json.dumps(
            dict(
                batches=len(batches),
                score_cells=len(batches) * 256,
                tp_fp_fn=counts.tolist(),
                split=corpus.fingerprint(parts),
                p50_p95_ms=np.percentile(latencies, [50, 95]).tolist(),
                parity=True,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
