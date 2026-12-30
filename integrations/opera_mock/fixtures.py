"""Only fictional practice rows. No Oracle endpoints or vendor data."""

from datetime import date

DAY = date(2027, 1, 12)


def returns(revised=False):
    for i, (given, last, category, nights) in enumerate(
        [
            ("Maya", "Noor", "DLX", 3),
            ("Omar", "Saeed", "STD", 2),
            ("Leila", "Abbas", "STE", 4),
            ("Hana", "Kamal", "DLX", 1),
            ("Ali", "Zaki", "STD", 2),
        ],
        1,
    ):
        if revised and i == 1:
            nights += 1
        if revised and i == 3:
            category = "STD"
        yield {
            "reservationIdList": [{"type": "Reservation", "id": "TRAIN-" + str(i)}],
            "reservationStatus": "Cancelled" if i == 5 else "Reserved",
            "roomStay": {
                "arrivalDate": DAY.isoformat(),
                "departureDate": date(2027, 1, 12 + nights).isoformat(),
                "roomType": category,
            },
            "reservationGuest": {"givenName": given, "surname": last},
        }
