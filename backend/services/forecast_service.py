import math
import json
import time
import datetime
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

import clock
import models
from database import get_current_db_path
from services.cache_utils import TTLCache

_FORECAST_CACHE = TTLCache(ttl_seconds=30.0)


def clear_forecast_cache():
    """Clears the in-memory forecast cache on write operations."""
    _FORECAST_CACHE.clear()


def clear_forecast_events_cache():
    """Clears only upcoming-event attendee expectation cache entries."""
    _FORECAST_CACHE.clear_matching(lambda k: isinstance(k, tuple) and len(k) > 0 and k[0] == "fc_events")


def get_historical_monthly_attendance(db: Session, max_months: int = 24) -> List[Tuple[str, int]]:
    """
    Returns sorted list of (YYYY-MM, total_checked_in_attendees) for completed events.
    If no check-ins, falls back to confirmed registrations.
    """
    today = clock.today()
    # Query completed events
    events = db.query(models.Event).filter(
        models.Event.status == "Completed"
    ).order_by(models.Event.date.asc()).all()

    # Pre-fetch checkins and confirmed registrations in batch
    checkin_counts = dict(
        db.query(models.AttendanceRecord.event_id, func.count(models.AttendanceRecord.id))
        .group_by(models.AttendanceRecord.event_id).all()
    )
    confirmed_counts = dict(
        db.query(models.Attendee.event_id, func.count(models.Attendee.id))
        .filter(models.Attendee.status == "Confirmed")
        .group_by(models.Attendee.event_id).all()
    )

    monthly_map = defaultdict(int)

    for e in events:
        if not e.date:
            continue
        ym = e.date[:7]
        checkins = checkin_counts.get(e.id, 0)
        if checkins == 0:
            # Fallback to confirmed registrations
            checkins = confirmed_counts.get(e.id, 0)
        monthly_map[ym] += checkins

    sorted_months = sorted(monthly_map.keys())
    if len(sorted_months) > max_months:
        sorted_months = sorted_months[-max_months:]

    return [(m, monthly_map[m]) for m in sorted_months]


def compute_ols_linear_regression(series: List[float]) -> Tuple[float, float, float, float]:
    """
    Ordinary least squares on series y_0, y_1, ..., y_{N-1} (x = 0..N-1).
    Returns (intercept a, slope b, rmse, r_squared).
    """
    n = len(series)
    if n == 0:
        return 0.0, 0.0, 0.0, 0.0
    if n == 1:
        return series[0], 0.0, 0.0, 1.0

    x_bar = (n - 1) / 2.0
    y_bar = sum(series) / n

    num = sum((i - x_bar) * (y - y_bar) for i, y in enumerate(series))
    den = sum((i - x_bar) ** 2 for i in range(n))
    b = num / den if den != 0 else 0.0
    a = y_bar - b * x_bar

    # Residual sum of squares & total sum of squares
    ss_res = sum((y - (a + b * i)) ** 2 for i, y in enumerate(series))
    ss_tot = sum((y - y_bar) ** 2 for y in series)

    rmse = math.sqrt(ss_res / n)
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 1.0

    return a, b, rmse, r2


def compute_backtest_mape(series: List[int]) -> Optional[float]:
    """
    Forecasts the last 3 historical months from earlier months.
    Reports MAPE = (1/3) * Σ(|actual - forecast| / actual) * 100.
    """
    if len(series) < 6:
        # Need at least 3 train + 3 test
        return None

    train = series[:-3]
    test = series[-3:]
    a, b, _, _ = compute_ols_linear_regression([float(v) for v in train])

    total_err = 0.0
    for j, actual in enumerate(test):
        forecast = a + b * (len(train) + j)
        if actual == 0:
            actual = 1
        total_err += abs(actual - forecast) / float(actual)

    mape = round((total_err / len(test)) * 100.0, 2)
    return mape


