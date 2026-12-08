from fastapi import FastAPI, Depends, HTTPException, status, Header, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.gzip import GZipMiddleware
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, text
import threading
from typing import List, Optional, Any
import datetime
import os
import sys
import json
import clock
import re
import hashlib
import secrets
import time
import logging

import config

logging.basicConfig(level=getattr(logging, config.LOG_LEVEL.upper(), logging.INFO))
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("eventsphere")

import models
import schemas
import database
from database import engine, get_db, get_current_db_path
from auth import hash_password, verify_password, DEFAULT_PASSWORD

# NOTE: EventSphere must run with a single uvicorn worker (--workers 1) because
# ACTIVE_TOKENS and login rate-limit counters are stored in process memory,
# and notification reminders run on an in-process background thread.
APP_START_TIME = time.time()

models.Base.metadata.create_all(bind=engine)
with engine.begin() as _conn:
    models.ensure_attendees_fts(_conn)

app = FastAPI(title="EventSphere API", version="2.0.0")

app.add_middleware(GZipMiddleware, minimum_size=100000, compresslevel=1)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"],
    expose_headers=["X-Total-Count", "X-Process-Time-ms", "Content-Disposition"],
)

MAX_BODY_SIZE = 1024 * 1024  # 1 MB


class SecurityAndTimingMiddleware:
    """Pure ASGI middleware avoiding BaseHTTPMiddleware stream/task-group overhead."""

    def __init__(self, asgi_app):
        self.app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        content_length = None
        forwarded_proto = ""
        for k, v in scope.get("headers") or ():
            if k == b"content-length":
                content_length = v
            elif k == b"x-forwarded-proto":
                forwarded_proto = v.decode("latin-1").split(",")[0].strip().lower()

        start_time = time.perf_counter()
        method = scope.get("method", "GET")
        path = scope.get("path", "")

        if content_length is not None:
            try:
                if int(content_length) > MAX_BODY_SIZE:
                    duration_ms = (time.perf_counter() - start_time) * 1000.0
                    logger.info("%s %s %d %.2fms", method, path, status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, duration_ms)
                    resp = JSONResponse(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        content={"detail": "Request body exceeds maximum allowed size of 1 MB."},
                    )
                    await resp(scope, receive, send)
                    return
            except ValueError:
                pass

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                duration_ms = (time.perf_counter() - start_time) * 1000.0
                status_code = message.get("status", 0)
                hdrs = MutableHeaders(scope=message)
                hdrs["X-Process-Time-ms"] = f"{duration_ms:.2f}"
                hdrs["X-Content-Type-Options"] = "nosniff"
                hdrs["X-Frame-Options"] = "DENY"
                hdrs["Referrer-Policy"] = "no-referrer"
                if path.startswith("/api"):
                    hdrs["Cache-Control"] = "no-store"
                if config.is_production() and forwarded_proto == "https":
                    hdrs["Strict-Transport-Security"] = "max-age=31536000"
                logger.info("%s %s %d %.2fms", method, path, status_code, duration_ms)
            await send(message)

        await self.app(scope, receive, send_wrapper)


app.add_middleware(SecurityAndTimingMiddleware)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    error_messages = []
    for err in exc.errors():
        loc = err.get("loc", [])
        field = [str(x) for x in loc if str(x) not in ("body", "query", "path", "header")]
        field_name = " ".join(field).replace("_", " ").capitalize() if field else "Field"
        msg = err.get("msg", "Invalid value")
        if field_name and not msg.lower().startswith(field_name.lower()):
            error_messages.append(f"{field_name}: {msg}")
        else:
            error_messages.append(msg)
    detail_str = "; ".join(error_messages) if error_messages else "Validation error"
    return JSONResponse(status_code=422, content={"detail": detail_str})

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    detail = exc.detail
    if isinstance(detail, list):
        detail = "; ".join(str(d) for d in detail)
    elif not isinstance(detail, str):
        detail = str(detail)
    headers = getattr(exc, "headers", None) or {}
    return JSONResponse(status_code=exc.status_code, content={"detail": detail}, headers=headers)

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.exception("Unexpected server error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server."})

from routers import finance, sponsors, notifications, automation, analytics, reports, optimization, forecasting
from services.finance import set_event_budget
from services.money import to_paise
from services.notification_service import notify_hook
from services.cache_utils import (
    invalidate_all_read_caches,
    invalidate_attendee_write_caches,
    _TICKET_SEQ_LOCK,
    _TICKET_SEQ_BY_DB,
)

app.include_router(finance.router)
app.include_router(sponsors.router)
app.include_router(notifications.router)
app.include_router(automation.router)
app.include_router(analytics.router)
app.include_router(reports.router)
app.include_router(optimization.router)
app.include_router(forecasting.router)

@app.on_event("startup")
def start_scheduler():
    config.validate_cors_origins()
    os.makedirs(config.REPORTS_DIR, exist_ok=True)
    os.makedirs(config.OUTBOX_DIR, exist_ok=True)
    os.makedirs(config.BACKUPS_DIR, exist_ok=True)
    try:
        from database import SessionLocal
        db = SessionLocal()
        try:
            is_empty = db.query(models.Event).count() == 0
        finally:
            db.close()

        if is_empty and config.SEED_ON_EMPTY:
            import seed
            try:
                seed.seed_database()
                if config.DEMO_HISTORY_ON_EMPTY:
                    import seed_history
                    hist_db = SessionLocal()
                    try:
                        seed_history.seed_history(hist_db)
                    finally:
                        hist_db.close()
            except ValueError as seed_err:
                logger.error("Startup seeding refused: %s", seed_err)
    except Exception as e:
        logger.warning(f"Startup seed check error: {e}")

    if config.DISABLE_SCHEDULER or os.getenv("DISABLE_SCHEDULER") == "1":
        return
    import threading
    import time
    from database import SessionLocal
    from services.reminders import run_reminders
    from services.notification_service import retry_failed

    interval = config.REMINDER_INTERVAL_SECONDS

    def scheduler_loop():
        while True:
            time.sleep(interval)
            try:
                db_sess = SessionLocal()
                try:
                    run_reminders(db_sess)
                    retry_failed(db_sess)
                finally:
                    db_sess.close()
            except Exception:
                pass

    t = threading.Thread(target=scheduler_loop, daemon=True)
    t.start()


# ==========================================
# AUTH / RBAC INFRASTRUCTURE
# ==========================================

from auth_deps import (
    ACTIVE_TOKENS,
    TOKEN_EXPIRY_SECONDS,
    get_current_user,
    require_roles,
    get_current_admin_user,
    revoke_user_tokens,
)
from rate_limiter import (
    check_login_rate_limit,
    record_login_failure,
    record_login_success,
    reset_all_rate_limits,
)


def format_user_response(user: models.User, token: Optional[str] = None) -> dict:
    vendor_name = user.vendor.company_name if user.vendor else None
    return {
        "id": user.id,
        "username": user.username,
        "name": user.name,
        "role": user.role,
        "email": user.email,
        "vendor_id": user.vendor_id,
        "vendor_name": vendor_name,
        "is_active": user.is_active,
        "must_change_password": bool(user.must_change_password),
        "created_at": str(user.created_at) if user.created_at else None,
        "token": token
    }


# ==========================================
# HELPERS & VALIDATORS
# ==========================================

def has_time_overlap(start1: str, end1: str, start2: str, end2: str) -> bool:
    """Returns True if two time intervals on the same day overlap."""
    return max(start1, start2) < min(end1, end2)


def validate_times(start: str, end: str):
    if end <= start:
        raise HTTPException(status_code=400, detail="End time must be after start time.")


def require_available(venue):
    if venue.availability == "Maintenance":
        raise HTTPException(
            status_code=400,
            detail="Selected venue is under maintenance."
        )


def find_resource_conflict(db, date: str, start: str, end: str, resource_id: int, exclude_event_id=None):
    """Return an allocation of this resource that overlaps the given date/time, or None."""
    allocs = db.query(models.EventResourceAllocation).filter(
        models.EventResourceAllocation.resource_id == resource_id
    ).all()
    for a in allocs:
        other = a.event
        if not other or other.id == exclude_event_id:
            continue
        if other.date == date and has_time_overlap(start, end, other.start_time, other.end_time):
            return a
    return None


def clean_and_validate_phone(phone: str) -> str:
    if not phone:
        raise HTTPException(status_code=400, detail="Enter a valid 10-digit phone number.")
    clean = re.sub(r'[\s\-]', '', str(phone))
    if clean.startswith('+91'):
        clean = clean[3:]
    elif clean.startswith('91') and len(clean) == 12:
        clean = clean[2:]
    if not (len(clean) == 10 and clean.isdigit()):
        raise HTTPException(status_code=400, detail="Enter a valid 10-digit phone number.")
    return clean


def validate_email_format(email: str):
    if not email or not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")


_TICKET_LOCK = threading.Lock()


def generate_ticket_id(db: Session) -> str:
    db_key = get_current_db_path()
    with _TICKET_SEQ_LOCK:
        cur = _TICKET_SEQ_BY_DB.get(db_key)
        if cur is None:
            row = db.execute(
                text(
                    "SELECT MAX(CAST(SUBSTR(ticket_id, 4) AS INTEGER)) "
                    "FROM attendees "
                    "WHERE ticket_id >= 'EVT' AND ticket_id < 'EVU' "
                    "AND LENGTH(ticket_id) > 3 "
                    "AND SUBSTR(ticket_id, 4) GLOB '[0-9]*'"
                )
            ).scalar()
            cur = max(1000, int(row)) if row is not None else 1000
        nxt = cur + 1
        _TICKET_SEQ_BY_DB[db_key] = nxt
        return f"EVT{nxt}"


def format_attendee_response(att: models.Attendee) -> dict:
    ev = att.event
    rec = att.check_in
    is_checked_in = rec is not None
    checked_in_at = rec.checked_in_at if rec else None
    attendance_status = rec.status if rec else ("Cancelled" if att.status == "Cancelled" else "Absent")
    check_in_info = {
        "id": rec.id,
        "checked_in_at": rec.checked_in_at,
        "status": rec.status,
    } if rec else None
    return {
        "id": att.id,
        "full_name": att.full_name,
        "email": att.email,
        "phone": att.phone,
        "category": att.category,
        "event_id": att.event_id,
        "ticket_id": att.ticket_id,
        "status": att.status,
        "registered_at": att.registered_at,
        "cancelled_at": att.cancelled_at,
        "is_checked_in": is_checked_in,
        "checked_in_at": checked_in_at,
        "attendance_status": attendance_status,
        "check_in": check_in_info,
        "event_name": ev.name if ev else None,
        "event_date": ev.date if ev else None,
        "event_time": f"{ev.start_time} - {ev.end_time}" if ev else None,
        "event_venue": ev.venue.name if (ev and ev.venue) else "Unassigned"
    }


