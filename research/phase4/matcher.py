"""Read-only name retrieval. Proposals are always subject to operator review."""

import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path

import numpy as np
from rapidfuzz import fuzz, process
from scipy.optimize import linear_sum_assignment
from scipy.special import expit

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
VERSION = "4.0.0"
FEATURES = {
    "Phonetic": "P",
    "PC": "PC",
    "PG": "PG",
    "CG": "CG",
    "Light": "PCG",
    "Full": "PCGAM",
    "Adaptive": "PCG",
    "Cascade": "PCGAM",
}
ORDER = list(FEATURES)


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REV = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
CHECKSUMS = {
    "config.json": "6300193cb75e01cf80c96decef7187dfb33094d97cc1490b7ead6ff134476e4e",
    "tokenizer_config.json": "5036ea374ffedd706e3bef33e2e0d6953cb868ef8a490e76e32ba0faa37a6b9b",
    "tokenizer.json": "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8",
    "special_tokens_map.json": "378eb3bf733eb16e65792d7e3fda5b8a4631387ca04d2015199c4d4f22ae554d",
    "sentencepiece.bpe.model": "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865",
    "model.safetensors": "eaa086f0ffee582aeb45b36e34cdd1fe2d6de2bef61f8a559a1bbc9bd955917b",
}


def norm(s):
    s = unicodedata.normalize("NFKD", s.casefold().replace("ـ", ""))
    return "".join(c for c in s if c.isalpha() and not unicodedata.combining(c)).replace("ى", "ي")


# Original single-token name alias groups in rooming/language.py.
BUILTIN = {
    "muhammad": "محمد mohammed mohammad mohamed mohamad muhammad",
    "ahmad": "احمد ahmed ahmad",
    "abdulrahman": "عبدالرحمن abdulrahman abdulrehman abdelrahman",
    "ali": "علي ali aly",
    "fatima": "فاطمة فاطمه fatima fatimah fatma",
    "alzahra": "الزهراء alzahra alzahraa",
    "yusuf": "يوسف yousuf yousef yusuf yusef",
    "abdullah": "عبدالله abdullah abdallah",
    "hassan": "حسن hassan hasan",
}
aliases = {norm(v): key for key, group in BUILTIN.items() for v in group.split()}
roman_map = dict(
    zip(
        "ءابتثجحخدذرزسشصضطظعغفقكلمنهويىةپچژگکڤی",
        "' a b t th j h kh d dh r z s sh s d t z ' gh f q k l m n h w y y a p ch zh g k v y".split(),
        strict=True,
    )
)


def roman(s):
    return "".join(roman_map.get(c, c) for c in s).replace("'", "")


def sound(s):
    t = roman(s)
    for spelling, key in [
        ("sh", "s"),
        ("ch", "s"),
        ("kh", "k"),
        ("th", "t"),
        ("dh", "d"),
        ("gh", "g"),
        ("ph", "f"),
    ]:
        t = t.replace(spelling, key)
    t = re.sub("[aeiouywh]", "", t.translate(str.maketrans("pqcvzgj", "bkkfskz")))
    return re.sub(r"(.)\1+", r"\1", t)


def ratios(left, right):
    m = process.cdist(left, right, scorer=fuzz.ratio, dtype=np.float64) / 100
    m[np.asarray([not x for x in left]), :] = 0
    m[:, np.asarray([not x for x in right])] = 0
    return m


def desk(A, E):
    # For disjoint alphabets the direct, token and original cosine scores are 0.
    sim = ratios([aliases.get(s, s) for s in A], [aliases.get(s, s) for s in E])
    return np.where(sim >= 0.82, 0.94 * sim, 0.0)


def phonetic(A, E):
    return ratios(list(map(sound, A)), list(map(sound, E)))


