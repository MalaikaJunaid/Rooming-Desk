"""Offline tests. Uses the full training output and fictional names."""

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from matcher import ORDER, Engine, checked, inputs, propose, routed, uncertain
from study import bootstrap, summarize, truth_counts

MODEL = Path(os.environ.get("RD4_MODEL", Path(__file__).parent / "model"))

A = ["علي", "خالد", "سليم", "نور", "نور"]
E = ["Khalid", "Ali", "Salim", "Noor"]


class OfflineTests(unittest.TestCase):
    def test_manifest(self):
        manifest = json.loads((MODEL / "manifest.json").read_text())
        for file in manifest["sha256"]:
            checked(MODEL, file, manifest["sha256"])
        p = json.loads((MODEL / "policy.json").read_text())
        self.assertEqual(set(p["cutoffs"]), set(ORDER))
        self.assertIn(p["candidate"], ORDER)

    def test_boundary(self):
        self.assertFalse(propose(np.array([[0.5]]), 0.5).any())
        self.assertTrue(propose(np.array([[0.501]]), 0.5).all())

    def test_global_assignment(self):
        h = propose(np.array([[0.9, 0.8], [0.87, 0.1]]), 0.5)
        self.assertEqual(h.tolist(), [[False, True], [True, False]])

    def test_collision(self):
        self.assertFalse(propose(np.ones((2, 1)), 0.4).any())
        self.assertFalse(propose(np.ones((1, 2)), 0.4).any())
        res = Engine(MODEL, method="PC", strict=True).suggest(A, E)
        self.assertTrue({3, 4}.issubset(res["unanswered_arabic"]))
        self.assertTrue(res["requires_human_review"])
        self.assertFalse(any(s in json.dumps(res) for s in E))

    def test_bad_inputs(self):
        for seq in [
            [],
            [""],
            ["New York"],
            ["خالد", "123"],
            ["а"],
            ["ا"] * 301,
            ["محمد علي"],
            None,
        ]:
            with self.assertRaises(ValueError):
                inputs(seq, E)

    def test_tiny(self):
        self.assertEqual(uncertain(np.array([[0.99]]), 0.9, 0.02, 0.2).size, 0)
        self.assertEqual(uncertain(np.array([[0.94], [0.95]]), 0.9, 0.02, 0.2).size, 2)

    def test_missing_policy_abstains(self):
        with tempfile.TemporaryDirectory() as folder:
            result = Engine(folder).suggest(A, E)
            self.assertEqual(result["degraded"], "review_only")
            self.assertFalse(result["proposed_indices"])

    def test_corrupt_optional_asset(self):
        with tempfile.TemporaryDirectory() as folder:
            for f in ["manifest.json", "policy.json"]:
                shutil.copy(MODEL / f, folder)
            (Path(folder) / "tfidf.json").write_text("{}")
            result = Engine(folder, method="PC").suggest(A, E)
            self.assertEqual(result["degraded"], "phonetic_fallback")
            self.assertEqual(
                result["proposed_indices"],
                Engine(MODEL, method="Phonetic").suggest(A, E)["proposed_indices"],
            )
            with self.assertRaises(ValueError):
                Engine(folder, method="PC", strict=True)

    def test_corrupt_policy(self):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(MODEL / "manifest.json", folder)
            (Path(folder) / "policy.json").write_text("{}")
            self.assertEqual(Engine(folder).suggest(A, E)["degraded"], "review_only")

    def test_runtime_failure(self):
        engine = Engine(MODEL, method="PC", strict=False)
        engine.vec = None
        result = engine.suggest(A, E)
        self.assertEqual(result["degraded"], "phonetic_fallback")
        self.assertEqual(result["proposed_indices"], engine.suggest(A, E)["proposed_indices"])

    def test_neural_reload(self):
        for name in ("Light", "Adaptive", "PG", "CG"):
            net = Engine(MODEL, method=name, strict=True)
            h, c = net.predict(A, E)
            hh, cc = Engine(MODEL, method=name, strict=True).predict(A, E)
            np.testing.assert_array_equal(h, hh)
            self.assertEqual(c, cc)
            self.assertEqual(c["M"], 0)

    def test_adaptive_skips(self):
        def price(k, ix):
            if k not in "PCL":
                raise AssertionError("Unnecessary neural call")
            return np.eye(2)[ix]

        heads = {"PC": {"w": [15.0, 0.0, 0.0], "b": -7.0}}
        v = routed(A[:2], E[:2], "Cascade", heads, price)
        self.assertEqual(v.argmax(1).tolist(), [0, 1])

    def test_adaptive_routes_subset(self):
        seen = []

        def fetch(k, ix):
            seen.append((k, ix.tolist()))
            return np.array([[1.0, 0.0], [0.0, 0.5]])[ix]

        heads = {
            "PC": {"w": [15.0, 0.0, 0.0], "b": -7.5},
            "Light": {"w": [15.0, 0.0, 0.0, 0.0], "b": -7.5},
            "Full": {"w": [15.0, 0.0, 0.0, 0.0, 0.0, 0.0], "b": -7.5},
        }
        routed(A[:2], E[:2], "Cascade", heads, fetch)
        self.assertIn(("G", [1]), seen)
        self.assertIn(("M", [1]), seen)

    def test_review_counts(self):
        data = [(A[:2], E[:2], np.array([[True, False], [False, False]]), "case")]
        c = truth_counts([[[1, 0]]], data)
        self.assertEqual(summarize(c, 5)["loss"], 6)
        self.assertEqual(summarize(c, 5)["absent_fp"], 1)
        with self.assertRaises(ValueError):
            truth_counts([[[0, 0], [1, 0]]], data)
        self.assertEqual(bootstrap(c, c, {"case": np.array([0])}), [0.0, 0.0])


if __name__ == "__main__":
    unittest.main()
