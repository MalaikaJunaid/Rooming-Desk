"""Session-scoped integration orchestration. Keep snapshots out of process-wide caches."""

from collections import Counter
from dataclasses import asdict
from datetime import date, timedelta
from io import BytesIO
from time import perf_counter

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from rooming.config import ROOMS
from rooming.operations import track, utc

from .canonical import Property, Window
from .exceptions import IntegrationError
from .registry import PROVIDERS, provider


def schema(snapshot):
    return dict(
        provider=snapshot.provider,
        property=asdict(snapshot.property) | dict(today=str(snapshot.property.today)),
        start=str(snapshot.window.start),
        end=str(snapshot.window.end),
    )


def restore(scope):
    if not isinstance(scope, dict) or scope.get("provider") not in PROVIDERS:
        raise IntegrationError("Invalid provider in this checkpoint.")
    data = scope["property"]
    return Property(
        data["id"], data["name"], data["timezone"], date.fromisoformat(data["today"])
    ), Window(date.fromisoformat(scope["start"]), date.fromisoformat(scope["end"]))


def preview(snap):
    return dict(
        **schema(snap),
        total=len(snap.records),
        eligible=len(snap.stays),
        exclusions=dict(Counter(r.issue for r in snap.records if r.issue)),
        rows=[dict(**asdict(r), issue=r.issue) for r in snap.records],
    )


def public_state(s):
    props = s.get("hub_props", [])
    return dict(
        code=s.get("hub_code", ""),
        props=[
            dict(
                id=p.id,
                name=p.name,
                tz=p.timezone,
                day=str(
                    p.today + timedelta(days=2)
                    if s.get("hub_code", "").startswith("mews-")
                    else p.today
                ),
            )
            for p in props
        ],
        preview=preview(s.hub_snapshot) if s.get("hub_snapshot") else None,
        scope=s.get("hub_scope"),
        history=s.get("hub_history", []),
    )


def record(s, code, action, start, outcome, count=None, client=None):
    transport = getattr(getattr(client, "client", None), "http", None)
    log = dict(
        utc=utc(),
        provider=code,
        action=action,
        outcome=outcome,
        count=count,
        ms=round((perf_counter() - start) * 1000),
        calls=getattr(transport, "calls", 0),
        retries=getattr(transport, "retries", 0),
    )
    if outcome == "Complete":
        snap = s.hub_snapshot
        log.update(
            property=snap.property.name,
            start=str(snap.window.start),
            end=str(snap.window.end),
            eligible=len(snap.stays),
        )
    s.hub_history = ([log] + s.get("hub_history", []))[:40]
    if s.get("run"):
        track(
            s.run,
            "Integration " + action,
            ms=log["ms"],
            failures=int(outcome == "Failed"),
            calls=log["calls"],
            retries=log["retries"],
        )


def sync(s, message, locked, make=provider):
    action = message["action"]
    start = perf_counter()
    scope = s.get("hub_scope")
    if action == "hubRefresh":
        if not scope or not s.get("run") or message.get("run") != s.run.review.run_id:
            raise IntegrationError("Reopen the current review.")
        code = scope["provider"]
    else:
        if s.get("run") or s.get("tables"):
            raise IntegrationError("Save and reset your review to change sources.")
        code = message["code"]
    client = make(code, locked)
    try:
        if action == "hubConnect":
            props = client.properties()
            if not props or len({p.id for p in props}) != len(props):
                raise IntegrationError("No unique authorized test property.")
            s.hub_code = code
            s.hub_props = props
            s.pop("hub_snapshot", None)
            record(s, code, "Connect", start, "Connected", client=client)
            return
        if action == "hubRefresh":
            prop, window = restore(scope)
        else:
            if code != s.get("hub_code"):
                raise IntegrationError("Test the selected connection first.")
            prop = next((p for p in s.hub_props if p.id == message["property"]), None)
            if not prop:
                raise IntegrationError("Choose an authorized property.")
            window = Window(
                date.fromisoformat(message["start"]), date.fromisoformat(message["end"])
            )
        snapshot = client.fetch(prop, window, revision=action == "hubRefresh")
        if (
            snapshot.provider != code
            or snapshot.property.id != prop.id
            or snapshot.window != window
        ):
            raise IntegrationError("The result does not match the requested scope.")
        if action == "hubRefresh" and not snapshot.stays:
            raise IntegrationError(
                "No eligible overnight stays returned. Your current review is unchanged."
            )
        s.hub_snapshot = snapshot
        record(
            s,
            code,
            "Refresh" if action == "hubRefresh" else "Retrieve",
            start,
            "Complete",
            len(snapshot.records),
            client,
        )
    except Exception as exc:
        record(
            s,
            code,
            {"hubConnect": "Connect", "hubFetch": "Retrieve", "hubRefresh": "Refresh"}[action],
            start,
            "Failed",
            client=client,
        )
        if isinstance(exc, IntegrationError):
            raise
        raise IntegrationError(
            "Check the property, date range and response format. Prior results are unchanged."
        ) from None


def prepare(cfg, snapshot, practice):
    cfg["event"] = "Practice · " + snapshot.property.name
    cfg["codes"] = ROOMS.copy()
    for row in snapshot.stays:
        category = row.room_type
        if (
            category
            and len(category) <= 64
            and "=" not in category
            and category.upper() not in cfg["codes"]
            and len(cfg["codes"]) < 60
        ):
            cfg["codes"][category.upper()] = category
    cfg["sources"][1].update(keys=snapshot.table().headers, checked=True)
    if practice:
        cfg["sources"][0].update(keys=snapshot.table(True).headers, checked=True)
    elif "hotel" not in cfg["sources"][0]["keys"]:
        cfg["sources"][0]["hotel"] = snapshot.property.name


def practice_book(snapshot):
    t = snapshot.table(True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Synthetic agency"
    ws.append(t.headers)
    for _, row in t.rows:
        ws.append(row)
    for c in ws[1]:
        c.fill = PatternFill("solid", fgColor="185844")
        c.font = Font(color="F2EBDD", bold=True)
        ws.column_dimensions[c.column_letter].width = 32
    for row in ws.rows:
        for c in row:
            if isinstance(c.value, str):
                c.data_type = "s"
    ws.freeze_panes = "A2"
    b = BytesIO()
    wb.save(b)
    return b.getvalue()
