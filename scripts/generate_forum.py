"""Fictional 250-stay conference across three properties."""

import csv
import random
from datetime import date, timedelta

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from rooming.config import ROOT
from rooming.events import PROPERTIES


def main():
    folder = ROOT / "samples" / "forum"
    folder.mkdir(exist_ok=True)
    first = "Hana Karim Yasmin Zahra Mariam Ali Reem Leila Amir Saif Aisha Anas Idris Anaya Omar Noor Zain Fatima Rayyan Hamza Elena Iman Aria Lina Javed Farah Sophia Yousef Sami Zoya Sana Mahnoor Taha Amna Dalia Yasir".split()
    last = "Saleh Amin Mir Saeed Qureshi Aziz Hussain Iqbal Khan Rao Omar Rehman Ali Salem Nasser Ahmed Zahid Zaman Habib Qasim Khalid Musa Ahmad Malik Jamal Faris Kazi Hadi Farooq Jamil".split()
    rng = random.Random(941)
    names = rng.sample(
        [a + " " + b for a in first for b in last if a != b and a + " " + b != "Sam Ali"], 250
    )
    names[:5] = ["Sara Khan", "Abdul Rehman", "Muhammad Ahmed", "Sam Ali", "Sam Ali"]
    agency = []
    hotels = [[], [], []]
    for i, guest in enumerate(names):
        j = i % 3
        if i == 4:
            j = 0
        d = 12 + i % 3
        n = 4 - i % 3
        code = ["STD", "DLX", "STE"][i % 3]
        if i in (3, 4):
            d, n, code = 13, 2, "STD"
        rate = {"STD": 420, "DLX": 615, "STE": 875}[code]
        ref = f"F-{i + 1:05}" if i not in (3, 4) else ""
        start = date(2027, 1, d)
        agency.append([guest, ref, start.isoformat(), n, code, PROPERTIES[j], rate * n, 0, "AED"])
        if i in (4, 17, 43, 151, 224):
            continue
        if i == 0:
            guest = "Sarah Khan"
        if i == 1:
            guest = "A. Rehman"
        if i == 2:
            guest = "Mohammad Ahmad"
        if i and i % 23 == 0:
            guest = " ".join(guest.split()[::-1])
        if i % 67 == 0:
            n -= 1
        if i % 41 == 1:
            start += timedelta(days=1)
        if i % 29 == 10:
            code = "STE" if code != "STE" else "STD"
        extra = 125 if i % 19 == 5 else 0
        number = str(300 + i if i != 9 else 306)
        hotels[j].append(
            [
                guest,
                ref,
                start.isoformat(),
                (start + timedelta(days=n)).isoformat(),
                code,
                number,
                n * rate + extra,
                extra,
                "AED",
            ]
        )
    hotels[2].append(hotels[2][8].copy())
    hotels[1].append(
        ["Yara Fadel", "F-99881", "2027-01-13", "2027-01-15", "DLX", "702", 1230, 0, "AED"]
    )
    heads = [
        [
            "Lead Guest",
            "Agency Ref",
            "Check-in",
            "Nights",
            "Room",
            "Property",
            "Agreed amount",
            "Included extras",
            "Currency",
        ],
        [
            "Name on booking",
            "Client booking no",
            "Arrival",
            "Until",
            "Category",
            "Assigned room",
            "Grand total",
            "Surcharges",
            "CCY",
        ],
        [
            "Customer",
            "Shared ref",
            "From",
            "Check-out",
            "Room code",
            "Unit number",
            "Booking total",
            "Additional charges",
            "Currency code",
        ],
        [
            "Guest",
            "Agency Ref",
            "Arrival date",
            "Departure date",
            "Room type",
            "Room no",
            "Amount due",
            "Extra charges",
            "Currency",
        ],
    ]
    for i, (filename, rows) in enumerate(
        zip(("agency.csv", "creekside.xlsx", "palm.csv", "marina.xlsx"), [agency, *hotels])
    ):
        if i:
            rng.shuffle(rows)
        if filename.endswith(".csv"):
            with (folder / filename).open("w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows([heads[i], *rows])
        else:
            wb = Workbook()
            ws = wb.active
            ws.title = "Stays"
            ws.append(heads[i])
            for row in rows:
                ws.append(row)
            for cell in ws[1]:
                ws.column_dimensions[cell.column_letter].width = 22
                cell.font = Font(color="F2EBDD", bold=True)
                cell.fill = PatternFill("solid", fgColor="185844")
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            wb.save(folder / filename)


if __name__ == "__main__":
    main()
