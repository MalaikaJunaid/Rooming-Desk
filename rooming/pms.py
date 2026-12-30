"""Synchronous, operator-triggered HTTP adapter. No automatic booking edits."""

import hashlib
import json
import os
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from .config import ALIASES, LIMIT
from .models import Options, Table
from .normalize import name, parse
from .operations import utc


class ConnectorError(ValueError):
    pass


def identifier(value):
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,99}", value)
        or value == "-"
    ):
        raise ConnectorError("A valid text PMS ID is required.")
    return value


def payload(run, x):
    a, h = x.a, x.h
    if x.bucket != "Confirmed" or x.status != "Correction requested" or not h.hotel:
        raise ConnectorError("Confirm a property and request a correction first.")
    rid = identifier(h.raw.get("local_ref"))
    if sum(r.raw.get("local_ref") == rid for r in run.rows.values() if r.id.startswith("H:")) != 1:
        raise ConnectorError("Hotel ID is repeated. Verify the source.")
    changes = {}
    for k in ("arrival", "departure", "rooms", "room", "unit"):
        value = getattr(a, k)
        if value and value != getattr(h, k):
            changes[{"room": "room_type", "unit": "room_number"}.get(k, k)] = (
                str(value) if k in ("arrival", "departure") else value
            )
    if not changes:
        raise ConnectorError("Use file review for charges, guest identity or unsupported changes.")
    return dict(reservation_id=rid, hotel=h.hotel, requested=changes)


def outbound(run):
    result = []
    for x in run.items():
        if x.status != "Correction requested":
            continue
        try:
            result.append(dict(key=x.key, body=payload(run, x)))
        except ConnectorError as exc:
            result.append(dict(key=x.key, error=str(exc)))
    return result


