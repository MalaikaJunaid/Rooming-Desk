"""One local team per SQLite file. Never deserialize executable objects."""

import hashlib
import hmac
import json
import os
import re
import secrets
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from sqlalchemy import URL, create_engine, text

from .config import ROOT

ROLES = ("Administrator", "Coordinator", "Supervisor", "Finance")
MIGRATIONS = (
    (
        """CREATE TABLE users (
          name TEXT PRIMARY KEY, role TEXT NOT NULL, salt BLOB NOT NULL, digest BLOB NOT NULL,
          failures INTEGER DEFAULT 0, blocked REAL DEFAULT 0, active INTEGER DEFAULT 1)""",
        """CREATE TABLE sessions (
          digest BLOB PRIMARY KEY, name TEXT NOT NULL, expires REAL NOT NULL)""",
        """CREATE TABLE events (
          id TEXT PRIMARY KEY, version INTEGER NOT NULL, title TEXT NOT NULL,
          updated TEXT NOT NULL, checkpoint BLOB NOT NULL)""",
        """CREATE TABLE activity (
          id INTEGER PRIMARY KEY, utc TEXT NOT NULL, actor TEXT NOT NULL,
          action TEXT NOT NULL, event TEXT, version INTEGER)""",
        """CREATE TABLE feedback (
          event TEXT, actor TEXT, agency INTEGER, hotel INTEGER, choice TEXT, utc TEXT,
          PRIMARY KEY(event, actor, agency, hotel))""",
    ),
    (
        """CREATE TABLE measurements (
          id INTEGER PRIMARY KEY, utc TEXT NOT NULL, category TEXT NOT NULL, source TEXT NOT NULL,
          ms REAL NOT NULL, failures INTEGER NOT NULL, retries INTEGER NOT NULL,
          numerator INTEGER NOT NULL, denominator INTEGER NOT NULL)""",
        "CREATE INDEX measurements_time ON measurements(utc)",
        "CREATE INDEX user_activity ON activity(actor,id)",
    ),
)


@dataclass(frozen=True)
class User:
    name: str
    role: str


class Conflict(ValueError):
    pass


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def database():
    path = Path(os.getenv("DESK_DB") or ROOT / "private" / "desk.sqlite3")
    return _engine(path.resolve())


@lru_cache(maxsize=8)
def _engine(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    engine = create_engine(
        URL.create("sqlite", database=str(path)), hide_parameters=True, connect_args={"timeout": 10}
    )
    with engine.begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        version = conn.exec_driver_sql("PRAGMA user_version").scalar_one()
        if version > len(MIGRATIONS):
            raise RuntimeError("Database requires a newer version of Rooming Desk.")
        for number, statements in enumerate(MIGRATIONS[version:], version + 1):
            for statement in statements:
                conn.exec_driver_sql(statement)
            conn.exec_driver_sql(f"PRAGMA user_version = {number}")
    return engine


def entries(sql, **params):
    with database().connect() as conn:
        return [dict(r) for r in conn.execute(text(sql), params).mappings()]


def log(conn, actor, action, event=None, version=None):
    conn.execute(
        text(
            "INSERT INTO activity(utc,actor,action,event,version) VALUES (:utc,:actor,:action,:event,:version)"
        ),
        dict(utc=now(), actor=actor, action=action, event=event, version=version),
    )


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=192 * 1024**2)


def account(name, role, password, *, replace=False):
    name = name.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{1,40}", name) or role not in ROLES:
        raise ValueError(
            "Use a valid role and a short username with ASCII letters, numbers, dots, underscores or dashes."
        )
    if not 12 <= len(password) <= 256 or not password.strip():
        raise ValueError("Choose a password of 12 to 256 characters.")
    salt = secrets.token_bytes(16)
    digest = derive(password, salt)
    with database().begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        exists = conn.execute(
            text("SELECT role FROM users WHERE name=:name"), dict(name=name)
        ).scalar()
        if bool(exists) != replace:
            raise ValueError("Check the username. Use reset only for an existing account.")
        if replace and role != exists:
            raise ValueError("Use the existing role for a password reset.")
        conn.execute(
            text(
                "INSERT OR REPLACE INTO users(name,role,salt,digest) VALUES (:name,:role,:salt,:digest)"
            ),
            dict(name=name, role=role, salt=salt, digest=digest),
        )
        conn.execute(text("DELETE FROM sessions WHERE name=:name"), dict(name=name))
        log(conn, name, "Password reset" if replace else "Account created")


def token_hash(token):
    return hashlib.sha256(token.encode()).digest()


