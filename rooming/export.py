import json
from collections import Counter
from datetime import date
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .hospitality import compare_money
from .operations import explain, overview, utc
from .reconcile import totals

BUCKETS = ("Confirmed", "Pending", "Agency Only", "Hotel Only", "Invalid")
FIELDS = [
    "Row ID",
    "Source row",
    "Name",
    "Shared reference",
    "Local reference",
    "Arrival",
    "Checkout",
    "Nights",
    "Room",
    "Rooms",
    "Original mapped cells",
]


def values(r):
    if not r:
        return [None] * len(FIELDS)
    return [
        r.id,
        int(r.id.rsplit(":", 1)[1]),
        r.guest,
        str(r.raw.get("shared_ref") if r.raw.get("shared_ref") is not None else ""),
        str(r.raw.get("local_ref") if r.raw.get("local_ref") is not None else ""),
        r.arrival,
        r.departure,
        r.nights,
        r.raw.get("room_type"),
        r.rooms,
        json.dumps(r.raw, default=str, ensure_ascii=False),
    ]


def conserve(rows, items):
    actual = Counter(r.id for x in items for r in (x.a, x.h) if r)
    if actual != Counter(rows.keys()) or any(x.bucket not in BUCKETS for x in items):
        raise ValueError("Export stopped. Each source record must appear exactly once.")


def workbook(run) -> bytes:
    items = run.items()
    conserve(run.rows, items)
    book = Workbook()
    book.remove(book.active)

    def sheet(title, heads):
        ws = book.create_sheet(title)
        ws.append(heads)
        ws.freeze_panes = "A2"
        return ws

    o = overview(run)
    executive = sheet("Executive Summary", ["Handover", "Decision and scope"])
    if run.preset.get("sandbox"):
        executive.append(["Synthetic practice", "Training only. Do not use for arrivals."])
    for row in [
        ["Event", run.preset.get("options", {}).get("event") or "Rooming list"],
        ["Properties", ", ".join(sorted({r.hotel or "Unspecified" for r in run.rows.values()}))],
        ["Exported UTC", utc()],
        ["Status", "FINAL" if o["ready"] else "DRAFT"],
        ["Readiness", o["status"]],
        ["Critical records", o["critical"]],
        ["Other records needing review", o["waiting"] - o["critical"]],
        ["Outstanding records", o["open"]],
        ["Accepted differences", o["accepted"]],
        ["Resolved records", o["resolved"]],
        [
            "Hotel minus agency",
            "Signed inclusive totals by currency. Pending amounts are provisional.",
        ],
    ]:
        executive.append(row)
    for label, value in o["money"].items():
        executive.append([label, value / 100])
    if not o["money"]:
        executive.append(["Financial comparison", "No comparable totals"])
    for action, count in o["actions"].items():
        executive.append([action, count])
    if o["ready"]:
        executive.append(["Next action", "Supervisor sign-off"])
    timeline = sheet("Timeline", ["UTC", "Run", "Stage", "Details"])
    for step in run.timeline:
        timeline.append(
            [
                step.get("utc"),
                step.get("run"),
                step["stage"],
                json.dumps({k: v for k, v in step.items() if k not in ("stage", "run", "utc")}),
            ]
        )
    summary = sheet("Summary", ["Measure", "Result"])
    draft = not o["ready"]
    summary.append(["Handover", "DRAFT" if draft else "Reviewed"])
    summary.append(["Run", run.review.run_id])
    for k, v in totals(items).items():
        summary.append([k, v if v is not None else "N/A"])
    summary.append(["Sign", "Hotel minus agency, confirmed comparable pairs only"])
    summary.append(
        ["Issue count", "Open field differences and warnings, including requested corrections"]
    )
    heads = [s + " " + f for s in ("Agency", "Hotel") for f in FIELDS] + [
        "Match / 100",
        "Confirmed room-night change",
        "Provisional change",
        "Disposition",
        "Notes",
        "Exceptions",
        "Next action",
        "Evidence",
    ]
    tabs = {b: sheet(b, heads) for b in BUCKETS}
    issues = sheet(
        "Issues",
        ["Agency ID", "Hotel ID", "Exception", "Status", "Outstanding", "Next action", "Notes"],
    )
    for x in items:
        next_step = {
            "Pending": "Check proposed link",
            "Invalid": "Repair source row",
            "Hotel Only": "Verify hotel entry",
            "Agency Only": "Check missing confirmation",
        }.get(x.bucket, "Review difference" if x.outstanding else "No action")
        if x.status == "Correction requested":
            next_step = "Await hotel response"
        status = x.status if x.issues else "No discrepancy"
        tabs[x.bucket].append(
            values(x.a)
            + values(x.h)
            + [
                round(x.evidence.score * 100, 2) if x.evidence else None,
                x.delta if x.bucket == "Confirmed" else None,
                x.delta if x.bucket == "Pending" else None,
                status,
                x.note,
                " | ".join(x.issues),
                next_step,
                explain(x),
            ]
        )
        for issue in x.issues:
            issues.append(
                [
                    x.a.id if x.a else None,
                    x.h.id if x.h else None,
                    issue,
                    status,
                    "Yes" if x.outstanding else "No",
                    next_step,
                    x.note,
                ]
            )
    mapping = sheet("Mapping", ["Setting", "Value"])
    for key, val in run.preset.items():
        mapping.append([key, json.dumps(val, ensure_ascii=False)])
    audit = sheet(
        "Audit",
        [
            "UTC",
            "Run",
            "Agency",
            "Hotel",
            "Action",
            "Before",
            "After",
            "Reason",
            "Reviewer",
            "Batch",
        ],
    )
    audit_keys = (
        "utc",
        "run",
        "agency",
        "hotel",
        "action",
        "before",
        "after",
        "reason",
        "reviewer",
        "batch",
    )
    for event in run.review.audit:
        audit.append(
            [
                json.dumps(event.get(k), ensure_ascii=False)
                if isinstance(event.get(k), dict)
                else event.get(k, "")
                for k in audit_keys
            ]
        )
    if any(
        r.hotel or r.amount is not None or r.unit or r.extras is not None for r in run.rows.values()
    ):
        cost = sheet(
            "Charges",
            [
                "Hotel",
                "Agency ID",
                "Hotel ID",
                "Link",
                "Currency",
                "Agency total",
                "Hotel total",
                "Hotel minus agency",
                "Extra charges change",
                "Issues",
                "Disposition",
            ],
        )
        alloc = sheet(
            "Allocation",
            [
                "Hotel",
                "Hotel ID",
                "Room",
                "Arrival",
                "Departure",
                "Category",
                "Rooms",
                "Allocation warnings",
            ],
        )
        for x in items:
            a, h = x.a, x.h
            m = compare_money(a, h)

            def amount(value):
                return None if value is None else value / 100

            if a and h:
                cost.append(
                    [
                        a.hotel,
                        a.id,
                        h.id,
                        x.bucket,
                        m.currency or "N/A",
                        amount(a.amount),
                        amount(h.amount),
                        amount(m.delta),
                        amount(m.extra_delta),
                        " | ".join(m.issues),
                        x.status if x.issues else "Clear",
                    ]
                )
                for c in cost[cost.max_row][5:9]:
                    c.number_format = "#,##0.00"
            if h:
                alloc.append(
                    [
                        h.hotel,
                        h.id,
                        h.unit,
                        h.arrival,
                        h.departure,
                        h.room,
                        h.rooms,
                        " | ".join(h.warnings + h.errors),
                    ]
                )
    for ws in book:
        ws.auto_filter.ref = ws.dimensions
        ws.row_dimensions[1].height = 25
        for col in ws.columns:
            width = 14
            for cell in col:
                if isinstance(cell.value, str):
                    cell.value = ILLEGAL_CHARACTERS_RE.sub("", cell.value)
                    cell.data_type = "s"
                    cell.number_format = "@"
                elif isinstance(cell.value, date):
                    cell.number_format = "yyyy-mm-dd"
                width = max(width, len(str(cell.value)) + 4)
                if cell.row == 1:
                    cell.fill = PatternFill("solid", fgColor="185844")
                    cell.font = Font(color="F2EBDD", bold=True)
                    cell.alignment = Alignment(vertical="center")
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(width, 65)
    executive.sheet_view.showGridLines = False
    executive.column_dimensions["A"].width = 39
    executive.column_dimensions["B"].width = 75
    executive.row_dimensions[1].height = 34
    for cells in list(executive.rows)[1:]:
        executive.row_dimensions[cells[0].row].height = 33
        for cell in cells:
            cell.fill = PatternFill("solid", fgColor="F2EBDD" if cell.row % 2 else "F7FAF7")
            cell.font = Font(
                name="Calibri", size=12, bold=cell.column == 1 or cell.row in (5, 6), color="102F27"
            )
            cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
        if isinstance(cells[1].value, float):
            cells[1].number_format = "#,##0.00"
    data = BytesIO()
    book.save(data)
    return data.getvalue()


