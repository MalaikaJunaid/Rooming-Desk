"""Bound both the compressed and expanded input before loading a worksheet."""

import csv
import re
from io import BytesIO, StringIO
from zipfile import ZipFile

from defusedxml.ElementTree import iterparse
from openpyxl import load_workbook

from .config import BYTES, CELL, COLS, LIMIT
from .models import Table


class InputError(ValueError):
    pass


def check_archive(data):
    with ZipFile(BytesIO(data)) as z:
        files = z.infolist()
        if len(files) > 120 or sum(x.file_size for x in files) > 12_000_000:
            raise InputError("Archive exceeds 120 entries or 12 MB expanded.")
        if len(set(z.namelist())) != len(files):
            raise InputError("Duplicate archive entries.")
        for info in files:
            name = info.filename.lower()
            if (
                info.flag_bits & 1
                or name.endswith((".bin", ".exe", ".vml"))
                or any(x in name for x in ("externallinks/", "embeddings/", "activex/", "../"))
            ):
                raise InputError("Remove encryption, external data or embedded objects.")
            if name == "[content_types].xml" and b"macroenabled" in z.read(info).lower():
                raise InputError("Macro workbooks are unsupported.")
            if name.startswith("xl/worksheets/") and name.endswith(".xml"):
                with z.open(info) as stream:
                    for _, node in iterparse(stream):
                        tag = node.tag.rsplit("}", 1)[-1]
                        if tag == "row" and int(node.get("r", "0")) > 5000:
                            raise InputError("Worksheet extends beyond row 5000.")
                        if tag == "c":
                            match = re.fullmatch(r"([A-Z]+)(\d+)", node.get("r", ""))
                            if (
                                not match
                                or len(match[1]) > 2
                                or (len(match[1]) == 2 and match[1] > "AN")
                                or int(match[2]) > 5000
                            ):
                                raise InputError("Worksheet extends beyond 40 columns or row 5000.")
                        node.clear()


def read(filename: str, data: bytes, sheet: str | None = None) -> Table:
    if len(data) > BYTES:
        raise InputError("File exceeds 2 MB.")
    book = None
    try:
        if filename.lower().endswith(".csv"):
            sheet = "CSV"
            sheets = [sheet]
            reader = csv.reader(StringIO(data.decode("utf-8-sig"), newline=""), strict=True)

            def csvrows():
                while True:
                    n = reader.line_num + 1
                    row = next(reader, None)
                    if row is None:
                        return
                    yield n, row

            source = csvrows()
        elif filename.lower().endswith(".xlsx"):
            check_archive(data)
            book = load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
            sheets = book.sheetnames
            if len(sheets) > 5:
                raise InputError("Use at most five worksheets.")
            sheet = sheet or sheets[0]
            ws = book[sheet]
            if (ws.max_column or 0) > COLS or (ws.max_row or 0) > 5000:
                raise InputError("Suspicious dimensions. Trim unused columns or rows.")
            ws.reset_dimensions()

            def excelrows():
                for i, cells in enumerate(ws.iter_rows(), 1):
                    if any(c.data_type == "f" for c in cells):
                        raise InputError(f"Row {i} contains a formula. Paste values instead.")
                    yield i, [c.value for c in cells]

            source = excelrows()
        else:
            raise InputError("Use UTF-8 CSV or XLSX without macros.")
        headers = []
        rows = []
        for n, row in source:
            if len(row) > COLS:
                raise InputError(f"Row {n} exceeds 40 columns.")
            if any(
                len(str(v)) > CELL or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", str(v))
                for v in row
            ):
                raise InputError(
                    f"Row {n} has control characters or more than 512 characters per cell."
                )
            if not any(v is not None and str(v).strip() for v in row):
                continue
            if not headers:
                headers = [str(x or "").strip() for x in row]
                continue
            if len(row) > len(headers):
                raise InputError(f"Add missing headers above row {n}.")
            rows.append((n, row + [None] * (len(headers) - len(row))))
            if len(rows) > LIMIT:
                raise InputError("Select at most 300 reservations per side.")
        if not rows:
            raise InputError("No reservations found. Include a header and data.")
        return Table(filename, sheet, headers, rows, sheets)
    except InputError:
        raise
    except Exception as exc:
        raise InputError(
            "Cannot read file. Check encoding, sheet, encryption and file integrity."
        ) from exc
    finally:
        if book:
            book.close()


def sheets_for(data):
    if len(data) > BYTES:
        raise InputError("File exceeds 2 MB.")
    try:
        check_archive(data)
        book = load_workbook(BytesIO(data), read_only=True, keep_links=False)
        sheets = book.sheetnames
        book.close()
        if not 1 <= len(sheets) <= 5:
            raise InputError("Choose a workbook with 1–5 sheets.")
        return sheets
    except InputError:
        raise
    except Exception as exc:
        raise InputError("Check workbook integrity and encryption.") from exc
