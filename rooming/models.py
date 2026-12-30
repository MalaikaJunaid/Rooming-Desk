from dataclasses import dataclass, field
from datetime import date

from .config import ROOMS


@dataclass(frozen=True)
class Table:
    filename: str
    sheet: str
    headers: list[str]
    rows: list[tuple[int, list]]
    sheets: list[str]


@dataclass
class Options:
    shared: bool = False
    one_room: bool = False
    codes: dict[str, str] = field(default_factory=lambda: ROOMS.copy())
    dates: tuple[str, str] = ("ISO", "ISO")
    currency: str = ""


@dataclass(frozen=True)
class Row:
    id: str
    raw: dict
    name: str
    ref: str
    arrival: date | None
    departure: date | None
    nights: int | None
    room: str
    rooms: int | None
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    hotel: str = ""
    unit: str = ""
    currency: str = ""
    amount: int | None = None
    extras: int | None = None

    @property
    def guest(self):
        return str(self.raw.get("guest_name") or "Missing guest")


@dataclass(frozen=True)
class Evidence:
    score: float
    name: float
    sorted_ratio: float
    direct: float
    cosine: float
    arrival: float
    stay: float
    room: float | None
    reference: str
    flags: tuple[str, ...]
    gaps: tuple[float, float]
    strong: bool