def propose(score, cut):
    n, m = score.shape
    v = score.astype(float).copy()
    tiedrow = (v == v.max(1, keepdims=True)).sum(1) > 1
    tiedcol = (v == v.max(0, keepdims=True)).sum(0) > 1
    v[tiedrow, :] = -1
    v[:, tiedcol] = -1
    cost = np.full((n, m + n), 2.0)
    cost[:, :m] = np.where(v > cut, 1 - v, 2.0)
    cost[np.arange(n), m + np.arange(n)] = 1 - cut
    i, j = linear_sum_assignment(cost)
    hit = np.zeros((n, m), dtype=bool)
    hit[i[j < m], j[j < m]] = True
    assert hit.sum(0).max() <= 1 and hit.sum(1).max() <= 1
    return hit


def initialize_device(device):
    import torch

    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    torch.set_num_threads(min(3, os.cpu_count() or 1))


def inputs(A, E):
    out = []
    for seq, pat in [(A, "[ء-يپچژگکڤی]{2,20}"), (E, "[a-z]{2,20}")]:
        if not isinstance(seq, list) or not 1 <= len(seq) <= 300:
            raise ValueError("Expected 1–300 names on each side.")
        values = []
        for s in seq:
            if (
                not isinstance(s, str)
                or len(s) > 80
                or not all(c.isalpha() or unicodedata.category(c).startswith("M") for c in s)
            ):
                raise ValueError("Single name tokens only. Send complex names to review.")
            v = norm(s)
            if not re.fullmatch(pat, v):
                raise ValueError("Unexpected script or token length.")
            values.append(v)
        out.append(values)
    return out


def load_tfidf(path):
    from sklearn.feature_extraction.text import TfidfVectorizer

    obj = json.loads(path.read_text())
    vec = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(2, 4),
        dtype=np.float32,
        vocabulary=obj["vocabulary"],
    )
    vec.idf_ = np.asarray(obj["idf"], dtype=np.float32)
    return vec


def character(A, E, vec):
    left = list(map(roman, A))
    z = vec.transform(left + E)
    return 0.5 * ratios(left, E) + 0.5 * (z[: len(A)] @ z[len(A) :].T).toarray()


def length_ratio(A, E):
    a = np.array([len(roman(s)) for s in A])[:, None]
    b = np.array([len(s) for s in E])[None, :]
    return np.minimum(a, b) / np.maximum(a, b)


def matrix(values, key):
    return np.stack([values[k] for k in FEATURES[key] + "L"], axis=-1)


def score(values, key, heads):
    if key == "Phonetic":
        return values["P"]
    h = heads[key]
    return expit(matrix(values, key) @ np.array(h["w"]) + h["b"])


def uncertain(s, high, low, margin):
    # Forward and reverse competition. Keep likely absences cheap.
    j = s.argmax(1)
    first = s.max(1)
    second = np.partition(np.c_[s, np.zeros(len(s))], -2, axis=1)[:, -2]
    rev = np.partition(np.vstack((s, np.zeros(s.shape[1]))), -2, axis=0)[-2, :]
    close = (first - second < margin) | (first - rev[j] < margin) | (first < s.max(0)[j])
    return np.flatnonzero((first > low) & ((first < high) | close))


def routed(A, E, method, heads, compute):
    # For tuning, compute slices cached feature matrices. At inference it calls real models.
    rows = np.arange(len(A))

    def values(key, ix):
        return {k: compute(k, ix) for k in FEATURES[key] + "L"}

    if method not in ("Adaptive", "Cascade"):
        return score(values(method, rows), method, heads)
    low = values("PC", rows)
    result = score(low, "PC", heads)
    ix = uncertain(result, 0.92, 0.025, 0.20)
    if len(ix):
        layer = {k: v[ix] for k, v in low.items()}
        layer["G"] = compute("G", ix)
        result[ix] = score(layer, "Light", heads)
        if method == "Cascade":
            sub = np.intersect1d(ix, uncertain(result, 0.88, 0.06, 0.15))
            if len(sub):
                layer = {k: v[np.searchsorted(ix, sub)] for k, v in layer.items()}
                for k in "AM":
                    layer[k] = compute(k, sub)
                result[sub] = score(layer, "Full", heads)
    return result


