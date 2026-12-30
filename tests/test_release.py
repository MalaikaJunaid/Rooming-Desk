from io import BytesIO

import pytest
from openpyxl import load_workbook

from rooming.events import event
from rooming.models import Options
from rooming.normalize import parse
from rooming.operations import overview
from rooming.pms import Connector, ConnectorError, outbound
from rooming.revisions import compare_revisions, export_revision, promote, revised_run
from rooming.service import Run
from tests.inputs import lists


def row(side, guest="Alpha", nights=2, ref="001", hotel="A", i=1):
    return parse(
        f"{side}:CSV:{i}",
        dict(
            guest_name=guest,
            hotel=hotel,
            nights=nights,
            arrival="2027-01-01",
            local_ref="01",
            shared_ref=ref,
        ),
        Options(),
    )


def linked(nights=2):
    r = Run([row("A")], [row("H", nights=nights)], Options(shared=True))
    r.review.act("Confirm link", "A:CSV:1", "H:CSV:1")
    return r


@pytest.mark.parametrize(
    "a,h",
    [
        ("محمد أحمد", "Mohammed Ahmed"),
        ("عبدالرحمن علي", "Abdul Rahman Ali"),
        ("فاطمة الزهراء", "Fatima Al Zahra"),
        ("مُحَمَّد يوسف", "Muhammad Yousuf"),
        ("عبدالله حسن", "Abdullah Hassan"),
    ],
)
def test_language(a, h):
    r = Run([row("A", a)], [row("H", h)], Options())
    assert r.review.pending and not r.review.strong_candidates()
    assert "Transliteration" in str(r.items()[0].issues)
    assert not Run([row("A", a)], [row("H", h, 4)], Options()).review.pending


@pytest.mark.parametrize(
    "v",
    [
        [row("H", ref="")],
        [row("H", ref=1)],
        [row("H", hotel="B")],
        [row("H"), row("H", i=2)],
        [row("H", "Other")],
        [row("H", nights=0)],
    ],
)
def test_revision_guard(v):
    r = linked()
    c = revised_run(r, v, r.opts)
    report = compare_revisions(r, v, True, candidate=c)
    assert not report.metrics.ready_for_arrivals
    assert not promote(r, c, report, "QA").review.state.locked
    assert sorted(i.v2_hotel_id for i in report.items if i.v2_hotel_id) == sorted(x.id for x in v)


def test_revised():
    r = linked(1)
    assert overview(r)["critical"] == 1
    r.review.act("Correction requested", "A:CSV:1", "H:CSV:1", "verify")
    assert outbound(r)[0]["body"]["requested"] == dict(departure="2027-01-03")
    rep = compare_revisions(r, [row("H")], True)
    assert (
        rep.metrics.resolved == 1
        and rep.metrics.resolution_pct == 100
        and rep.metrics.changed_confirmed == 1
    )
    assert load_workbook(BytesIO(export_revision(rep)))["Revision Review"]["A2"].value == "Resolved"
    assert compare_revisions(linked(), [row("H")], True).metrics.ready_for_arrivals
    assert compare_revisions(linked(), [row("H", nights=1)], True).metrics.new_issues == 1
    assert compare_revisions(linked(), [row("H")], False).metrics.review_needed == 1


def test_policy():
    t, cfg = lists()
    cfg["policy"].update(approval="individual")
    r = event(t, cfg)
    assert not r.review.strong_candidates()
    cfg["policy"].update(threshold=50)
    with pytest.raises(ValueError):
        event(t, cfg)


def test_insecure_endpoint(monkeypatch):
    monkeypatch.setenv("PMS_URL", "http://external.invalid")
    with pytest.raises(ConnectorError):
        Connector()


def test_checkpoint_corrections_and_cli(tmp_path):
    from rooming.cli import main
    from rooming.presets import export_checkpoint

    r = linked(1)
    r.review.act("Correction requested", "A:CSV:1", "H:CSV:1", "internal note")
    path = tmp_path / "checkpoint.json"
    path.write_bytes(export_checkpoint(r))
    out = tmp_path / "corrections.xlsx"
    cmd = ["--checkpoint", str(path), "--corrections", str(out), "--property", "A"]
    assert main(cmd) == 0
    assert "internal note" not in str(list(load_workbook(out).active.values))
    assert main(cmd) != 0


def test_currency_and_missing_room():
    r = linked()
    new = row("H")
    from dataclasses import replace

    old = replace(row("H"), room="Deluxe", raw=dict(row("H").raw, room_type="DLX"))
    r = Run([row("A")], [old], r.opts)
    r.review.act("Confirm link", "A:CSV:1", "H:CSV:1")
    rep = compare_revisions(r, [new], shared=True)
    assert rep.metrics.review_needed == 1 and not rep.metrics.ready_for_arrivals
    assert parse("A:CSV:1", dict(new.raw, total=33), Options(currency="AED")).currency == "AED"


def test_schema_change_and_profiles():
    import json
    from pathlib import Path

    from rooming.presets import export_preset, parse_preset, schema_id

    t, cfg = lists()
    data = json.loads(export_preset(cfg))
    data["columns"][0]["schema"] = schema_id(t[0].headers)
    t[0].headers.reverse()
    with pytest.raises(ValueError, match="changed"):
        parse_preset(json.dumps(data), t)
    from rooming.config import ALIASES

    for name in ("DMY-AED", "MDY-USD"):
        for tab in t:
            tab.headers[:] = list(ALIASES)
        profile = parse_preset(
            (Path(__file__).parents[1] / "profiles" / f"{name}.json").read_bytes(), t
        )
        assert profile["policy"]["currency"] == name[-3:]


def test_revise_api(monkeypatch, api_headers):
    import asyncio

    import httpx

    from api.main import app

    monkeypatch.setenv("PUBLIC_DEMO", "false")
    row_data = dict(guest_name="Alpha", arrival="2027-01-01", nights=2, shared_ref="01")
    data = dict(
        agency=[row_data],
        hotel=[row_data | dict(nights=1)],
        hotel_v2=[row_data],
        options=dict(shared=True),
        confirmed=[dict(agency_id="A:JSON:1", hotel_id="H:JSON:1", reason="Reviewed")],
    )

    async def run():
        async with httpx.AsyncClient(
            headers=api_headers, transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            assert (await client.post("/reconcile/revise", json=data)).json()["metrics"][
                "resolved"
            ] == 1
            data["confirmed"] *= 2
            assert (await client.post("/reconcile/revise", json=data)).status_code == 422

    asyncio.run(run())


def test_multifile():
    from rooming.events import initial

    agency = b"guest_name,hotel,arrival,nights,shared_ref\nAlpha,A,2027-01-01,2,001\nAlpha,B,2027-01-01,2,001\n"
    hotel = b"guest_name,arrival,nights,shared_ref\nAlpha,2027-01-01,2,001\n"
    tabs, cfg = initial([("a.csv", agency), ("h.csv", hotel), ("b.csv", hotel)])
    cfg["shared"] = True
    with pytest.raises(ValueError):
        event(tabs, cfg)
    cfg["sources"][1]["hotel"] = "B"
    cfg["sources"][2]["hotel"] = "A"
    run = event(tabs, cfg)
    assert len(run.review.strong_candidates()) == 2
    assert all(x.a.hotel == x.h.hotel for x in run.items())
    run.review.act("Confirm strong")
    assert overview(run)["ready"]
    run.review.act("Undo")
    assert len(run.review.strong_candidates()) == 2
