"""Deterministic API contract tests. No external service, sandbox account or guest data."""

import json
from dataclasses import replace
from datetime import date, timedelta
from io import BytesIO

import httpx
import pytest
from openpyxl import load_workbook

from integrations import hub
from integrations.apaleo.adapter import Apaleo
from integrations.apaleo.client import Client as ApaleoClient
from integrations.base import Transport
from integrations.canonical import Window, local_day
from integrations.exceptions import IntegrationError
from integrations.mews.adapter import Mews
from integrations.mews.client import BASE, Client
from integrations.opera_mock.fixtures import DAY
from integrations.registry import provider


class State(dict):
    __getattr__ = dict.__getitem__
    __setattr__ = dict.__setitem__


@pytest.fixture
def desk():
    state = State()
    hub.sync(state, dict(action="hubConnect", code="replay"), True)
    hub.sync(
        state,
        dict(action="hubFetch", code="replay", property="practice", start=str(DAY), end=str(DAY)),
        True,
    )
    return state


def test_replay(desk):
    s = desk.hub_snapshot
    assert len(s.records) == 5 and len(s.stays) == 4
    assert hub.public_state(desk)["preview"]["exclusions"] == {"Cancelled": 1}
    assert hub.restore(hub.schema(s)) == (s.property, s.window)
    book = load_workbook(BytesIO(hub.practice_book(s))).active
    assert book.max_row == 5 and book.cell(2, 3).value == str(
        s.stays[0].departure + timedelta(days=1)
    )
    revised = provider("replay", True).fetch(s.property, s.window, revision=True)
    assert revised.stays[0].departure == s.stays[0].departure + timedelta(days=1)
    assert revised.stays[2].room_type != s.stays[2].room_type
    assert all(entry["calls"] == 0 for entry in desk.hub_history)
    with pytest.raises(IntegrationError):
        replace(s, records=s.records * 2)
    with pytest.raises(IntegrationError):
        replace(s, records=s.records * 61)
    with pytest.raises(IntegrationError):
        replace(s, records=(replace(s.records[0], hotel="Different"),))


def test_formula_in_test_account_stays_literal(desk):
    snap = desk.hub_snapshot
    snap = replace(snap, records=(replace(snap.stays[0], guest_name="=1+1"),))
    assert load_workbook(BytesIO(hub.practice_book(snap))).active["A2"].data_type == "s"


def test_preserves_snapshot_on_error(desk):
    original = desk.hub_snapshot
    with pytest.raises(IntegrationError):
        hub.sync(
            desk,
            dict(action="hubFetch", code="replay", property="wrong", start=str(DAY), end=str(DAY)),
            True,
        )
    assert desk.hub_snapshot is original and desk.hub_history[0]["outcome"] == "Failed"
    desk.run = State(review=State(run_id="current"))
    desk.hub_scope = hub.schema(original)
    with pytest.raises(IntegrationError):
        hub.sync(desk, dict(action="hubRefresh", run="stale"), True)
    assert desk.hub_snapshot is original


def test_locked_routes(monkeypatch, desk):
    from ui import views

    monkeypatch.setattr(views, "S", desk)
    monkeypatch.setenv("PUBLIC_DEMO", "true")
    for code in ["mews-gross", "mews-net", "apaleo", "unknown"]:
        with pytest.raises(IntegrationError):
            views.handle(dict(action="hubConnect", code=code))
    for action in [
        "hubBegin",
        "load",
        "resumeCheckpoint",
        "pmsSend",
        "pmsHealth",
        "practiceBook",
        "uploadRevision",
    ]:
        with pytest.raises(ValueError):
            views.handle(dict(action=action, testOnly=True, practice=False))
    views.handle(dict(action="hubBegin", practice=True))
    assert desk.run.preset["sandbox"]["provider"] == "replay"
    monkeypatch.setenv("PUBLIC_DEMO", "false")
    for action in ["pmsSend", "pullRevision", "uploadRevision", "pmsHealth", "pmsStatus"]:
        with pytest.raises(ValueError, match="read-only"):
            views.handle(dict(action=action))


