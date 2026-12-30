"""Authenticated Streamlit boundary. The component cannot choose its permissions."""

from time import perf_counter

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from rooming import store
from rooming.presets import export_checkpoint

SUPERVISORS = ("Administrator", "Supervisor")
SUPERVISED = ("pmsSend",)
READ_ONLY = ("reset", "alternatives", "download")


def authorize(user, message):
    action = message["action"]
    if user.role == "Finance" and action not in READ_ONLY:
        raise ValueError("Finance has read-only access to saved events.")
    if action in SUPERVISED and user.role not in SUPERVISORS:
        raise ValueError("Only a supervisor or administrator can submit corrections.")
    if action == "resumeCheckpoint" and user.role != "Administrator":
        raise ValueError("Only administrators can import external checkpoints. Use Saved events.")
    if user.role != "Administrator":
        message["role"] = user.role
    message["reviewer"] = user.name


def reset(state):
    for k in list(state):
        if k not in ("auth_token", "workspace"):
            del state[k]


def sign_in(state):
    user = store.identify(state.get("auth_token"))
    if user:
        return user
    if state.get("auth_token"):
        state.clear()
        st.warning("Session ended. Sign in to reopen a saved event.")
    st.title("Rooming Desk")
    if not store.entries("SELECT 1 FROM users LIMIT 1"):
        st.info(
            "Start with START.cmd or run python -m scripts.accounts admin Administrator from your project environment."
        )
        st.stop()
    with st.form("sign_in", clear_on_submit=True):
        name = st.text_input("Username", max_chars=40)
        password = st.text_input("Password", type="password", max_chars=256)
        if st.form_submit_button("Sign in", type="primary"):
            token = store.login(name, password)
            if token:
                state.auth_token = token
                st.rerun()
            st.error("Sign-in failed. Check your details or wait a minute and try again.")
    st.stop()


def panel(state, user, restore):
    with st.expander(
        f"{user.name} · {user.role}   /   Saved events and activity",
        expanded=user.role == "Finance" and not state.get("run"),
    ):
        if st.button("Sign out"):
            store.logout(state.auth_token)
            state.clear()
            st.rerun()
        events = store.recent()
        if events:
            choices = {
                e["id"]: f"{e['title']} · {e['updated'][:19]} UTC · v{e['version']} · {e['id'][:8]}"
                for e in events
            }
            key = st.selectbox("Saved events", list(choices), format_func=choices.get)
            if st.button("Open saved event", type="primary"):
                version, raw = store.read_event(key)
                restore(raw, user.role if user.role != "Administrator" else "Coordinator")
                state.saved_key, state.saved_version = key, version
                state.pop("epoch", None)
                st.rerun()
        else:
            st.caption("No saved reviews yet.")
        if st.checkbox("Activity history"):
            st.dataframe(store.history(user), hide_index=True)
        if user.role in SUPERVISORS and st.checkbox("Daily operational metrics"):
            st.caption(
                "UTC · Rate = cases / total. Integration success reflects observed requests only."
            )
            st.dataframe(store.metrics(), hide_index=True)
        if user.role == "Administrator" and st.checkbox("Create account"):
            with st.form("new_account", clear_on_submit=True):
                name = st.text_input("New username")
                role = st.selectbox("Access", store.ROLES, index=1)
                password = st.text_input("New password", type="password", max_chars=256)
                if st.form_submit_button("Add user"):
                    try:
                        store.account(name, role, password)
                        st.success("Account created.")
                    except ValueError as exc:
                        st.error(str(exc))


def lab(state, user, action, message):
    report = state.lab_report
    key = state.get("saved_key") or "example"
    if action == "labFeedback":
        index = message["index"]
        pair = next(row for row in report["rows"] if row["i"] == index)
        store.rate(user, key, index, pair["candidate"], message["choice"])
        return
    ratings = store.ratings(user, key)
    rows = report["rows"]
    report["feedback"] = {
        r["i"]: ratings[r["i"], r["candidate"]] for r in rows if (r["i"], r["candidate"]) in ratings
    }
    eligible = [r for r in rows if r["different"] is not None]
    source = report["source"]
    store.measure(
        "Disagreement",
        source,
        report["ms"],
        numerator=sum(bool(r["different"]) for r in eligible),
        denominator=len(eligible),
    )
    store.measure(
        "Fallback",
        source,
        report["ms"],
        failures=report["method"] == "Review only",
        numerator=report["method"] == "Phonetic",
        denominator=report["method"] != "No eligible pairs",
    )


def dispatch(state, handle, message):
    user = store.identify(state.get("auth_token"))
    if not user:
        raise ValueError("Sign in again.")
    message = dict(message)
    authorize(user, message)
    action = message["action"]
    start = perf_counter()
    key = state.get("saved_key")
    version = state.get("saved_version")
    if key and action in ("review", "promote", "pmsSend", "download", "saveCheckpoint"):
        if store.read_event(key)[0] != version:
            raise store.Conflict("This event changed. Reopen it from Saved events.")
    before = len(state.run.review.audit) if state.get("run") else 0
    old_log = state.get("hub_history")
    try:
        handle(message)
    finally:
        if (
            action in ("hubFetch", "hubConnect", "hubRefresh")
            and state.get("hub_history")
            and state.hub_history is not old_log
        ):
            entry = state.hub_history[0]
            store.measure(
                "Integration",
                entry["provider"],
                entry["ms"],
                entry["outcome"] == "Failed",
                entry["retries"],
            )
    ms = round(1000 * (perf_counter() - start), 2)
    if action in ("labRun", "labFeedback"):
        lab(state, user, action, message)
    elif action in ("hubRefresh", "compareRevision"):
        m = state.revision_report.metrics
        store.measure(
            "Resolution", "Revision", ms, numerator=m.resolved, denominator=m.original_discrepancies
        )
    elif action in ("apply", "hubBegin", "review", "resumeCheckpoint", "promote") and state.get(
        "run"
    ):
        run = state.run
        source = "Sandbox" if run.preset.get("sandbox") else "Files"
        measurement = None
        if action == "review":
            links = [e for e in run.review.audit[before:] if e["action"] == "Confirm link"]
            if links:
                measurement = dict(
                    category="Override",
                    source=source,
                    ms=ms,
                    numerator=sum(bool(e.get("override")) for e in links),
                    denominator=len(links),
                )
        else:
            measurement = dict(
                category="Invalid rows",
                source=source,
                ms=ms,
                numerator=sum(bool(r.errors) for r in run.rows.values()),
                denominator=len(run.rows),
            )
        try:
            checkpoint = export_checkpoint(run, state.get("cfg"))
            update = action in ("review", "promote")
            state.saved_key, state.saved_version = store.save(
                user,
                message["decision"] if action == "review" else action,
                checkpoint,
                (state.get("cfg") or {}).get("event"),
                key if update else None,
                version,
                fork=action == "promote",
                measurement=measurement,
            )
        except (ValueError, SQLAlchemyError):
            reset(state)
            raise
    elif action in ("download", "saveCheckpoint", "pmsSend", "labExport"):
        with store.database().begin() as conn:
            store.log(conn, user.name, action, key, version)
