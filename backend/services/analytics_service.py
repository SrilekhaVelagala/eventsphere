import time
import datetime
from typing import Optional, Dict, Any, List, Tuple
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, case, text
from fastapi import HTTPException, status

import clock
import models
from database import get_current_db_path
from services.money import from_paise
from services.cache_utils import TTLCache

# Thread-safe 30-second in-memory cache
_ANALYTICS_CACHE = TTLCache(ttl_seconds=30.0)
CACHE_TTL_SECONDS = 30


def clear_analytics_cache():
    """Clears the in-memory analytics cache (used for consistency tests and write invalidation)."""
    _ANALYTICS_CACHE.clear()


def parse_and_validate_dates(
    from_date_str: Optional[str],
    to_date_str: Optional[str]
) -> Tuple[Optional[str], Optional[str], Optional[datetime.date], Optional[datetime.date]]:
    """
    Validates from and to date strings (YYYY-MM-DD).
    Default: last 6 months (180 days) plus upcoming 6 months (180 days).
    Raises 400 if from_date > to_date with exact brief message:
    'Invalid date range: the start date must be before the end date.'
    """
    today = clock.today()
    from_d = None
    to_d = None

    if from_date_str:
        try:
            from_d = datetime.date.fromisoformat(from_date_str.strip())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid start date format. Expected YYYY-MM-DD."
            )
    else:
        # Default: last 6 months
        from_d = today - datetime.timedelta(days=180)

    if to_date_str:
        try:
            to_d = datetime.date.fromisoformat(to_date_str.strip())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid end date format. Expected YYYY-MM-DD."
            )
    else:
        # Default: upcoming 6 months
        to_d = today + datetime.timedelta(days=180)

    if from_d and to_d and from_d > to_d:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date range: the start date must be before the end date."
        )

    return from_d.isoformat(), to_d.isoformat(), from_d, to_d


def compute_previous_period(
    from_d: Optional[datetime.date],
    to_d: Optional[datetime.date]
) -> Tuple[Optional[str], Optional[str]]:
    """
    Computes the same-length period immediately preceding the [from_d, to_d] window.
    """
    if not from_d or not to_d:
        return None, None
    length_days = (to_d - from_d).days + 1
    prev_to = from_d - datetime.timedelta(days=1)
    prev_from = prev_to - datetime.timedelta(days=length_days - 1)
    return prev_from.isoformat(), prev_to.isoformat()


def compute_change_percent(current_val: float, prev_val: Optional[float]) -> Optional[float]:
    """
    Returns percentage change vs previous period (1 decimal place).
    Returns null if previous value is 0 or None.
    """
    if prev_val is None or prev_val == 0:
        return None
    return round(((current_val - prev_val) / abs(prev_val)) * 100.0, 1)


