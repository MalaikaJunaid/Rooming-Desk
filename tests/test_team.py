import asyncio
import sqlite3
from base64 import b64encode

import httpx
import pytest

from api.main import app
from rooming import store
from rooming.presets import export_checkpoint, load_checkpoint
from tests.test_hub import State
from tests.test_release import linked
from ui import team, views

PASSWORD = "unique test passphrase"


def test_database_upgrade(monkeypatch, tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        for statement in store.MIGRATIONS[0]:
            conn.execute(statement)
        conn.execute("PRAGMA user_version = 1")
        conn.execute("INSERT INTO activity(utc,actor,action) VALUES ('2026','abc','prior')")
    conn.close()
    monkeypatch.setenv("DESK_DB", str(path))
    assert store.history(store.User("abc", "Coordinator"))[0]["action"] == "prior"
    assert store.metrics() == []
    assert store.entries("PRAGMA user_version")[0]["user_version"] == len(store.MIGRATIONS)
    store.database().dispose()


def test_session(db, monkeypatch):
    with pytest.raises(ValueError):
        store.account("a", "Administrator", "short")
    store.account("abc", "Coordinator", PASSWORD)
    store.account("xyz", "Supervisor", PASSWORD)
    assert len({u["digest"] for u in store.entries("SELECT digest FROM users")}) == 2
    assert not store.login("abc", "incorrect")
    token = store.login("ABC", PASSWORD)
    user = store.identify(token)
    assert user == store.User("abc", "Coordinator")
    assert all(e["actor"] == "abc" for e in store.history(user))
    store.account("abc", "Coordinator", "replacement passphrase", replace=True)
    assert not store.identify(token)
    token = store.login("xyz", PASSWORD)
    t = store.time.time()
    monkeypatch.setattr(store.time, "time", lambda: t + 28801)
    assert not store.identify(token)


@pytest.mark.parametrize(
    "action",
    [
        "review",
        "pmsSend",
        "load",
        "hubFetch",
        "saveCheckpoint",
        "resumeCheckpoint",
        "labFeedback",
        "promote",
    ],
)
def test_readonly(action):
    with pytest.raises(ValueError):
        team.authorize(store.User("f", "Finance"), dict(action=action, role="Administrator"))


def test_role():
    u = store.User("c", "Coordinator")
    with pytest.raises(ValueError):
        team.authorize(u, dict(action="pmsSend", role="Supervisor"))
    msg = dict(action="review", role="Supervisor", reviewer="forged")
    team.authorize(u, msg)
    assert msg["role"] == "Coordinator" and msg["reviewer"] == "c"
    team.authorize(store.User("s", "Supervisor"), dict(action="pmsSend"))


def test_concurrent_edit(db):
    user = store.User("alice", "Coordinator")
    data = export_checkpoint(linked())
    key, v = store.save(user, "apply", data, "Test")
    assert store.save(user, "review", data, "Test", key, v) == (key, 2)
    with pytest.raises(store.Conflict):
        store.save(user, "review", b'{"audit":[]}', "Test", key, v)
    assert store.read_event(key) == (2, data)
    assert len(store.history(user)) == 2
    next_key, _ = store.save(user, "promote", data, "Test", key, 2, fork=True)
    assert key != next_key and len(store.recent()) == 2


def test_ui_save_and_recovery(db, monkeypatch):
    store.account("admin", "Administrator", PASSWORD)
    state = State(auth_token=store.login("admin", PASSWORD))
    monkeypatch.setattr(views, "S", state)

    def send(**msg):
        team.dispatch(state, views.handle, msg)

    run = linked(1)
    send(action="resumeCheckpoint", body=b64encode(export_checkpoint(run)).decode())
    key = state.saved_key
    send(
        action="review",
        decision="Correction requested",
        run=run.review.run_id,
        revision=1,
        a="A:CSV:1",
        h="H:CSV:1",
        reason="Verify",
        reviewer="forged",
    )
    version, raw = store.read_event(key)
    restored = load_checkpoint(raw)[0]
    assert version == 2 and restored.items()[0].status == "Correction requested"
    assert restored.review.audit[-1]["reviewer"] == "Coordinator · admin"
    send(action="reset")
    assert state.auth_token and not state.get("run")
    send(action="labRun")
    send(action="labFeedback", index=0, snapshot=state.lab_report["id"], choice="Unsure")
    send(action="reset")
    send(action="labRun")
    assert state.lab_report["feedback"] == {0: "Unsure"}
    assert not store.ratings(store.User("other", "Supervisor"), "example")
    assert any(m["category"] == "Fallback" for m in store.metrics())


def test_rates(db):
    store.measure("Integration", "test", 10, 1, 2)
    store.measure("Integration", "test", 5)
    m = store.metrics()[0]
    assert (
        m["retries"] == 2
        and m["success_pct"] == 50
        and m["mean_ms"] == 7.5
        and m["rate_pct"] is None
    )
    store.measure("Override", "test", 0, numerator=1, denominator=4)
    assert store.metrics()[1]["rate_pct"] == 25


def test_api_sessions_and_metrics(db, monkeypatch):
    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as c:
            assert (await c.get("/metrics")).status_code == 401
            for role in ("Finance", "Supervisor"):
                store.account(role, role, PASSWORD)
                r = await c.post("/session", json=dict(username=role, password=PASSWORD))
                c.headers["Authorization"] = "Bearer " + r.json()["token"]
                expected = 200 if role == "Supervisor" else 403
                assert (await c.get("/metrics")).status_code == expected
                assert (
                    await c.post("/reconcile", json=dict(agency=[], hotel=[]))
                ).status_code == expected
                assert (await c.delete("/session")).status_code == 204
                assert (await c.get("/metrics")).status_code == 401
            monkeypatch.setenv("PUBLIC_DEMO", "true")
            assert (await c.get("/metrics")).status_code == 403
            assert (await c.post("/session", json={})).status_code == 403
            assert any(r["failed"] for r in store.metrics())

    asyncio.run(run())