def corrections(run, hotel=None):
    """External action list, excluding audit, private notes and hotel-only rows."""

    book = Workbook()
    ws = book.active
    ws.title = "Synthetic practice" if run.preset.get("sandbox") else "Requested corrections"
    ws.append(
        [
            "Property",
            "Guest",
            "Shared ID",
            "Hotel reference",
            "Agency source",
            "Hotel source",
            "Requested arrival",
            "Requested departure",
            "Requested nights",
            "Requested category",
            "Requested rooms",
            "Agreed total",
            "Currency",
            "Hotel total",
            "Hotel currency",
            "Check with hotel",
        ]
    )
    for x in run.items():
        a, h = x.a, x.h
        if (
            x.bucket != "Confirmed"
            or x.status != "Correction requested"
            or (hotel is not None and a.hotel.casefold() != hotel.casefold())
        ):
            continue
        ws.append(
            [
                a.hotel,
                a.guest,
                a.ref,
                h.raw.get("local_ref"),
                a.id,
                h.id,
                a.arrival,
                a.departure,
                a.nights,
                a.room,
                a.rooms,
                a.amount / 100 if a.amount is not None else None,
                a.currency,
                h.amount / 100 if h.amount is not None else None,
                h.currency,
                " | ".join(x.issues),
            ]
        )
    if ws.max_row == 1:
        raise ValueError("Request a correction first.")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col in ws.columns:
        width = 14
        for cell in col:
            if isinstance(cell.value, str):
                cell.value = ILLEGAL_CHARACTERS_RE.sub("", cell.value)
                cell.data_type = "s"
                cell.number_format = "@"
            elif isinstance(cell.value, date):
                cell.number_format = "yyyy-mm-dd"
            elif isinstance(cell.value, float) and cell.column in (12, 14):
                cell.number_format = "#,##0.00"
            width = max(width, len(str(cell.value or "")) + 4)
            if cell.row == 1:
                cell.font = Font(color="F2EBDD", bold=True)
                cell.fill = PatternFill("solid", fgColor="102F27")
                cell.alignment = Alignment(vertical="center")
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(width, 65)
    buf = BytesIO()
    book.save(buf)
    return buf.getvalue()
