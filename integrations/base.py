"""Adapters own transport details. Only bounded, read-only operations reach the hub."""

import json
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Protocol

import httpx

from .canonical import Property, Snapshot, Window
from .exceptions import IntegrationError


class Provider(Protocol):
    def properties(self) -> list[Property]: ...
    def fetch(self, prop: Property, window: Window, *, revision: bool = False) -> Snapshot: ...


def retry_seconds(header):
    try:
        return max(0, int(header))
    except (ValueError, TypeError):
        try:
            return max(0, (parsedate_to_datetime(header) - datetime.now(UTC)).total_seconds())
        except (ValueError, TypeError, OverflowError, AttributeError):
            return 1


class Transport:
    def __init__(self, transport=None, sleep=time.sleep):
        self.transport = transport
        self.sleep = sleep
        self.calls = 0
        self.retries = 0

    def request(self, method, url, *, markdown=False, **kwargs):
        waited_for_quota = False
        for attempt in range(3):
            if self.calls >= 36:
                raise IntegrationError("Request limit reached. Try a smaller arrival range.")
            self.calls += 1
            status = 0
            delay = 0.6 * 2**attempt
            try:
                with httpx.Client(
                    transport=self.transport,
                    timeout=httpx.Timeout(16, connect=8),
                    follow_redirects=False,
                ) as client:
                    with client.stream(method, url, **kwargs) as r:
                        status = r.status_code
                        if status == 204 and method == "GET":
                            return {}
                        if status == 200:
                            raw = bytearray()
                            for block in r.iter_bytes(chunk_size=65536):
                                raw.extend(block)
                                if len(raw) > 4_000_000:
                                    raise IntegrationError(
                                        "Response too large. Narrow the date range."
                                    )
                            if markdown:
                                return raw.decode("utf-8")
                            data = json.loads(raw)
                            if not isinstance(data, dict):
                                raise IntegrationError("Expected a JSON object from the provider.")
                            return data
                        if status in (401, 403):
                            raise IntegrationError(
                                "Access denied. Check the sandbox credential pair and permissions."
                            )
                        if status not in (408, 429, 500, 502, 503, 504):
                            raise IntegrationError(
                                f"Provider returned HTTP {status}. Check the request and date range."
                            )
                        if "Retry-After" in r.headers:
                            delay = max(delay, retry_seconds(r.headers["Retry-After"]))
                        elif status == 429:
                            delay = 30
            except IntegrationError:
                raise
            except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
                pass
            except (ValueError, UnicodeError, RecursionError, httpx.HTTPError, ImportError):
                raise IntegrationError(
                    "Could not validate the response. Check the network, proxy and provider contract."
                ) from None
            # Respect a normal shared-demo throttle once, without holding a session indefinitely.
            if status == 429 and attempt < 2 and not waited_for_quota and delay <= 35:
                waited_for_quota = True
                self.retries += 1
                self.sleep(delay + 0.5)
                continue
            if attempt == 2 or delay > 5 or status == 429:
                if status == 429 or delay > 5:
                    raise IntegrationError(
                        f"Provider busy. Wait at least {int(delay) + 1} seconds before retrying."
                    )
                raise IntegrationError(
                    "Service unavailable after three attempts. Your review is unchanged."
                )
            self.retries += 1
            self.sleep(delay)
