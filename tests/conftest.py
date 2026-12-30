import pytest

from rooming import store


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_DB", str(tmp_path / "test.sqlite3"))
    monkeypatch.setenv("PUBLIC_DEMO", "false")
    yield store.database()
    store.database().dispose()


@pytest.fixture
def api_headers(db):
    store.account("qa", "Coordinator", "test password for QA")
    return {"Authorization": "Bearer " + store.login("qa", "test password for QA")}
