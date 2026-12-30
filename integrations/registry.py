"""Server-side factories. Browser selection never controls a network address."""

from .apaleo.adapter import Apaleo
from .exceptions import IntegrationError
from .mews.adapter import Mews
from .opera_mock.adapter import Replay

PROVIDERS = {
    "mews-gross": lambda: Mews("Gross"),
    "mews-net": lambda: Mews("Net"),
    "apaleo": Apaleo,
    "replay": Replay,
}


def provider(code, public=False):
    if code not in PROVIDERS or (public and code != "replay"):
        raise IntegrationError("This environment allows offline replay only.")
    return PROVIDERS[code]()