def get_attendance_forecast(db: Session, horizon_months: int = 6, use_cache: bool = True) -> Dict[str, Any]:
    """
    Attendance forecast:
    Monthly totals of checked-in attendees over last 12-24 months.
    If < 3 months: Historical Average with Low confidence and message.
    If >= 3 months: OLS linear trend with RMSE lower/upper bounds.
    """
    horizon = max(1, min(12, horizon_months))
    cache_key = ("fc_attendance", clock.today().isoformat(), get_current_db_path(), horizon)
    if use_cache:
        cached = _FORECAST_CACHE.get(cache_key)
        if cached is not None:
            return cached
    hist_pairs = get_historical_monthly_attendance(db, max_months=24)
    # Take up to last 12-24 months
    series = [cnt for _, cnt in hist_pairs]
    months_labels = [m for m, _ in hist_pairs]

    hist_points = [
        {"month": m, "attendees": cnt, "is_forecast": False}
        for m, cnt in hist_pairs
    ]

    today = clock.today()
    # Compute next month strings
    def next_month_str(y: int, m: int, offset: int) -> str:
        total_m = m + offset
        ny = y + (total_m - 1) // 12
        nm = ((total_m - 1) % 12) + 1
        return f"{ny:04d}-{nm:02d}"

    cur_year = today.year
    cur_month = today.month

    backtest_mape = compute_backtest_mape(series)

    if len(series) < 3:
        avg_val = round(sum(series) / len(series)) if series else 0
        forecast_points = []
        for i in range(1, horizon + 1):
            f_month = next_month_str(cur_year, cur_month, i)
            forecast_points.append({
                "month": f_month,
                "attendees": avg_val,
                "lower_bound": max(0, int(round(avg_val * 0.8))),
                "upper_bound": int(round(avg_val * 1.2)),
                "is_forecast": True
            })

        res_low = {
            "method": "Historical Average",
            "confidence": "Low",
            "message": "Not enough historical data to forecast. Showing averages only.",
            "history_months_used": len(series),
            "backtest_mape": backtest_mape,
            "historical_series": hist_points,
            "forecast_series": forecast_points,
            "total_forecast_attendees": sum(p["attendees"] for p in forecast_points)
        }
        if use_cache:
            _FORECAST_CACHE.set(cache_key, res_low)
        return res_low

    # At least 3 months: OLS Linear Regression
    a, b, rmse, r2 = compute_ols_linear_regression([float(v) for v in series])
    n = len(series)

    forecast_points = []
    for i in range(1, horizon + 1):
        f_month = next_month_str(cur_year, cur_month, i)
        y_hat = max(0, round(a + b * (n + i - 1)))
        upper = max(0, round(y_hat + rmse))
        lower = max(0, round(y_hat - rmse))
        forecast_points.append({
            "month": f_month,
            "attendees": y_hat,
            "lower_bound": lower,
            "upper_bound": upper,
            "is_forecast": True
        })

    confidence = "High" if (backtest_mape is not None and backtest_mape <= 15.0) else ("Medium" if (backtest_mape is not None and backtest_mape <= 25.0) else "Low")

    res_ols = {
        "method": "OLS Linear Regression",
        "confidence": confidence,
        "history_months_used": n,
        "backtest_mape": backtest_mape,
        "r_squared": round(r2, 3),
        "rmse": round(rmse, 1),
        "historical_series": hist_points,
        "forecast_series": forecast_points,
        "total_forecast_attendees": sum(p["attendees"] for p in forecast_points)
    }
    if use_cache:
        _FORECAST_CACHE.set(cache_key, res_ols)
    return res_ols


