"""Checks for expanded scope, independent of the original eight-row example."""

from io import BytesIO

import pytest
from openpyxl import load_workbook

from rooming.export import corrections
from rooming.hospitality import annotate, compare_money
from rooming.models import Options
from rooming.normalize import parse
from rooming.service import Run


def make(i, **override):
    return parse(
        i,
        dict(
            guest_name="Sara Khan",
            arrival="2027-01-12",
            nights=2,
            hotel="Palm",
            shared_ref="42",
            room_number="010",
            currency="AED",
            total="143.02",
            extras="0",
        )
        | override,
        Options(True, True),
    )


def test_different_properties_cannot_link_even_manually():
    a = make("A:CSV:2")
    h = make("H:1:CSV:2", hotel="Marina")
    r = Run([a], [h], Options(True, True))
    assert not r.review.pending and not r.review.alternatives(a.id)
    with pytest.raises(ValueError, match="property"):
        r.review.act("Confirm link", a.id, h.id, "Manual choice")


def test_day_boundaries_and_properties():
    items = annotate([make("1"), make("2", arrival="2027-01-14"), make("3", hotel="Other")])
    assert all(not r.warnings for r in items)
    items = annotate(items + [make("4", arrival="2027-01-13")])
    assert {r.id for r in items if r.warnings} == {"1", "2", "4"}


def test_money():
    a = make("a")
    h = make("h", total="143.12", extras="0.10")
    m = compare_money(a, h)
    assert m.delta == 10 == m.extra_delta and "Additional charges" in m.issues
    assert compare_money(h, a).delta == -10
    assert compare_money(a, make("h", currency="USD")).delta is None
    assert compare_money(a, make("h", total="")).delta is None
    assert make("h", total="12.888").amount is None
    assert make("h", total="100", extras="200").warnings
    assert make("h", currency="XXX").warnings
    assert not compare_money(a, make("h")).issues


def test_separate_drafts_and_literal_text():
    left = [make("A:CSV:2", guest_name="=Khan"), make("A:CSV:3", hotel="Marina", shared_ref="52")]
    right = [
        make("H:1:CSV:2", guest_name="=Khan", total="99"),
        make("H:2:CSV:2", hotel="Marina", shared_ref="52", total="52"),
    ]
    run = Run(left, right, Options(True, True))
    with pytest.raises(ValueError):
        corrections(run)
    for a, h in zip(left, right):
        run.review.act("Confirm link", a.id, h.id)
        run.review.act("Correction requested", a.id, h.id, "PRIVATE NOTE")
    wb = load_workbook(BytesIO(corrections(run, "Palm")))
    assert wb.active.max_row == 2 and wb.active["B2"].data_type == "s"
    assert "PRIVATE NOTE" not in str(list(wb.active.values))
    assert "Marina" not in str(list(wb.active.values))


def test_public_reject_upload(monkeypatch):
    from ui.views import upload

    monkeypatch.setenv("PUBLIC_DEMO", "true")
    with pytest.raises(ValueError, match="disabled"):
        upload([])
