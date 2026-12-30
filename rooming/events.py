"""Ingest an agency file and independently mapped hotel returns."""

from .config import ALIASES, LIMIT, ROOMS
from .ingest import read
from .mapping import suggest, validate
from .models import Options
from .normalize import parse
from .operations import policy
from .service import Run


def initial(files):
    tabs = [read(*f) if isinstance(f, tuple) else f for f in files]
    cfg = dict(shared=False, one_room=False, codes=ROOMS.copy(), sources=[], policy=policy({}))
    for t in tabs:
        cfg["sources"].append(
            dict(sheet=t.sheet, date="ISO", hotel="", keys=[x[0] for x in suggest(t)])
        )
    return tabs, cfg


def event(tables, cfg):
    if not isinstance(cfg.get("event", ""), str) or len(cfg.get("event", "")) > 100:
        raise ValueError("Use a shorter event title.")
    rules = policy(cfg)
    configs = cfg["sources"]
    if not 2 <= len(tables) <= 4 or len(configs) != len(tables):
        raise ValueError("Select one agency and one to three hotel files.")
    if sum(len(t.rows) for t in tables[1:]) > LIMIT:
        raise ValueError("Hotel files combined exceed 300 rows.")
    codes = cfg["codes"]
    if (
        not isinstance(codes, dict)
        or len(codes) > 60
        or any(
            not isinstance(x, str) or not x.strip() or len(x) > 64
            for x in [*codes, *codes.values()]
        )
    ):
        raise ValueError("Check room codes and category names.")
    shared = cfg["shared"] is True
    one = cfg["one_room"] is True
    a, h = [], []
    multi = len(tables) > 2
    if multi and "hotel" not in configs[0]["keys"]:
        raise ValueError("Map the agency hotel column for a multi-property event.")
    if shared and any("shared_ref" not in c["keys"] for c in configs):
        raise ValueError("Map shared IDs on every file or turn off shared reference comparison.")
    for i, (t, conf) in enumerate(zip(tables, configs)):
        keys = conf["keys"]
        prop = conf["hotel"].strip()
        if (
            len(prop) > 80
            or conf["date"] not in ("ISO", "DMY", "MDY")
            or len(keys) != len(t.headers)
            or any(k not in ALIASES and k != "Ignore" for k in keys)
        ):
            raise ValueError("Check column selections, date convention and hotel name.")
        if problems := validate(keys):
            raise ValueError(f"{t.filename} · " + ", ".join(problems))
        if multi and i and not prop and "hotel" not in keys:
            raise ValueError(f"Name the property for {t.filename}.")
        opts = Options(shared, one, codes, (conf["date"],) * 2, rules["currency"])
        prefix = "A" if not i else f"H:{i}" if multi else "H"
        for n, values in t.rows:
            raw = {k: v for k, v in zip(keys, values) if k != "Ignore"}
            if "hotel" not in keys and prop:
                raw["hotel"] = prop
            row = parse(f"{prefix}:{t.sheet}:{n}", raw, opts)
            if multi and not row.hotel:
                raise ValueError(f"{t.filename} row {n} · supply a hotel.")
            (h if i else a).append(row)
    if bool(any(x.hotel for x in a)) != bool(any(x.hotel for x in h)):
        raise ValueError(
            "Map hotel names on both sides or remove the hotel field for a single property."
        )
    if any(x.hotel for x in a + h) and not all(x.hotel for x in a + h):
        raise ValueError(
            "Fill in every mapped hotel name to prevent comparisons outside a property."
        )
    if not {x.hotel.casefold() for x in a} & {x.hotel.casefold() for x in h}:
        raise ValueError("No hotel names agree. Check the mapped property names.")
    return Run(
        a,
        h,
        Options(shared, one, codes, currency=rules["currency"]),
        dict(
            options=cfg,
            files=[t.filename for t in tables],
            source_headers=[t.headers for t in tables],
        ),
    )