def compute_vendor_contract_details(vendor: models.Vendor):
    today = clock.today()
    days_left = None
    expiring_soon = False
    contract_status = vendor.contract_status or "None"

    if vendor.contract_end:
        try:
            end_date = datetime.date.fromisoformat(str(vendor.contract_end).strip()[:10])
            days_left = (end_date - today).days
            expiring_soon = (0 <= days_left <= 30)
            if days_left < 0:
                contract_status = "Expired"
        except (ValueError, TypeError):
            days_left = None
            expiring_soon = False

    return days_left, expiring_soon, contract_status


def compute_vendor_contract_status(vendor: models.Vendor) -> str:
    _, _, contract_status = compute_vendor_contract_details(vendor)
    return contract_status


def is_contract_expiring_soon(vendor: models.Vendor) -> bool:
    _, expiring_soon, _ = compute_vendor_contract_details(vendor)
    return expiring_soon


def check_and_create_contract_reminders(db: Session):
    vendors = db.query(models.Vendor).all()
    now = clock.now()
    seven_days_ago = now - datetime.timedelta(days=7)
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")

    created = False
    for v in vendors:
        days_left, expiring_soon, _ = compute_vendor_contract_details(v)
        if expiring_soon and v.contract_id and v.contract_end:
            existing_reminders = db.query(models.Notification).filter(
                models.Notification.vendor_id == v.id,
                models.Notification.type == "Contract Reminder"
            ).all()

            has_recent = False
            for r in existing_reminders:
                if r.created_at:
                    try:
                        r_date = datetime.datetime.strptime(r.created_at[:19], "%Y-%m-%d %H:%M:%S")
                        if r_date >= seven_days_ago:
                            has_recent = True
                            break
                    except (ValueError, TypeError):
                        pass

            if not has_recent:
                notif = models.Notification(
                    vendor_id=v.id,
                    event_id=None,
                    type="Contract Reminder",
                    message=f"Your contract {v.contract_id} ends on {v.contract_end} ({days_left} days left).",
                    created_at=now_str,
                    is_read=False
                )
                db.add(notif)
                created = True
    if created:
        db.commit()


@app.get("/")
def read_root(current_user: models.User = Depends(get_current_user)):
    return {"message": "Welcome to EventSphere API"}


@app.get("/api/health", tags=["System"])
def health_check():
    """
    Public minimal liveness endpoint.
    """
    uptime = round(time.time() - APP_START_TIME, 2)
    return {
        "status": "healthy",
        "version": app.version,
        "uptime_seconds": uptime,
    }


@app.get("/api/health/ready", tags=["System"])
def health_ready():
    """
    Readiness endpoint checking database connectivity. Returns 503 if unreadable.
    """
    db_path = get_current_db_path()
    try:
        if db_path != ":memory:" and not os.path.exists(db_path):
            raise FileNotFoundError("Database file missing")
        with database.engine.connect() as conn:
            conn.execute(text("SELECT 1")).fetchone()
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        logger.error("Readiness check failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_ready", "database": "unavailable"},
        )


@app.get("/api/system/backup", tags=["System"])
def system_backup(
    current_user: models.User = Depends(require_roles("Admin"))
):
    """
    Create an online SQLite backup in BACKUPS_DIR (keeping last 7). Admin only.
    Returns metadata including filename, never the raw database.
    """
    tools_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools"))
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from backup_db import create_backup
    result = create_backup(db_path=get_current_db_path(), backups_dir=config.BACKUPS_DIR, keep=7)
    return {
        "filename": result["filename"],
        "created_at": result["created_at"],
        "backups_kept": result["backups_kept"],
        "size_bytes": result["size_bytes"],
    }