def get_raw_metrics_for_window(
    db: Session,
    from_iso: Optional[str],
    to_iso: Optional[str],
    event_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Computes all card metrics for a specific date window and optional event filter using SQL aggregation.
    """
    now_dt = clock.now()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M")

    clauses = ["1=1"]
    params: Dict[str, Any] = {"now_str": now_str}
    if from_iso:
        clauses.append("e.date >= :from_iso")
        params["from_iso"] = from_iso
    if to_iso:
        clauses.append("e.date <= :to_iso")
        params["to_iso"] = to_iso
    if event_id:
        clauses.append("e.id = :event_id")
        params["event_id"] = event_id
    where_sql = " AND ".join(clauses)

    ev_row = db.execute(
        text(
            f"SELECT "
            f"COUNT(e.id), "
            f"COALESCE(SUM(CASE WHEN e.status = 'Cancelled' THEN 1 ELSE 0 END), 0), "
            f"COALESCE(SUM(CASE WHEN e.status != 'Cancelled' AND (e.date || ' ' || e.end_time) < :now_str THEN 1 ELSE 0 END), 0), "
            f"COALESCE(SUM(CASE WHEN e.status != 'Cancelled' AND (e.date || ' ' || e.end_time) >= :now_str THEN 1 ELSE 0 END), 0), "
            f"COALESCE(SUM(COALESCE(eb.total_paise, ROUND(COALESCE(e.budget, 0.0) * 100.0))), 0) "
            f"FROM events e LEFT JOIN event_budgets eb ON eb.event_id = e.id "
            f"WHERE {where_sql}"
        ),
        params,
    ).first()

    total_events = int(ev_row[0] or 0) if ev_row else 0
    cancelled_events = int(ev_row[1] or 0) if ev_row else 0
    completed_events = int(ev_row[2] or 0) if ev_row else 0
    upcoming_events = int(ev_row[3] or 0) if ev_row else 0
    total_budget = from_paise(int(round(ev_row[4] or 0))) if ev_row else 0.0

    att_row = db.execute(
        text(
            f"SELECT "
            f"COUNT(a.id), "
            f"COALESCE(SUM(CASE WHEN a.status = 'Confirmed' THEN 1 ELSE 0 END), 0), "
            f"COALESCE(SUM(CASE WHEN a.status = 'Cancelled' THEN 1 ELSE 0 END), 0), "
            f"COALESCE(SUM(CASE WHEN ar.status = 'Present' THEN 1 ELSE 0 END), 0) "
            f"FROM attendees a "
            f"JOIN events e ON e.id = a.event_id "
            f"LEFT JOIN attendance_records ar ON ar.attendee_id = a.id "
            f"WHERE {where_sql}"
        ),
        params,
    ).first()
    total_regs = int(att_row[0] or 0) if att_row else 0
    registered_attendees = int(att_row[1] or 0) if att_row else 0
    cancelled_registrations = int(att_row[2] or 0) if att_row else 0
    active_registrations = total_regs - cancelled_registrations
    checked_in = int(att_row[3] or 0) if att_row else 0
    attendance_rate = round((checked_in / active_registrations) * 100.0, 1) if active_registrations > 0 else 0.0

    fin_row = db.execute(
        text(
            f"SELECT "
            f"COALESCE((SELECT SUM(CASE WHEN ex.status = 'Approved' THEN ex.amount_paise ELSE 0 END) "
            f"FROM expenses ex JOIN events e ON e.id = ex.event_id WHERE {where_sql}), 0), "
            f"COALESCE((SELECT SUM(CASE WHEN ex.status = 'Pending' THEN ex.amount_paise ELSE 0 END) "
            f"FROM expenses ex JOIN events e ON e.id = ex.event_id WHERE {where_sql}), 0), "
            f"COALESCE((SELECT SUM(sp.amount_paise) "
            f"FROM sponsors sp JOIN events e ON e.id = sp.event_id WHERE {where_sql}), 0)"
        ),
        params,
    ).first()
    approved_expenses = from_paise(int(fin_row[0] or 0) if fin_row else 0)
    pending_expenses = from_paise(int(fin_row[1] or 0) if fin_row else 0)
    remaining_budget = max(0.0, total_budget - approved_expenses)
    utilization_percent = round((approved_expenses / total_budget) * 100.0, 1) if total_budget > 0 else 0.0
    sponsorship_total = from_paise(int(fin_row[2] or 0) if fin_row else 0)

    return {
        "total_events": total_events,
        "upcoming_events": upcoming_events,
        "completed_events": completed_events,
        "cancelled_events": cancelled_events,
        "registered_attendees": registered_attendees,
        "checked_in": checked_in,
        "attendance_rate": attendance_rate,
        "total_budget": total_budget,
        "approved_expenses": approved_expenses,
        "pending_expenses": pending_expenses,
        "remaining_budget": remaining_budget,
        "utilization_percent": utilization_percent,
        "sponsorship_total": sponsorship_total,
    }


def get_events_timeline(
    db: Session,
    from_iso: Optional[str],
    to_iso: Optional[str],
    event_id: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Events per month: created, completed, upcoming, cancelled.
    Note: 'created' uses the event's date month since creation timestamp is not stored on events.
    """
    now_str = clock.now().strftime("%Y-%m-%d %H:%M")
    clauses = ["1=1"]
    params: Dict[str, Any] = {"now_str": now_str}
    if from_iso:
        clauses.append("e.date >= :from_iso")
        params["from_iso"] = from_iso
    if to_iso:
        clauses.append("e.date <= :to_iso")
        params["to_iso"] = to_iso
    if event_id:
        clauses.append("e.id = :event_id")
        params["event_id"] = event_id
    where_sql = " AND ".join(clauses)

    rows = db.execute(
        text(
            f"SELECT SUBSTR(e.date, 1, 7) AS m, "
            f"COUNT(e.id), "
            f"COALESCE(SUM(CASE WHEN e.status != 'Cancelled' AND (e.date || ' ' || e.end_time) < :now_str THEN 1 ELSE 0 END), 0), "
            f"COALESCE(SUM(CASE WHEN e.status != 'Cancelled' AND (e.date || ' ' || e.end_time) >= :now_str THEN 1 ELSE 0 END), 0), "
            f"COALESCE(SUM(CASE WHEN e.status = 'Cancelled' THEN 1 ELSE 0 END), 0) "
            f"FROM events e WHERE {where_sql} GROUP BY m ORDER BY m ASC"
        ),
        params,
    ).fetchall()

    return [
        {
            "month": r[0],
            "created": int(r[1] or 0),
            "completed": int(r[2] or 0),
            "upcoming": int(r[3] or 0),
            "cancelled": int(r[4] or 0),
        }
        for r in rows
    ]


def get_registrations_trend(
    db: Session,
    from_iso: Optional[str],
    to_iso: Optional[str],
    event_id: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Registrations, cancellations, and check-ins grouped per month.
    """
    clauses = ["1=1"]
    params: Dict[str, Any] = {}
    if from_iso:
        clauses.append("e.date >= :from_iso")
        params["from_iso"] = from_iso
    if to_iso:
        clauses.append("e.date <= :to_iso")
        params["to_iso"] = to_iso
    if event_id:
        clauses.append("e.id = :event_id")
        params["event_id"] = event_id
    where_sql = " AND ".join(clauses)

    reg_rows = db.execute(
        text(
            f"SELECT SUBSTR(a.registered_at, 1, 7) AS period, "
            f"COUNT(a.id), "
            f"COALESCE(SUM(CASE WHEN a.status = 'Cancelled' THEN 1 ELSE 0 END), 0) "
            f"FROM attendees a JOIN events e ON e.id = a.event_id "
            f"WHERE a.registered_at IS NOT NULL AND {where_sql} "
            f"GROUP BY period ORDER BY period ASC"
        ),
        params,
    ).fetchall()

    ci_rows = db.execute(
        text(
            f"SELECT SUBSTR(ar.checked_in_at, 1, 7) AS period, COUNT(ar.id) "
            f"FROM attendance_records ar JOIN events e ON e.id = ar.event_id "
            f"WHERE ar.status = 'Present' AND ar.checked_in_at IS NOT NULL AND {where_sql} "
            f"GROUP BY period ORDER BY period ASC"
        ),
        params,
    ).fetchall()

    periods_map: Dict[str, Dict[str, int]] = {}
    for period, regs, cancs in reg_rows:
        if period:
            periods_map[period] = {
                "period": period,
                "registrations": int(regs or 0),
                "cancellations": int(cancs or 0),
                "check_ins": 0
            }
    for period, cis in ci_rows:
        if period:
            if period not in periods_map:
                periods_map[period] = {
                    "period": period,
                    "registrations": 0,
                    "cancellations": 0,
                    "check_ins": int(cis or 0)
                }
            else:
                periods_map[period]["check_ins"] = int(cis or 0)

    return sorted(periods_map.values(), key=lambda x: x["period"])


def get_budget_utilization(
    db: Session,
    from_iso: Optional[str],
    to_iso: Optional[str],
    event_id: Optional[int] = None,
    metrics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Returns budget utilization summary: used, pending, remaining, percent, by_category, by_event top 10.
    """
    if metrics is None:
        metrics = get_raw_metrics_for_window(db, from_iso, to_iso, event_id=event_id)

    clauses = ["1=1"]
    params: Dict[str, Any] = {}
    if from_iso:
        clauses.append("e.date >= :from_iso")
        params["from_iso"] = from_iso
    if to_iso:
        clauses.append("e.date <= :to_iso")
        params["to_iso"] = to_iso
    if event_id:
        clauses.append("e.id = :event_id")
        params["event_id"] = event_id
    where_sql = " AND ".join(clauses)

    cat_rows = db.execute(
        text(
            f"SELECT ex.category, "
            f"COALESCE(SUM(CASE WHEN ex.status = 'Approved' THEN ex.amount_paise ELSE 0 END), 0), "
            f"COALESCE(SUM(CASE WHEN ex.status = 'Pending' THEN ex.amount_paise ELSE 0 END), 0) "
            f"FROM expenses ex JOIN events e ON e.id = ex.event_id "
            f"WHERE {where_sql} GROUP BY ex.category"
        ),
        params,
    ).fetchall()

    by_category = [
        {
            "category": r[0],
            "used": from_paise(int(r[1] or 0)),
            "pending": from_paise(int(r[2] or 0)),
        }
        for r in cat_rows
    ]

    ev_rows = db.execute(
        text(
            f"SELECT e.id, e.name, "
            f"COALESCE(eb.total_paise, ROUND(COALESCE(e.budget, 0.0) * 100.0)) AS tot_paise, "
            f"COALESCE(ex_sum.app_paise, 0) AS app_paise "
            f"FROM events e "
            f"LEFT JOIN event_budgets eb ON eb.event_id = e.id "
            f"LEFT JOIN ("
            f"  SELECT event_id, SUM(amount_paise) AS app_paise "
            f"  FROM expenses WHERE status = 'Approved' GROUP BY event_id"
            f") ex_sum ON ex_sum.event_id = e.id "
            f"WHERE {where_sql} "
            f"ORDER BY tot_paise DESC LIMIT 10"
        ),
        params,
    ).fetchall()

    by_event = []
    for ev_id_val, ev_name, tot_p, app_p in ev_rows:
        ev_budget = from_paise(int(round(tot_p or 0)))
        ev_used = from_paise(int(app_p or 0))
        ev_rem = max(0.0, ev_budget - ev_used)
        ev_pct = round((ev_used / ev_budget) * 100.0, 1) if ev_budget > 0 else 0.0
        by_event.append({
            "event_id": ev_id_val,
            "event_name": ev_name,
            "total_budget": ev_budget,
            "used": ev_used,
            "remaining": ev_rem,
            "percent": ev_pct
        })

    return {
        "total_budget": metrics["total_budget"],
        "used": metrics["approved_expenses"],
        "pending": metrics["pending_expenses"],
        "remaining": metrics["remaining_budget"],
        "percent": metrics["utilization_percent"],
        "by_category": by_category,
        "by_event": by_event
    }


def get_category_distribution(
    db: Session,
    from_iso: Optional[str],
    to_iso: Optional[str],
    event_id: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Event category breakdown: category, events count, attendees count, percent of total events.
    """
    clauses = ["1=1"]
    params: Dict[str, Any] = {}
    if from_iso:
        clauses.append("e.date >= :from_iso")
        params["from_iso"] = from_iso
    if to_iso:
        clauses.append("e.date <= :to_iso")
        params["to_iso"] = to_iso
    if event_id:
        clauses.append("e.id = :event_id")
        params["event_id"] = event_id
    where_sql = " AND ".join(clauses)

    cat_rows = db.execute(
        text(
            f"SELECT e.type, COUNT(e.id) AS ev_cnt "
            f"FROM events e WHERE {where_sql} GROUP BY e.type"
        ),
        params,
    ).fetchall()
    total_events = sum(int(r[1] or 0) for r in cat_rows)

    att_map = {
        r[0]: int(r[1] or 0)
        for r in db.execute(
            text(
                f"SELECT e.type, COUNT(a.id) "
                f"FROM attendees a JOIN events e ON e.id = a.event_id "
                f"WHERE a.status = 'Confirmed' AND {where_sql} "
                f"GROUP BY e.type"
            ),
            params,
        ).fetchall()
    }

    results = []
    for raw_cat, ev_cnt in cat_rows:
        cat_name = raw_cat or "Other"
        ev_count = int(ev_cnt or 0)
        pct = round((ev_count / total_events) * 100.0, 1) if total_events > 0 else 0.0
        results.append({
            "category": cat_name,
            "events": ev_count,
            "attendees": att_map.get(raw_cat, 0),
            "percent": pct
        })

    return sorted(results, key=lambda x: x["events"], reverse=True)


def get_upcoming_events_preview(
    db: Session,
    from_iso: Optional[str],
    to_iso: Optional[str],
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Returns next upcoming events with registered and expected attendees.
    """
    now_dt = clock.now()
    today_iso = now_dt.date().isoformat()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M")
    clauses = ["e.status != 'Cancelled'", "e.date >= :today_iso", "(e.date || ' ' || e.end_time) >= :now_str"]
    params: Dict[str, Any] = {"today_iso": today_iso, "now_str": now_str, "lim": limit}
    if from_iso:
        clauses.append("e.date >= :from_iso")
        params["from_iso"] = from_iso
    if to_iso:
        clauses.append("e.date <= :to_iso")
        params["to_iso"] = to_iso
    where_sql = " AND ".join(clauses)

    rows = db.execute(
        text(
            f"SELECT e.id, e.name, e.date, COALESCE(v.name, 'TBD'), e.type, "
            f"COALESCE((SELECT COUNT(*) FROM attendees a WHERE a.event_id = e.id AND a.status = 'Confirmed'), 0), "
            f"COALESCE(e.expected_attendees, 0) "
            f"FROM events e LEFT JOIN venues v ON v.id = e.venue_id "
            f"WHERE {where_sql} ORDER BY e.date ASC, e.start_time ASC LIMIT :lim"
        ),
        params,
    ).fetchall()

    return [
        {
            "id": r[0],
            "name": r[1],
            "date": r[2],
            "venue": r[3],
            "category": r[4],
            "registered": int(r[5] or 0),
            "expected": int(r[6] or 0),
        }
        for r in rows
    ]


def get_dashboard_analytics(
    db: Session,
    from_date_str: Optional[str],
    to_date_str: Optional[str],
    event_id: Optional[int] = None,
    no_cache: bool = False
) -> Dict[str, Any]:
    """
    Aggregates full dashboard analytics payload including cards with previous-period change %.
    Utilizes 30-second in-memory caching unless no_cache is True.
    """
    from_iso, to_iso, from_d, to_d = parse_and_validate_dates(from_date_str, to_date_str)
    cache_key = f"dash:{get_current_db_path()}:{clock.today().isoformat()}:{from_iso}:{to_iso}:{event_id}"

    def _compute():
        # Current period metrics
        current = get_raw_metrics_for_window(db, from_iso, to_iso, event_id=event_id)

        # Previous period metrics for comparison
        prev_from_iso, prev_to_iso = compute_previous_period(from_d, to_d)
        prev = get_raw_metrics_for_window(db, prev_from_iso, prev_to_iso, event_id=event_id) if prev_from_iso else None

        # Compute cards with change %
        cards = {}
        for key, val in current.items():
            prev_val = prev.get(key) if prev else None
            change = compute_change_percent(val, prev_val)
            cards[key] = {
                "value": val,
                "change_percent": change
            }

        # Visualizations data
        timeline = get_events_timeline(db, from_iso, to_iso, event_id=event_id)
        reg_trend = get_registrations_trend(db, from_iso, to_iso, event_id=event_id)
        budget_util = get_budget_utilization(db, from_iso, to_iso, event_id=event_id, metrics=current)
        cat_dist = get_category_distribution(db, from_iso, to_iso, event_id=event_id)
        upcoming = get_upcoming_events_preview(db, from_iso, to_iso, limit=5)

        return {
            "period": {
                "from": from_iso,
                "to": to_iso,
                "prev_from": prev_from_iso,
                "prev_to": prev_to_iso
            },
            "cards": cards,
            "events_timeline": timeline,
            "registrations_trend": reg_trend,
            "budget_utilization": budget_util,
            "category_distribution": cat_dist,
            "upcoming_events": upcoming
        }

    if not no_cache:
        return _ANALYTICS_CACHE.get_or_compute(cache_key, _compute)

    return _compute()
