"""Conservative Arabic/Latin aliases. A key creates evidence, never approval."""

import json
import os
import re
from functools import lru_cache
from pathlib import Path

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


def compact(s):
    return re.sub(r"\b(عبد|abdul|abdel|al|ال)\s+", "\\1", s.replace("ـ", "").replace("ى", "ي"))


@lru_cache(maxsize=1)
def aliases():
    from .normalize import name

    table = {v: k for k, group in BUILTIN.items() for v in group.split()}
    if path := os.getenv("ROOMING_ALIASES"):
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or len(data) > 2000:
            raise ValueError("Check local name aliases.")
        for variant, key in data.items():
            a, b = compact(name(variant)), compact(name(key))
            if not a or not b or " " in a + b or len(a + b) > 128:
                raise ValueError("Use one token per name alias.")
            table[a] = b
    return table


def variant(s):
    return " ".join(aliases().get(w, w) for w in compact(s).split())


def arabic(s):
    return bool(re.search("[\u0600-\u06ff]", s))
