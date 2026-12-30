from openpyxl import Workbook

from rooming.config import ROOT


def main():
    dest = ROOT / "samples"
    dest.mkdir(exist_ok=True)
    (dest / "agency.csv").write_text(
        """Lead Guest,Agency Ref,Check-in,Nights,Room
Muhammad Ahmed,00041,2027-01-12,3,Deluxe
Sara Khan,00042,2027-01-12,4,Standard
Abdul Rehman,00043,2027-01-13,2,Suite
Sam Ali,,2027-01-13,2,Standard
Sam Ali,,2027-01-13,2,Standard
Noor Salem,00046,2027-01-14,2,Deluxe
Laila Noor,00047,2027-01-12,2,Suite
Omar Faris,00048,2027-01-12,0,Standard
""",
        encoding="utf-8",
    )
    book = Workbook()
    ws = book.active
    ws.title = "Confirmed stays"
    ws.append(["Name on booking", "Client booking no", "Arrival", "Until", "Category"])
    for guest, ref, a, b, code in [
        ("Sarah Khan", "00042", 12, 15, "STD"),
        ("Sam Ali", "", 13, 15, "STD"),
        ("A. Rehman", "00043", 14, 16, "STE"),
        ("Mohammad Ahmad", "00041", 12, 15, "DLX"),
        ("Yara Fadel", "00049", 13, 15, "STD"),
        ("Laila Noor", "00047", 12, 14, "DLX"),
    ]:
        ws.append([guest, ref, f"{a} Jan 2027", f"{b} Jan 2027", code])
    for c in "ABCDE":
        ws.column_dimensions[c].width = 23
    ws.freeze_panes = "A2"
    book.save(dest / "hotel.xlsx")

    # Revised hotel confirmation export (V2) for Revision Review workflow.
    v2 = Workbook()
    ws2 = v2.active
    ws2.title = "Confirmed stays V2"
    ws2.append(["Name on booking", "Client booking no", "Arrival", "Until", "Category"])
    for guest, ref, a, b, code in [
        ("Sarah Khan", "00042", 12, 16, "STD"),  # Resolved: restored to 4 nights
        ("Sam Ali", "", 13, 15, "STD"),  # Review: still ambiguous
        ("A. Rehman", "00043", 13, 15, "STE"),  # Resolved: arrival corrected
        ("Mohammad Ahmad", "00041", 12, 15, "STD"),  # New issue / Changed confirmed: DLX -> STD
        ("Yara Fadel", "00049", 13, 15, "STD"),  # Still hotel-only
        ("Laila Noor", "00047", 12, 14, "DLX"),  # Outstanding: still DLX instead of Suite
    ]:
        ws2.append([guest, ref, f"{a} Jan 2027", f"{b} Jan 2027", code])
    for c in "ABCDE":
        ws2.column_dimensions[c].width = 23
    ws2.freeze_panes = "A2"
    v2.save(dest / "hotel_v2.xlsx")


if __name__ == "__main__":
    main()