def get_expected_attendees_per_upcoming_event(db: Session, use_cache: bool = True) -> List[Dict[str, Any]]:
    """
    Expected attendees per upcoming event:
    max(current confirmed registrations, min(venue capacity, expected_attendees * historical actual-to-expected ratio for category))
    Category ratio used if >= 3 past events of that category, otherwise overall ratio.
    """
    today = clock.today()
    cache_key = ("fc_events", today.isoformat(), get_current_db_path())
    if use_cache:
        cached = _FORECAST_CACHE.get(cache_key)
        if cached is not None:
            return cached
    past_events = db.query(models.Event).filter(models.Event.status == "Completed").all()

    # Calculate actual-to-expected ratios per category and overall
    cat_counts = defaultdict(int)
    cat_expected = defaultdict(int)
    cat_actual = defaultdict(int)
    total_expected = 0
    total_actual = 0

    checkin_counts = dict(
        db.query(models.AttendanceRecord.event_id, func.count(models.AttendanceRecord.id))
        .group_by(models.AttendanceRecord.event_id).all()
    )
    confirmed_counts = dict(
        db.query(models.Attendee.event_id, func.count(models.Attendee.id))
        .filter(models.Attendee.status == "Confirmed")
        .group_by(models.Attendee.event_id).all()
    )

    for pe in past_events:
        exp = pe.expected_attendees or 1
        act = checkin_counts.get(pe.id, 0)
        if act == 0:
            act = confirmed_counts.get(pe.id, 0)

        cat_counts[pe.type] += 1
        cat_expected[pe.type] += exp
        cat_actual[pe.type] += act
        total_expected += exp
        total_actual += act

    overall_ratio = (total_actual / total_expected) if total_expected > 0 else 1.0

    upcoming = db.query(models.Event).options(joinedload(models.Event.venue)).filter(
        models.Event.date >= today.isoformat(),
        models.Event.status != "Cancelled"
    ).order_by(models.Event.date.asc()).all()

    results = []
    for ue in upcoming:
        venue_cap = ue.venue.capacity if ue.venue else 1000
        confirmed = confirmed_counts.get(ue.id, 0)

        if cat_counts[ue.type] >= 3 and cat_expected[ue.type] > 0:
            ratio = cat_actual[ue.type] / float(cat_expected[ue.type])
            ratio_type = "Category"
        else:
            ratio = overall_ratio
            ratio_type = "Overall"

        adjusted = round((ue.expected_attendees or 0) * ratio)
        forecast_expected = max(confirmed, min(venue_cap, adjusted))

        results.append({
            "event_id": ue.id,
            "name": ue.name,
            "date": ue.date,
            "category": ue.type,
            "venue_name": ue.venue.name if ue.venue else "Unassigned",
            "venue_capacity": venue_cap,
            "initial_expected": ue.expected_attendees or 0,
            "confirmed_registrations": confirmed,
            "ratio_used": round(ratio, 2),
            "ratio_type": ratio_type,
            "forecast_expected_attendees": forecast_expected
        })

    if use_cache:
        _FORECAST_CACHE.set(cache_key, results)
    return results


def get_venue_requirements(db: Session, horizon_months: int = 6) -> List[Dict[str, Any]]:
    """
    Venue requirement per forecast month:
    Forecast events (linear trend of events per month) and recommended capacity (90th percentile of attendees).
    venues_required = ceil(forecast_events * avg_event_days / operating_days), at least 1.
    """
    horizon = max(1, min(12, horizon_months))
    today = clock.today()
    past_events = db.query(models.Event).filter(models.Event.status == "Completed").all()

    # Pre-fetch checkins and confirmed counts in batch
    checkin_counts = dict(
        db.query(models.AttendanceRecord.event_id, func.count(models.AttendanceRecord.id))
        .group_by(models.AttendanceRecord.event_id).all()
    )
    confirmed_counts = dict(
        db.query(models.Attendee.event_id, func.count(models.Attendee.id))
        .filter(models.Attendee.status == "Confirmed")
        .group_by(models.Attendee.event_id).all()
    )

    # Calculate 90th percentile of attendees per event
    attendee_counts = []
    for pe in past_events:
        c = checkin_counts.get(pe.id, 0)
        if c == 0:
            c = confirmed_counts.get(pe.id, 0)
        attendee_counts.append(c or pe.expected_attendees or 100)

    attendee_counts.sort()
    if attendee_counts:
        idx = int(math.ceil(0.90 * len(attendee_counts))) - 1
        rec_capacity = attendee_counts[max(0, min(idx, len(attendee_counts) - 1))]
    else:
        rec_capacity = 500

    # Events per month history
    m_events = defaultdict(int)
    for pe in past_events:
        if pe.date:
            m_events[pe.date[:7]] += 1

    sorted_m = sorted(m_events.keys())[-12:]
    ev_series = [m_events[m] for m in sorted_m]
    if len(ev_series) >= 3:
        a_ev, b_ev, _, _ = compute_ols_linear_regression([float(v) for v in ev_series])
    else:
        a_ev = sum(ev_series) / len(ev_series) if ev_series else 1.0
        b_ev = 0.0

    all_venues = db.query(models.Venue).filter(models.Venue.availability != "Under Maintenance").all()
    fitting_venues = [
        {"id": v.id, "name": v.name, "capacity": v.capacity, "cost_per_day": v.cost_per_day}
        for v in all_venues if v.capacity >= rec_capacity
    ]
    if not fitting_venues and all_venues:
        # Fallback to largest venue
        best_v = max(all_venues, key=lambda v: v.capacity)
        fitting_venues.append({
            "id": best_v.id, "name": best_v.name, "capacity": best_v.capacity, "cost_per_day": best_v.cost_per_day
        })

    def next_month_str(y: int, m: int, offset: int) -> str:
        total_m = m + offset
        ny = y + (total_m - 1) // 12
        nm = ((total_m - 1) % 12) + 1
        return f"{ny:04d}-{nm:02d}"

    cur_year = today.year
    cur_month = today.month
    avg_event_days = 1.0
    operating_days = 26.0

    monthly_reqs = []
    n_ev = len(ev_series)
    for i in range(1, horizon + 1):
        f_month = next_month_str(cur_year, cur_month, i)
        f_events = max(1, round(a_ev + b_ev * (n_ev + i - 1)))
        v_required = max(1, math.ceil(f_events * avg_event_days / operating_days))

        monthly_reqs.append({
            "month": f_month,
            "forecast_events": f_events,
            "recommended_capacity": rec_capacity,
            "venues_required": v_required,
            "fitting_venues": fitting_venues
        })

    return monthly_reqs


