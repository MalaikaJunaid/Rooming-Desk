"""The common boundary for test PMS reads, file mapping and the matching engine."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from rooming.models import Table

from .exceptions import IntegrationError


def clean(v, required=True):
    if v is None and not required:
        return ""
    if (
        not isinstance(v, str)
        or (required and not v.strip())
        or len(v) > 512
        or re.search(r"[\x00-\x1f]", v)
    ):
        raise IntegrationError(
            "The provider returned a missing or invalid field. Review its data or narrow the range."
        )
    return v.strip()


def zone(value):
    try:
        return ZoneInfo(clean(value))
    except (ZoneInfoNotFoundError, ValueError):
        raise IntegrationError("Unknown property time zone. Check tzdata.") from None


def local_day(value, tz):
    try:
        dt = datetime.fromisoformat(clean(value))
        if dt.utcoffset() is None:
            raise ValueError()
        return dt.astimezone(zone(tz)).date()
    except (ValueError, OverflowError):
        raise IntegrationError("Expected a timestamp with UTC offset.") from None


@dataclass(frozen=True)
class Property:
    id: str
    name: str
    timezone: str
    today: date

    def __post_init__(self):
        clean(self.id)
        if len(clean(self.name)) > 80:
            raise IntegrationError("Property name exceeds 80 characters.")
        zone(self.timezone)


@dataclass(frozen=True)
class Window:
    start: date
    end: date

    def __post_init__(self):
        if (
            not 0 <= (self.end - self.start).days < 7
            or self.start.year < 2000
            or self.end.year > 2100
        ):
            raise IntegrationError("Select one to seven consecutive arrival dates, inclusive.")

    def bounds(self, tz):
        from datetime import UTC, time

        return tuple(
            datetime.combine(d, time.min, zone(tz))
            .astimezone(UTC)
            .isoformat()
            .replace("+00:00", "Z")
            for d in (self.start, self.end + timedelta(days=1))
        )


@dataclass(frozen=True)
class Reservation:
    local_ref: str
    hotel: str
    guest_name: str
    arrival: date
    departure: date
    room_type: str
    status: str
    number: str = ""

    def __post_init__(self):
        for v in (self.local_ref, self.hotel, self.status):
            clean(v)
        for v in (self.guest_name, self.room_type, self.number):
            clean(v, False)

    @property
    def stay_issue(self):
        if self.status not in ("Confirmed", "In house", "Checked out"):
            return self.status
        if not self.room_type:
            return "Missing category"
        if self.departure <= self.arrival:
            return "Not an overnight stay"
        return ""

    @property
    def issue(self):
        return self.stay_issue or ("" if self.guest_name else "No individual guest")


@dataclass(frozen=True)
class Snapshot:
    provider: str
    property: Property
    window: Window
    records: tuple[Reservation, ...]

    def __post_init__(self):
        if len(self.records) > 300:
            raise IntegrationError("Over 300 reservations. Narrow your arrival dates.")
        if len({r.local_ref for r in self.records}) != len(self.records):
            raise IntegrationError("Repeated booking ID across pages. Refresh the full range.")
        if any(
            r.hotel != self.property.name or not self.window.start <= r.arrival <= self.window.end
            for r in self.records
        ):
            raise IntegrationError("Provider returned a different property or arrival range.")

    @property
    def stays(self):
        return [r for r in self.records if not r.issue]

    def table(self, agency=False):
        if not self.stays:
            raise IntegrationError("No eligible overnight stays. Choose different dates.")
        headers = ["guest_name", "arrival", "departure", "room_type", "rooms", "hotel"]
        if not agency:
            headers.append("local_ref")
        rows = []
        for i, r in enumerate(self.records, 1):
            if r.issue:
                continue
            departure = r.departure
            # Deliberate training difference kept on the local practice side only.
            if agency and not rows:
                departure += timedelta(days=1)
            values = [
                r.guest_name,
                r.arrival.isoformat(),
                departure.isoformat(),
                r.room_type,
                1,
                r.hotel,
            ]
            if not agency:
                values.append(r.local_ref)
            rows.append((i, values))
        sheet = "Practice" if agency else self.provider
        return Table(
            "Practice agency" if agency else self.property.name, sheet, headers, rows, [sheet]
        )
