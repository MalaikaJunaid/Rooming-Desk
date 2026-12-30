"""Phase 5 contract checks. Never use hotel data or contact an external service."""

import json
from copy import deepcopy
from shutil import copyfile

import numpy as np
import pytest

from rooming import pg_model as pg
from rooming import shadow
from rooming.models import Options
from rooming.normalize import parse
from rooming.pms import outbound
from rooming.service import Run


def build(a="سعيد", h="Said", **hotel):
    opts = Options(shared=True)
    data = dict(
        rooms=1, arrival="2027-01-03", nights=2, hotel="Sensitive property", local_ref="D-115"
    )
    return Run(
        [parse("A:agency:2", dict(data, guest_name=a, shared_ref="PRIVATE"), opts)],
        [parse("H:hotel:2", data | dict(guest_name=h) | hotel, opts)],
        opts,
    )


@pytest.fixture
def artifacts():
    # START.cmd also runs pytest when the optional model assets are absent.
    for key in pg.HASHES:
        try:
            pg.verified(pg.ROOT, key)
        except (OSError, ValueError):
            pytest.skip(
                "Optional PG assets unavailable. Restore the pinned study to test inference."
            )


def test_model(artifacts):
    m = pg.Model()
    v, p, g, length, strings = m.features(["سعيد", "محمد", "سعيد"], ["said", "mohammed"])
    assert m.cut == 0.35
    assert strings == ["said", "mahmad", "said"]
    assert v[0, 0] == pytest.approx(0.99759686) and v[1, 1] == pytest.approx(0.40326532)
    assert (p[0, 0], g[0, 0], length[0, 0]) == (1, 1, 0.75)
    hit = pg.propose(v, m.cut)
    assert hit.sum() == 1 and hit[1, 1]
    assert not pg.propose(np.array([[m.cut]]), m.cut).any()


@pytest.mark.parametrize(
    "a,h",
    [("سعيد", "Said"), ("Saïd", "سَعِيد"), ("فاطمة علي", "Fatima Ali"), ("Fatima Ali", "فاطمة علي")],
)
def test_orientation_and_weakest_token(artifacts, a, h):
    r = build(a, h)
    v = shadow.compare(r)
    assert v["method"] == "PG"
    x = v["rows"][0]
    assert x["shadow"] == 0 and x["score"] == min(t["score"] for t in x["tokens"])
    assert x["scope"] == ("Multi" if " " in a else "Single")


@pytest.mark.parametrize(
    "a,h,extras",
    [
        ("محمد", "Mohammed", dict(shared_ref="OTHER")),
        ("محمد", "Mohammed", dict(arrival="2027-01-04")),
        ("محمد", "Mohammed", dict(nights=3)),
        ("محمد", "Mohammed", dict(hotel="Foreign")),
        ("محمد", "Mohammed", dict(nights=-1)),
        ("محمد Ali", "Mohammed Ali", {}),
        ("نور", "Noor Ali", {}),
        ("Li", "Li", {}),
        ("", "", {}),
        ("Mary", "Mariam", {}),
    ],
)
def test_not_scored(a, h, extras, tmp_path):
    v = shadow.compare(build(a, h, **extras), tmp_path)
    assert v["method"] == "No eligible pairs" and not v["rows"]


def test_invalid_policy(tmp_path):
    (tmp_path / "policy.json").write_bytes(b"{}")
    r = build()
    v = shadow.compare(r, tmp_path)
    assert v["method"] == "Review only" and not v["rows"] and v["warning"]
    assert not r.review.pending


def test_bad_weights(tmp_path):
    try:
        pg.verified(pg.ROOT, "policy.json")
    except (OSError, ValueError):
        pytest.skip("Pinned policy absent")
    copyfile(pg.ROOT / "policy.json", tmp_path / "policy.json")
    if (pg.ROOT / "alphabet.json").exists():
        copyfile(pg.ROOT / "alphabet.json", tmp_path / "alphabet.json")
    (tmp_path / "gru.safetensors").write_bytes(b"invalid")
    v = shadow.compare(build(), tmp_path)
    assert v["method"] == "Phonetic" and v["cut"] == 0.9 and v["warning"]
    assert v["rows"][0]["tokens"][0]["generated"] is None