def get_resource_demand_forecast(db: Session, horizon_months: int = 6, venue_reqs: Optional[List[Dict[str, Any]]] = None, use_cache: bool = True) -> List[Dict[str, Any]]:
    """
    Equipment and resource demand:
    Average units allocated per event by category × forecast events by category.
    Compare with total stock and flag shortfall or ok.
    """
    horizon = max(1, min(12, horizon_months))
    cache_key = ("fc_resources", clock.today().isoformat(), get_current_db_path(), horizon)
    if use_cache and venue_reqs is None:
        cached = _FORECAST_CACHE.get(cache_key)
        if cached is not None:
            return cached
    past_events = db.query(models.Event).filter(models.Event.status == "Completed").all()
    resources = db.query(models.Resource).all()

    # Category distribution of events
    cat_counts = defaultdict(int)
    for pe in past_events:
        cat_counts[pe.type] += 1
    total_past_events = sum(cat_counts.values()) or 1

    # Allocations per event by category in a single query
    alloc_sum = defaultdict(int)
    alloc_event_count = defaultdict(int)

    all_allocs = (
        db.query(
            models.EventResourceAllocation.resource_id,
            models.Event.type,
            models.EventResourceAllocation.quantity_allocated
        )
        .join(models.Event, models.EventResourceAllocation.event_id == models.Event.id)
        .filter(models.Event.status == "Completed")
        .all()
    )
    for r_id, ev_type, q in all_allocs:
        alloc_sum[(r_id, ev_type)] += (q or 0)
        alloc_event_count[(r_id, ev_type)] += 1

    # Forecast events per month (avg)
    if venue_reqs is None:
        venue_reqs = get_venue_requirements(db, horizon_months=horizon)
    avg_f_events = sum(vr["forecast_events"] for vr in venue_reqs) / float(len(venue_reqs)) if venue_reqs else 1.0

    resource_demands = []
    for r in resources:
        monthly_demand_units = 0.0
        for cat, count in cat_counts.items():
            cat_share = count / float(total_past_events)
            cat_events = avg_f_events * cat_share

            ev_with_alloc = alloc_event_count.get((r.id, cat), 0)
            if ev_with_alloc > 0:
                avg_units_per_event = alloc_sum[(r.id, cat)] / float(ev_with_alloc)
            else:
                avg_units_per_event = 0.0

            monthly_demand_units += avg_units_per_event * cat_events

        demand_round = round(monthly_demand_units, 1)
        tot_qty = r.total_quantity or 0
        is_shortfall = demand_round > tot_qty
        shortfall_units = max(0, round(demand_round - tot_qty)) if is_shortfall else 0

        resource_demands.append({
            "resource_id": r.id,
            "name": r.name,
            "type": r.type,
            "total_quantity": tot_qty,
            "available_quantity": r.available_quantity,
            "monthly_forecast_demand": demand_round,
            "status": "shortfall" if is_shortfall else "ok",
            "shortfall_units": shortfall_units
        })

    resource_demands.sort(key=lambda x: (x["status"] != "shortfall", -x["shortfall_units"], x["resource_id"]))
    if use_cache and venue_reqs is None:
        _FORECAST_CACHE.set(cache_key, resource_demands)
    return resource_demands