def test_clock():
    d = date(2026, 3, 29)
    assert Window(d, d).bounds("Europe/Budapest") == (
        "2026-03-28T23:00:00Z",
        "2026-03-29T22:00:00Z",
    )
    assert local_day("2026-03-28T21:00:00Z", "Asia/Dubai") == d
    with pytest.raises(IntegrationError):
        local_day("2026-03-28T21:00:00", "UTC")
    for n in [-1, 7]:
        with pytest.raises(IntegrationError):
            Window(d, d + timedelta(days=n))


@pytest.fixture
def mews(monkeypatch):
    monkeypatch.setenv("MEWS_DEMO_GROSS_CLIENT_TOKEN", "test-client")
    monkeypatch.setenv("MEWS_DEMO_GROSS_ACCESS_TOKEN", "test-access")

    def client(handler):
        return Client("Gross", Transport(httpx.MockTransport(handler)), limiter=lambda: None)

    return client


def test_contract_mews(mews):
    calls = []

    def respond(req):
        assert req.method == "POST" and str(req.url).startswith(BASE)
        payload = json.loads(req.content)
        assert (
            payload.pop("AccessToken") == "test-access"
            and payload.pop("ClientToken") == "test-client"
        )
        path = str(req.url)[len(BASE) :]
        calls.append(path)
        if path == "configuration/get":
            result = dict(
                Enterprise=dict(Id="hotel", Name="Example", TimeZoneIdentifier="Asia/Dubai"),
                NowUtc="2027-01-11T21:00:00Z",
            )
        elif path == "reservations/getAll/2023-06-06":
            assert payload["ScheduledStartUtc"] == dict(
                StartUtc="2027-01-11T20:00:00Z", EndUtc="2027-01-12T20:00:00Z"
            )
            first = dict(
                Id="a",
                EnterpriseId="hotel",
                ServiceId="s",
                ScheduledStartUtc="2027-01-11T22:00:00Z",
                ScheduledEndUtc="2027-01-15T07:00:00Z",
                AccountId="c",
                AccountType="Customer",
                RequestedResourceCategoryId="k",
                State="Confirmed",
            )
            result = dict(
                Reservations=[
                    first,
                    dict(first, Id="b", State="Canceled", AccountId="other"),
                    dict(first, Id="c", State="Future"),
                    dict(first, Id="d", AccountType="Company"),
                    dict(first, Id="e", RequestedResourceCategoryId=None),
                    dict(first, Id="f", ScheduledStartUtc="2027-01-12T20:00:00Z"),
                    dict(first, Id="g", RequestedResourceCategoryId="park"),
                ]
            )
        elif path == "customers/getAll":
            assert payload["CustomerIds"] == ["c"]
            result = dict(Customers=[dict(Id="c", FirstName="Test", LastName="Person")])
        else:
            assert path == "resourceCategories/getAll" and payload["ServiceIds"] == ["s"]
            result = dict(
                ResourceCategories=[
                    dict(Id="k", Type="Room", Names={"en-GB": "Suite"}),
                    dict(Id="park", Type="ParkingSpot", Names={"en-GB": "Parking"}),
                ]
            )
        return httpx.Response(200, json=result)

    client = mews(respond)
    api = Mews(client=client)
    p = api.properties()[0]
    assert p.today == DAY
    s = api.fetch(p, Window(DAY, DAY))
    assert s.stays[0].room_type == "Suite" and s.stays[0].guest_name == "Test Person"
    assert [r.issue for r in s.records] == [
        "",
        "Cancelled",
        "Unknown state",
        "No individual guest",
        "Missing category",
        "Other resource",
    ]
    assert "test-access" not in str(hub.preview(s))
    with pytest.raises(IntegrationError):
        client.read("reservations/update")
    with pytest.raises(IntegrationError):
        client.read("configuration/get", ClientToken="other")
    assert len(calls) == 5


def test_paging(mews):
    def page(r):
        cursor = json.loads(r.content)["Limitation"].get("Cursor")
        return httpx.Response(
            200, json=dict(Customers=[{"Id": cursor or "first"}], Cursor=None if cursor else "next")
        )

    assert mews(page).pages("customers/getAll", size=1) == [dict(Id="first"), dict(Id="next")]
    for data in [
        dict(Customers=[{}], Cursor="repeat"),
        dict(Customers=["wrong"]),
        dict(),
        dict(Customers=[{}, {}]),
    ]:
        with pytest.raises(IntegrationError):
            mews(lambda _: httpx.Response(200, json=data)).pages("customers/getAll", size=1)


