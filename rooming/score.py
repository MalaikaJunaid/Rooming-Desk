from collections import Counter

import numpy as np
from rapidfuzz import fuzz, process
from sklearn.feature_extraction.text import TfidfVectorizer

from .config import GAP, LEXICAL, MIN_SCORE, REF_WEIGHT, STRONG, WEIGHTS
from .language import arabic, variant
from .models import Evidence, Row


def baseline(a, h):
    def unique(rows):
        keys = [(x.name, x.arrival) for x in rows]
        counts = Counter(keys)
        return {key: x.id for key, x in zip(keys, rows) if counts[key] == 1 and all(key)}

    left, right = unique(a), unique(h)
    return {v: right[k] for k, v in left.items() if k in right}


def initial_mismatch(left_name: str, right_name: str) -> bool:
    """Flag when an abbreviated initial conflicts with the other side's unmatched given name."""
    ta, th = left_name.split(), right_name.split()
    if not ta or not th:
        return False
    shared = {w for w in ta if len(w) > 1} & {w for w in th if len(w) > 1}
    if not shared:
        return False
    rem_a = [w for w in ta if w not in shared]
    rem_h = [w for w in th if w not in shared]
    if not rem_a or not rem_h:
        return False
    for side, other in ((rem_a, rem_h), (rem_h, rem_a)):
        initials = [w for w in side if len(w) == 1]
        if initials and not any(o.startswith(init) for init in initials for o in other):
            return True
    return False


def warnings(rows, shared):
    names = Counter((r.hotel.casefold(), r.name, r.arrival) for r in rows)
    refs = Counter((r.hotel.casefold(), r.ref) for r in rows if r.ref)
    return {
        r.id: r.warnings
        + (("Possible duplicate",) if names[r.hotel.casefold(), r.name, r.arrival] > 1 else ())
        + (("Repeated reference",) if shared and refs[r.hotel.casefold(), r.ref] > 1 else ())
        for r in rows
    }


def gap(matrix):
    """Margin over the next eligible choice or the private no-match option."""
    if not matrix.size:
        return matrix.copy()
    ranked = np.sort(np.c_[matrix, np.full(len(matrix), MIN_SCORE)], axis=1)
    return matrix - np.where(matrix == ranked[:, [-1]], ranked[:, [-2]], ranked[:, [-1]])


class Scores:
    threshold = STRONG
    batch = True

    def __init__(self, agency: list[Row], hotel: list[Row], shared: bool):
        self.a = [r for r in agency if not r.errors]
        self.h = [r for r in hotel if not r.errors]
        self.ai = {r.id: i for i, r in enumerate(self.a)}
        self.hi = {r.id: i for i, r in enumerate(self.h)}
        self.warnings = warnings(agency, shared) | warnings(hotel, shared)
        self.values = np.zeros((len(self.a), len(self.h)))
        if not self.values.size:
            return
        a, h = self.a, self.h
        left, right = [x.name for x in a], [x.name for x in h]
        v = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)).fit_transform(left + right)
        self.cosine = (v[: len(a)] @ v[len(a) :].T).toarray().clip(0, 1)
        self.token = (
            process.cdist(left, right, scorer=fuzz.token_sort_ratio, dtype=np.float64) / 100
        )
        self.direct = process.cdist(left, right, scorer=fuzz.ratio, dtype=np.float64) / 100
        t, d, c = LEXICAL
        self.name = t * self.token + d * self.direct + c * self.cosine
        variants = (
            process.cdist(
                [variant(x) for x in left],
                [variant(x) for x in right],
                scorer=fuzz.token_sort_ratio,
                dtype=np.float64,
            )
            / 100
        )
        self.cross = (
            np.array([arabic(x) for x in left])[:, None]
            != np.array([arabic(x) for x in right])[None, :]
        )
        changed = (
            np.array([variant(v) != v for v in left])[:, None]
            | np.array([variant(v) != v for v in right])[None, :]
        )
        self.translated = changed & (variants >= 0.82) & (variants * 0.94 > self.name)
        self.name = np.where(self.translated, variants * 0.94, self.name)

        def both(fn):
            return np.array([fn(x) for x in a])[:, None], np.array([fn(x) for x in h])[None, :]

        def proximity(fn):
            x, y = both(fn)
            return np.maximum(0, 1 - np.abs(x - y) * 0.5)

        self.arrival = proximity(lambda r: r.arrival.toordinal())
        self.stay = proximity(lambda r: r.nights)
        x, y = both(lambda r: r.room)
        self.known = (x != "") & (y != "")
        self.room = self.known & (x == y)
        n, i, s, r = WEIGHTS
        base = (n * self.name + i * self.arrival + s * self.stay + r * self.room) / (
            n + i + s + r * self.known
        )
        x, y = both(lambda r: r.ref)
        comparable = shared & (x != "") & (y != "")
        p, q = both(lambda r: r.hotel.casefold())
        self.foreign = p != q
        self.conflict = comparable & (x != y)
        self.block = self.conflict | self.foreign
        u, w = both(
            lambda r: (
                not any("Repeated reference" in z or "numeric ID" in z for z in self.warnings[r.id])
            )
        )
        self.boost = comparable & (x == y) & u & w & ~self.foreign
        self.block |= self.cross & ~self.boost & ((self.arrival != 1) | (self.stay != 1))
        self.values = np.where(self.boost, REF_WEIGHT + (1 - REF_WEIGHT) * base, base).clip(0, 1)
        self.eligible = np.where(self.block, -1.0, self.values)
        self.ga = gap(self.eligible)
        self.gh = gap(self.eligible.T).T

    def evidence(self, aid, hid) -> Evidence:
        i, j = self.ai[aid], self.hi[hid]
        score = float(self.values[i, j])
        flags = list(self.warnings[aid] + self.warnings[hid])
        ref = "No verified unique ID"
        if self.cross[i, j] or self.translated[i, j]:
            flags.append("Transliteration · verify identity independently")
        if (
            self.block[i, j]
            and not self.foreign[i, j]
            and self.cross[i, j]
            and not self.conflict[i, j]
        ):
            flags.append("Insufficient independent evidence")
        elif self.block[i, j]:
            ref = "Different property" if self.foreign[i, j] else "Conflicting shared IDs"
            flags.append(ref)
        if self.boost[i, j]:
            ref = "Unique shared ID"
        if self.name[i, j] < 0.6:
            flags.append("Weak name support")
        if initial_mismatch(self.a[i].name, self.h[j].name):
            flags.append("Initial mismatch")
        if not (self.arrival[i, j] or self.stay[i, j] or self.room[i, j] or self.boost[i, j]):
            flags.append("Name only")
        gaps = (float(self.ga[i, j]), float(self.gh[i, j]))
        if min(gaps) < GAP:
            flags.append("Close or better alternative")
        if score <= MIN_SCORE:
            flags.append("Below suggestion threshold")
        return Evidence(
            score,
            float(self.name[i, j]),
            float(self.token[i, j]),
            float(self.direct[i, j]),
            float(self.cosine[i, j]),
            float(self.arrival[i, j]),
            float(self.stay[i, j]),
            float(self.room[i, j]) if self.known[i, j] else None,
            ref,
            tuple(dict.fromkeys(flags)),
            gaps,
            score >= self.threshold and not flags,
        )