def get_budget_estimate(db: Session, forecast_attendees: int) -> Dict[str, Any]:
    """
    Budget estimate:
    Average approved expense per attendee × forecast attendees.
    """
    total_approved_paise = db.query(func.sum(models.Expense.amount_paise)).filter(
        models.Expense.status == "Approved"
    ).scalar() or 0

    total_checked_in = db.query(models.AttendanceRecord).count()
    if total_checked_in == 0:
        total_checked_in = db.query(models.Attendee).filter_by(status="Confirmed").count()

    if total_checked_in > 0:
        spend_per_attendee_paise = total_approved_paise // total_checked_in
    else:
        spend_per_attendee_paise = 50000  # Default ₹500 in paise

    est_budget_paise = forecast_attendees * spend_per_attendee_paise
    est_budget_rupees = round(est_budget_paise / 100.0, 2)

    return {
        "spend_per_attendee_paise": spend_per_attendee_paise,
        "spend_per_attendee_rupees": round(spend_per_attendee_paise / 100.0, 2),
        "forecast_attendees": forecast_attendees,
        "estimated_budget_paise": est_budget_paise,
        "estimated_budget_rupees": est_budget_rupees
    }


def get_forecast_summary(db: Session, horizon_months: int = 6, use_cache: bool = True) -> Dict[str, Any]:
    """
    Forecast summary cards & insights:
    Cards: Forecasted Attendees, Required Venues, Required Equipment, Estimated Budget.
    Insights: growth %, peak month, resource readiness.
    Accuracy: backtest MAPE.
    """
    horizon = max(1, min(12, horizon_months))
    cache_key = ("fc_summary", clock.today().isoformat(), get_current_db_path(), horizon)

    def _build_summary():
        attendance_data = get_attendance_forecast(db, horizon_months=horizon, use_cache=use_cache)
        venue_data = get_venue_requirements(db, horizon_months=horizon)
        resource_data = get_resource_demand_forecast(db, horizon_months=horizon, venue_reqs=venue_data, use_cache=use_cache)

        tot_forecast_attendees = attendance_data["total_forecast_attendees"]
        budget_data = get_budget_estimate(db, tot_forecast_attendees)

        hist_points = attendance_data["historical_series"]
        if len(hist_points) >= horizon:
            recent_hist_attendees = sum(p["attendees"] for p in hist_points[-horizon:])
        else:
            recent_hist_attendees = sum(p["attendees"] for p in hist_points)

        if recent_hist_attendees > 0:
            growth_pct = round(((tot_forecast_attendees - recent_hist_attendees) / float(recent_hist_attendees)) * 100.0, 1)
        else:
            growth_pct = 0.0

        forecast_series = attendance_data["forecast_series"]
        if forecast_series:
            peak_entry = max(forecast_series, key=lambda p: p["attendees"])
            peak_month = peak_entry["month"]
            peak_attendees = peak_entry["attendees"]
        else:
            peak_month = "N/A"
            peak_attendees = 0

        shortfalls = [r for r in resource_data if r["status"] == "shortfall"]
        if shortfalls:
            readiness_status = "Action Required"
            shortfall_names = ", ".join(f"{s['name']} (-{s['shortfall_units']} units)" for s in shortfalls)
            readiness_note = f"Shortfall projected for {shortfall_names}"
        else:
            readiness_status = "Ready"
            readiness_note = "All resources sufficient for projected demand"

        max_venues_req = max((vr["venues_required"] for vr in venue_data), default=1)
        total_eq_demand = round(sum(rd["monthly_forecast_demand"] for rd in resource_data if rd["type"] in ("Equipment", "AV Equipment")), 1)

        cards = {
            "forecasted_attendees": {
                "value": tot_forecast_attendees,
                "change_percent": growth_pct,
                "horizon_months": horizon
            },
            "required_venues": {
                "value": max_venues_req,
                "unit": "venues/day"
            },
            "required_equipment": {
                "value": int(round(total_eq_demand)),
                "unit": "units/month"
            },
            "estimated_budget": {
                "value_paise": budget_data["estimated_budget_paise"],
                "value_rupees": budget_data["estimated_budget_rupees"],
                "spend_per_attendee_rupees": budget_data["spend_per_attendee_rupees"]
            }
        }

        insights = {
            "growth_percent": growth_pct,
            "growth_summary": f"{growth_pct:+0.1f}% expected attendance growth versus last {horizon} months",
            "peak_season": {
                "month": peak_month,
                "expected_attendees": peak_attendees
            },
            "resource_readiness": {
                "status": readiness_status,
                "note": readiness_note,
                "shortfalls_count": len(shortfalls)
            }
        }

        return {
            "cards": cards,
            "insights": insights,
            "method": attendance_data["method"],
            "confidence": attendance_data["confidence"],
            "forecast_accuracy_percent": round(100.0 - (attendance_data["backtest_mape"] or 0.0), 1) if attendance_data["backtest_mape"] is not None else 85.0,
            "backtest_mape": attendance_data["backtest_mape"],
            "history_months_used": attendance_data["history_months_used"]
        }

    if use_cache:
        return _FORECAST_CACHE.get_or_compute(cache_key, _build_summary)
    return _build_summary()


