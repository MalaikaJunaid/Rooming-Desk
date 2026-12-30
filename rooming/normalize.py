import re
import unicodedata
from datetime import date, datetime, timedelta

from .hospitality import financials
from .models import Options, Row


def clean(s):
    s = unicodedata.normalize("NFKD", str(s).casefold().replace("ـ", ""))
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in s if not unicodedata.combining(c))))


def name(s):
    words = clean(s).split()
    while words and words[0] in {"mr", "mrs", "ms", "dr", "miss", "prof"}:
        words.pop(0)
    return " ".join(words)


def day(v, locale):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    formats = ["%Y-%m-%d", "%d %b %Y", "%d %B %Y"]
    if locale in ("DMY", "MDY"):
        formats.append("%d/%m/%Y" if locale == "DMY" else "%m/%d/%Y")
    for fmt in formats:
        try:
            return datetime.strptime(s.replace("-", "/") if "/" in fmt else s, fmt).date()
        except ValueError:
            pass
    raise ValueError


def parse(rid: str, raw: dict, opts: Options) -> Row:
    errors = []
    warnings = []

    def text(k):
        v = raw.get(k)
        return "" if v is None else str(v).strip()

    guest = name(text("guest_name"))
    if not guest or not any(c.isalpha() for c in guest):
        errors.append("guest_name: enter a lead guest")
    if guest and all(len(x) == 1 for x in guest.split()):
        warnings.append("Initials only")
    for k in ("shared_ref", "local_ref"):
        if isinstance(raw.get(k), (int, float)):
            warnings.append(f"{k}: numeric ID, verify leading zeros")
    ref = text("shared_ref").upper()
    if ref in ("—", "-"):
        ref = ""

    def number(k, default=None):
        if not text(k):
            return default
        if re.fullmatch(r"[0-9]+", text(k)) and 0 < int(text(k)) <= 9999:
            return int(text(k))
        errors.append(f"{k}: enter an integer from 1 to 9999")

    def asdate(k):
        try:
            return day(raw.get(k), opts.dates[int(rid.startswith("H:"))])
        except ValueError:
            errors.append(f"{k}: check date format or use YYYY-MM-DD")

    start = asdate("arrival")
    end = asdate("departure") if text("departure") else None
    nights = number("nights")
    rooms = number("rooms", 1 if opts.one_room else None)
    if not text("departure") and not text("nights"):
        errors.append("departure: supply departure or nights")
    if start and end:
        diff = (end - start).days
        if diff <= 0:
            errors.append("departure: must follow arrival")
        elif nights and nights != diff:
            errors.append("nights: correct disagreement with dates")
        else:
            nights = diff
    elif start and nights:
        try:
            end = start + timedelta(days=nights)
        except OverflowError:
            errors.append("departure: date out of range")
    mapping = {k.upper(): v for k, v in opts.codes.items()} | {
        v.upper(): v for v in opts.codes.values()
    }
    room = mapping.get(text("room_type").upper(), "")
    if text("room_type") and not room:
        warnings.append("Unknown room code")
    currency, amount, extras = financials(
        raw if text("currency") or not opts.currency else dict(raw, currency=opts.currency),
        errors,
        warnings,
    )
    return Row(
        rid,
        raw,
        guest,
        ref,
        start,
        end,
        nights,
        room,
        rooms,
        tuple(errors),
        tuple(warnings),
        text("hotel"),
        text("room_number"),
        currency,
        amount,
        extras,
    )
