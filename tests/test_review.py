from io import BytesIO

import pytest
from openpyxl import load_workbook

from rooming.export import BUCKETS, conserve, workbook
from rooming.reconcile import totals
from tests.inputs import reviewed_input


def test_review_export():
    r = reviewed_input()
    s = r.items()[0]
    act = r.review.act
    act("Confirm link", s.key, s.h.id)
    with pytest.raises(ValueError):
        act("Confirm link", s.key, s.h.id)
    assert r.items()[0].outstanding
    assert totals(r.items())["Confirmed room-night change"] == -1
    act("Correction requested", s.key, s.h.id, "Please restore checkout on 16 Jan")
    b = load_workbook(BytesIO(workbook(r)))
    assert b.sheetnames == [
        "Executive Summary",
        "Timeline",
        "Summary",
        *BUCKETS,
        "Issues",
        "Mapping",
        "Audit",
    ]
    assert b["Summary"]["B2"].value == "DRAFT"
    assert b["Confirmed"]["D2"].value == "00042" and b["Confirmed"]["G2"].value.day == 16
    assert b["Confirmed"]["X2"].value == -1
    assert b["Issues"]["D2"].value == "Correction requested" and b["Issues"]["E2"].value == "Yes"
    ids = [row[i] for k in BUCKETS for row in list(b[k].values)[1:] for i in (0, 11) if row[i]]
    assert sorted(ids) == sorted(r.rows)
    assert len(b["Audit"]["A"]) == 3
    act("Resolved", s.key, s.h.id, "Hotel verified correction")
    act("Undo")
    assert r.items()[0].outstanding and r.review.audit[-1]["action"] == "Undo"
    with pytest.raises(ValueError):
        conserve(r.rows, r.items()[1:])
    assert not reviewed_input().review.audit


@pytest.mark.parametrize(
    "value", ["=2+3", "+5", "-2", "@avg", " \t=HYPERLINK()", "  +A1", "\t-foo", " @foo"]
)
def test_safe(value):
    r = reviewed_input()
    s = r.items()[0]
    r.review.act("Confirm link", s.key, s.h.id, reviewer=value)
    cell = load_workbook(BytesIO(workbook(r)))["Audit"]["I2"]
    assert cell.value == value and cell.data_type == "s"


def test_locks():
    r = reviewed_input()
    s = r.items()[0]
    a, b, h = [x.key for x in r.items() if x.label == "Beta"]
    act = r.review.act
    with pytest.raises(ValueError):
        act("Confirm link", a, h)
    act("Confirm link", a, h, "Coordinator verified first Sam")
    with pytest.raises(ValueError):
        act("Confirm link", b, h, "Swap")
    act("Reject", s.key, s.h.id)
    assert r.review.pending.get(s.key) != s.h.id and r.review.state.locked[a] == h
    act("Undo")
    act("Undo")
    assert not r.review.state.locked


def test_outcomes_and_redo():
    r = reviewed_input()
    s = r.items()[0]
    rv = r.review
    rv.act("Leave unresolved", s.key, s.h.id)
    assert s.key in rv.state.deferred
    rv.act("Confirm link", s.key, s.h.id)
    with pytest.raises(ValueError):
        rv.act("Accepted difference", s.key, s.h.id)
    rv.act("Accepted difference", s.key, s.h.id, "Shorter stay approved")
    assert not next(x for x in r.items() if x.key == s.key).outstanding
    rv.act("Undo")
    assert next(x for x in r.items() if x.key == s.key).outstanding
    rv.act("Correction requested", s.key, s.h.id, "Verify checkout")
    with pytest.raises(ValueError):
        rv.act("Accepted difference", s.key, s.h.id, "Skip")
    assert totals(r.items())["Corrections"] == 1
    rv.act("Resolved", s.key, s.h.id, "Received hotel note")
    assert totals(r.items())["Corrections"] == 0
    issues = list(load_workbook(BytesIO(workbook(r)))["Issues"].values)[1:]
    assert [(row[3], row[4]) for row in issues if row[0] == s.key] == [("Resolved", "No")]