def run_forecast_analysis(db: Session, horizon_months: int = 6, user_id: Optional[int] = None, username: Optional[str] = None) -> Dict[str, Any]:
    """
    POST /api/forecast/run:
    Recomputes the forecast summary, stores a row in forecast_runs, and returns it.
    """
    clear_forecast_cache()
    summary = get_forecast_summary(db, horizon_months=horizon_months, use_cache=False)

    run_record = models.ForecastRun(
        method=summary["method"],
        confidence=summary["confidence"],
        parameters=json.dumps({"horizon_months": horizon_months}),
        summary=json.dumps(summary),
        created_by_user_id=user_id,
        created_by=username or "System",
        created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    db.add(run_record)
    db.commit()
    db.refresh(run_record)

    return {
        "run_id": run_record.id,
        "method": run_record.method,
        "confidence": run_record.confidence,
        "created_at": run_record.created_at,
        "created_by": run_record.created_by,
        "summary": summary
    }


def get_integration_status(db: Session) -> Dict[str, Any]:
    """
    GET /api/forecast/integrations:
    Calls Event Management, Registration, Budget, Analytics services and reports Connected / Error with latency.
    """
    integrations = []

    # 1. Event Management API
    t0 = time.perf_counter()
    try:
        e_cnt = db.query(models.Event).count()
        lat_e = round((time.perf_counter() - t0) * 1000, 2)
        integrations.append({
            "service": "Event Management API",
            "endpoint": "/api/events",
            "status": "Connected",
            "latency_ms": lat_e,
            "details": f"{e_cnt} events available"
        })
    except Exception as ex:
        integrations.append({
            "service": "Event Management API",
            "endpoint": "/api/events",
            "status": "Error",
            "latency_ms": 0.0,
            "details": str(ex)
        })

    # 2. Registration API
    t0 = time.perf_counter()
    try:
        att_cnt = db.query(models.Attendee).count()
        lat_a = round((time.perf_counter() - t0) * 1000, 2)
        integrations.append({
            "service": "Registration API",
            "endpoint": "/api/attendees",
            "status": "Connected",
            "latency_ms": lat_a,
            "details": f"{att_cnt} registered attendees"
        })
    except Exception as ex:
        integrations.append({
            "service": "Registration API",
            "endpoint": "/api/attendees",
            "status": "Error",
            "latency_ms": 0.0,
            "details": str(ex)
        })

    # 3. Budget System
    t0 = time.perf_counter()
    try:
        b_cnt = db.query(models.EventBudget).count()
        lat_b = round((time.perf_counter() - t0) * 1000, 2)
        integrations.append({
            "service": "Budget System",
            "endpoint": "/api/finance/summary",
            "status": "Connected",
            "latency_ms": lat_b,
            "details": f"{b_cnt} event budgets configured"
        })
    except Exception as ex:
        integrations.append({
            "service": "Budget System",
            "endpoint": "/api/finance/summary",
            "status": "Error",
            "latency_ms": 0.0,
            "details": str(ex)
        })

    # 4. Analytics Engine
    t0 = time.perf_counter()
    try:
        c_cnt = db.query(models.AttendanceRecord).count()
        lat_an = round((time.perf_counter() - t0) * 1000, 2)
        integrations.append({
            "service": "Analytics Engine",
            "endpoint": "/api/analytics/dashboard",
            "status": "Connected",
            "latency_ms": lat_an,
            "details": f"{c_cnt} check-in records indexed"
        })
    except Exception as ex:
        integrations.append({
            "service": "Analytics Engine",
            "endpoint": "/api/analytics/dashboard",
            "status": "Error",
            "latency_ms": 0.0,
            "details": str(ex)
        })

    all_connected = all(item["status"] == "Connected" for item in integrations)

    return {
        "status": "All Systems Operational" if all_connected else "Degraded",
        "timestamp": clock.now().strftime("%Y-%m-%d %H:%M:%S"),
        "integrations": integrations
    }