class Connector:
    def __init__(self):
        self.url = os.getenv("PMS_URL", "").rstrip("/")
        u = urlsplit(self.url)
        if (
            not u.hostname
            or u.username is not None
            or u.query
            or u.fragment
            or not (
                u.scheme == "https"
                or u.scheme == "http"
                and u.hostname in ("localhost", "127.0.0.1", "::1")
            )
        ):
            raise ConnectorError("Configure PMS_URL with a trusted HTTPS base address.")
        self.paths = {
            "health": "health",
            "reservations": "reservations",
            "corrections": "correction-requests",
        }
        for k in self.paths:
            v = os.getenv("PMS_" + k.upper() + "_PATH", self.paths[k]).strip("/")
            if not re.fullmatch("[A-Za-z0-9_/-]+", v):
                raise ConnectorError("Check connector paths.")
            self.paths[k] = v
        try:
            self.fields = json.loads(os.getenv("PMS_FIELDS", "{}"))
        except ValueError:
            raise ConnectorError("Check PMS_FIELDS JSON.") from None
        if (
            not isinstance(self.fields, dict)
            or set(self.fields) - set(ALIASES)
            or any(not isinstance(v, str) for v in self.fields.values())
        ):
            raise ConnectorError("Check PMS_FIELDS canonical field mapping.")
        if len({self.fields.get(k, "id" if k == "local_ref" else k) for k in ALIASES}) != len(
            ALIASES
        ):
            raise ConnectorError("Each hotel source field must be mapped only once.")
        self.scope = os.getenv("PMS_EVENT", "").strip()
        self.journal = Path(
            os.getenv("PMS_JOURNAL", str(Path.home() / ".rooming-desk" / "receipts.db"))
        )
        self.audit = []

    def call(self, resource, rid=None, params=None, body=None, key=None):
        url = (
            self.url
            + "/"
            + self.paths[resource]
            + ("/" + identifier(rid) if rid is not None else "")
        )
        headers = {"Accept": "application/json"}
        if token := os.getenv("PMS_TOKEN"):
            headers["Authorization"] = "Bearer " + token
        if key:
            headers["Idempotency-Key"] = key
        method = "POST" if body else "GET"
        with httpx.Client(
            timeout=httpx.Timeout(8, connect=4), trust_env=False, follow_redirects=False
        ) as client:
            for attempt in range(1, 4):
                start = time.perf_counter()
                status = 0
                try:
                    with client.stream(
                        method, url, params=params, headers=headers, json=body
                    ) as res:
                        status = res.status_code
                        if 200 <= status < 300:
                            raw = bytearray()
                            for block in res.iter_bytes():
                                raw.extend(block)
                                if len(raw) > 2_000_000:
                                    raise ConnectorError("Hotel response exceeded 2 MB.")
                            try:
                                data = json.loads(raw)
                            except (ValueError, RecursionError):
                                raise ConnectorError("Hotel response was not valid JSON.") from None
                            if not isinstance(data, dict):
                                raise ConnectorError("Expected a JSON object.")
                            return data
                        if status not in (408, 429, 500, 502, 503, 504):
                            break
                except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
                    status = 0
                except (httpx.HTTPError, httpx.InvalidURL, UnicodeError):
                    raise ConnectorError("Check connector settings.") from None
                finally:
                    self.audit.append(
                        dict(
                            utc=utc(),
                            route=resource,
                            method=method,
                            status=status,
                            attempt=attempt,
                            ms=round((time.perf_counter() - start) * 1000),
                        )
                    )
                if attempt < 3:
                    time.sleep(0.3 * 2 ** (attempt - 1))
        raise ConnectorError(
            "Hotel service unavailable or timed out."
            if not status
            else f"Hotel returned HTTP {status}. Verify access or try again."
        )

    def health(self):
        if self.call("health").get("status") not in ("ok", "healthy", "up"):
            raise ConnectorError("Hotel health check failed.")

    def entry(self, obj):
        if not isinstance(obj, dict):
            raise ConnectorError("Invalid reservation response.")
        row = {k: obj.get(self.fields.get(k, "id" if k == "local_ref" else k)) for k in ALIASES}
        identifier(row["local_ref"])
        if (
            any(
                not isinstance(row[k], str) or not row[k].strip()
                for k in ("guest_name", "arrival", "hotel")
            )
            or any(
                v is not None
                and (
                    type(v) not in (str, int, float)
                    or len(str(v)) > 512
                    or re.search(r"[\x00-\x1f]", str(v))
                )
                for v in row.values()
            )
            or parse("H:HTTP:1", row, Options()).errors
        ):
            raise ConnectorError("Check hotel field mapping, property and stay dates.")
        return {k: v for k, v in row.items() if v is not None}

    def pull(self):
        if not self.scope:
            raise ConnectorError("Set PMS_EVENT to the authorized group code before pulling.")
        page = 1
        rows = []
        seen = set()
        while True:
            data = self.call("reservations", params=dict(page=page, page_size=50, event=self.scope))
            if not isinstance(data.get("items"), list) or "next_page" not in data:
                raise ConnectorError("Expected items and next_page.")
            for obj in data["items"]:
                r = self.entry(obj)
                if r["local_ref"] in seen or len(rows) >= LIMIT:
                    raise ConnectorError(
                        "Duplicate hotel ID or more than 300 stays. No changes imported."
                    )
                rows.append(r)
                seen.add(r["local_ref"])
            if data["next_page"] is None:
                break
            if (
                not data["items"]
                or type(data["next_page"]) is not int
                or data["next_page"] != page + 1
            ):
                raise ConnectorError("Incomplete pagination.")
            page += 1
        if not rows:
            raise ConnectorError("No stays returned for the configured event.")
        headers = [k for k in ALIASES if any(k in r for r in rows)]
        return Table(
            "Hotel connection",
            "HTTP",
            headers,
            [(i, [r.get(k) for k in headers]) for i, r in enumerate(rows, 1)],
            ["HTTP"],
        )

    def receipt(self, data, rid, expected=None):
        request = identifier(data.get("id"))
        state = data.get("status")
        if (
            (expected and request != expected)
            or data.get("reservation_id") != rid
            or state
            not in (
                "pending",
                "accepted",
                "rejected",
                "resolved",
                "open",
                "completed",
                "submitted",
                "in_progress",
            )
        ):
            raise ConnectorError("Verify correction receipt with the hotel.")
        return request, state

    def submit(self, run, item, check=False):
        body = payload(run, item)
        rid = body["reservation_id"]
        key = hashlib.sha256(
            json.dumps([self.url, self.paths["corrections"], body], sort_keys=True).encode()
        ).hexdigest()
        self.journal.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.journal, timeout=2)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS receipts (fingerprint TEXT PRIMARY KEY, receipt TEXT, sent TEXT)"
            )
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute(
                "SELECT receipt FROM receipts WHERE fingerprint=?", (key,)
            ).fetchone()
            if prior:
                if not check:
                    return dict(receipt=prior[0], status="Already submitted")
                req, status = self.receipt(self.call("corrections", prior[0]), rid, prior[0])
            else:
                if check:
                    raise ConnectorError("No local receipt for this change.")
                if os.getenv("PMS_ALLOW_SEND") != "true":
                    raise ConnectorError("Outbound requests are disabled.")
                current = self.entry(self.call("reservations", rid))
                h = item.h
                live = parse(
                    "H:HTTP:1",
                    current,
                    Options(
                        codes=run.opts.codes, one_room=run.opts.one_room, currency=run.opts.currency
                    ),
                )
                if (
                    current["local_ref"] != rid
                    or h.hotel.casefold() != live.hotel.casefold()
                    or name(h.guest) != live.name
                    or (h.ref and h.ref != live.ref)
                    or any(
                        getattr(h, k) != getattr(live, k)
                        for k in ("arrival", "departure", "room", "rooms", "unit")
                    )
                ):
                    raise ConnectorError(
                        "Hotel record changed. Retrieve a new revision before sending."
                    )
                req, status = self.receipt(self.call("corrections", body=body, key=key), rid)
                db.execute("INSERT INTO receipts VALUES(?,?,?)", (key, req, utc()))
            return dict(receipt=req, status=status)
