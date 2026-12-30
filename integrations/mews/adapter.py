from ..canonical import Property, Snapshot, clean, local_day
from ..exceptions import IntegrationError
from .client import Client
from .mapper import map_stay


class Mews:
    def __init__(self, pricing="Gross", client=None):
        self.client = client or Client(pricing)
        self.code = "mews-" + pricing.lower()

    def properties(self):
        config = self.client.read("configuration/get")
        e = config.get("Enterprise")
        if not isinstance(e, dict) or e.get("IsPortfolio"):
            raise IntegrationError("Select an individual Mews demo enterprise.")
        tz = clean(e.get("TimeZoneIdentifier"))
        return [
            Property(
                clean(e.get("Id")), clean(e.get("Name")), tz, local_day(config.get("NowUtc"), tz)
            )
        ]

    def fetch(self, prop, window, *, revision=False):
        p = self.properties()[0]
        if (p.id, p.timezone, p.name) != (prop.id, prop.timezone, prop.name):
            raise IntegrationError("Mews property changed. Reconnect before retrieving.")
        start, end = window.bounds(p.timezone)
        rows = self.client.pages(
            "reservations/getAll/2023-06-06",
            ScheduledStartUtc=dict(StartUtc=start, EndUtc=end),
            States=["Confirmed", "Started", "Processed", "Canceled", "Optional", "Inquired"],
        )
        if any(r.get("EnterpriseId", p.id) != p.id for r in rows):
            raise IntegrationError("Unexpected Mews property.")
        rows = [
            r
            for r in rows
            if window.start <= local_day(r.get("ScheduledStartUtc"), p.timezone) <= window.end
        ]
        cats = {
            clean(r["RequestedResourceCategoryId"])
            for r in rows
            if r.get("RequestedResourceCategoryId")
        }
        services = {clean(r.get("ServiceId")) for r in rows}
        types = (
            self.client.pages(
                "resourceCategories/getAll",
                ServiceIds=sorted(services),
                ResourceCategoryIds=sorted(cats),
            )
            if cats
            else []
        )

        def index(records, expected):
            lookup = {clean(r.get("Id")): r for r in records}
            if len(lookup) != len(records) or not set(lookup) <= expected:
                raise IntegrationError("Mews lookup returned unexpected IDs.")
            return lookup

        categories = index(types, cats)
        # Resolve individuals only for potentially eligible overnight categories.
        ids = {
            clean(r.get("AccountId"))
            for r in rows
            if r.get("AccountType") == "Customer" and not map_stay(r, p, {}, categories).stay_issue
        }
        people = self.client.pages("customers/getAll", CustomerIds=sorted(ids)) if ids else []
        people = index(people, ids)
        return Snapshot(
            self.code, p, window, tuple(map_stay(r, p, people, categories) for r in rows)
        )
