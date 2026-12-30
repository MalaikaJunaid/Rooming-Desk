from time import perf_counter
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.concurrency import run_in_threadpool

from rooming import store
from rooming.config import LIMIT, NAME, ROOMS, VERSION, public
from rooming.export import workbook
from rooming.hospitality import compare_money
from rooming.models import Evidence, Options
from rooming.normalize import parse
from rooming.reconcile import totals
from rooming.revisions import compare_revisions
from rooming.service import Run

app = FastAPI(title=NAME, version=VERSION)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=512)


class Reservation(Strict):
    guest_name: str
    arrival: str
    departure: str | None = None
    nights: int | str | None = None
    shared_ref: str | None = None
    local_ref: str | None = None
    room_type: str | None = None
    rooms: int | str | None = None
    hotel: str | None = None
    room_number: str | None = None
    currency: str | None = None
    total: str | None = None
    extras: str | None = None


class Settings(Strict):
    shared: bool = False
    one_room: bool = False
    dates: tuple[Literal["ISO", "DMY", "MDY"], Literal["ISO", "DMY", "MDY"]] = ("ISO", "ISO")
    codes: dict[str, str] = Field(default_factory=lambda: ROOMS.copy(), max_length=50)

    @field_validator("codes")
    @classmethod
    def codes_valid(cls, v):
        if any(not s.strip() or len(s) > 64 for s in [*v, *v.values()]):
            raise ValueError("Check code lengths.")
        return v


class Batch(Strict):
    agency: list[Reservation] = Field(max_length=LIMIT)
    hotel: list[Reservation] = Field(max_length=LIMIT)
    options: Settings = Field(default_factory=Settings)


class Candidate(BaseModel):
    hotel_id: str
    evidence: Evidence


class Result(BaseModel):
    agency_id: str | None
    hotel_id: str | None
    bucket: str
    evidence: Evidence | None
    exceptions: list[str]
    candidates: list[Candidate]
    room_night_delta: int | None
    currency: str
    cost_delta_minor: int | None
    extras_delta_minor: int | None


class Report(BaseModel):
    version: str = VERSION
    run_id: str
    draft: bool
    properties: list[str]
    records: list[Result]
    counts: dict[str, int | None]


def _token(request):
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return token if scheme.lower() == "bearer" else ""


@app.middleware("http")
async def restrict(request: Request, call_next):
    path = request.url.path
    if public():
        if request.method in ("POST", "DELETE") or path == "/metrics":
            return JSONResponse({"detail": "Private service disabled."}, 403)
        return await call_next(request)
    started = perf_counter()
    status = 500
    source = (
        path
        if path
        in (
            "/health",
            "/session",
            "/reconcile",
            "/reconcile/export",
            "/reconcile/revise",
            "/metrics",
        )
        else "Other"
    )

    def error(code, detail):
        nonlocal status
        status = code
        return JSONResponse({"detail": detail}, code)

    try:
        if request.method == "POST":
            n = request.headers.get("content-length", "")
            if not n.isdecimal() or len(n) > 8 or int(n) > 4_000_000:
                return error(413, "Use a JSON request under 4 MB with a content length.")
        if (
            (request.method == "POST" and path != "/session")
            or request.method == "DELETE"
            or path.rstrip("/") == "/metrics"
        ):
            user = await run_in_threadpool(store.identify, _token(request))
            if not user:
                return error(401, "Sign in first.")
            if (
                path.rstrip("/") == "/metrics" and user.role not in ("Supervisor", "Administrator")
            ) or (path.startswith("/reconcile") and user.role == "Finance"):
                return error(403, "Permission denied.")
            request.state.user = user
        response = await call_next(request)
        status = response.status_code
        response.headers["Cache-Control"] = "no-store"
        return response
    finally:
        await run_in_threadpool(
            store.measure, "API", source, (perf_counter() - started) * 1000, status >= 400
        )


