import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "Rooming Desk"
VERSION = "1.2.0"
LIMIT = 300
COLS = 40
CELL = 512
BYTES = 2_000_000
MIN_SCORE = 0.72
STRONG = 0.92
GAP = 0.08
WEIGHTS = (0.70, 0.15, 0.10, 0.05)
LEXICAL = (0.45, 0.25, 0.30)
REF_WEIGHT = 0.65
ROOMS = {"DLX": "Deluxe", "STD": "Standard", "STE": "Suite"}
ALIASES = {
    "guest_name": ["Lead Guest", "Name on booking", "Customer", "Guest", "Name"],
    "shared_ref": ["Agency Ref", "Client booking no"],
    "local_ref": ["PMS ID", "Hotel confirmation"],
    "arrival": ["Check-in", "From", "Arrival date"],
    "departure": ["Check-out", "Until", "Departure date"],
    "nights": ["Duration", "Stay", "No. of nights"],
    "room_type": ["Room", "Category", "Room code"],
    "rooms": ["Units", "Room count"],
    "hotel": ["Hotel name", "Property", "Property name", "Venue", "Accommodation"],
    "room_number": ["Room no", "Assigned room", "Unit number", "Room ID"],
    "total": [
        "Inclusive total",
        "Booking total",
        "Grand total",
        "Stay total",
        "Total amount",
        "Agreed amount",
        "Amount due",
    ],
    "extras": ["Extra charges", "Additional charges", "Included extras", "Surcharges", "Add ons"],
    "currency": ["Currency code", "ISO currency", "CCY"],
}


def public():
    return os.getenv("PUBLIC_DEMO", "true").lower() != "false"
