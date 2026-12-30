"""One working copy per browser. Scores, permissions and commits stay on the server."""

import json
import os
import sqlite3
from base64 import b64decode, b64encode
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import streamlit as st
from rapidfuzz.distance import Levenshtein
from sqlalchemy.exc import SQLAlchemyError

from integrations import hub
from rooming import shadow, store
from rooming.config import ALIASES, BYTES, NAME, public
from rooming.events import event, initial
from rooming.export import corrections, workbook
from rooming.hospitality import compare_money
from rooming.ingest import InputError, read, sheets_for
from rooming.mapping import convert, suggest, validate
from rooming.models import Options
from rooming.operations import explain, overview, track
from rooming.pms import Connector, ConnectorError, outbound
from rooming.presets import export_checkpoint, load_checkpoint, parse_preset, schema_id
from rooming.reconcile import totals
from rooming.revisions import compare_revisions, export_revision, promote, revised_run
from ui import team

HERE = Path(__file__).parent


def asset(name):
    return (HERE / name).read_text(encoding="utf-8")


view = st.components.v2.component(
    "rooming_workspace",
    html='<main id="desk"></main>',
    css=asset("style.css"),
    js="export default function({parentElement, data:d, setTriggerValue}) {\n"
    + "\n".join(
        asset(f)
        for f in (
            "desk.js",
            "illustration.js",
            "review.js",
            "mapping.js",
            "hub.js",
            "lab.js",
            "events.js",
        )
    )
    + "\n}",
)
S = st.session_state
ROLES = ("Coordinator", "Supervisor", "Finance")


def encoded(data):
    return b64encode(data).decode("ascii")


def describe(tables, aliases=None):
    return [
        dict(
            file=t.filename,
            headers=t.headers,
            schema=schema_id(t.headers),
            sheets=t.sheets,
            rows=len(t.rows),
            examples=[
                [str(row[j] if row[j] is not None else "")[:65] for _, row in t.rows[:2]]
                for j in range(len(t.headers))
            ],
            suggestions=suggest(t, aliases or ALIASES),
        )
        for t in tables
    ]


def record(r):
    if not r:
        return None
    return dict(
        id=r.id,
        name=r.guest,
        norm=r.name,
        ref=r.ref,
        local=str(r.raw.get("local_ref") or ""),
        arrival=str(r.arrival or ""),
        departure=str(r.departure or ""),
        nights=r.nights,
        room=r.room,
        rawRoom=r.raw.get("room_type"),
        rooms=r.rooms,
        unit=r.unit,
        hotel=r.hotel,
        currency=r.currency,
        total=r.amount,
        extras=r.extras,
        raw=r.raw,
    )


def project(run):
    items = run.items()
    rv = run.review
    rows = []
    for x in items:
        a, h = x.a, x.h
        top = []
        if a and not a.errors:
            for hid in rv.alternatives(a.id):
                if h and h.id == hid:
                    continue
                e = run.scores.evidence(a.id, hid)
                top.append(
                    dict(
                        id=hid,
                        name=run.rows[hid].guest,
                        score=e.score,
                        ref=e.reference,
                        flags=e.flags,
                    )
                )
                if len(top) == 3:
                    break
        delta = asdict(compare_money(a, h))
        rows.append(
            dict(
                id=x.key,
                a=record(a),
                h=record(h),
                bucket=x.bucket,
                issues=x.issues,
                open=x.outstanding,
                status=x.status,
                note=x.note,
                delta=x.delta,
                ev=asdict(x.evidence) if x.evidence else None,
                edits=Levenshtein.distance(a.name, h.name) if a and h else None,
                top=top,
                deferred=x.key in rv.state.deferred,
                rejected=[
                    dict(id=hid, name=run.rows[hid].guest)
                    for hid in (rv.rejected_for(a.id) if a else [])
                ],
                money=delta,
                why=explain(x),
            )
        )
    return dict(
        rows=rows,
        rules=run.rules,
        counts=totals(items),
        audit=rv.audit,
        undo=bool(rv.history),
        strongCount=len(rv.strong_candidates()),
        run=rv.run_id,
    )


