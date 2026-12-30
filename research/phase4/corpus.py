"""Public research inputs. One disjoint, versioned split for every device."""

import hashlib
import json
import random
import re
import time
import urllib.request
from collections import Counter

import numpy as np

from matcher import CHECKSUMS, MODEL, REV, digest, norm

SEED = 27021
PRIOR = "782346d5b390e7650ed5a1d3aba2b502aca434c613eb8a00fe73f41fd0eb5a38"


def download(url, path, expected):
    if path.is_file() and digest(path) == expected:
        return path
    tmp = path.with_suffix(path.suffix + ".part")
    for attempt in range(3):
        try:
            with (
                urllib.request.urlopen(url, timeout=120) as stream,
                tmp.open("wb") as f,
            ):
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    f.write(block)
            if digest(tmp) != expected:
                raise ValueError("File content differs from the pinned revision.")
            tmp.replace(path)
            return path
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            if attempt == 2:
                raise RuntimeError(
                    f"Could not verify {path.name}. Check public Hugging Face access, then rerun."
                ) from exc
            time.sleep(2**attempt)


DATA_REV = "9a069304998c970931140093ce45ca7a0c4db08a"
DATA_SHA = "599e2e227600e3d91d62513a13afacef62d8802c19287cfa863d2395f22148d6"


def prepare(cache):
    cache.mkdir(parents=True, exist_ok=True)
    folder = cache / "MiniLM"
    folder.mkdir(exist_ok=True)
    download(
        f"https://huggingface.co/datasets/moha/ANETAC/resolve/{DATA_REV}/EN-AR%20Named-entities.txt",
        cache / "anetac.txt",
        DATA_SHA,
    )
    for f, h in CHECKSUMS.items():
        download(f"https://huggingface.co/{MODEL}/resolve/{REV}/{f}", folder / f, h)


def fingerprint(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def partition(cache, quick=False):
    if digest(cache / "anetac.txt") != DATA_SHA:
        raise ValueError("ANETAC checksum mismatch")
    lines = (cache / "anetac.txt").read_text(encoding="utf-8-sig").splitlines()

    def person_rows(lines):
        return [(norm(ar), norm(en)) for kind, en, ar in map(str.split, lines) if kind == "PERSON"]

    people = person_rows(lines)
    prior = person_rows(lines[:100])
    assert len(prior) == 85 and len(people) == 61662
    oldA, oldE = map(set, zip(*prior))
    unique = sorted(set(people))
    ca, ce = [Counter(x) for x in zip(*unique)]
    eligible = [
        (a, e)
        for a, e in unique
        if re.fullmatch("[ء-يپچژگکڤی]{2,20}", a) and re.fullmatch("[a-z]{2,20}", e)
    ]
    single = [(a, e) for a, e in eligible if ca[a] == 1 and ce[e] == 1]
    pool = [(a, e) for a, e in single if a not in oldA and e not in oldE]
    random.Random(SEED).shuffle(pool)

    previous = dict(
        train=pool[:20000],
        stack=pool[20000:21600],
        validation=pool[21600:22800],
        test=pool[22800:24800],
    )
    if fingerprint(previous) != PRIOR:
        raise ValueError("Cannot reconstruct Phase 3 split. Check Unicode and Python version.")
    # The first 24,800 include every study and quick pair used by Phase 3.
    # Reserve separate blocks for the quick profile after the Study partition.
    start = 32000 if quick else 24800
    lengths = (200, 160, 240) if quick else (1600, 1200, 2000)
    parts = {"train": pool[: 2000 if quick else 20000]}
    for k, n in zip(("stack", "validation", "test"), lengths):
        parts[k] = pool[start : start + n]
        assert len(parts[k]) == n
        start += n
    fresh = parts["stack"] + parts["validation"] + parts["test"]
    check = pool[:24800] + fresh
    for forms in zip(*check):
        assert len(set(forms)) == len(check)
    return parts


def events(rows, seed):
    rng = random.Random(seed)
    assert len(rows) % 40 == 0
    mid = len(rows) // 2
    batches = []
    for mode, seq in [
        ("Random", rows[:mid]),
        ("Similar spellings", sorted(rows[mid:], key=lambda pair: pair[1])),
    ]:
        for start in range(0, len(seq), 20):
            block = seq[start : start + 20]
            rng.shuffle(block)
            left = list(range(16))
            right = list(range(12)) + list(range(16, 20))
            rng.shuffle(left)
            rng.shuffle(right)
            A = [block[i][0] for i in left]
            E = [block[j][1] for j in right]
            truth = np.equal.outer(left, right)
            assert truth.sum() == 12 and truth.sum(0).max() == truth.sum(1).max() == 1
            batches.append((A, E, truth, mode))
    rng.shuffle(batches)
    return batches
