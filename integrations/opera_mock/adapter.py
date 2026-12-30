from datetime import date

from ..canonical import Property, Reservation, Snapshot
from ..exceptions import IntegrationError
from .fixtures import DAY
from .server import LocalContract


class Replay:
    def __init__(self, client=None):
        self.client = client or LocalContract()

    def properties(self):
        return [Property("practice", "Training House", "Asia/Dubai", DAY)]

    def fetch(self, prop, window, *, revision=False):
        if prop != self.properties()[0]:
            raise IntegrationError("Unknown practice property.")
        records = []
        for r in self.client.get_reservations(revision)["reservations"]["reservationInfo"]:
            stay = r["roomStay"]
            guest = r["reservationGuest"]
            arrival = date.fromisoformat(stay["arrivalDate"])
            if window.start <= arrival <= window.end:
                records.append(
                    Reservation(
                        r["reservationIdList"][0]["id"],
                        prop.name,
                        guest["givenName"] + " " + guest["surname"],
                        arrival,
                        date.fromisoformat(stay["departureDate"]),
                        stay["roomType"],
                        "Confirmed" if r["reservationStatus"] == "Reserved" else "Cancelled",
                    )
                )
        return Snapshot("replay", prop, window, tuple(records))
