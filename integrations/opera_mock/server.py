"""In-process contract fixture. No network listener or hotel connection."""

from .fixtures import returns


class LocalContract:
    def get_reservations(self, revision):
        return {"reservations": {"reservationInfo": list(returns(revision))}}