class Credentials(Strict):
    username: str = Field(max_length=40)
    password: str = Field(max_length=256)


@app.post("/session")
def create_session(credentials: Credentials):
    token = store.login(credentials.username, credentials.password)
    if not token:
        raise HTTPException(401, "Sign-in failed.")
    return {"token": token, "expires_in": 28800}


@app.delete("/session", status_code=204)
def revoke_session(request: Request):
    store.logout(_token(request))
    return Response(status_code=204)


@app.get("/metrics")
def metrics():
    return store.metrics()


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {
            "errors": [{"path": list(e["loc"][:3]), "type": e["type"]} for e in exc.errors()[:10]],
            "hint": "Check required fields, options and the 300-row cap.",
        },
        422,
    )


@app.get("/health")
def health():
    return {"status": "ok", "version": VERSION, "public_demo": public()}


def _run_from_batch(batch: Batch) -> Run:
    opts = Options(**batch.options.model_dump())

    def rows(s, seq):
        return [parse(f"{s}:JSON:{i}", x.model_dump(), opts) for i, x in enumerate(seq, 1)]

    return Run(rows("A", batch.agency), rows("H", batch.hotel), opts)


@app.post("/reconcile")
def reconcile(batch: Batch) -> Report:
    run = _run_from_batch(batch)
    results = []
    items = run.items()
    for x in items:
        aid = x.a.id if x.a else None
        cost = compare_money(x.a, x.h)
        results.append(
            Result(
                agency_id=aid,
                hotel_id=x.h.id if x.h else None,
                bucket=x.bucket,
                evidence=x.evidence,
                exceptions=x.issues,
                room_night_delta=x.delta,
                currency=cost.currency,
                cost_delta_minor=cost.delta,
                extras_delta_minor=cost.extra_delta,
                candidates=[
                    Candidate(hotel_id=h, evidence=run.scores.evidence(aid, h))
                    for h in run.review.alternatives(aid)[:3]
                ],
            )
        )
    props = sorted({(x.a or x.h).hotel for x in items if (x.a or x.h).hotel})
    draft = any(x.outstanding or x.bucket != "Confirmed" for x in items)
    return Report(
        version=VERSION,
        run_id=run.review.run_id,
        draft=draft,
        properties=props,
        records=results,
        counts=totals(items),
    )


class Confirmation(Strict):
    agency_id: str
    hotel_id: str
    reason: str = Field(min_length=1, max_length=512)


class RevisionBatch(Strict):
    confirmed: list[Confirmation] = Field(default_factory=list, max_length=LIMIT)
    stable_local_ids: bool = False
    agency: list[Reservation] = Field(max_length=LIMIT)
    hotel: list[Reservation] = Field(max_length=LIMIT)
    hotel_v2: list[Reservation] = Field(max_length=LIMIT)
    options: Settings = Field(default_factory=Settings)


@app.post("/reconcile/revise")
def reconcile_revise(batch: RevisionBatch) -> dict:
    opts = Options(**batch.options.model_dump())

    def rows(s, seq):
        return [parse(f"{s}:JSON:{i}", x.model_dump(), opts) for i, x in enumerate(seq, 1)]

    v1 = Run(rows("A", batch.agency), rows("H", batch.hotel), opts)
    try:
        for pair in batch.confirmed:
            v1.review.act("Confirm link", pair.agency_id, pair.hotel_id, pair.reason, "API")
    except ValueError as exc:
        raise HTTPException(422, "Verify confirmed pairs and property assignments.") from exc
    v2_rows = rows("H", batch.hotel_v2)
    return compare_revisions(
        v1, v2_rows, shared=opts.shared, opts=opts, local=batch.stable_local_ids
    ).to_dict()


@app.post("/reconcile/export")
def reconcile_export(batch: Batch) -> Response:
    run = _run_from_batch(batch)
    data = workbook(run)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="rooming-review.xlsx"'},
    )
