from datetime import date
from io import BytesIO
from zipfile import ZipFile

import pytest
from openpyxl import Workbook

from rooming.ingest import InputError, read, sheets_for
from rooming.mapping import convert, suggest, validate
from rooming.models import Options
from rooming.normalize import parse


def test_csv():
    t = read(
        "abc.csv",
        b"\xef\xbb\xbfNights,Lead Guest,Check-in,Agency Ref,Other\n\n4,Sara,01/02/2027,00042,ok\n",
    )
    keys = [x[0] for x in suggest(t)]
    assert keys[:4] == ["nights", "guest_name", "arrival", "shared_ref"]
    keys[4] = "Ignore"
    r = convert(t, "A", keys, Options(dates=("DMY", "ISO")))[0]
    assert r.id == "A:CSV:3" and r.ref == "00042" and r.arrival == date(2027, 2, 1)
    assert convert(t, "A", keys, Options())[0].errors
    assert convert(t, "A", keys, Options(dates=("MDY", "ISO")))[0].arrival == date(2027, 1, 2)
    assert validate(keys + ["arrival"])
    assert all(k[2] for k in suggest(read("x.csv", b"Guest,Guest\nx,y")))


@pytest.mark.parametrize(
    "n,data",
    [
        ("a.csv", b""),
        ("a.csv", b"\xff"),
        ("x.xls", b"bad"),
        ("x.xlsm", b"bad"),
        ("x.xlsx", b"bad"),
        ("a.csv", b"X\n" + b"x\n" * 301),
        ("a.csv", b"x" * 2000001),
        ("a.csv", b"a," * 41 + b"\n1"),
        ("x.csv", b"x\n" + b"x" * 513),
    ],
)
def test_bad(n, data):
    with pytest.raises(InputError):
        read(n, data)


def test_workbook():
    wb = Workbook()
    ws = wb.active
    ws.append(["Guest"])
    ws.append(["=1+2"])
    good = wb.create_sheet("values")
    good.append(["Guest", "Arrival", "Nights", "Agency Ref"])
    good.append([])
    good.append(["Anas", date(2027, 1, 15), 2, 42])
    buf = BytesIO()
    wb.save(buf)
    assert sheets_for(buf.getvalue()) == ["Sheet", "values"]
    with pytest.raises(InputError, match="formula"):
        read("x.xlsx", buf.getvalue())
    t = read("x.xlsx", buf.getvalue(), "values")
    r = convert(t, "H", [k[0] for k in suggest(t)], Options())[0]
    assert r.warnings and r.arrival == date(2027, 1, 15) and r.id == "H:values:3"
    for _ in range(4):
        wb.create_sheet()
    buf = BytesIO()
    wb.save(buf)
    with pytest.raises(InputError):
        read("x.xlsx", buf.getvalue())


def test_archive():
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("xl/vbaProject.bin", b"bad")
    with pytest.raises(InputError, match="encryption"):
        read("x.xlsx", buf.getvalue())


def test_validation():
    raw = dict(guest_name="T", arrival="2027-01-12", departure="2027-01-14", room_type="zzz")
    r = parse("A:1", raw, Options())
    assert r.rooms is None and r.nights == 2 and len(r.warnings) == 2
    for change in [
        dict(nights="3"),
        dict(guest_name=""),
        dict(departure="2027-01-11"),
        dict(rooms=0),
        dict(arrival="31/02/2027"),
    ]:
        assert parse("A:1", raw | change, Options()).errors