@app.get("/api/system/test-results", tags=["System"])
def get_system_test_results(
    current_user: models.User = Depends(require_roles("Admin"))
):
    """
    Reads docs/test_results.json and returns its content or an empty summary if missing.
    Admin only.
    """
    results_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "docs", "test_results.json"))
    if not os.path.exists(results_path):
        results_path = os.path.abspath("docs/test_results.json")

    if os.path.exists(results_path):
        try:
            with open(results_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    return {
        "status": "No test results recorded yet",
        "total_suites": 0,
        "total_tests": 0,
        "passed": 0,
        "failed": 0,
        "results": []
    }


# ==========================================
# 1. VENUES
# ==========================================

@app.get(
    "/api/venues",
    response_model=List[schemas.VenueResponse],
    tags=["Venues"],
    summary="List venues with optional search and pagination"
)
def get_venues(
    response: Response,
    page: Optional[int] = None,
    page_size: Optional[int] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    query = db.query(models.Venue)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (models.Venue.name.ilike(term)) |
            (models.Venue.location.ilike(term))
        )
    total_count = query.count()
    response.headers["X-Total-Count"] = str(total_count)
    query = query.order_by(models.Venue.id.asc())
    if page is not None or page_size is not None:
        p = page if (page is not None and page >= 1) else 1
        ps = page_size if (page_size is not None and 1 <= page_size <= 200) else 20
        query = query.offset((p - 1) * ps).limit(ps)
    venues = query.all()
    results = []
    for v in venues:
        vr = schemas.VenueResponse.model_validate(v)
        if current_user.role in ("Vendor", "Attendee"):
            vr.cost_per_day = None
        results.append(vr)
    return results


@app.get("/api/venues/availability")
def get_venues_availability(
    date: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    venues = db.query(models.Venue).all()
    results = []
    for v in venues:
        events = db.query(models.Event).filter(
            models.Event.venue_id == v.id,
            models.Event.date == date
        ).all()
        bookings = [
            {
                "event_id": e.id,
                "event_name": e.name,
                "start_time": e.start_time,
                "end_time": e.end_time
            }
            for e in events
        ]
        if v.availability == "Maintenance":
            v_status = "Maintenance"
        elif len(bookings) > 0:
            v_status = "Booked"
        else:
            v_status = "Free"
        results.append({
            "venue_id": v.id,
            "name": v.name,
            "status": v_status,
            "bookings": bookings
        })
    return results


@app.post("/api/venues", response_model=schemas.VenueResponse, status_code=status.HTTP_201_CREATED)
def create_venue(
    venue: schemas.VenueCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    db_venue = models.Venue(**venue.model_dump())
    db.add(db_venue)
    db.commit()
    db.refresh(db_venue)
    invalidate_all_read_caches()
    return db_venue


@app.put("/api/venues/{venue_id}", response_model=schemas.VenueResponse)
def update_venue(
    venue_id: int,
    updated_data: schemas.VenueUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    venue = db.query(models.Venue).filter(models.Venue.id == venue_id).first()
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")
    for key, value in updated_data.model_dump().items():
        setattr(venue, key, value)
    db.commit()
    db.refresh(venue)
    invalidate_all_read_caches()
    return venue


@app.delete("/api/venues/{venue_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_venue(
    venue_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin"))
):
    venue = db.query(models.Venue).filter(models.Venue.id == venue_id).first()
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")
    if venue.events:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete a venue that has events scheduled. Reassign or delete those events first."
        )
    db.delete(venue)
    db.commit()
    invalidate_all_read_caches()
    return None


# ==========================================
# 2. VENUE CONFLICT CHECKER ENDPOINT
# ==========================================

@app.post("/api/check-conflict")
def check_venue_conflict(
    req: schemas.ConflictCheckRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    venue = db.query(models.Venue).filter(models.Venue.id == req.venue_id).first()
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")

    validate_times(req.start_time, req.end_time)

    query = db.query(models.Event).filter(
        models.Event.venue_id == req.venue_id,
        models.Event.date == req.date
    )
    if req.exclude_event_id:
        query = query.filter(models.Event.id != req.exclude_event_id)

    existing_events = query.all()
    for e in existing_events:
        if has_time_overlap(req.start_time, req.end_time, e.start_time, e.end_time):
            return {
                "conflict": True,
                "message": f"Venue Conflict: {venue.name} is already booked during this time. ({e.name}, {e.start_time}-{e.end_time} on {e.date})"
            }

    return {
        "conflict": False,
        "message": "Venue Available — Booking Confirmed."
    }


# ==========================================
# 3. EVENTS
# ==========================================

@app.get(
    "/api/events",
    response_model=List[schemas.EventResponse],
    tags=["Events"],
    summary="List events with optional search, filters, and pagination"
)
def get_events(
    response: Response,
    page: Optional[int] = None,
    page_size: Optional[int] = None,
    search: Optional[str] = None,
    date: Optional[str] = None,
    status: Optional[str] = None,
    venue_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    clauses = ["1=1"]
    params: dict[str, Any] = {}

    if current_user.role in ("Admin", "Organizer"):
        pass
    elif current_user.role == "Vendor":
        if not current_user.vendor_id:
            return JSONResponse(content=[], headers={"X-Total-Count": "0"})
        params["vid"] = current_user.vendor_id
        clauses.append("e.id IN (SELECT event_id FROM event_vendor_assignments WHERE vendor_id = :vid)")
    elif current_user.role == "Attendee":
        clauses.append("e.status != 'Cancelled'")
    else:
        return JSONResponse(content=[], headers={"X-Total-Count": "0"})

    if date:
        clauses.append("e.date = :date")
        params["date"] = date
    if status:
        clauses.append("e.status = :status")
        params["status"] = status
    if venue_id:
        clauses.append("e.venue_id = :venue_id")
        params["venue_id"] = venue_id
    if search:
        params["term"] = f"%{search.strip()}%"
        clauses.append("(e.name || char(31) || COALESCE(e.description, '') || char(31) || e.type) LIKE :term")

    where_sql = " AND ".join(clauses)
    is_paginated = (page is not None or page_size is not None)
    limit_sql = ""
    total_count = None
    if is_paginated:
        total_count = int(
            db.execute(text(f"SELECT COUNT(e.id) FROM events e WHERE {where_sql}"), params).scalar() or 0
        )
        p = page if (page is not None and page >= 1) else 1
        ps = page_size if (page_size is not None and 1 <= page_size <= 200) else 20
        params["lim"] = ps
        params["off"] = (p - 1) * ps
        limit_sql = " LIMIT :lim OFFSET :off"

    rows = db.execute(
        text(
            "SELECT e.id, e.name, e.type, e.date, e.start_time, e.end_time, "
            "e.expected_attendees, e.budget, e.status, e.description, e.venue_id, "
            "v.id, v.name, v.location, v.capacity, v.cost_per_day, v.availability, v.description "
            "FROM events e LEFT JOIN venues v ON e.venue_id = v.id "
            f"WHERE {where_sql} ORDER BY e.date ASC, e.start_time ASC{limit_sql}"
        ),
        params,
    ).fetchall()

    hide_financials = current_user.role in ("Vendor", "Attendee")
    results = []
    for r in rows:
        venue_dict = None
        if r[11] is not None:
            venue_dict = {
                "id": r[11],
                "name": r[12],
                "location": r[13],
                "capacity": r[14],
                "cost_per_day": None if hide_financials else r[15],
                "availability": r[16],
                "description": r[17],
            }
        results.append({
            "id": r[0],
            "name": r[1],
            "type": r[2],
            "date": r[3],
            "start_time": r[4],
            "end_time": r[5],
            "expected_attendees": r[6],
            "budget": None if hide_financials else r[7],
            "status": r[8],
            "description": r[9],
            "venue_id": r[10],
            "venue": venue_dict,
        })
    if total_count is None:
        total_count = len(results)
    return JSONResponse(content=results, headers={"X-Total-Count": str(total_count)})


@app.get(
    "/api/events/{event_id}",
    response_model=schemas.EventResponse,
    tags=["Events"],
    summary="Get event details by ID"
)
def get_event_by_id(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    event = db.query(models.Event).options(joinedload(models.Event.venue)).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    if current_user.role in ("Admin", "Organizer"):
        return event

    if current_user.role == "Vendor":
        if not current_user.vendor_id:
            raise HTTPException(status_code=403, detail="You do not have permission to do this.")
        is_assigned = db.query(models.EventVendorAssignment).filter(
            models.EventVendorAssignment.event_id == event_id,
            models.EventVendorAssignment.vendor_id == current_user.vendor_id
        ).first() is not None
        if not is_assigned:
            raise HTTPException(status_code=403, detail="You do not have permission to do this.")

        er = schemas.EventResponse.model_validate(event)
        er.budget = None
        if er.venue:
            er.venue.cost_per_day = None
        return er

    if current_user.role == "Attendee":
        if event.status == "Cancelled":
            raise HTTPException(status_code=404, detail="Event not found")
        er = schemas.EventResponse.model_validate(event)
        er.budget = None
        if er.venue:
            er.venue.cost_per_day = None
        return er

    raise HTTPException(status_code=403, detail="You do not have permission to do this.")


@app.post("/api/events", response_model=schemas.EventResponse, status_code=status.HTTP_201_CREATED)
def create_event(
    event: schemas.EventCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    validate_times(event.start_time, event.end_time)

    today_str = clock.today().isoformat()
    if event.date < today_str:
        raise HTTPException(status_code=400, detail="Event date cannot be in the past.")

    if event.venue_id:
        venue = db.query(models.Venue).filter(models.Venue.id == event.venue_id).first()
        if not venue:
            raise HTTPException(status_code=404, detail="Venue not found")

        require_available(venue)

        if event.expected_attendees > venue.capacity:
            raise HTTPException(
                status_code=400,
                detail="Selected venue does not have sufficient capacity."
            )

        existing = db.query(models.Event).filter(
            models.Event.venue_id == venue.id,
            models.Event.date == event.date
        ).all()
        for e in existing:
            if has_time_overlap(event.start_time, event.end_time, e.start_time, e.end_time):
                raise HTTPException(
                    status_code=400,
                    detail=f"Venue Conflict: {venue.name} is already booked during this time. ({e.name}, {e.start_time}-{e.end_time})"
                )

    db_event = models.Event(**event.model_dump())
    db.add(db_event)
    db.commit()
    db.refresh(db_event)

    paise = to_paise(event.budget) if (event.budget is not None and event.budget > 0) else 0
    set_event_budget(db, db_event.id, paise, current_user)
    db.refresh(db_event)
    invalidate_all_read_caches()
    return db_event


@app.put("/api/events/{event_id}", response_model=schemas.EventResponse)
def update_event(
    event_id: int,
    updated_data: schemas.EventUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    validate_times(updated_data.start_time, updated_data.end_time)

    if updated_data.venue_id:
        venue = db.query(models.Venue).filter(models.Venue.id == updated_data.venue_id).first()
        if not venue:
            raise HTTPException(status_code=404, detail="Venue not found")

        require_available(venue)

        if updated_data.expected_attendees > venue.capacity:
            raise HTTPException(
                status_code=400,
                detail="Selected venue does not have sufficient capacity."
            )

        existing = db.query(models.Event).filter(
            models.Event.venue_id == venue.id,
            models.Event.date == updated_data.date,
            models.Event.id != event.id
        ).all()
        for e in existing:
            if has_time_overlap(updated_data.start_time, updated_data.end_time, e.start_time, e.end_time):
                raise HTTPException(
                    status_code=400,
                    detail=f"Venue Conflict: {venue.name} is already booked during this time. ({e.name}, {e.start_time}-{e.end_time})"
                )

    # Vendor scheduling clash & notification check
    new_date = updated_data.date
    new_start = updated_data.start_time
    new_end = updated_data.end_time
    time_changed = (new_date != event.date or new_start != event.start_time or new_end != event.end_time)

    if time_changed:
        for va in event.vendor_assignments:
            v = va.vendor
            other_assignments = db.query(models.EventVendorAssignment).filter(
                models.EventVendorAssignment.vendor_id == v.id,
                models.EventVendorAssignment.event_id != event.id
            ).all()
            for oa in other_assignments:
                oe = oa.event
                if oe and oe.date == new_date and has_time_overlap(new_start, new_end, oe.start_time, oe.end_time):
                    raise HTTPException(
                        status_code=400,
                        detail=f"{v.company_name} is already assigned to another event during this time."
                    )

        for va in event.vendor_assignments:
            notif = models.Notification(
                vendor_id=va.vendor_id,
                event_id=event.id,
                type="Schedule Change",
                message=f"Schedule changed for {event.name}: new time is {new_date} {new_start}-{new_end}.",
                created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S"),
                is_read=False
            )
            db.add(notif)

    update_dict = updated_data.model_dump()
    new_budget = update_dict.pop("budget", None)

    for key, value in update_dict.items():
        setattr(event, key, value)

    if new_budget is not None:
        paise = to_paise(new_budget) if new_budget > 0 else 0
        set_event_budget(db, event.id, paise, current_user)

    db.commit()
    db.refresh(event)
    invalidate_all_read_caches()

    if time_changed:
        notify_hook("event_schedule_changed", event=event, db=db)

    return event


@app.delete("/api/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    # Restore resource stock before deleting event
    for alloc in event.allocations:
        res = alloc.resource
        if res:
            res.available_quantity += alloc.quantity_allocated
            res.status = "Available"

    db.delete(event)
    db.commit()
    invalidate_all_read_caches()
    return None


@app.get("/api/events/{id}/summary")
def get_event_summary(
    id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    event = db.query(models.Event).filter(models.Event.id == id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    confirmed_count = sum(1 for a in event.attendees if a.status == "Confirmed")
    cancelled_count = sum(1 for a in event.attendees if a.status == "Cancelled")
    active_regs = confirmed_count
    checked_in = sum(1 for a in event.attendees if a.status == "Confirmed" and a.check_in is not None)
    absent_count = max(0, active_regs - checked_in)
    att_rate = round((checked_in / active_regs * 100), 1) if active_regs > 0 else 0.0
    cap = event.venue.capacity if (event.venue and event.venue.capacity) else (event.expected_attendees or 0)
    seats_left = max(0, cap - confirmed_count)

    vendors = [
        {
            "name": va.vendor.company_name,
            "company_name": va.vendor.company_name,
            "service": va.vendor.service_category,
            "service_status": va.service_status,
            "contract_status": compute_vendor_contract_status(va.vendor)
        }
        for va in event.vendor_assignments
    ]

    allocations = [
        {
            "resource_name": a.resource.name if a.resource else "Unknown",
            "quantity": a.quantity_allocated
        }
        for a in event.allocations
    ]

    return {
        "id": event.id,
        "name": event.name,
        "registrations": confirmed_count,
        "registrations_count": confirmed_count,
        "seats_left": seats_left,
        "active_registrations": active_regs,
        "cancelled_count": cancelled_count,
        "checked_in": checked_in,
        "absent": absent_count,
        "attendance_rate": att_rate,
        "capacity": cap,
        "vendors_assigned": vendors,
        "allocations": allocations
    }


# ==========================================
# 4. RESOURCES & ALLOCATIONS
# ==========================================

@app.get(
    "/api/resources",
    response_model=List[schemas.ResourceResponse],
    tags=["Resources"],
    summary="List resources with optional search and pagination"
)
def get_resources(
    response: Response,
    page: Optional[int] = None,
    page_size: Optional[int] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    query = db.query(models.Resource)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (models.Resource.name.ilike(term)) |
            (models.Resource.category.ilike(term))
        )
    total_count = query.count()
    response.headers["X-Total-Count"] = str(total_count)
    query = query.order_by(models.Resource.id.asc())
    if page is not None or page_size is not None:
        p = page if (page is not None and page >= 1) else 1
        ps = page_size if (page_size is not None and 1 <= page_size <= 200) else 20
        query = query.offset((p - 1) * ps).limit(ps)
    return query.all()


@app.post("/api/resources", response_model=schemas.ResourceResponse, status_code=status.HTTP_201_CREATED)
def create_resource(
    resource: schemas.ResourceCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    db_resource = models.Resource(
        name=resource.name,
        type=resource.type,
        total_quantity=resource.total_quantity,
        available_quantity=resource.total_quantity,
        status="Available",
        description=resource.description
    )
    db.add(db_resource)
    db.commit()
    db.refresh(db_resource)
    invalidate_all_read_caches()
    return db_resource


@app.put("/api/resources/{resource_id}", response_model=schemas.ResourceResponse)
def update_resource(
    resource_id: int,
    updated_data: schemas.ResourceUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    resource = db.query(models.Resource).filter(models.Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    if updated_data.total_quantity < 0 or not (0 <= updated_data.available_quantity <= updated_data.total_quantity):
        raise HTTPException(
            status_code=400,
            detail="Available quantity must be between 0 and the total quantity."
        )
    for key, value in updated_data.model_dump().items():
        setattr(resource, key, value)
    db.commit()
    db.refresh(resource)
    invalidate_all_read_caches()
    return resource


@app.delete("/api/resources/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin"))
):
    resource = db.query(models.Resource).filter(models.Resource.id == resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    db.delete(resource)
    db.commit()
    invalidate_all_read_caches()
    return None


@app.post("/api/check-resource")
def check_resource(
    payload: schemas.ResourceCheckRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    event = db.query(models.Event).options(joinedload(models.Event.venue)).filter(models.Event.id == payload.event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    resource = db.query(models.Resource).filter(models.Resource.id == payload.resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")

    if payload.quantity < 1:
        raise HTTPException(status_code=400, detail="Enter a quantity of 1 or more.")

    # Time-based conflict check
    if find_resource_conflict(db, event.date, event.start_time, event.end_time, resource.id, exclude_event_id=event.id):
        return {
            "conflict": True,
            "message": f"{resource.name} already allocated during this period."
        }

    # Available quantity check
    if payload.quantity > resource.available_quantity:
        return {
            "conflict": True,
            "message": f"Cannot allocate {payload.quantity} units. Only {resource.available_quantity} available."
        }

    return {
        "conflict": False,
        "message": f"{resource.name} available: {resource.available_quantity} units free."
    }


@app.post("/api/allocations", status_code=status.HTTP_201_CREATED)
def allocate_resource(
    payload: schemas.AllocationCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    event = db.query(models.Event).options(joinedload(models.Event.venue)).filter(models.Event.id == payload.event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    resource = db.query(models.Resource).filter(models.Resource.id == payload.resource_id).first()
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")

    if find_resource_conflict(db, event.date, event.start_time, event.end_time, resource.id, exclude_event_id=event.id):
        raise HTTPException(
            status_code=400,
            detail=f"{resource.name} already allocated during this period."
        )

    if payload.quantity <= 0:
        raise HTTPException(status_code=400, detail="Allocation quantity must be greater than zero.")

    if payload.quantity > resource.available_quantity:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot allocate {payload.quantity} units. Only {resource.available_quantity} available."
        )

    resource.available_quantity -= payload.quantity
    resource.status = "In Use" if resource.available_quantity == 0 else "Available"

    allocation = models.EventResourceAllocation(
        event_id=event.id,
        resource_id=resource.id,
        quantity_allocated=payload.quantity
    )
    db.add(allocation)
    db.commit()
    db.refresh(allocation)
    invalidate_all_read_caches()

    return {
        "id": allocation.id,
        "event_name": event.name,
        "resource_name": resource.name,
        "quantity_allocated": allocation.quantity_allocated,
        "remaining_available": resource.available_quantity
    }


@app.get("/api/allocations")
def get_allocations(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    allocations = db.query(models.EventResourceAllocation).all()
    results = []
    for a in allocations:
        results.append({
            "id": a.id,
            "event_id": a.event_id,
            "resource_id": a.resource_id,
            "quantity_allocated": a.quantity_allocated,
            "event_name": a.event.name if a.event else None,
            "resource_name": a.resource.name if a.resource else None
        })
    return results


@app.delete("/api/allocations/{allocation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_allocation(
    allocation_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    allocation = db.query(models.EventResourceAllocation).filter(
        models.EventResourceAllocation.id == allocation_id
    ).first()
    if not allocation:
        raise HTTPException(status_code=404, detail="Allocation not found")

    resource = allocation.resource
    if resource:
        resource.available_quantity += allocation.quantity_allocated
        resource.status = "Available"

    db.delete(allocation)
    db.commit()
    invalidate_all_read_caches()
    return None


# ==========================================
# 5. AUTH / LOGIN & USER MANAGEMENT
# ==========================================

def get_client_ip(request: Request) -> str:
    if config.TRUST_PROXY:
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            first_ip = xff.split(",")[0].strip()
            if first_ip:
                return first_ip
    return request.client.host if request.client else "127.0.0.1"


@app.post("/api/login", response_model=schemas.UserResponse)
def login(request: Request, payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    clean_username = payload.username.strip().lower() if payload.username else ""
    check_login_rate_limit(clean_username, client_ip)

    if not clean_username:
        record_login_failure(clean_username, client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password."
        )
    user = db.query(models.User).filter(
        func.lower(models.User.username) == clean_username
    ).first()
    if not user:
        user = db.query(models.User).filter(
            func.lower(models.User.email) == clean_username
        ).first()
    if not user or not verify_password(payload.password, user.password):
        record_login_failure(clean_username, client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password."
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is disabled."
        )
    record_login_success(clean_username, client_ip)
    token = secrets.token_hex(32)
    ACTIVE_TOKENS[token] = {"user_id": user.id, "created_at": time.time()}
    return format_user_response(user, token=token)


@app.post("/api/logout")
def logout(
    authorization: Optional[str] = Header(None),
    current_user: models.User = Depends(get_current_user)
):
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split("Bearer ", 1)[1].strip()
        ACTIVE_TOKENS.pop(token, None)
    return {"message": "Logged out successfully."}


@app.post("/api/change-password")
def change_password(
    request: Request,
    payload: schemas.ChangePasswordRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not verify_password(payload.current_password, current_user.password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    
    if not payload.new_password or len(payload.new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    
    if verify_password(payload.new_password, current_user.password):
        raise HTTPException(status_code=400, detail="New password must be different from the old one.")
    
    if payload.new_password == DEFAULT_PASSWORD:
        raise HTTPException(status_code=400, detail="Choose a password other than the default one.")
    
    current_user.password = hash_password(payload.new_password)
    current_user.must_change_password = False
    db.commit()
    db.refresh(current_user)
    
    auth_header = request.headers.get("Authorization")
    token = auth_header.split("Bearer ", 1)[1].strip() if (auth_header and auth_header.startswith("Bearer ")) else None
    # Keep current token valid, revoke all other tokens for current_user
    revoke_user_tokens(current_user.id, keep_token=token)

    resp = format_user_response(current_user, token=token)
    resp["message"] = "Password changed successfully."
    return resp


@app.post("/api/test/reset-rate-limit", tags=["Testing"])
def reset_rate_limit_endpoint():
    """Reset all login rate limit counters (for testing and dev)."""
    reset_all_rate_limits()
    return {"status": "ok"}


@app.post("/api/register", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: schemas.UserRegister, db: Session = Depends(get_db)):
    if not payload.name or len(payload.name.strip()) < 1:
        raise HTTPException(status_code=400, detail="Name is required.")
    validate_email_format(payload.email)
    if not payload.password or len(payload.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    
    clean_username = payload.username.strip().lower()
    if not clean_username:
        raise HTTPException(status_code=400, detail="Username is required.")
    
    existing = db.query(models.User).filter(func.lower(models.User.username) == clean_username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already taken.")
    
    new_user = models.User(
        name=payload.name.strip(),
        username=clean_username,
        email=payload.email.strip(),
        role="Attendee",  # ALWAYS Attendee, ignores any role sent
        vendor_id=None,
        password=hash_password(payload.password),
        is_active=True,
        must_change_password=False,
        created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return format_user_response(new_user)


@app.get("/api/users", response_model=List[schemas.UserResponse])
def get_users(
    current_admin: models.User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    users = db.query(models.User).order_by(models.User.id.asc()).all()
    return [format_user_response(u) for u in users]


@app.post("/api/users", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: schemas.UserCreate,
    current_admin: models.User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    if not payload.name or len(payload.name.strip()) < 1:
        raise HTTPException(status_code=400, detail="Name is required.")
    
    clean_username = payload.username.strip().lower()
    if not clean_username:
        raise HTTPException(status_code=400, detail="Username is required.")
    
    existing = db.query(models.User).filter(func.lower(models.User.username) == clean_username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already taken.")
    
    clean_email = payload.email.strip() if payload.email and payload.email.strip() else None
    
    allowed_roles = {"Admin", "Organizer", "Vendor", "Attendee"}
    if payload.role not in allowed_roles:
        raise HTTPException(status_code=400, detail="Role must be Admin, Organizer, Vendor, or Attendee.")
    
    if payload.role == "Attendee":
        if not clean_email:
            raise HTTPException(status_code=400, detail="Email is required for Attendee role.")
        validate_email_format(clean_email)
        existing_email = db.query(models.User).filter(
            func.lower(models.User.email) == clean_email.lower()
        ).first()
        if existing_email:
            raise HTTPException(status_code=400, detail="A user with this email already exists.")
    elif clean_email:
        validate_email_format(clean_email)
    
    password_to_set = DEFAULT_PASSWORD
    if payload.password and payload.password.strip():
        if len(payload.password) < 6:
            raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
        password_to_set = payload.password
    
    assigned_vendor_id = None
    if payload.role == "Vendor":
        if not payload.vendor_id:
            raise HTTPException(status_code=400, detail="Vendor ID is required for Vendor role.")
        vendor = db.query(models.Vendor).filter(models.Vendor.id == payload.vendor_id).first()
        if not vendor:
            raise HTTPException(status_code=400, detail="Selected vendor does not exist.")
        assigned_vendor_id = payload.vendor_id
        
    new_user = models.User(
        name=payload.name.strip(),
        username=clean_username,
        email=clean_email,
        role=payload.role,
        vendor_id=assigned_vendor_id,
        password=hash_password(password_to_set),
        is_active=True,
        must_change_password=True,
        created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return format_user_response(new_user)


@app.put("/api/users/{id}", response_model=schemas.UserResponse)
def update_user(
    id: int,
    payload: schemas.UserUpdate,
    current_admin: models.User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    
    if payload.email is not None:
        if payload.email.strip():
            validate_email_format(payload.email)
            target_role = payload.role if payload.role is not None else user.role
            if target_role == "Attendee":
                existing_email = db.query(models.User).filter(
                    func.lower(models.User.email) == payload.email.strip().lower(),
                    models.User.id != user.id
                ).first()
                if existing_email:
                    raise HTTPException(status_code=400, detail="A user with this email already exists.")
        else:
            target_role = payload.role if payload.role is not None else user.role
            if target_role == "Attendee":
                raise HTTPException(status_code=400, detail="Email is required for Attendee role.")
    
    if payload.password is not None:
        if payload.password == "" or payload.password == DEFAULT_PASSWORD:
            user.password = hash_password(DEFAULT_PASSWORD)
            user.must_change_password = True
        else:
            if len(payload.password) < 6:
                raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
            user.password = hash_password(payload.password)
            user.must_change_password = True

    # An Admin cannot disable or demote themselves
    if user.id == current_admin.id:
        if payload.is_active is False:
            raise HTTPException(status_code=400, detail="You cannot disable your own account.")
        if payload.role is not None and payload.role != "Admin":
            raise HTTPException(status_code=400, detail="You cannot change your own admin role.")

    # At least one active Admin is required
    will_be_inactive = (payload.is_active is False)
    will_demote_admin = (payload.role is not None and payload.role != "Admin")
    if (user.role == "Admin" and user.is_active) and (will_be_inactive or will_demote_admin):
        other_active_admins = db.query(models.User).filter(
            models.User.role == "Admin",
            models.User.is_active == True,
            models.User.id != user.id
        ).count()
        if other_active_admins == 0:
            raise HTTPException(status_code=400, detail="At least one active Admin is required.")

    if payload.role is not None:
        allowed_roles = {"Admin", "Organizer", "Vendor", "Attendee"}
        if payload.role not in allowed_roles:
            raise HTTPException(status_code=400, detail="Role must be Admin, Organizer, Vendor, or Attendee.")
        user.role = payload.role
        if payload.role == "Vendor":
            target_vendor_id = payload.vendor_id if payload.vendor_id is not None else user.vendor_id
            if not target_vendor_id:
                raise HTTPException(status_code=400, detail="Vendor ID is required for Vendor role.")
            vendor = db.query(models.Vendor).filter(models.Vendor.id == target_vendor_id).first()
            if not vendor:
                raise HTTPException(status_code=400, detail="Selected vendor does not exist.")
            user.vendor_id = target_vendor_id
        else:
            user.vendor_id = None
    elif payload.vendor_id is not None:
        if user.role == "Vendor":
            vendor = db.query(models.Vendor).filter(models.Vendor.id == payload.vendor_id).first()
            if not vendor:
                raise HTTPException(status_code=400, detail="Selected vendor does not exist.")
            user.vendor_id = payload.vendor_id

    if payload.name is not None and payload.name.strip():
        user.name = payload.name.strip()
    if payload.email is not None:
        user.email = payload.email.strip()
    if payload.is_active is not None:
        user.is_active = payload.is_active
        if payload.is_active is False:
            revoke_user_tokens(user.id)

    if payload.password is not None:
        revoke_user_tokens(user.id)

    db.commit()
    db.refresh(user)
    return format_user_response(user)


@app.delete("/api/users/{id}")
def delete_user(
    id: int,
    current_admin: models.User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if user.id == current_admin.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account.")

    if user.role == "Admin" and user.is_active:
        other_active_admins = db.query(models.User).filter(
            models.User.role == "Admin",
            models.User.is_active == True,
            models.User.id != user.id
        ).count()
        if other_active_admins == 0:
            raise HTTPException(status_code=400, detail="At least one active Admin is required.")

    # Invalidate active tokens for deleted user
    for tok, data in list(ACTIVE_TOKENS.items()):
        uid = data.get("user_id") if isinstance(data, dict) else data
        if uid == user.id:
            del ACTIVE_TOKENS[tok]

    db.delete(user)
    db.commit()
    return {"message": "User deleted successfully."}


# ==========================================
# 6. REGISTRATION & ATTENDEES
# ==========================================

@app.post(
    "/api/attendees",
    response_model=schemas.AttendeeResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Attendees"],
    summary="Register an attendee for an event"
)
def register_attendee(
    payload: schemas.AttendeeRegister,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Attendee"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    if current_user.role == "Attendee":
        if payload.email.strip().lower() != current_user.email.strip().lower():
            raise HTTPException(status_code=403, detail="You can only register yourself.")

    if not payload.full_name or len(payload.full_name.strip()) < 2:
        raise HTTPException(status_code=400, detail="Full name is required.")

    validate_email_format(payload.email)
    clean_phone = clean_and_validate_phone(payload.phone)

    allowed_categories = {"General", "VIP", "Speaker", "Sponsor", "Volunteer", "Guest"}
    if payload.category not in allowed_categories:
        raise HTTPException(status_code=400, detail="Select a valid attendee category.")

    event = db.query(models.Event).options(joinedload(models.Event.venue)).filter(models.Event.id == payload.event_id).first()
    if not event:
        raise HTTPException(status_code=400, detail="Selected event does not exist.")

    today_str = clock.today().isoformat()
    if event.date < today_str:
        raise HTTPException(status_code=400, detail="Registration closed: this event has already taken place.")

    # Check duplicate Confirmed registration and capacity in one indexed scan
    email_lower = payload.email.strip().lower()
    capacity_limit = event.venue.capacity if (event.venue and event.venue.capacity) else (event.expected_attendees or 0)
    reg_row = db.execute(
        text(
            "SELECT COUNT(*) AS confirmed_cnt, "
            "COALESCE(MAX(CASE WHEN LOWER(email) = :em THEN 1 ELSE 0 END), 0) AS is_dup "
            "FROM attendees WHERE event_id = :eid AND status = 'Confirmed'"
        ),
        {"eid": event.id, "em": email_lower},
    ).first()
    confirmed_count = int(reg_row[0] or 0) if reg_row else 0
    is_dup = bool(reg_row[1]) if reg_row else False
    if is_dup:
        raise HTTPException(status_code=400, detail="This email is already registered for this event.")

    seats_left = max(0, capacity_limit - confirmed_count) if capacity_limit else 0
    if capacity_limit and (confirmed_count >= capacity_limit or seats_left <= 0):
        raise HTTPException(status_code=400, detail="Event is full. No more attendees can register.")

    attendee = None
    with _TICKET_LOCK:
        for attempt in range(5):
            ticket_id = generate_ticket_id(db)
            if attempt > 0:
                num = int(ticket_id[3:]) + attempt
                ticket_id = f"EVT{num}"
            attendee = models.Attendee(
                full_name=payload.full_name.strip(),
                email=payload.email.strip().lower(),
                phone=clean_phone,
                category=payload.category,
                event_id=event.id,
                ticket_id=ticket_id,
                status="Confirmed",
                registered_at=clock.now().strftime("%Y-%m-%d %H:%M:%S")
            )
            db.add(attendee)
            try:
                db.commit()
                break
            except Exception:
                db.rollback()
                with _TICKET_SEQ_LOCK:
                    _TICKET_SEQ_BY_DB.pop(get_current_db_path(), None)
                if attempt == 4:
                    raise
    invalidate_attendee_write_caches(include_check_in=False)

    notify_hook("registration_confirmed", attendee=attendee, event=event, db=db)

    return JSONResponse(
        status_code=201,
        content={
            "id": attendee.id,
            "full_name": attendee.full_name,
            "email": attendee.email,
            "phone": attendee.phone,
            "category": attendee.category,
            "event_id": attendee.event_id,
            "ticket_id": attendee.ticket_id,
            "status": attendee.status,
            "registered_at": attendee.registered_at,
            "cancelled_at": attendee.cancelled_at,
            "is_checked_in": False,
            "checked_in_at": None,
            "attendance_status": "Absent",
            "check_in": None,
            "event_name": event.name,
            "event_date": event.date,
            "event_time": f"{event.start_time} - {event.end_time}",
            "event_venue": event.venue.name if event.venue else "Unassigned",
        },
    )


@app.get(
    "/api/attendees",
    response_model=List[schemas.AttendeeResponse],
    tags=["Attendees"],
    summary="List attendees with optional filters, search, and pagination"
)
def get_attendees(
    response: Response,
    event_id: Optional[int] = None,
    email: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    page: Optional[int] = None,
    page_size: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Attendee"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    clauses = ["1=1"]
    params: dict[str, Any] = {}
    if current_user.role == "Attendee":
        clauses.append("LOWER(a.email) = :curr_em")
        params["curr_em"] = current_user.email.strip().lower()
    else:
        if event_id:
            clauses.append("a.event_id = :event_id")
            params["event_id"] = event_id
        if email:
            clauses.append("LOWER(a.email) = :em")
            params["em"] = email.strip().lower()
        if category:
            clauses.append("a.category = :category")
            params["category"] = category
        if status:
            clauses.append("a.status = :status")
            params["status"] = status

    use_direct_fts = False
    if search:
        term_raw = search.strip()
        if len(term_raw) >= 3 and "%" not in term_raw and "\x00" not in term_raw:
            params["fts_q"] = '"' + term_raw.replace('"', '""') + '"'
            if len(clauses) == 1:
                use_direct_fts = True
            else:
                clauses.append("a.id IN (SELECT rowid FROM attendees_fts WHERE attendees_fts MATCH :fts_q)")
        else:
            params["term"] = f"%{term_raw}%"
            clauses.append("(a.full_name LIKE :term OR a.email LIKE :term OR a.ticket_id LIKE :term OR a.phone LIKE :term)")

    where_sql = " AND ".join(clauses)
    is_paginated = (page is not None or page_size is not None)
    p = page if (page is not None and page >= 1) else 1
    ps = page_size if (page_size is not None and 1 <= page_size <= 200) else 50
    off = (p - 1) * ps

    select_cols = (
        "SELECT a.id, a.full_name, a.email, a.phone, a.category, a.event_id, a.ticket_id, a.status, "
        "a.registered_at, a.cancelled_at, e.name, e.date, e.start_time, e.end_time, v.name, "
        "ar.id, ar.checked_in_at, ar.status "
        "FROM attendees a "
        "LEFT JOIN events e ON a.event_id = e.id "
        "LEFT JOIN venues v ON e.venue_id = v.id "
        "LEFT JOIN attendance_records ar ON ar.attendee_id = a.id "
    )

    if use_direct_fts:
        total_count = int(
            db.execute(
                text("SELECT COUNT(*) FROM attendees_fts WHERE attendees_fts MATCH :fts_q"),
                params,
            ).scalar() or 0
        )
        params["lim"] = ps if is_paginated else 50
        params["off"] = off if is_paginated else 0
        rows = db.execute(
            text(
                "SELECT a.id, a.full_name, a.email, a.phone, a.category, a.event_id, a.ticket_id, a.status, "
                "a.registered_at, a.cancelled_at, e.name, e.date, e.start_time, e.end_time, v.name, "
                "ar.id, ar.checked_in_at, ar.status "
                "FROM (SELECT rowid AS rid FROM attendees_fts WHERE attendees_fts MATCH :fts_q ORDER BY rowid ASC LIMIT :lim OFFSET :off) f "
                "JOIN attendees a ON a.id = f.rid "
                "LEFT JOIN events e ON a.event_id = e.id "
                "LEFT JOIN venues v ON e.venue_id = v.id "
                "LEFT JOIN attendance_records ar ON ar.attendee_id = a.id "
                "ORDER BY a.id ASC"
            ),
            params,
        ).fetchall()
    else:
        limit_sql = ""
        total_count = None
        if is_paginated or search:
            total_count = int(
                db.execute(text(f"SELECT COUNT(a.id) FROM attendees a WHERE {where_sql}"), params).scalar() or 0
            )
            if is_paginated:
                params["lim"] = ps
                params["off"] = off
                limit_sql = " LIMIT :lim OFFSET :off"
            else:
                limit_sql = " LIMIT 50"

        rows = db.execute(
            text(f"{select_cols} WHERE {where_sql} ORDER BY a.id ASC{limit_sql}"),
            params,
        ).fetchall()
        if total_count is None:
            total_count = len(rows)

    results = []
    for r in rows:
        is_checked_in = r[15] is not None
        attendance_status = r[17] if is_checked_in else ("Cancelled" if r[7] == "Cancelled" else "Absent")
        results.append({
            "id": r[0],
            "full_name": r[1],
            "email": r[2],
            "phone": r[3],
            "category": r[4],
            "event_id": r[5],
            "ticket_id": r[6],
            "status": r[7],
            "registered_at": r[8],
            "cancelled_at": r[9],
            "is_checked_in": is_checked_in,
            "checked_in_at": r[16] if is_checked_in else None,
            "attendance_status": attendance_status,
            "check_in": {
                "id": r[15],
                "checked_in_at": r[16],
                "status": r[17],
            } if is_checked_in else None,
            "event_name": r[10],
            "event_date": r[11],
            "event_time": f"{r[12]} - {r[13]}" if r[10] else None,
            "event_venue": r[14] if r[14] else "Unassigned",
        })
    return JSONResponse(content=results, headers={"X-Total-Count": str(total_count)})


@app.get(
    "/api/attendees/{attendee_id}",
    response_model=schemas.AttendeeResponse,
    tags=["Attendees"],
    summary="Get attendee details by ID"
)
def get_attendee_by_id(
    attendee_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Attendee"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    attendee = (
        db.query(models.Attendee)
        .options(
            joinedload(models.Attendee.event).joinedload(models.Event.venue),
            joinedload(models.Attendee.check_in)
        )
        .filter(models.Attendee.id == attendee_id)
        .first()
    )
    if not attendee:
        raise HTTPException(status_code=404, detail="Attendee not found")

    if current_user.role == "Attendee":
        if attendee.email.strip().lower() != current_user.email.strip().lower():
            raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    return format_attendee_response(attendee)


@app.put(
    "/api/attendees/{attendee_id}",
    response_model=schemas.AttendeeResponse,
    tags=["Attendees"],
    summary="Update attendee details"
)
def update_attendee(
    attendee_id: int,
    payload: schemas.AttendeeUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Attendee"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    attendee = db.query(models.Attendee).filter(models.Attendee.id == attendee_id).first()
    if not attendee:
        raise HTTPException(status_code=404, detail="Attendee not found")

    if current_user.role == "Attendee":
        if attendee.email.strip().lower() != current_user.email.strip().lower():
            raise HTTPException(status_code=403, detail="You do not have permission to do this.")
        if payload.email and payload.email.strip().lower() != current_user.email.strip().lower():
            raise HTTPException(status_code=403, detail="You can only register yourself.")

    update_dict = payload.model_dump(exclude_unset=True)
    if "full_name" in update_dict and update_dict["full_name"]:
        if len(update_dict["full_name"].strip()) < 2:
            raise HTTPException(status_code=400, detail="Full name is required.")
        attendee.full_name = update_dict["full_name"].strip()

    if "email" in update_dict and update_dict["email"]:
        validate_email_format(update_dict["email"])
        attendee.email = update_dict["email"].strip().lower()

    if "phone" in update_dict and update_dict["phone"]:
        attendee.phone = clean_and_validate_phone(update_dict["phone"])

    if "category" in update_dict and update_dict["category"]:
        allowed_categories = {"General", "VIP", "Speaker", "Sponsor", "Volunteer", "Guest"}
        if update_dict["category"] not in allowed_categories:
            raise HTTPException(status_code=400, detail="Select a valid attendee category.")
        attendee.category = update_dict["category"]

    if "event_id" in update_dict and update_dict["event_id"]:
        event = db.query(models.Event).filter(models.Event.id == update_dict["event_id"]).first()
        if not event:
            raise HTTPException(status_code=400, detail="Selected event does not exist.")
        attendee.event_id = event.id

    db.commit()
    db.refresh(attendee)
    invalidate_attendee_write_caches(include_check_in=False)
    return format_attendee_response(attendee)


@app.delete(
    "/api/attendees/{attendee_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Attendees"],
    summary="Hard delete attendee (Admin only)"
)
def delete_attendee(
    attendee_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin"))
):
    attendee = db.query(models.Attendee).filter(models.Attendee.id == attendee_id).first()
    if not attendee:
        raise HTTPException(status_code=404, detail="Attendee not found")
    db.delete(attendee)
    db.commit()
    invalidate_all_read_caches()
    return None


@app.put(
    "/api/attendees/{id}/cancel",
    tags=["Attendees"],
    summary="Cancel an attendee registration"
)
def cancel_registration(
    id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Attendee"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    attendee = db.query(models.Attendee).options(
        joinedload(models.Attendee.event),
        joinedload(models.Attendee.check_in),
    ).filter(models.Attendee.id == id).first()
    if not attendee:
        raise HTTPException(status_code=404, detail="Attendee not found")

    if current_user.role == "Attendee":
        if attendee.email.strip().lower() != current_user.email.strip().lower():
            raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    if attendee.status == "Cancelled":
        raise HTTPException(status_code=400, detail="Registration is already cancelled.")

    if attendee.check_in is not None:
        raise HTTPException(status_code=400, detail="Cannot cancel: attendee has already checked in.")

    attendee.status = "Cancelled"
    attendee.cancelled_at = clock.now().strftime("%Y-%m-%d %H:%M:%S")
    db.commit()
    invalidate_attendee_write_caches(include_check_in=False)

    notify_hook("registration_cancelled", attendee=attendee, event=attendee.event, db=db)

    return {
        "message": "Registration cancelled successfully",
        "status": "Cancelled",
        "ticket_id": attendee.ticket_id
    }


# ==========================================
# 7. TICKETS
# ==========================================

@app.get("/api/tickets/verify/{ticket_id}")
def verify_ticket(
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Attendee"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    raw_ticket = ticket_id.strip()
    base_q = db.query(
        models.Attendee.ticket_id,
        models.Attendee.full_name,
        models.Attendee.email,
        models.Attendee.category,
        models.Attendee.status,
        models.Event.name.label("event_name"),
        models.Event.date.label("event_date"),
        models.Event.start_time.label("event_start"),
        models.Event.end_time.label("event_end"),
        models.Venue.name.label("venue_name"),
        models.AttendanceRecord.id.label("rec_id"),
        models.AttendanceRecord.checked_in_at.label("checked_in_at"),
    ).outerjoin(models.Event, models.Attendee.event_id == models.Event.id
    ).outerjoin(models.Venue, models.Event.venue_id == models.Venue.id
    ).outerjoin(models.AttendanceRecord, models.AttendanceRecord.attendee_id == models.Attendee.id)

    row = base_q.filter(models.Attendee.ticket_id == raw_ticket.upper()).first()
    if not row:
        row = base_q.filter(func.lower(models.Attendee.ticket_id) == raw_ticket.lower()).first()
    if not row:
        raise HTTPException(
            status_code=404,
            detail="Invalid ticket. No registration found for this ID."
        )

    if current_user.role == "Attendee":
        if row.email.strip().lower() != current_user.email.strip().lower():
            raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    if row.status == "Cancelled":
        return {
            "valid": False,
            "message": "Ticket cancelled. This registration is no longer valid."
        }

    return {
        "valid": True,
        "message": "Ticket Valid. This ticket is genuine and can be used for event entry.",
        "ticket_id": row.ticket_id,
        "attendee_name": row.full_name,
        "email": row.email,
        "event_name": row.event_name,
        "date": row.event_date,
        "time": f"{row.event_start} - {row.event_end}" if row.event_name else None,
        "venue": row.venue_name if row.venue_name else "Unassigned",
        "category": row.category,
        "status": row.status,
        "checked_in": row.rec_id is not None,
        "checked_in_at": row.checked_in_at if row.rec_id is not None else None,
    }


# ==========================================
# 8. ATTENDANCE TRACKING
# ==========================================

@app.post("/api/attendance/check-in")
def check_in_attendee(
    payload: schemas.CheckInRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    raw_ticket = payload.ticket_id.strip()
    base_q = db.query(models.Attendee).options(
        joinedload(models.Attendee.event),
        joinedload(models.Attendee.check_in),
    )
    attendee = base_q.filter(models.Attendee.ticket_id == raw_ticket.upper()).first()
    if not attendee:
        attendee = base_q.filter(func.lower(models.Attendee.ticket_id) == raw_ticket.lower()).first()
    if not attendee:
        raise HTTPException(
            status_code=404,
            detail="Invalid ticket. No registration found for this ID."
        )

    if attendee.status == "Cancelled":
        raise HTTPException(
            status_code=400,
            detail="Registration cancelled. This ticket is no longer valid."
        )

    if attendee.check_in is not None:
        return JSONResponse(
            status_code=409,
            content={
                "detail": "Already Checked In",
                "previous_check_in": attendee.check_in.checked_in_at,
                "attendee_name": attendee.full_name,
                "email": attendee.email,
                "ticket_id": attendee.ticket_id
            }
        )

    now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")
    record = models.AttendanceRecord(
        attendee_id=attendee.id,
        event_id=attendee.event_id,
        checked_in_at=now_str,
        status="Present"
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    invalidate_attendee_write_caches(include_check_in=True)

    ev = attendee.event
    return JSONResponse(
        status_code=201,
        content={
            "message": "Check-in successful",
            "ticket_id": attendee.ticket_id,
            "attendee_name": attendee.full_name,
            "email": attendee.email,
            "event_id": attendee.event_id,
            "event_name": ev.name if ev else None,
            "category": attendee.category,
            "checked_in_at": record.checked_in_at,
            "status": "Present"
        }
    )


@app.get("/api/attendance/records")
def get_attendance_records(
    event_id: Optional[int] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    query = db.query(models.AttendanceRecord)
    if event_id:
        query = query.filter(models.AttendanceRecord.event_id == event_id)

    records = query.all()
    results = []
    for r in records:
        att = r.attendee
        ev = r.event
        if not att:
            continue

        if search:
            s = search.lower()
            if (s not in att.full_name.lower() and
                s not in att.email.lower() and
                s not in att.ticket_id.lower()):
                continue

        results.append({
            "ticket_id": att.ticket_id,
            "name": att.full_name,
            "full_name": att.full_name,
            "email": att.email,
            "event_id": r.event_id,
            "event_name": ev.name if ev else None,
            "check_in_time": r.checked_in_at,
            "checked_in_at": r.checked_in_at,
            "status": r.status
        })
    return results


@app.get("/api/attendance/stats")
def get_attendance_stats(
    event_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    rows = db.execute(
        text(
            "SELECT e.id, e.name, COALESCE(a.tot, 0), COALESCE(a.canc, 0), COALESCE(c.cnt, 0) "
            "FROM events e "
            "LEFT JOIN ("
            "  SELECT event_id, COUNT(*) AS tot, "
            "  SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) AS canc "
            "  FROM attendees GROUP BY event_id"
            ") a ON a.event_id = e.id "
            "LEFT JOIN ("
            "  SELECT event_id, COUNT(*) AS cnt FROM attendance_records GROUP BY event_id"
            ") c ON c.event_id = e.id "
            "ORDER BY e.id ASC"
        )
    ).fetchall()

    per_event = []
    sum_total = 0
    sum_cancelled = 0
    sum_checked = 0
    for ev_id_val, ev_name, e_total, e_cancelled, e_checked in rows:
        e_total = int(e_total or 0)
        e_cancelled = int(e_cancelled or 0)
        e_checked = int(e_checked or 0)
        e_active = max(0, e_total - e_cancelled)
        e_rate = round((e_checked / e_active * 100), 1) if e_active > 0 else 0.0
        if event_id is None or ev_id_val == event_id:
            sum_total += e_total
            sum_cancelled += e_cancelled
            sum_checked += e_checked
        per_event.append({
            "event_id": ev_id_val,
            "event_name": ev_name,
            "registrations": e_total,
            "cancelled": e_cancelled,
            "active_registrations": e_active,
            "checked_in": e_checked,
            "attendance_rate": e_rate
        })

    total_registered = sum_total
    cancelled = sum_cancelled
    checked_in = sum_checked
    active_registrations = max(0, total_registered - cancelled)
    absent = max(0, active_registrations - checked_in)
    attendance_rate = round((checked_in / active_registrations * 100), 1) if active_registrations > 0 else 0.0

    return JSONResponse(
        content={
            "total_registered": total_registered,
            "active_registrations": active_registrations,
            "checked_in": checked_in,
            "cancelled": cancelled,
            "absent": absent,
            "attendance_rate": attendance_rate,
            "per_event": per_event,
        }
    )


# ==========================================
# 9. VENDORS & ASSIGNMENTS
# ==========================================

@app.get("/api/vendors/stats")
def get_vendor_stats(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    check_and_create_contract_reminders(db)
    vendors = db.query(models.Vendor).all()
    total = len(vendors)
    active = sum(1 for v in vendors if v.status == "Active")

    assigned_vendor_ids = db.query(models.EventVendorAssignment.vendor_id).distinct().all()
    assigned_to_events = len(assigned_vendor_ids)

    expiring_soon = sum(1 for v in vendors if is_contract_expiring_soon(v))

    return {
        "total": total,
        "active": active,
        "assigned_to_events": assigned_to_events,
        "contracts_expiring_soon": expiring_soon
    }


@app.post("/api/vendors/assign", status_code=status.HTTP_201_CREATED)
def assign_vendor(
    payload: schemas.VendorAssignRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    event = db.query(models.Event).options(joinedload(models.Event.venue)).filter(models.Event.id == payload.event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    vendor = db.query(models.Vendor).filter(models.Vendor.id == payload.vendor_id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    if vendor.status != "Active":
        raise HTTPException(
            status_code=400,
            detail=f"Vendor is not approved yet (status: {vendor.status})."
        )

    computed_status = compute_vendor_contract_status(vendor)
    if computed_status == "Expired":
        raise HTTPException(
            status_code=400,
            detail="Vendor contract has expired. Renew it before assigning."
        )

    existing = db.query(models.EventVendorAssignment).filter(
        models.EventVendorAssignment.event_id == event.id,
        models.EventVendorAssignment.vendor_id == vendor.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="This vendor is already assigned to this event.")

    other_assignments = db.query(models.EventVendorAssignment).filter(
        models.EventVendorAssignment.vendor_id == vendor.id,
        models.EventVendorAssignment.event_id != event.id
    ).all()
    for oa in other_assignments:
        oe = oa.event
        if oe and oe.date == event.date and has_time_overlap(event.start_time, event.end_time, oe.start_time, oe.end_time):
            raise HTTPException(
                status_code=400,
                detail=f"{vendor.company_name} is already assigned to another event during this time."
            )

    assignment = models.EventVendorAssignment(
        event_id=event.id,
        vendor_id=vendor.id,
        assigned_date=clock.today().isoformat(),
        service_status="Assigned",
        notes=payload.notes
    )
    db.add(assignment)

    venue_name = event.venue.name if event.venue else "Unassigned"
    notif = models.Notification(
        vendor_id=vendor.id,
        event_id=event.id,
        type="Assignment",
        message=f"You have been assigned to {event.name} on {event.date} {event.start_time}-{event.end_time} at {venue_name}.",
        created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S"),
        is_read=False
    )
    db.add(notif)
    db.commit()
    db.refresh(assignment)
    invalidate_all_read_caches()

    return {
        "id": assignment.id,
        "event_id": assignment.event_id,
        "vendor_id": assignment.vendor_id,
        "assigned_date": assignment.assigned_date,
        "service_status": assignment.service_status,
        "notes": assignment.notes,
        "event_name": event.name,
        "company_name": vendor.company_name,
        "vendor_name": vendor.company_name,
        "date": event.date,
        "start_time": event.start_time,
        "end_time": event.end_time,
        "venue": venue_name
    }


@app.get("/api/vendors/assignments")
def get_vendor_assignments(
    event_id: Optional[int] = None,
    vendor_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Vendor"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    query = db.query(models.EventVendorAssignment)
    if current_user.role == "Vendor":
        if not current_user.vendor_id:
            return []
        query = query.filter(models.EventVendorAssignment.vendor_id == current_user.vendor_id)
    else:
        if event_id:
            query = query.filter(models.EventVendorAssignment.event_id == event_id)
        if vendor_id:
            query = query.filter(models.EventVendorAssignment.vendor_id == vendor_id)

    assignments = query.all()
    results = []
    for a in assignments:
        ev = a.event
        vn = a.vendor
        results.append({
            "id": a.id,
            "event_id": a.event_id,
            "vendor_id": a.vendor_id,
            "assigned_date": a.assigned_date,
            "service_status": a.service_status,
            "notes": a.notes,
            "event_name": ev.name if ev else None,
            "company_name": vn.company_name if vn else None,
            "vendor_name": vn.company_name if vn else None,
            "date": ev.date if ev else None,
            "start_time": ev.start_time if ev else None,
            "end_time": ev.end_time if ev else None,
            "venue": ev.venue.name if (ev and ev.venue) else "Unassigned"
        })
    return results


@app.delete("/api/vendors/assignments/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vendor_assignment(
    id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    assignment = db.query(models.EventVendorAssignment).filter(models.EventVendorAssignment.id == id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    db.delete(assignment)
    db.commit()
    invalidate_all_read_caches()
    return None


@app.put("/api/vendors/assignments/{id}/status")
def update_assignment_status(
    id: int,
    payload: schemas.AssignmentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Vendor"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    assignment = db.query(models.EventVendorAssignment).filter(models.EventVendorAssignment.id == id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")

    if current_user.role == "Vendor":
        if assignment.vendor_id != current_user.vendor_id:
            raise HTTPException(status_code=403, detail="You do not have permission to do this.")
        if payload.service_status not in ["Assigned", "Confirmed", "Completed"]:
            raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    assignment.service_status = payload.service_status
    db.commit()
    db.refresh(assignment)
    invalidate_all_read_caches()
    return {"message": "Assignment status updated", "service_status": assignment.service_status}


@app.get("/api/vendors")
def get_vendors(
    search: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Vendor"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    check_and_create_contract_reminders(db)

    query = db.query(models.Vendor)
    if current_user.role == "Vendor":
        if not current_user.vendor_id:
            return []
        query = query.filter(models.Vendor.id == current_user.vendor_id)
    else:
        if status:
            query = query.filter(models.Vendor.status == status)

    vendors = query.all()
    results = []
    for v in vendors:
        if search:
            s = search.lower()
            if (s not in v.company_name.lower() and
                s not in v.contact_person.lower() and
                s not in v.email.lower() and
                s not in v.service_category.lower()):
                continue

        if category and category.lower() not in v.service_category.lower():
            continue

        days_left, expiring, c_status = compute_vendor_contract_details(v)
        count = len(v.assignments)

        results.append({
            "id": v.id,
            "company_name": v.company_name,
            "contact_person": v.contact_person,
            "email": v.email,
            "phone": v.phone,
            "address": v.address,
            "service_category": v.service_category,
            "status": v.status,
            "contract_id": v.contract_id,
            "contract_status": c_status,
            "contract_start": v.contract_start,
            "contract_end": v.contract_end,
            "payment_terms": v.payment_terms,
            "contract_terms": v.contract_terms,
            "renewal_terms": v.renewal_terms,
            "days_left": days_left,
            "expiring_soon": expiring,
            "assignments_count": count
        })
    return results


@app.post("/api/vendors", status_code=status.HTTP_201_CREATED)
def create_vendor(
    payload: schemas.VendorCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    if not payload.company_name or not payload.company_name.strip():
        raise HTTPException(status_code=400, detail="Company name is required.")
    if not payload.contact_person or not payload.contact_person.strip():
        raise HTTPException(status_code=400, detail="Contact person is required.")
    if not payload.service_category or not payload.service_category.strip():
        raise HTTPException(status_code=400, detail="Service category is required.")

    validate_email_format(payload.email)
    clean_phone = clean_and_validate_phone(payload.phone)

    # Check duplicate email
    existing = db.query(models.Vendor).filter(
        func.lower(models.Vendor.email) == payload.email.strip().lower()
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="A vendor with this email already exists.")

    vendor_status = payload.status or "Pending"
    if current_user.role == "Organizer":
        vendor_status = "Pending"

    vendor = models.Vendor(
        company_name=payload.company_name.strip(),
        contact_person=payload.contact_person.strip(),
        email=payload.email.strip().lower(),
        phone=clean_phone,
        address=payload.address,
        service_category=payload.service_category.strip(),
        status=vendor_status,
        contract_id=payload.contract_id,
        contract_status=payload.contract_status or "None",
        contract_start=payload.contract_start,
        contract_end=payload.contract_end,
        payment_terms=payload.payment_terms,
        contract_terms=payload.contract_terms,
        renewal_terms=payload.renewal_terms
    )
    db.add(vendor)
    db.commit()
    db.refresh(vendor)

    days_left, expiring, c_status = compute_vendor_contract_details(vendor)
    return {
        "id": vendor.id,
        "company_name": vendor.company_name,
        "contact_person": vendor.contact_person,
        "email": vendor.email,
        "phone": vendor.phone,
        "address": vendor.address,
        "service_category": vendor.service_category,
        "status": vendor.status,
        "contract_id": vendor.contract_id,
        "contract_status": c_status,
        "contract_start": vendor.contract_start,
        "contract_end": vendor.contract_end,
        "payment_terms": vendor.payment_terms,
        "contract_terms": vendor.contract_terms,
        "renewal_terms": vendor.renewal_terms,
        "days_left": days_left,
        "expiring_soon": expiring,
        "assignments_count": 0
    }


@app.get("/api/vendors/{id}")
def get_vendor(
    id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Vendor"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    if current_user.role == "Vendor" and current_user.vendor_id != id:
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    vendor = db.query(models.Vendor).filter(models.Vendor.id == id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    assignments = []
    for a in vendor.assignments:
        ev = a.event
        assignments.append({
            "id": a.id,
            "event_id": a.event_id,
            "event_name": ev.name if ev else None,
            "date": ev.date if ev else None,
            "time": f"{ev.start_time} - {ev.end_time}" if ev else None,
            "venue": ev.venue.name if (ev and ev.venue) else "Unassigned",
            "service_status": a.service_status
        })

    days_left, expiring, c_status = compute_vendor_contract_details(vendor)
    return {
        "id": vendor.id,
        "company_name": vendor.company_name,
        "contact_person": vendor.contact_person,
        "email": vendor.email,
        "phone": vendor.phone,
        "address": vendor.address,
        "service_category": vendor.service_category,
        "status": vendor.status,
        "contract_id": vendor.contract_id,
        "contract_status": c_status,
        "contract_start": vendor.contract_start,
        "contract_end": vendor.contract_end,
        "payment_terms": vendor.payment_terms,
        "contract_terms": vendor.contract_terms,
        "renewal_terms": vendor.renewal_terms,
        "days_left": days_left,
        "expiring_soon": expiring,
        "assignments": assignments
    }


@app.put("/api/vendors/{id}")
def update_vendor(
    id: int,
    payload: schemas.VendorUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    vendor = db.query(models.Vendor).filter(models.Vendor.id == id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    update_dict = payload.model_dump(exclude_unset=True)

    if current_user.role == "Organizer":
        if "status" in update_dict and update_dict["status"] is not None and update_dict["status"] != vendor.status:
            raise HTTPException(status_code=403, detail="Only an Admin can approve or change a vendor's status.")

    contract_fields = {"contract_id", "contract_status", "contract_start", "contract_end", "payment_terms", "contract_terms", "renewal_terms"}
    contract_changed = any(k in update_dict and getattr(vendor, k) != update_dict[k] for k in contract_fields)

    for k, v in update_dict.items():
        if k == "email" and v:
            validate_email_format(v)
            # Check duplicate email
            dup = db.query(models.Vendor).filter(
                func.lower(models.Vendor.email) == v.strip().lower(),
                models.Vendor.id != vendor.id
            ).first()
            if dup:
                raise HTTPException(status_code=400, detail="A vendor with this email already exists.")
            setattr(vendor, k, v.strip().lower())
        elif k == "phone" and v:
            setattr(vendor, k, clean_and_validate_phone(v))
        else:
            setattr(vendor, k, v)

    if contract_changed:
        notif = models.Notification(
            vendor_id=vendor.id,
            type="Contract Update",
            message=f"Contract terms have been updated for {vendor.company_name}.",
            created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S"),
            is_read=False
        )
        db.add(notif)

    db.commit()
    db.refresh(vendor)

    days_left, expiring, c_status = compute_vendor_contract_details(vendor)
    return {
        "id": vendor.id,
        "company_name": vendor.company_name,
        "contact_person": vendor.contact_person,
        "email": vendor.email,
        "phone": vendor.phone,
        "address": vendor.address,
        "service_category": vendor.service_category,
        "status": vendor.status,
        "contract_id": vendor.contract_id,
        "contract_status": c_status,
        "contract_start": vendor.contract_start,
        "contract_end": vendor.contract_end,
        "payment_terms": vendor.payment_terms,
        "contract_terms": vendor.contract_terms,
        "renewal_terms": vendor.renewal_terms,
        "days_left": days_left,
        "expiring_soon": expiring
    }


@app.delete("/api/vendors/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vendor(
    id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin"))
):
    vendor = db.query(models.Vendor).filter(models.Vendor.id == id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    if vendor.assignments and len(vendor.assignments) > 0:
        raise HTTPException(status_code=400, detail="Cannot delete a vendor that is assigned to events.")

    db.delete(vendor)
    db.commit()
    return None


@app.post("/api/vendors/{id}/payment-reminder")
def send_payment_reminder(
    id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    vendor = db.query(models.Vendor).filter(models.Vendor.id == id).first()
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    notif = models.Notification(
        vendor_id=vendor.id,
        type="Payment Reminder",
        message=f"Payment reminder for {vendor.company_name}.",
        created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S"),
        is_read=False
    )
    db.add(notif)
    db.commit()

    return {"message": "Payment reminder sent successfully"}


# ==========================================
# 10. NOTIFICATIONS
# ==========================================

@app.get("/api/notifications")
def get_notifications(
    vendor_id: Optional[int] = None,
    limit: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Vendor"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    query = db.query(models.Notification)
    if current_user.role == "Vendor":
        if not current_user.vendor_id:
            return []
        query = query.filter(models.Notification.vendor_id == current_user.vendor_id)
    else:
        if vendor_id:
            query = query.filter(models.Notification.vendor_id == vendor_id)
    query = query.order_by(models.Notification.id.desc())
    if limit:
        query = query.limit(limit)

    notifs = query.all()
    return [
        {
            "id": n.id,
            "vendor_id": n.vendor_id,
            "event_id": n.event_id,
            "type": n.type,
            "message": n.message,
            "created_at": n.created_at,
            "is_read": n.is_read
        }
        for n in notifs
    ]


@app.put("/api/notifications/{id}/read")
def mark_notification_read(
    id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role not in ("Admin", "Organizer", "Vendor"):
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    notif = db.query(models.Notification).filter(models.Notification.id == id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")

    if current_user.role == "Vendor" and notif.vendor_id != current_user.vendor_id:
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    notif.is_read = True
    db.commit()
    return {"message": "Notification marked as read"}


# ==========================================
# 11. REPORTS SUMMARY
# ==========================================

@app.get("/api/reports/summary")
def get_report_summary(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    events = db.query(models.Event).all()
    venues = db.query(models.Venue).all()
    resources = db.query(models.Resource).all()
    allocations = db.query(models.EventResourceAllocation).all()
    attendees = db.query(models.Attendee).all()
    assignments = db.query(models.EventVendorAssignment).all()

    today_str = clock.today().isoformat()
    upcoming_events_count = len([e for e in events if e.date >= today_str and e.status not in ("Cancelled", "Completed")])

    free_venues_today = 0
    for v in venues:
        if v.availability != "Maintenance":
            has_booking_today = any(
                e.venue_id == v.id and e.date == today_str and e.status != "Cancelled"
                for e in events
            )
            if not has_booking_today:
                free_venues_today += 1

    total_reg = len(attendees)
    confirmed_reg = len([a for a in attendees if a.status == "Confirmed"])
    cancelled_reg = len([a for a in attendees if a.status == "Cancelled"])
    active_reg = max(0, total_reg - cancelled_reg)

    checked_in_count = sum(1 for a in attendees if a.check_in is not None)
    absent_count = max(0, active_reg - checked_in_count)
    att_rate = round((checked_in_count / active_reg * 100), 1) if active_reg > 0 else 0.0

    return {
        "total_events": len(events),
        "upcoming_events": upcoming_events_count,
        "total_venues": len(venues),
        "available_venues": free_venues_today,
        "total_resources": len(resources),
        "total_resource_items": sum(r.total_quantity for r in resources),
        "available_resource_items": sum(r.available_quantity for r in resources),
        "total_allocations": len(allocations),
        "total_attendees": len(attendees),
        "registrations": {
            "total": total_reg,
            "confirmed": confirmed_reg,
            "cancelled": cancelled_reg
        },
        "attendance": {
            "total_registered": total_reg,
            "active_registrations": active_reg,
            "checked_in": checked_in_count,
            "cancelled": cancelled_reg,
            "absent": absent_count,
            "attendance_rate": att_rate
        },
        "vendor_assignments": [
            {
                "id": a.id,
                "event_id": a.event_id,
                "event_name": a.event.name if a.event else None,
                "vendor_id": a.vendor_id,
                "vendor_name": a.vendor.company_name if a.vendor else None,
                "service_category": a.vendor.service_category if a.vendor else None,
                "service_status": a.service_status
            }
            for a in assignments
        ],
        "events": [{
            "id": e.id, "name": e.name, "type": e.type, "date": e.date,
            "start_time": e.start_time, "end_time": e.end_time,
            "venue_name": e.venue.name if e.venue else None,
            "venue": {"id": e.venue.id, "name": e.venue.name} if e.venue else None,
            "status": e.status, "expected_attendees": e.expected_attendees, "budget": e.budget
        } for e in events],
        "resource_usage": [{
            "id": r.id, "name": r.name, "type": r.type,
            "total_quantity": r.total_quantity,
            "available_quantity": r.available_quantity,
            "status": r.status
        } for r in resources],
        "allocation_details": [{
            "id": a.id,
            "event_name": a.event.name if a.event else "Unknown",
            "resource_name": a.resource.name if a.resource else "Unknown",
            "resource_type": a.resource.type if a.resource else "Unknown",
            "quantity": a.quantity_allocated,
            "quantity_allocated": a.quantity_allocated
        } for a in allocations]
    }