def login(name, password):
    name = name.strip().lower()
    if not 1 <= len(name) <= 40 or len(password) > 256:
        return None
    rows = entries("SELECT * FROM users WHERE name=:name AND active=1", name=name)
    user = rows[0] if rows else {}
    if user.get("blocked", 0) > time.time():
        return None
    candidate = derive(password, user.get("salt", bytes(16)))
    if not user:
        return None
    with database().begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        params = dict(name=name, digest=user["digest"], t=time.time())
        if not hmac.compare_digest(candidate, user["digest"]):
            conn.execute(
                text("""UPDATE users SET failures=(failures+1)%5,
              blocked=CASE WHEN failures>=4 THEN :t+60 ELSE 0 END
              WHERE name=:name AND digest=:digest AND blocked<=:t"""),
                params,
            )
            log(conn, name, "Failed sign-in")
            return None
        if not conn.execute(
            text("""UPDATE users SET failures=0, blocked=0 WHERE name=:name
                          AND digest=:digest AND active=1 AND blocked<=:t"""),
            params,
        ).rowcount:
            return None
        token = secrets.token_urlsafe(32)
        conn.execute(text("DELETE FROM sessions WHERE expires<=:t"), params)
        conn.execute(
            text("INSERT INTO sessions VALUES (:hash,:name,:expiry)"),
            dict(hash=token_hash(token), name=name, expiry=time.time() + 8 * 3600),
        )
        log(conn, name, "Signed in")
        return token


def identify(token):
    if not token:
        return None
    users = entries(
        """SELECT u.name, u.role FROM users u JOIN sessions s ON u.name=s.name
                     WHERE s.digest=:digest AND s.expires>:t AND u.active=1""",
        digest=token_hash(token),
        t=time.time(),
    )
    return User(**users[0]) if users else None


def logout(token):
    with database().begin() as conn:
        name = conn.execute(
            text("DELETE FROM sessions WHERE digest=:d RETURNING name"), dict(d=token_hash(token))
        ).scalar()
        if name:
            log(conn, name, "Signed out")


def recent():
    return entries("SELECT id,title,updated,version FROM events ORDER BY updated DESC")


def history(user):
    where = "" if user.role == "Administrator" else "WHERE actor=:name"
    return entries(
        f"SELECT utc,actor,action,event,version FROM activity {where} ORDER BY id DESC LIMIT 100",
        name=user.name,
    )


def read_event(key):
    rows = entries("SELECT version,checkpoint FROM events WHERE id=:key", key=key)
    if not rows:
        raise Conflict("Event unavailable. Reopen a saved event.")
    return rows[0]["version"], rows[0]["checkpoint"]


def advance(conn, key, version):
    changed = conn.execute(
        text("""UPDATE events SET version=version+1, updated=:utc
                                  WHERE id=:key AND version=:v"""),
        dict(key=key, v=version, utc=now()),
    )
    if changed.rowcount != 1:
        raise Conflict("Someone changed this event. Reopen the saved version before continuing.")


def save(user, action, checkpoint, title, key=None, version=None, *, fork=False, measurement=None):
    if user.role not in ROLES[:3]:
        raise PermissionError("Read-only workspace.")
    if len(json.loads(checkpoint)["audit"]) > 10000:
        raise Conflict("Audit size limit reached. Start a new review.")
    with database().begin() as conn:
        if key:
            advance(conn, key, version)
            version += 1
        if key and not fork:
            conn.execute(
                text("UPDATE events SET checkpoint=:data WHERE id=:key"),
                dict(data=checkpoint, key=key),
            )
        else:
            key, version = uuid4().hex, 1
            conn.execute(
                text("INSERT INTO events VALUES (:key,1,:title,:utc,:data)"),
                dict(key=key, title=title or "Rooming list", utc=now(), data=checkpoint),
            )
        log(conn, user.name, action, key, version)
        if measurement:
            measure(**measurement, conn=conn)
    return key, version


def rate(user, key, agency, hotel, choice):
    with database().begin() as conn:
        params = dict(
            event=key, actor=user.name, agency=agency, hotel=hotel, choice=choice, utc=now()
        )
        if choice == "Clear":
            conn.execute(
                text("""DELETE FROM feedback WHERE event=:event AND actor=:actor
                                 AND agency=:agency AND hotel=:hotel"""),
                params,
            )
        else:
            conn.execute(
                text("""INSERT OR REPLACE INTO feedback VALUES
                                (:event,:actor,:agency,:hotel,:choice,:utc)"""),
                params,
            )
        log(conn, user.name, "Lab feedback", key)


def ratings(user, key):
    return {
        (r["agency"], r["hotel"]): r["choice"]
        for r in entries(
            "SELECT * FROM feedback WHERE event=:event AND actor=:actor", event=key, actor=user.name
        )
    }


def measure(category, source, ms=0, failures=0, retries=0, numerator=0, denominator=0, conn=None):
    params = dict(
        utc=now(),
        category=category,
        source=source,
        ms=ms,
        failures=int(failures),
        retries=retries,
        n=int(numerator),
        d=int(denominator),
    )
    query = text("""INSERT INTO measurements(utc,category,source,ms,failures,retries,numerator,denominator)
                  VALUES (:utc,:category,:source,:ms,:failures,:retries,:n,:d)""")
    if conn is not None:
        conn.execute(query, params)
    else:
        with database().begin() as c:
            c.execute(query, params)


def metrics():
    return entries("""SELECT substr(utc,1,10) AS day,category,source,count(*) AS samples,
        round(avg(ms),1) AS mean_ms, round(max(ms),1) AS max_ms,
        sum(failures) AS failed,sum(retries) AS retries,
        round(100.0*(1.0-avg(failures)),1) AS success_pct,
        sum(numerator) AS cases,sum(denominator) AS total,
        round(100.0*sum(numerator)/nullif(sum(denominator),0),2) AS rate_pct
        FROM measurements GROUP BY day,category,source ORDER BY day DESC,category,source""")