def connector(message, run=None):
    client = Connector()
    action = message["action"]
    results = []
    failures = 0
    try:
        if action == "pmsHealth":
            client.health()
            S.reply = dict(pmsDone="Connection verified")
        elif action == "pmsPull":
            return client.pull()
        else:
            keys = message.get("keys", [])
            if (
                (action == "pmsSend" and message.get("approved") is not True)
                or not 1 <= len(keys) <= 20
                or message.get("revision") != len(run.review.audit)
            ):
                raise ValueError("Select up to 20 requests and approve the displayed changes.")
            items = {x.key: x for x in run.items() if x.status == "Correction requested"}
            if any(k not in items for k in keys):
                raise ValueError("Refresh pending requests.")
            for k in dict.fromkeys(keys):
                try:
                    results.append(
                        dict(key=k, **client.submit(run, items[k], action == "pmsStatus"))
                    )
                except (ConnectorError, sqlite3.Error, OSError) as exc:
                    failures += 1
                    results.append(
                        dict(
                            key=k,
                            status=str(exc)
                            if isinstance(exc, ConnectorError)
                            else "Check local receipt storage.",
                            error=True,
                        )
                    )
            S.pms_results = results
            S.reply = dict(pmsDone=f"{len(results)} checked · {failures} need attention")
    except ConnectorError:
        failures += 1
        raise
    finally:
        if not public():
            for entry in client.audit:
                store.measure(
                    "Integration",
                    "Event HTTP",
                    entry["ms"],
                    not 200 <= entry["status"] < 300,
                    int(entry["attempt"] > 1),
                )
        S.pms_log = (S.get("pms_log", []) + client.audit)[-100:]
        if run:
            track(run, action, failures=failures, requests=len(results), attempts=len(client.audit))
            for entry in client.audit:
                track(
                    run,
                    "HTTP " + entry["method"] + " " + entry["route"],
                    status=entry["status"],
                    attempt=entry["attempt"],
                    ms=entry["ms"],
                )


def clear_revision():
    for k in (
        "revision",
        "revision_report",
        "next_run",
        "next_cfg",
        "revisionTable",
        "revisionPanel",
        "vfile",
    ):
        S.pop(k, None)


def open_sources(files, mode, role):
    start = perf_counter()
    tabs, cfg = initial(files)
    panel = describe(tabs)
    S.import_ms = round(1000 * (perf_counter() - start), 2)
    run = None
    S.pop("saved_key", None)
    S.pop("saved_version", None)
    S.files = files
    S.tables = tabs
    S.mode = mode
    S.cfg = cfg
    S.panel = panel
    S.role = role
    shadow.clear(S)
    S.run = run
    S.screen = "map" if not run else ("queue" if role == "Coordinator" else "summary")
    S.payload = project(run) if run else {}
    S.preview = None
    S.pop("revision", None)
    S.pop("revision_report", None)


def upload(entries):
    if public():
        raise ValueError("Uploads are disabled in restricted mode.")
    if not 1 <= len(entries) <= 4:
        raise ValueError("Choose one agency file and up to three hotel returns.")
    files = []
    for f in entries:
        if len(f["body"]) > BYTES * 4 // 3 + 4:
            raise ValueError("Each file must be 2 MB or smaller.")
        files.append((str(f["name"])[:180], b64decode(f["body"], validate=True)))
    return files


def restore(raw, role):
    run, cfg, mode = load_checkpoint(raw)
    scope = run.preset.get("sandbox")
    if scope:
        hub.restore(scope)
    for key in list(S.keys()):
        if key not in ("workspace", "epoch", "auth_token"):
            del S[key]
    if scope:
        S.hub_scope = scope
    S.run = run
    S.cfg = cfg
    S.mode = mode
    S.role = role
    S.panel = []
    S.screen = "queue" if role == "Coordinator" else "summary"
    S.payload = project(run)
    S.preview = None
    S.reply = dict(resumed=True)
    return


