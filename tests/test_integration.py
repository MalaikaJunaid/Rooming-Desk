"""Contract tests only. No external network traffic or customer data."""

import json

import httpx
import pytest

from rooming.pms import Connector, ConnectorError
from scripts.evaluate import benchmark, load_events
from scripts.pilot import summarize
from tests.test_release import linked


def test_connector(monkeypatch, tmp_path):
    monkeypatch.setenv("PMS_URL", "https://contract.invalid/v1")
    monkeypatch.setenv("PMS_TOKEN", "PRIVATE")
    monkeypatch.setenv("PMS_EVENT", "scope")
    monkeypatch.setenv("PMS_JOURNAL", str(tmp_path / "journal.db"))
    c = Connector()
    r = linked(1)
    r.review.act("Correction requested", "A:CSV:1", "H:CSV:1", "PRIVATE")
    item = r.items()[0]
    posts = []
    row = dict(
        id="01", guest_name="Alpha", arrival="2027-01-01", nights=1, hotel="A", shared_ref="001"
    )

    def handler(request):
        assert request.headers["Authorization"] == "Bearer PRIVATE"
        path = request.url.path
        if path.endswith("health"):
            return httpx.Response(200, json={"status": "ok"})
        if path.endswith("/reservations"):
            page = int(request.url.params["page"])
            assert request.url.params["event"] == "scope"
            return httpx.Response(
                200,
                json=dict(
                    items=[row if page == 1 else row | dict(id="02")],
                    next_page=2 if page == 1 else None,
                ),
            )
        if path.endswith("/reservations/01"):
            return httpx.Response(200, json=row)
        if request.method == "POST":
            assert b"PRIVATE" not in request.content and b"Alpha" not in request.content
            posts.append(request.headers["Idempotency-Key"])
            if len(posts) == 1:
                return httpx.Response(503)
        return httpx.Response(200, json=dict(id="REQ", reservation_id="01", status="pending"))

    original = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(handler), **kw)
    )
    c.health()
    assert len(c.pull().rows) == 2
    with pytest.raises(ConnectorError):
        c.submit(r, item)
    monkeypatch.setenv("PMS_ALLOW_SEND", "true")
    assert c.submit(r, item)["status"] == "pending"
    assert Connector().submit(r, item)["status"] == "Already submitted"
    assert c.submit(r, item, check=True)["status"] == "pending"
    assert len(posts) == 2 and posts[0] == posts[1]
    assert "PRIVATE" not in json.dumps(c.audit)
    assert r.items()[0].outstanding
    monkeypatch.setenv("PMS_JOURNAL", str(tmp_path / "alternate.db"))
    row["hotel"] = "B"
    with pytest.raises(ConnectorError, match="changed"):
        Connector().submit(r, item)
    assert len(posts) == 2


def test_no_retry(monkeypatch):
    monkeypatch.setenv("PMS_URL", "https://contract.invalid")
    original = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kw: original(
            transport=httpx.MockTransport(lambda req: httpx.Response(401, text="PRIVATE")), **kw
        ),
    )
    c = Connector()
    with pytest.raises(ConnectorError, match="401"):
        c.health()
    assert len(c.audit) == 1 and "PRIVATE" not in str(c.audit)


def test_offline_contract():
    data = []
    for split in ("train", "validation", "test"):
        rows = [
            dict(
                person=split + k,
                booking=split + k,
                fields=dict(guest_name=k, arrival="2027-01-01", nights=2),
            )
            for k in ("Alpha", "Beta")
        ]
        data.append(
            dict(split=split, event=split, scenario="clean", shared=False, agency=rows, hotel=rows)
        )
    report = benchmark(data)
    assert len(report["results"][0]["methods"]) == 12
    assert "arabic" in report["missing_scenarios"]
    data[-1]["agency"][0]["person"] = "trainAlpha"
    with pytest.raises(ValueError, match="crosses"):
        load_events(data)


def test_paired():
    row = dict(seconds=2, incorrect=0, completed=1, missed=0, false_flags=0, corrections=0)
    entry = dict(participant="unit", excel=row, desk=row | dict(seconds=1))
    assert summarize([entry])["median_pct"] == 50
    assert summarize([entry | dict(desk=row | dict(completed=0))])["median_pct"] is None
