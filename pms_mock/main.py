"""Simulated Hotel PMS — lightweight mock service using synthetic data only.

Explicitly NOT Oracle OPERA or any commercial hotel platform.
Exists to demonstrate API integration, pagination, timeouts, retries,
idempotency, duplicate prevention, partial failures, and audit tracking.
"""

from datetime import UTC, date, datetime
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

SERVICE_NAME = "Simulated Hotel PMS"


class PMSReservation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    hotel: str = "Creekside Hotel"
    guest_name: str
    shared_ref: str = ""
    arrival: str
    departure: str
    nights: int
    room_type: str
    rooms: int = 1
    status: Literal["confirmed", "pending_review"] = "confirmed"
    updated_utc: str


class PaginatedReservations(BaseModel):
    service: str = SERVICE_NAME
    simulation: bool = True
    items: list[PMSReservation]
    total: int
    page: int
    page_size: int
    has_more: bool


class CorrectionRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=512)

    reservation_id: str
    agency_id: str
    guest_name: str
    requested_arrival: str
    requested_departure: str
    requested_nights: int = Field(ge=1, le=365)
    requested_room_type: str
    reason: str = Field(min_length=1, max_length=512)
    idempotency_key: str | None = None


class CorrectionRequestOut(BaseModel):
    service: str = SERVICE_NAME
    simulation: bool = True
    request_id: str
    idempotency_key: str
    reservation_id: str
    agency_id: str
    status: Literal["pending", "applied", "rejected"]
    duplicate: bool = False
    requested_arrival: str
    requested_departure: str
    requested_nights: int
    requested_room_type: str
    reason: str
    created_utc: str


class FaultConfig(BaseModel):
    failures_remaining: int = Field(ge=0, le=20)
    message: str = "Simulated transient PMS outage (HTTP 503)."


def _seed_reservations() -> dict[str, PMSReservation]:
    now = datetime.now(UTC).isoformat()
    seed = [
        ("PMS-1001", "Sarah Khan", "00042", "2027-01-12", "2027-01-15", 3, "STD"),
        ("PMS-1002", "Sam Ali", "", "2027-01-13", "2027-01-15", 2, "STD"),
        ("PMS-1003", "A. Rehman", "00043", "2027-01-14", "2027-01-16", 2, "STE"),
        ("PMS-1004", "Mohammad Ahmad", "00041", "2027-01-12", "2027-01-15", 3, "DLX"),
        ("PMS-1005", "Yara Fadel", "00049", "2027-01-13", "2027-01-15", 2, "STD"),
        ("PMS-1006", "Laila Noor", "00047", "2027-01-12", "2027-01-14", 2, "DLX"),
    ]
    return {
        rid: PMSReservation(
            id=rid,
            hotel="Creekside Hotel",
            guest_name=name,
            shared_ref=ref,
            arrival=arr,
            departure=dep,
            nights=nights,
            room_type=room,
            rooms=1,
            updated_utc=now,
        )
        for rid, name, ref, arr, dep, nights, room in seed
    }


class _Store:
    def __init__(self):
        self.reset()

    def reset(self):
        self.reservations: dict[str, PMSReservation] = _seed_reservations()
        self.requests: dict[str, CorrectionRequestOut] = {}
        self.by_idempotency: dict[str, str] = {}
        self.failures_remaining: int = 0
        self.fault_message: str = "Simulated transient PMS outage (HTTP 503)."

    def maybe_fail(self):
        if self.failures_remaining > 0:
            self.failures_remaining -= 1
            return JSONResponse(
                {
                    "service": SERVICE_NAME,
                    "simulation": True,
                    "detail": self.fault_message,
                    "failures_remaining": self.failures_remaining,
                },
                status_code=503,
            )
        return None