def handle(message, internal=False):
    action = message["action"]
    role = message.get("role", S.get("role", "Coordinator"))
    if role not in ROLES:
        raise ValueError("Choose a valid role.")
    if action == "reset":
        for key in list(S.keys()):
            if key not in ("workspace", "auth_token"):
                del S[key]
        return
    if action in ("labRun", "labFeedback", "labExport"):
        try:
            body = shadow.handle(S, message)
            if body:
                S.download = [dict(name="rooming-shadow.json", body=encoded(body))]
            S.reply = dict(labAction=action)
        except ValueError:
            raise ValueError("Reopen the current comparison and try again.") from None
        except Exception:
            raise ValueError("The model lab is unavailable. The desk is unchanged.") from None
        return
    if (
        public()
        and not internal
        and action
        not in (
            "hubConnect",
            "hubFetch",
            "hubBegin",
            "hubRefresh",
            "review",
            "alternatives",
            "download",
            "promote",
        )
    ):
        raise ValueError("Public replay blocks uploads and network integrations.")
    if S.get("hub_scope") and action in (
        "pmsHealth",
        "pmsSend",
        "pmsStatus",
        "uploadRevision",
        "pullRevision",
        "revisionSheet",
    ):
        raise ValueError(
            "This is a read-only sandbox review. Use the original integration to refresh."
        )
    if action in ("hubConnect", "hubFetch", "hubRefresh"):
        hub.sync(S, message, public())
        if action == "hubRefresh":
            tab = S.hub_snapshot.table()
            clear_revision()
            S.revisionTable = tab
            handle(
                dict(
                    action="compareRevision",
                    run=S.run.review.run_id,
                    role=role,
                    date="ISO",
                    keys=tab.headers,
                    local=True,
                ),
                internal=True,
            )
        else:
            S.reply = dict(hubAction=action)
        return
    if action in ("hubBegin", "practiceBook"):
        snap = S.get("hub_snapshot")
        if (
            S.get("run")
            or S.get("tables")
            or not snap
            or not snap.stays
            or (public() and snap.provider != "replay")
        ):
            raise ValueError("Retrieve a fresh set of practice stays first.")
        if action == "practiceBook":
            S.download = [dict(name="synthetic-agency.xlsx", body=encoded(hub.practice_book(snap)))]
            return
        practice = message.get("practice") is True
        if not practice and (public() or message.get("testOnly") is not True):
            raise ValueError("Use synthetic practice data only.")
        agency = snap.table(True) if practice else upload([message["file"]])[0]
        open_sources([agency, snap.table()], "local", role)
        hub.prepare(S.cfg, snap, practice)
        S.hub_scope = hub.schema(snap)
        if practice:
            S.run = event(S.tables, S.cfg)
            S.run.preset["sandbox"] = S.hub_scope
            S.run.timings["import"] = S.import_ms
            S.payload = project(S.run)
            S.screen = "queue" if role == "Coordinator" else "summary"
        S.reply = dict(hubStarted=True)
        return
    if action == "load":
        files = upload(message["files"])
        if message.get("http"):
            if len(files) != 1:
                raise ValueError("Choose one agency list.")
            files.append(connector(dict(action="pmsPull")))
        if len(files) < 2:
            raise ValueError("Select both lists.")
        open_sources(files, "local", role)
        for key in ("hub_snapshot", "hub_props", "hub_code", "hub_scope", "hub_history"):
            S.pop(key, None)
        return
    if action == "resumeCheckpoint":
        if public():
            raise ValueError("Checkpoint uploads are disabled in restricted mode.")
        raw_body = message.get("body", "")
        if not isinstance(raw_body, str) or len(raw_body) > 11_000_000:
            raise ValueError("Checkpoint file exceeds 8 MB limit.")
        restore(b64decode(raw_body, validate=True), role)
        return
    if action == "importPreset":
        if "tables" not in S:
            raise ValueError("Load files before applying a preset.")
        raw_text = message.get("text", "")
        if not isinstance(raw_text, str):
            raise ValueError("Choose a valid JSON preset file.")
        parsed = parse_preset(raw_text, S.tables)
        old_cfg = S.get("cfg") or {}
        for i, src in enumerate(parsed["sources"]):
            old_sources = old_cfg.get("sources") or []
            if i < len(old_sources) and old_sources[i].get("hotel"):
                src["hotel"] = old_sources[i]["hotel"]
        parsed["event"] = old_cfg.get("event", "")
        S.pending_preset = parsed
        S.preview = None
        S.reply = dict(presetApplied=True)
        return
    if action == "saveCheckpoint":
        run = S.get("run")
        if not run or message.get("run") != run.review.run_id:
            raise ValueError("Load an event before saving a checkpoint.")
        data = export_checkpoint(run, S.get("cfg"), S.get("mode", "local"))
        S.download = [dict(name="rooming-checkpoint.json", body=encoded(data))]
        return
    if "tables" not in S and not S.get("run"):
        raise ValueError("Load your files first.")
    if action == "changeSheet":
        if "tables" not in S:
            raise ValueError("Source files are unavailable for a resumed checkpoint.")
        idx = message["index"]
        if not isinstance(S.files[idx], tuple):
            raise ValueError("The provider supplies a single table.")
        n, b = S.files[idx]
        if message["sheet"] not in sheets_for(b):
            raise ValueError("Unknown worksheet.")
        t = read(n, b, message["sheet"])
        S.tables[idx] = t
        S.panel = describe(S.tables)
        S.preview = None
        S.reply = dict(changed=idx)
        return
    if action == "aliases":
        if "tables" not in S:
            raise ValueError("Source files are unavailable for a resumed checkpoint.")
        aliases = {k: list(v) for k, v in ALIASES.items()}
        for line in message["aliases"][:1200].splitlines():
            if not line.strip():
                continue
            label, _, key = line.partition("=")
            if key.strip() not in aliases or not label.strip():
                raise ValueError("Enter one alias per line, like Traveler = guest_name.")
            aliases[key.strip()].append(label.strip())
        S.panel = describe(S.tables, aliases)
        S.reply = dict(aliases=True)
        return
    if action in ("validate", "apply"):
        if "tables" not in S:
            raise ValueError("Source files are unavailable for a resumed checkpoint.")
        cfg = message["config"]
        if any(t.sheet != c["sheet"] for t, c in zip(S.tables, cfg["sources"])):
            raise ValueError("Select the correct sheet again.")
        if any(
            any(x[2] for x in t["suggestions"]) and not c.get("checked")
            for t, c in zip(S.panel, cfg["sources"])
        ):
            raise ValueError("Acknowledge the uncertain columns on each file.")
        if S.get("hub_scope") and (
            cfg["sources"][1]["keys"] != S.tables[1].headers or cfg["sources"][1]["date"] != "ISO"
        ):
            raise ValueError("Keep the provider’s original mapped fields and ISO dates.")
        candidate = event(S.tables, cfg)
        if S.get("hub_scope"):
            candidate.preset["sandbox"] = S.hub_scope
        invalid = [dict(id=r.id, errors=r.errors) for r in candidate.rows.values() if r.errors]
        if action == "validate":
            S.reply = dict(validated=True)
            S.preview = dict(invalid=invalid, counts=totals(candidate.items()), config=cfg)
            return
        if not S.preview or S.preview["config"] != cfg:
            raise ValueError("Preview these mappings again before comparing.")
        if invalid and not message.get("quarantine"):
            raise ValueError("Confirm that invalid rows should stay in the handover.")
        if S.run and S.run.review.audit and not message.get("discard"):
            raise ValueError("Acknowledge that comparing again will replace prior decisions.")
        clear_revision()
        candidate.timings["import"] = S.get("import_ms", 0)
        shadow.clear(S)
        S.run = candidate
        S.cfg = cfg
        S.payload = project(candidate)
        S.screen = "queue" if role == "Coordinator" else "summary"
        S.preview = None
        S.reply = dict(applied=True)
        return
    run = S.run
    if not run or message.get("run") != run.review.run_id:
        raise ValueError("This run changed. Reopen the event.")
    if action == "review":
        if message.get("decision") in (
            "Correction requested",
            "Resolved",
            "Accepted difference",
            "Open",
        ) and not any(x.key == message.get("a") and x.issues for x in run.items()):
            raise ValueError("Choose a booking with an issue first.")
        if message["revision"] != len(run.review.audit):
            raise ValueError("Review state has changed. Try again.")
        name = message.get("reviewer", "").strip() or role
        run.review.act(
            message["decision"],
            message.get("a", ""),
            message.get("h", ""),
            message.get("reason", ""),
            (role + " · " + name if name != role else role)[:80],
        )
        S.payload = project(run)
        clear_revision()
        track(run, message["decision"])
        S.pop("pms_results", None)
        S.reply = dict(saved=message["decision"])
    elif action == "alternatives":
        a = message["a"]
        rv = run.review
        S.reply = dict(
            candidates=[
                dict(
                    row=record(run.rows[h]),
                    ev=asdict(run.scores.evidence(a, h)),
                    locked=h in rv.state.locked.values(),
                    rejected=(a, h) in rv.state.rejected,
                )
                for h in rv.alternatives(a)
            ]
        )
    elif action == "download":
        start = perf_counter()
        if message.get("kind") == "requests":
            data = corrections(run, message.get("hotel"))
            name = "requested-corrections.xlsx"
        elif message.get("kind") == "revision":
            rep = S.get("revision_report")
            if not rep:
                raise ValueError("Run Revision Review before exporting.")
            data = export_revision(rep)
            name = "revision-review.xlsx"
        else:
            data = workbook(run)
            name = "rooming-review.xlsx"
        run.timings["export"] = round((perf_counter() - start) * 1000, 2)
        track(run, "Exported", ms=run.timings["export"])
        if S.get("hub_scope"):
            name = "practice-" + name
        S.download = [dict(name=name, body=encoded(data))]
    elif action in ("uploadRevision", "pullRevision", "revisionSheet"):
        if action == "pullRevision":
            tab = connector(dict(action="pmsPull"), run)
            source = None
        elif action == "revisionSheet":
            source = S.vfile
            tab = read(*source, message["sheet"])
        else:
            source = upload([message])[0]
            tab = read(*source)
        clear_revision()
        S.vfile = source
        S.revisionTable = tab
        S.revisionPanel = describe([tab])[0] | dict(sheet=tab.sheet)
        S.reply = dict(v2map=True)
    elif action == "compareRevision":
        tab = S.revisionTable
        keys = message["keys"]
        if (
            any(k not in ALIASES and k != "Ignore" for k in keys)
            or len(keys) != len(tab.headers)
            or validate(keys)
        ):
            raise ValueError("Use each column once. Map name, check-in and checkout or nights.")
        loc = message["date"]
        if loc not in ("ISO", "DMY", "MDY"):
            raise ValueError("Check the date format.")
        opts = Options(
            run.opts.shared,
            run.opts.one_room,
            run.opts.codes,
            (run.opts.dates[0], loc),
            run.opts.currency,
        )
        v2 = convert(tab, "H", keys, opts)
        hotels = {r.hotel for r in run.rows.values()}
        if any(hotels) and ("hotel" not in keys or any(not h.hotel for h in v2)):
            raise ValueError("Include hotel names for all properties in this full revision.")
        if not {h.hotel.casefold() for h in v2}.intersection({z.casefold() for z in hotels}):
            raise ValueError("No properties match this event.")
        candidate = revised_run(run, v2, opts)
        cfg = S.cfg or {}
        next_cfg = dict(
            shared=opts.shared,
            one_room=opts.one_room,
            codes=opts.codes,
            policy=run.rules,
            event=cfg.get("event", ""),
            sources=[
                (cfg.get("sources") or [dict(date=opts.dates[0])])[0],
                dict(keys=keys, sheet=tab.sheet, date=loc),
            ],
        )
        candidate.preset.update(options=next_cfg, hotel_headers=tab.headers)
        if S.get("hub_scope"):
            candidate.preset["sandbox"] = S.hub_scope
        rep = compare_revisions(
            run, v2, opts.shared, opts, local=message.get("local") is True, candidate=candidate
        )
        S.revision_report = rep
        S.revision = rep.to_dict()
        S.next_run = candidate
        S.next_cfg = next_cfg
        track(
            run,
            "Revised file compared",
            resolved=rep.metrics.resolved,
            outstanding=rep.metrics.outstanding,
        )
        S.reply = dict(revisionReady=True)
    elif action == "promote":
        if message.get("approved") is not True or not S.get("revision_report"):
            raise ValueError("Confirm the change of review version.")
        S.run = promote(
            run,
            S.next_run,
            S.revision_report,
            message.get("reviewer") if not public() and message.get("reviewer") else role,
        )
        shadow.clear(S)
        S.cfg = S.next_cfg
        S.payload = project(S.run)
        S.screen = "queue"
        S.panel = []
        for k in ("tables", "files", "pms_results"):
            S.pop(k, None)
        clear_revision()
        S.reply = dict(applied=True)
    elif action in ("pmsSend", "pmsStatus", "pmsHealth"):
        connector(message, run)
    else:
        raise ValueError("Unknown action.")