def test_inference_failure_isolated(artifacts, monkeypatch):
    def fail(*args):
        raise RuntimeError("sensitive error")

    monkeypatch.setattr(pg.Model, "features", fail)
    v = shadow.compare(shadow.example())
    assert v["method"] == "Phonetic" and "sensitive" not in str(v)
    assert all(t["gru"] is None for x in v["rows"] for t in x["tokens"])


def test_read_only_and_feedback(artifacts):
    r = build()

    def snapshot():
        return deepcopy(
            (r.review.state, r.review.pending, r.review.audit, r.items(), outbound(r), r.timeline)
        )

    state = {"run": r}
    before = snapshot()
    msg = dict(run=r.review.run_id, action="labRun")
    shadow.handle(state, msg)
    d = shadow.current(state)
    assert d["rows"][0]["different"] is True
    vote = msg | dict(snapshot=d["id"], action="labFeedback", index=0, choice="Unsure")
    shadow.handle(state, vote)
    assert snapshot() == before
    with pytest.raises(ValueError):
        shadow.handle(state, vote | dict(index=-1))
    with pytest.raises(ValueError):
        shadow.handle(state, vote | dict(choice="Approve"))
    r.review.act("Confirm link", "A:agency:2", "H:hotel:2", "Reviewer secret")
    body = shadow.handle(state, vote | dict(action="labExport")).decode()
    for secret in [
        "Said",
        "said",
        "Sensitive",
        "Reviewer",
        "PRIVATE",
        "D-115",
        "2027-01",
        "agency:2",
        "hotel:2",
        "generated",
        "\\u0633",
    ]:
        assert secret not in body
    record = json.loads(body)["rows"][0]
    assert record["locked"] == 0 and record["desk"] is None and record["feedback"] == "Unsure"
    r.review.act("Undo")
    assert shadow.current(state)["rows"][0]["locked"] is None
    r.review.act("Reject", "A:agency:2", "H:hotel:2")
    assert shadow.current(state)["rows"][0]["rejected"] == [0]
    shadow.handle(state, msg)
    assert shadow.current(state)["rows"][0]["feedback"] == "Unsure"
    with pytest.raises(ValueError):
        shadow.handle(state, vote)
    state["run"] = build()
    assert shadow.current(state) is None
    with pytest.raises(ValueError):
        shadow.handle(state, msg)
    shadow.clear(state)
    assert list(state) == ["run"]


def test_demo(artifacts):
    s = {}
    shadow.handle(s, dict(action="labRun"))
    d = shadow.current(s)
    assert d["demo"] and "run" not in s and d["total"] == 8
    assert d["rows"][3]["status"] == "Ambiguous" and d["rows"][3]["shadow"] is None
    assert d["rows"][-1]["different"] is None
    assert len({x["shadow"] for x in d["rows"] if x["shadow"] is not None}) == 5
    assert len(d["history"]) == 1
    assert json.loads(shadow.handle(s, dict(action="labExport", snapshot=d["id"])))["demo"]
    shadow.clear(s)
    assert not s


def test_300_collisions(artifacts):
    # Repeated names lack any evidence for choosing a specific counterpart.
    def side(prefix, guest):
        return [
            parse(
                f"{prefix}:file:{i}",
                dict(guest_name=guest, arrival="2027-01-02", nights=1, rooms=1),
                Options(),
            )
            for i in range(300)
        ]

    r = Run(side("A", "سعيد"), side("H", "Said"), Options())
    result = shadow.compare(r)
    assert result["method"] == "PG" and len(result["rows"]) == 300
    assert {x["status"] for x in result["rows"]} == {"Ambiguous"}
    assert not r.review.pending
