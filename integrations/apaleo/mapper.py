from ..canonical import Reservation, clean, local_day
from ..exceptions import IntegrationError


def map_stay(r, prop):
    if (r.get("property") or {}).get("id") != prop.id:
        raise IntegrationError("Unexpected Apaleo property.")
    person = r.get("primaryGuest") or {}
    guest = " ".join(filter(None, [clean(person.get(k), False) for k in ("firstName", "lastName")]))
    status = {
        "InHouse": "In house",
        "Confirmed": "Confirmed",
        "Canceled": "Cancelled",
        "NoShow": "No show",
        "CheckedOut": "Checked out",
    }.get(clean(r.get("status")), "Unknown state")
    return Reservation(
        clean(r.get("id")),
        prop.name,
        guest,
        local_day(r.get("arrival"), prop.timezone),
        local_day(r.get("departure"), prop.timezone),
        clean((r.get("unitGroup") or {}).get("name"), False),
        status,
    )
