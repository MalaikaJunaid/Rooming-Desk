"""Demo-only operation allowlist. No production host, mutations or caller-supplied URL."""

import os
import re
import threading
import time

from ..base import Transport
from ..canonical import clean
from ..exceptions import IntegrationError

DOC = "https://docs.mews.com/connector-api/guidelines/environments.md"
BASE = "https://api.mews-demo.com/api/connector/v1/"
READS = {
    "configuration/get": None,
    "reservations/getAll/2023-06-06": "Reservations",
    "customers/getAll": "Customers",
    "resourceCategories/getAll": "ResourceCategories",
}
_lock = threading.Lock()
_last = 0.0


def pace():
    global _last
    with _lock:
        time.sleep(max(0, 0.35 - (time.monotonic() - _last)))
        _last = time.monotonic()


def credentials(http, pricing):
    if pricing not in ("Gross", "Net"):
        raise IntegrationError("Choose a Mews demo property.")
    pair = [
        os.getenv(f"MEWS_DEMO_{pricing.upper()}_{name}_TOKEN", "").strip()
        for name in ("CLIENT", "ACCESS")
    ]
    if any(pair):
        if not all(pair):
            raise IntegrationError("Set both Mews demo tokens or remove both overrides.")
        return pair
    text = http.request("GET", DOC, markdown=True)
    section = text.partition("### API tokens (" + pricing + " Pricing Environment)")[2].split(
        "\n### ", 1
    )[0]
    values = re.findall(r"\*\*(Client|Access)Token\*\*\s*-\s*`([a-zA-Z0-9_-]{16,512})`", section)
    if [k for k, _ in values[:2]] != ["Client", "Access"]:
        raise IntegrationError(
            "Official demo tokens unavailable. Configure the documented test pair on the server."
        )
    return [v for _, v in values[:2]]


class Client:
    def __init__(self, pricing="Gross", http=None, limiter=pace):
        self.http = http or Transport()
        self.pricing = pricing
        self.limiter = limiter
        self._tokens = None

    def read(self, path, **body):
        if path not in READS or set(body) & {"Client", "ClientToken", "AccessToken"}:
            raise IntegrationError("Operation disabled for the demo.")
        if not self._tokens:
            self._tokens = credentials(self.http, self.pricing)
        self.limiter()
        return self.http.request(
            "POST",
            BASE + path,
            json=dict(
                Client="Rooming Desk 1.1.0",
                ClientToken=self._tokens[0],
                AccessToken=self._tokens[1],
                **body,
            ),
        )

    def pages(self, path, limit=300, size=100, **filters):
        cursor = None
        seen = set()
        items = []
        for _ in range(12):
            paging = dict(Count=size)
            if cursor:
                paging["Cursor"] = cursor
            res = self.read(path, Limitation=paging, **filters)
            page = res.get(READS[path])
            if (
                not isinstance(page, list)
                or len(page) > size
                or not all(isinstance(x, dict) for x in page)
            ):
                raise IntegrationError("Malformed Mews result page.")
            items.extend(page)
            if len(items) > limit:
                raise IntegrationError(
                    "Too many stays or lookup records. Choose fewer arrival dates."
                )
            cursor = res.get("Cursor")
            if cursor is None or len(page) < size:
                return items
            if not page or clean(cursor) in seen:
                raise IntegrationError("Mews pagination stopped safely at an invalid cursor.")
            seen.add(cursor)
        raise IntegrationError("Too many pages. Narrow the arrival range.")