@pytest.mark.parametrize("failure", [401, 403, 400, 302, 200])
def test_sanitized_failure(failure):
    transport = Transport(
        httpx.MockTransport(lambda _: httpx.Response(failure, text="confidential"))
    )
    with pytest.raises(IntegrationError) as e:
        transport.request("GET", "https://test.invalid/")
    assert "confidential" not in str(e.value) and transport.calls == 1


def test_throttling():
    waits = []
    responses = iter(
        [httpx.Response(429, headers={"Retry-After": "30"}), httpx.Response(200, json={"ok": 1})]
    )
    http = Transport(httpx.MockTransport(lambda _: next(responses)), sleep=waits.append)
    assert http.request("GET", "https://test.invalid/") == {"ok": 1}
    assert waits == [30.5] and http.retries == 1
    for code, tries in [(503, 3), (429, 2)]:
        http = Transport(httpx.MockTransport(lambda _: httpx.Response(code)), sleep=waits.append)
        with pytest.raises(IntegrationError):
            http.request("GET", "https://test.invalid/")
        assert http.calls == tries


def test_apaleo(monkeypatch):
    for name, value in dict(CLIENT_ID="test", CLIENT_SECRET="private", PROPERTY_IDS="one").items():
        monkeypatch.setenv("APALEO_" + name, value)
    monkeypatch.setenv("APALEO_SANDBOX", "false")

    def respond(req):
        if req.url.host == "identity.apaleo.com":
            assert req.method == "POST" and req.headers["authorization"].startswith("Basic ")
            return httpx.Response(200, json=dict(access_token="ok"))
        assert req.method == "GET" and req.headers["authorization"] == "Bearer ok"
        if req.url.path.endswith("properties"):
            return httpx.Response(
                200,
                json=dict(
                    properties=[dict(id=k, name=k, timeZone="Asia/Dubai") for k in ("one", "two")]
                ),
            )
        assert req.url.params["propertyIds"] == "one" and req.url.params["dateFilter"] == "Arrival"
        row = dict(
            property=dict(id="one"),
            primaryGuest=dict(lastName="Example"),
            arrival="2027-01-12T14:00:00+04:00",
            departure="2027-01-15T12:00:00+04:00",
            status="Confirmed",
            id="local",
            unitGroup=dict(name="Suite"),
        )
        return httpx.Response(200, json=dict(reservations=[row]))

    client = ApaleoClient(Transport(httpx.MockTransport(respond)))
    api = Apaleo(client)
    with pytest.raises(IntegrationError):
        api.properties()
    assert client.http.calls == 0
    monkeypatch.setenv("APALEO_SANDBOX", "true")
    (p,) = api.properties()
    snap = api.fetch(p, Window(DAY, DAY))
    assert snap.stays[0].guest_name == "Example" and snap.stays[0].local_ref == "local"


@pytest.mark.parametrize("confirm", [False, True])
def test_practice_resume_and_refresh(monkeypatch, desk, confirm):
    from base64 import b64encode

    from rooming.presets import export_checkpoint
    from ui import views

    monkeypatch.setattr(views, "S", desk)
    monkeypatch.setenv("PUBLIC_DEMO", "false")
    views.handle(dict(action="hubBegin", practice=True))
    if confirm:
        for i in (1, 3):
            desk.run.review.act("Confirm link", f"A:Practice:{i}", f"H:replay:{i}")
    encoded = b64encode(export_checkpoint(desk.run, desk.cfg)).decode()
    views.handle(dict(action="reset"))
    views.handle(dict(action="resumeCheckpoint", body=encoded))
    assert desk.hub_scope["provider"] == "replay"
    with pytest.raises(ValueError, match="read-only"):
        views.handle(dict(action="pmsSend"))
    views.handle(dict(action="hubRefresh", run=desk.run.review.run_id))
    assert desk.revision_report.practice
    assert desk.revision_report.metrics.resolved == int(confirm)
    if confirm:
        assert desk.revision_report.metrics.new_issues >= 1
    else:
        assert desk.revision_report.metrics.outstanding == 1
