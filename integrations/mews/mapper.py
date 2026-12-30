from ..canonical import Reservation, clean, local_day

STATES = {
    "Confirmed": "Confirmed",
    "Started": "In house",
    "Processed": "Checked out",
    "Canceled": "Cancelled",
    "Optional": "Tentative",
    "Inquired": "Inquiry",
}


def label(category):
    names = category.get("Names") or {}
    if not isinstance(names, dict):
        return ""
    return clean(names.get("en-GB") or names.get("en-US") or next(iter(names.values()), ""), False)


def map_stay(r, prop, people, categories):
    person = people.get(r.get("AccountId"), {}) if r.get("AccountType") == "Customer" else {}
    guest = " ".join(filter(None, (clean(person.get(k), False) for k in ("FirstName", "LastName"))))
    cat = categories.get(r.get("RequestedResourceCategoryId"), {})
    status = STATES.get(clean(r.get("State")), "Unknown state")
    if cat and cat.get("Type") not in (
        "Room",
        "Suite",
        "Bed",
        "Dormitory",
        "Apartment",
        "Villa",
        "Bungalow",
        "Cabin",
        "House",
        "Studio",
        "Cottage",
        "Tent",
        "Space",
        "Site",
    ):
        status = "Other resource"
    return Reservation(
        clean(r.get("Id")),
        prop.name,
        guest,
        local_day(r.get("ScheduledStartUtc"), prop.timezone),
        local_day(r.get("ScheduledEndUtc"), prop.timezone),
        label(cat),
        status,
        clean(r.get("Number"), False),
    )
