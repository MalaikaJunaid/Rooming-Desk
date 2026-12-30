from sklearn.feature_extraction.text import TfidfVectorizer

from .config import ALIASES
from .models import Options, Table
from .normalize import clean, day, parse


def suggest(table: Table, aliases=ALIASES):
    fields = [(k, clean(x)) for k, v in aliases.items() for x in [k, *v]]
    headers = list(map(clean, table.headers))
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)).fit_transform(
        [x for k, x in fields] + headers
    )
    scores = (vec[len(fields) :] @ vec[: len(fields)].T).toarray()
    result = []
    for i, h in enumerate(headers):
        values = [str(row[i]) for _, row in table.rows[:6] if row[i] is not None]
        types = set()
        if values and all(x.isdigit() for x in values):
            types.update(["rooms", "nights"])
        try:
            if values and all(day(v, "DMY") for v in values):
                types.update(["arrival", "departure"])
        except ValueError:
            pass
        ranks = {}
        for (key, x), sim in zip(fields, scores[i]):
            ranks[key] = max(ranks.get(key, 0), float(sim) + 0.06 * (key in types))
        ranked = sorted(ranks, key=ranks.get, reverse=True)
        known = {k for k, x in fields if x == h}
        best = ranked[0]
        result.append(
            (
                best if ranks[best] > 0.23 else "Ignore",
                ranked[:3],
                len(known) != 1 or headers.count(h) > 1 or ranks[best] - ranks[ranked[1]] < 0.1,
            )
        )
    return result


def validate(keys):
    active = [x for x in keys if x != "Ignore"]
    issues = [f"Map {x} once" for x in sorted(set(active)) if active.count(x) > 1]
    issues.extend(f"Map {x}" for x in ("guest_name", "arrival") if x not in active)
    if not {"departure", "nights"}.intersection(active):
        issues.append("Map departure or nights")
    return issues


def convert(table: Table, side: str, keys: list[str], opts: Options):
    if errors := validate(keys):
        raise ValueError(", ".join(errors))
    return [
        parse(
            f"{side}:{table.sheet}:{n}",
            {k: v for k, v in zip(keys, row, strict=True) if k != "Ignore"},
            opts,
        )
        for n, row in table.rows
    ]
