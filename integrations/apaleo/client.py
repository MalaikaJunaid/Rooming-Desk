import os

from ..base import Transport
from ..exceptions import IntegrationError


class Client:
    def __init__(self, http=None):
        self.http = http or Transport()
        self._token = None

    def pages(self, key, params):
        endpoints = {
            "reservations": "booking/v1/reservations",
            "properties": "inventory/v1/properties",
        }
        if key not in endpoints:
            raise IntegrationError("Unsupported read.")
        if not self._token:
            pair = [os.getenv("APALEO_CLIENT_" + k) for k in ("ID", "SECRET")]
            if not all(pair) or os.getenv("APALEO_SANDBOX") != "true":
                raise IntegrationError("Configure sandbox-only Apaleo credentials first.")
            result = self.http.request(
                "POST",
                "https://identity.apaleo.com/connect/token",
                auth=tuple(pair),
                data={"grant_type": "client_credentials"},
            )
            self._token = result.get("access_token")
            if not isinstance(self._token, str) or not self._token:
                raise IntegrationError("Invalid Apaleo access token response.")
        out = []
        for n in range(1, 5):
            data = self.http.request(
                "GET",
                "https://api.apaleo.com/" + endpoints[key],
                params=dict(params, pageNumber=n, pageSize=100),
                headers={"Authorization": "Bearer " + self._token},
            )
            if not data:
                return out
            page = data.get(key)
            if (
                not isinstance(page, list)
                or len(page) > 100
                or any(not isinstance(v, dict) for v in page)
            ):
                raise IntegrationError("Invalid Apaleo page.")
            out.extend(page)
            if len(out) > 300:
                raise IntegrationError("Limit exceeded. Select a narrower range.")
            if len(page) < 100:
                return out
        raise IntegrationError("Incomplete Apaleo pagination.")
