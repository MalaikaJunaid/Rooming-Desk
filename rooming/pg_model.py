"""Phase 4 PG scorer. Offline, immutable study artifacts and CPU inference."""

import hashlib
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
from rapidfuzz import fuzz, process
from rapidfuzz.distance import Levenshtein
from scipy.optimize import linear_sum_assignment
from scipy.special import expit

ROOT = Path(__file__).with_name("pg")
VERSION = "4.0.0"
HASHES = {
    "policy.json": "a8dd6b546c24a62a2b264193d1784ee16c5b98b520b30282e49f655b47ec3d4a",
    "alphabet.json": "7cb1159c2171b332ccc26b7b12369bcffd6bbcb9c85fe92dc6e7a488c79e8501",
    "gru.safetensors": "06632a62d55eba42913be1a964d0620c66a8ccb381874c7449c5799e98af6f53",
}


def norm(s):
    s = unicodedata.normalize("NFKD", s.casefold().replace("ـ", ""))
    return "".join(c for c in s if c.isalpha() and not unicodedata.combining(c)).replace("ى", "ي")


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


def length_ratio(A, E):
    a = np.array([len(roman(s)) for s in A])[:, None]
    b = np.array([len(s) for s in E])[None, :]
    return np.minimum(a, b) / np.maximum(a, b)


def verified(folder, filename):
    raw = (folder / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[filename]:
        raise ValueError("Study artifact checksum mismatch")
    return raw


def policy(folder):
    settings = json.loads(verified(folder, "policy.json"))
    if settings["version"] != VERSION or settings["candidate"] != "PG":
        raise ValueError("Unexpected study policy")
    return settings


def load_weights(folder):
    """Only the pinned F32 export. No external paths, pickle or executable model code."""
    blob = verified(folder, "gru.safetensors")
    offset = 8 + int.from_bytes(blob[:8], "little")
    header = json.loads(blob[8:offset])
    weights = {}
    for key, desc in header.items():
        if desc["dtype"] != "F32":
            raise ValueError("Unexpected tensor")
        first, last = desc["data_offsets"]
        data = memoryview(blob)[offset + first : offset + last]
        weights[key] = np.frombuffer(data, dtype="<f4").reshape(desc["shape"])
    return weights


def linear(x, weight, bias):
    # A single-threaded contraction avoids BLAS thread startup on short names.
    return np.einsum("bi,oi->bo", x, weight, optimize=False) + bias


class Model:
    def __init__(self, folder=ROOT):
        settings = policy(folder)
        self.head = settings["heads"]["PG"]
        self.cut = settings["cutoffs"]["PG"]
        letters = json.loads(verified(folder, "alphabet.json"))
        self.av = letters["ar"]
        self.decode = {i: c for c, i in letters["en"].items()}
        self.w = load_weights(folder)

    def step(self, prefix, x, h):
        def gates(v, key):
            y = linear(
                v,
                self.w[prefix + ".weight_" + key + "_l0"],
                self.w[prefix + ".bias_" + key + "_l0"],
            )
            return np.split(y, 3, axis=1)

        ir, iz, inn = gates(x, "ih")
        hr, hz, hn = gates(h, "hh")
        reset, update = expit(ir + hr), expit(iz + hz)
        candidate = np.tanh(inn + reset * hn)
        return candidate + update * (h - candidate)

    def generate(self, names):
        # Encode through EOS. Padding must leave each completed state unchanged.
        words = [[self.av.get(c, 3) for c in word] + [2] for word in names]
        h = np.zeros((len(words), 128), dtype=np.float32)
        for pos in range(max(map(len, words))):
            tokens = np.array([word[pos] if pos < len(word) else 0 for word in words])
            new = self.step("encoder", self.w["a.weight"][tokens], h)
            h = np.where(tokens[:, None] != 0, new, h)
        tokens = np.ones(len(words), dtype=int)
        active = np.ones(len(words), dtype=bool)
        strings = [""] * len(words)
        for _ in range(20):
            h = self.step("decoder", self.w["e.weight"][tokens], h)
            logits = linear(h, self.w["out.weight"], self.w["out.bias"])
            logits[:, [0, 1, 3]] = -np.inf
            tokens = logits.argmax(axis=1)
            active &= tokens != 2
            if not active.any():
                break
            for i in np.flatnonzero(active):
                strings[i] += self.decode[tokens[i]]
        return strings

    def features(self, arabic, latin):
        words, ix = np.unique(arabic, return_inverse=True)
        generated = np.asarray(self.generate(words))[ix.ravel()].tolist()
        g = process.cdist(
            generated, latin, scorer=Levenshtein.normalized_similarity, dtype=np.float64
        )
        p, length = phonetic(arabic, latin), length_ratio(arabic, latin)
        values = expit(
            np.stack((p, g, length), axis=-1) @ np.array(self.head["w"]) + self.head["b"]
        )
        if not np.isfinite(values).all():
            raise ValueError("Invalid score")
        return values, p, g, length, generated