def requirements(method):
    keys = FEATURES[method]
    paths = ["policy.json"]
    if "C" in keys:
        paths.append("tfidf.json")
    if "G" in keys:
        paths += ["gru.safetensors", "alphabet.json"]
    return paths


def checked(folder, name, hashes):
    p = folder / name
    if digest(p) != hashes[name]:
        raise ValueError("Artifact checksum mismatch")
    return p


class Engine:
    """Read-only ranker with a deterministic fallback. No booking actions."""

    def __init__(self, dest, cache=None, method=None, device="cpu", strict=False):
        self.strict = strict
        self.device = device
        self.degraded = None
        self.method = "Phonetic"
        self.cutoff = 1.0
        self.heads = {}
        self.review_only = True
        if method and method not in FEATURES:
            raise ValueError("Unknown scoring method")
        try:
            dest = Path(dest)
            manifest = json.loads((dest / "manifest.json").read_text())
            if manifest["version"] != VERSION:
                raise ValueError("Unexpected model version")
            hashes = manifest["sha256"]
            p = json.loads(checked(dest, "policy.json", hashes).read_text())
            if p["version"] != VERSION:
                raise ValueError("Unexpected policy version")
            self.heads = p["heads"]
            self.cuts = p["cutoffs"]
            self.cutoff = self.cuts["Phonetic"]
            self.review_only = False
            key = method or p["candidate"]
            for f in requirements(key)[1:]:
                checked(dest, f, hashes)
            if "C" in FEATURES[key]:
                self.vec = load_tfidf(dest / "tfidf.json")
            if "G" in FEATURES[key]:
                initialize_device(device)
                from neural import GRU

                self.gru = GRU(
                    dest / "gru.safetensors",
                    json.loads((dest / "alphabet.json").read_text()),
                    device,
                )
            if "M" in FEATURES[key]:
                from neural import Mini

                folder = Path(cache or "cache") / "MiniLM"
                for f in CHECKSUMS:
                    checked(folder, f, CHECKSUMS)
                self.mini = Mini(folder, device)
            self.cutoff = self.cuts[key]
            self.method = key
        except Exception as exc:
            if strict:
                raise
            self.degraded = "review_only" if self.review_only else "phonetic_fallback"
            self.failure_type = type(exc).__name__

    def predict(self, arabic, latin):
        A, E = inputs(arabic, latin)
        counts = {"G": 0, "M": 0}

        def compute(k, ix):
            X = [A[i] for i in ix]
            if k == "P":
                return phonetic(X, E)
            if k == "C":
                return character(X, E, self.vec)
            if k == "L":
                return length_ratio(X, E)
            if k == "A":
                return desk(X, E)
            counts[k] += len(ix)
            return self.gru(X, E) if k == "G" else self.mini(X, E)

        if self.review_only:
            return np.zeros((len(A), len(E)), dtype=bool), counts
        try:
            s = routed(A, E, self.method, self.heads, compute)
            if not np.isfinite(s).all():
                raise ValueError("Invalid model score")
            hit = propose(s, self.cutoff)
        except Exception as exc:
            if self.strict:
                raise
            self.failure_type = type(exc).__name__
            self.method = "Phonetic"
            self.cutoff = self.cuts["Phonetic"]
            self.degraded = "phonetic_fallback"
            hit = propose(phonetic(A, E), self.cutoff)
        return hit, counts

    def suggest(self, arabic, latin):
        hit, counts = self.predict(arabic, latin)
        return dict(
            version=VERSION,
            method=self.method if not self.review_only else None,
            degraded=self.degraded,
            requires_human_review=True,
            proposed_indices=np.argwhere(hit).tolist(),
            unanswered_arabic=np.flatnonzero(~hit.any(1)).tolist(),
            unanswered_latin=np.flatnonzero(~hit.any(0)).tolist(),
            neural_rows=counts,
        )