def create_app() -> FastAPI:
    """Build an isolated Simulated Hotel PMS FastAPI app with its own in-memory store."""
    svc = FastAPI(
        title=SERVICE_NAME,
        version="0.4.0",
        description="Synthetic-only mock hotel reservation service for Rooming Desk integration testing.",
    )
    store = _Store()
    svc.state.store = store

    @svc.get("/health")
    def health():
        err = store.maybe_fail()
        if err:
            return JSONResponse(
                {
                    "status": "degraded",
                    "service": SERVICE_NAME,
                    "simulation": True,
                    "fault_active": True,
                    "failures_remaining": store.failures_remaining,
                },
                status_code=503,
            )
        return {
            "status": "ok",
            "service": SERVICE_NAME,
            "simulation": True,
            "fault_active": False,
            "reservations_count": len(store.reservations),
            "correction_requests_count": len(store.requests),
        }

    @svc.get("/reservations", response_model=PaginatedReservations)
    def list_reservations(
        page: int = Query(1, ge=1),
        page_size: int = Query(25, ge=1, le=100),
        hotel: str | None = Query(None),
    ):
        err = store.maybe_fail()
        if err:
            return err
        rows = sorted(store.reservations.values(), key=lambda r: r.id)
        if hotel:
            rows = [r for r in rows if r.hotel.casefold() == hotel.casefold()]
        total = len(rows)
        start = (page - 1) * page_size
        chunk = rows[start : start + page_size]
        return PaginatedReservations(
            items=chunk,
            total=total,
            page=page,
            page_size=page_size,
            has_more=(start + len(chunk)) < total,
        )

    @svc.get("/reservations/{reservation_id}", response_model=PMSReservation)
    def get_reservation(reservation_id: str):
        err = store.maybe_fail()
        if err:
            return err
        res = store.reservations.get(reservation_id)
        if not res:
            raise HTTPException(status_code=404, detail="Reservation not found.")
        return res

    @svc.post("/correction-requests", response_model=CorrectionRequestOut)
    def submit_correction(
        payload: CorrectionRequestIn,
        idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
        x_simulate_partial_fail: str | None = Header(None, alias="X-Simulate-Partial-Fail"),
    ):
        err = store.maybe_fail()
        if err:
            return err
        key = (idempotency_key or payload.idempotency_key or "").strip()
        if not key:
            raise HTTPException(
                status_code=400, detail="Supply an Idempotency-Key header to prevent duplicates."
            )
        if key in store.by_idempotency:
            existing = store.requests[store.by_idempotency[key]]
            return existing.model_copy(update={"duplicate": True})
        if x_simulate_partial_fail == "1":
            raise HTTPException(
                status_code=502, detail="Simulated partial failure for this record."
            )
        if payload.reservation_id not in store.reservations:
            raise HTTPException(status_code=404, detail="Target reservation not found in PMS.")
        try:
            arr = date.fromisoformat(payload.requested_arrival)
            dep = date.fromisoformat(payload.requested_departure)
            if dep <= arr or (dep - arr).days != payload.requested_nights:
                raise ValueError("Requested dates and nights do not agree.")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        req_id = f"CR-{uuid4().hex[:10].upper()}"
        record = CorrectionRequestOut(
            request_id=req_id,
            idempotency_key=key,
            reservation_id=payload.reservation_id,
            agency_id=payload.agency_id,
            status="pending",
            duplicate=False,
            requested_arrival=payload.requested_arrival,
            requested_departure=payload.requested_departure,
            requested_nights=payload.requested_nights,
            requested_room_type=payload.requested_room_type,
            reason=payload.reason,
            created_utc=datetime.now(UTC).isoformat(),
        )
        store.requests[req_id] = record
        store.by_idempotency[key] = req_id
        return JSONResponse(status_code=201, content=record.model_dump())

    @svc.get("/correction-requests/{request_id}", response_model=CorrectionRequestOut)
    def get_correction(request_id: str):
        err = store.maybe_fail()
        if err:
            return err
        rec = store.requests.get(request_id)
        if not rec:
            raise HTTPException(status_code=404, detail="Correction request not found.")
        return rec

    @svc.post("/admin/simulate-fault")
    def simulate_fault(cfg: FaultConfig):
        """Simulation helper: inject N transient HTTP 503 responses."""
        store.failures_remaining = cfg.failures_remaining
        store.fault_message = cfg.message
        return {
            "service": SERVICE_NAME,
            "simulation": True,
            "failures_remaining": store.failures_remaining,
        }

    @svc.post("/admin/apply-corrections")
    def apply_corrections(introduce_regression: bool = Query(False)):
        """Simulation helper: apply pending correction requests to produce V2 reservations."""
        applied = []
        now = datetime.now(UTC).isoformat()
        for req_id, req in list(store.requests.items()):
            if req.status != "pending":
                continue
            res = store.reservations.get(req.reservation_id)
            if not res:
                continue
            code_map = {"Standard": "STD", "Deluxe": "DLX", "Suite": "STE"}
            store.reservations[res.id] = res.model_copy(
                update={
                    "arrival": req.requested_arrival,
                    "departure": req.requested_departure,
                    "nights": req.requested_nights,
                    "room_type": code_map.get(req.requested_room_type, req.requested_room_type),
                    "updated_utc": now,
                }
            )
            store.requests[req_id] = req.model_copy(update={"status": "applied"})
            applied.append(req_id)
        if introduce_regression and "PMS-1004" in store.reservations:
            r = store.reservations["PMS-1004"]
            if r.room_type == "DLX":
                store.reservations["PMS-1004"] = r.model_copy(
                    update={"room_type": "STD", "updated_utc": now}
                )
        return {
            "service": SERVICE_NAME,
            "simulation": True,
            "applied_count": len(applied),
            "applied": applied,
        }

    @svc.post("/admin/reset")
    def reset_store():
        store.reset()
        return {"service": SERVICE_NAME, "simulation": True, "status": "reset"}

    return svc


app = create_app()
STORE = app.state.store
