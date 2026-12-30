import os
from datetime import datetime

from ..canonical import Property, Snapshot, clean, zone
from ..exceptions import IntegrationError
from .client import Client
from .mapper import map_stay


class Apaleo:
    def __init__(self, client=None):
        self.client = client or Client()

    def properties(self):
        allowed = set(
            v.strip() for v in os.getenv("APALEO_PROPERTY_IDS", "").split(",") if v.strip()
        )
        if not allowed:
            raise IntegrationError("Set the list of Apaleo sandbox property IDs on the server.")
        props = []
        for r in self.client.pages("properties", {}):
            if r.get("id") in allowed and not (r.get("isArchived") or r.get("isTemplate")):
                tz = clean(r.get("timeZone"))
                props.append(
                    Property(r["id"], clean(r.get("name")), tz, datetime.now(zone(tz)).date())
                )
        if not props:
            raise IntegrationError("No allowed sandbox property found.")
        return props

    def fetch(self, prop, window, *, revision=False):
        if not any(
            p.id == prop.id and p.timezone == prop.timezone and p.name == prop.name
            for p in self.properties()
        ):
            raise IntegrationError("Reconnect to verify the property.")
        start, end = window.bounds(prop.timezone)
        rows = self.client.pages(
            "reservations",
            {"propertyIds": prop.id, "dateFilter": "Arrival", "from": start, "to": end},
        )
        records = [map_stay(r, prop) for r in rows]
        return Snapshot(
            "apaleo",
            prop,
            window,
            tuple(r for r in records if window.start <= r.arrival <= window.end),
        )