def receive():
    try:
        if public():
            handle(S.workspace.event)
        else:
            team.dispatch(S, handle, S.workspace.event)
    except SQLAlchemyError:
        team.reset(S)
        S.error = "Storage unavailable. Reopen your last saved review."
    except store.Conflict as exc:
        team.reset(S)
        S.error = str(exc)
    except (ValueError, InputError) as exc:
        S.error = str(exc)[:320]
    except (KeyError, TypeError, IndexError, AttributeError, RecursionError, OverflowError):
        S.error = "Check all required values and retry."


def main():
    user = None
    if not public():
        user = team.sign_in(S)
        team.panel(S, user, restore)
        if user.role == "Finance" and not S.get("run"):
            st.info("Choose a saved event to review charges.")
            return
        if user.role != "Administrator":
            S.role = user.role
    if "epoch" not in S:
        S.epoch = uuid4().hex
    try:
        lab = shadow.current(S)
    except Exception:
        shadow.clear(S)
        lab = None
        S.error = "Reopen the model lab. Your review is unchanged."
    data = dict(
        lab=lab,
        epoch=S.epoch,
        brand=NAME,
        account=user.name if user else "",
        access=user.role if user else "",
        saved=S.get("saved_version"),
        public=public(),
        screen=S.get("screen", "start"),
        mode=S.get("mode", ""),
        role=S.get("role", "Coordinator"),
        fields=list(ALIASES),
        cfg=S.pop("pending_preset", None) or S.get("cfg"),
        panel=S.get("panel", []),
        canMap="tables" in S and not public(),
        hub=hub.public_state(S)
        | dict(
            apaleo=not public()
            and os.getenv("APALEO_SANDBOX") == "true"
            and all(
                os.getenv("APALEO_" + key) for key in ("CLIENT_ID", "CLIENT_SECRET", "PROPERTY_IDS")
            )
        ),
        revision=S.get("revision"),
        revisionPanel=S.get("revisionPanel"),
        overview=overview(S.run) if S.get("run") else {},
        timeline=S.run.timeline if S.get("run") else [],
        pms=dict(
            enabled=bool(os.getenv("PMS_URL")) and not public() and not S.get("hub_scope"),
            send=os.getenv("PMS_ALLOW_SEND") == "true" and not public() and not S.get("hub_scope"),
            log=S.get("pms_log", []),
            results=S.get("pms_results", []),
            requests=outbound(S.run) if S.get("run") else [],
        ),
        preview=S.get("preview"),
        error=S.pop("error", ""),
        download=S.pop("download", None),
        reply=S.pop("reply", {}),
        **S.get("payload", {}),
    )
    if public():
        st.html("<style>.st-key-room{margin-top:-44px;margin-bottom:-70px}</style>")
    with st.container(key="room"):
        view(
            key="workspace", data=json.loads(json.dumps(data, default=str)), on_event_change=receive
        )
