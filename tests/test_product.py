"""Regression tests for v0.3.0 product capabilities."""

import json
from io import BytesIO

import pytest
from openpyxl import load_workbook

from rooming.events import event
from rooming.export import corrections, workbook
from rooming.models import Options
from rooming.normalize import parse
from rooming.presets import export_checkpoint, export_preset, load_checkpoint, parse_preset
from rooming.score import initial_mismatch
from rooming.service import Run
from tests.inputs import lists, reviewed_input


def test_initial_mismatch_detection():
    assert initial_mismatch("dirasa sadaka", "s sadaka")
    assert initial_mismatch("sadaka dirasa", "s sadaka")
    assert initial_mismatch("a khan", "b khan")
    assert not initial_mismatch("abdul rehman", "a rehman")
    assert not initial_mismatch("lasafa rezeka", "l rezeka")
    assert not initial_mismatch("muhammad ahmed", "mohammad ahmad")
    opts = Options(True, True)
    a = parse("A:CSV:2", dict(guest_name="Dirasa Sadaka", arrival="2027-02-01", nights=2), opts)
    h = parse("H:CSV:2", dict(guest_name="S. Sadaka", arrival="2027-02-01", nights=2), opts)
    ev = Run([a], [h], opts).scores.evidence(a.id, h.id)
    assert "Initial mismatch" in ev.flags
    assert not ev.strong


def test_unlink_restore_and_confirm_strong():
    tabs, cfg = lists()
    run = event(tabs, cfg)
    rv = run.review
    strong_before = rv.strong_candidates()
    assert len(strong_before) > 0
    rv.act("Confirm strong", reason="Batch review approved", reviewer="Ops Lead")
    assert not rv.strong_candidates()
    assert len(rv.state.locked) == len(strong_before)
    assert len(rv.audit) == len(strong_before)
    assert all(entry.get("batch") for entry in rv.audit)
    first_a, first_h = strong_before[0]
    with pytest.raises(ValueError, match="Explain"):
        rv.act("Unlink", first_a, first_h)
    rv.act("Unlink", first_a, first_h, "Reverify arrival", "Ops Lead")
    assert first_a not in rv.state.locked
    rv.act("Reject", first_a, first_h, "Not same booking", "Ops Lead")
    assert (first_a, first_h) in rv.state.rejected
    with pytest.raises(ValueError, match="Explain"):
        rv.act("Restore candidate", first_a, first_h)
    rv.act("Restore candidate", first_a, first_h, "Confirmed by phone", "Ops Lead")
    assert (first_a, first_h) not in rv.state.rejected
    rv.act("Undo")
    rv.act("Undo")
    rv.act("Undo")
    assert first_a in rv.state.locked
    rv.act("Undo")
    assert not rv.state.locked
    wb = load_workbook(BytesIO(workbook(run)))
    assert wb["Audit"]["J1"].value == "Batch"


def test_preset_roundtrip_and_validation():
    tabs, cfg = lists()
    raw = export_preset(cfg)
    data = json.loads(raw)
    assert set(data) == {"shared", "one_room", "codes", "columns", "policy"}
    applied = parse_preset(raw, tabs)
    assert applied["shared"] is True
    assert applied["one_room"] is True
    assert applied["codes"] == cfg["codes"]
    assert [s["keys"] for s in applied["sources"]] == [s["keys"] for s in cfg["sources"]]
    with pytest.raises(ValueError, match="unsupported keys"):
        parse_preset(json.dumps(data | {"guest_name": "leak"}), tabs)
    with pytest.raises(ValueError, match="64 KB"):
        parse_preset(" " * 70_000, tabs)
    bad = dict(data)
    bad["columns"] = data["columns"][:1]
    with pytest.raises(ValueError, match="files"):
        parse_preset(json.dumps(bad), tabs)
    bad_codes = dict(data, codes={"DLX": "Deluxe", "dlx": "Duplicate"})
    with pytest.raises(ValueError, match="Duplicate"):
        parse_preset(json.dumps(bad_codes), tabs)


def test_checkpoint_roundtrip_and_tamper_guards():
    r = reviewed_input()
    s = r.items()[0]
    r.review.act("Confirm link", s.key, s.h.id, reviewer="QA")
    r.review.act("Correction requested", s.key, s.h.id, "Restore 16 Jan", reviewer="QA")
    raw = export_checkpoint(r, mode="local")
    restored, _, mode = load_checkpoint(raw)
    assert mode == "local"
    assert restored.review.run_id == r.review.run_id
    assert restored.review.state.locked == r.review.state.locked
    assert restored.review.state.disposition == r.review.state.disposition
    assert len(restored.review.audit) == len(r.review.audit)
    tampered = json.loads(raw)
    tampered["decisions"]["disposition"]["A:NONEXISTENT:1"] = ["Resolved", "fake"]
    with pytest.raises(ValueError, match="unconfirmed"):
        load_checkpoint(json.dumps(tampered))
    bad_schema = json.loads(raw)
    bad_schema["schema"] = "unknown/v9"
    with pytest.raises(ValueError, match="Unsupported checkpoint"):
        load_checkpoint(json.dumps(bad_schema))


def test_corrections_sanitization_and_casefold():
    opts = Options(True, True)
    a = parse(
        "A:CSV:2",
        dict(
            guest_name="=Evil",
            arrival="2027-01-12",
            nights=3,
            hotel="Palm Court",
            currency="AED",
            total="500.00",
        ),
        opts,
    )
    h = parse(
        "H:CSV:2",
        dict(
            guest_name="=Evil",
            arrival="2027-01-12",
            nights=2,
            hotel="Palm Court",
            currency="AED",
            total="400.00",
        ),
        opts,
    )
    r = Run([a], [h], opts)
    r.review.act("Confirm link", a.id, h.id, "Verified")
    r.review.act("Correction requested", a.id, h.id, "Check nights")
    wb = load_workbook(BytesIO(corrections(r, "palm court")))
    ws = wb.active
    assert ws.max_row == 2
    assert ws["B2"].data_type == "s"
    assert ws["G2"].number_format == "yyyy-mm-dd"
    assert ws["L2"].number_format == "#,##0.00"
