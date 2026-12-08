import math
import datetime
from collections import defaultdict
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, text
from fastapi import HTTPException

import clock
import models
from database import get_current_db_path
from services.cache_utils import TTLCache

_OPT_CACHE = TTLCache(ttl_seconds=30.0)


def clear_optimization_cache():
    """Clears the in-memory optimization cache on write operations."""
    _OPT_CACHE.clear()


def clear_optimization_attendee_cache():
    """Clears attendee-sensitive optimization caches while keeping allocation base metrics warm."""
    _OPT_CACHE.clear_matching(
        lambda k: isinstance(k, tuple) and len(k) > 0 and k[0] in ("opt_summary", "alerts", "opt_suggestions")
    )


def parse_date(date_str: str) -> datetime.date:
    return datetime.date.fromisoformat(date_str)


def parse_time_minutes(time_str: str) -> int:
    parts = time_str.split(":")
    return int(parts[0]) * 60 + int(parts[1])


def event_duration_hours(start_time: str, end_time: str) -> float:
    try:
        s = parse_time_minutes(start_time)
        e = parse_time_minutes(end_time)
        if e <= s:
            return 0.0
        return (e - s) / 60.0
    except Exception:
        return 0.0


def has_time_overlap(s1: str, e1: str, s2: str, e2: str) -> bool:
    try:
        start1 = parse_time_minutes(s1)
        end1 = parse_time_minutes(e1)
        start2 = parse_time_minutes(s2)
        end2 = parse_time_minutes(e2)
        return max(start1, start2) < min(end1, end2)
    except Exception:
        return False


def get_date_window(from_str: Optional[str] = None, to_str: Optional[str] = None):
    """
    Returns (from_date, to_date, days_in_window)
    Defaults to the last 90 days if not provided.
    Validates from_date <= to_date.
    """
    today = clock.today()
    if to_str:
        to_date = parse_date(to_str)
    else:
        to_date = today

    if from_str:
        from_date = parse_date(from_str)
    else:
        from_date = to_date - datetime.timedelta(days=90)

    if from_date > to_date:
        raise HTTPException(
            status_code=400,
            detail="Invalid date range: the start date must be before the end date."
        )

    days_in_window = max(1, (to_date - from_date).days + 1)
    return from_date, to_date, days_in_window


def get_venue_utilization(db: Session, from_date: datetime.date, to_date: datetime.date) -> Dict[str, Any]:
    """
    Operating window: 08:00 to 20:00 (12 hours/day).
    Venue utilization = booked hours ÷ (12 × days in window) per venue; overall = average.
    """
    days = max(1, (to_date - from_date).days + 1)
    total_operating_hours = 12.0 * days
    from_iso = from_date.isoformat()
    to_iso = to_date.isoformat()

    venues = db.query(models.Venue).all()
    events_in_window = db.query(models.Event).filter(
        models.Event.venue_id.isnot(None),
        models.Event.date >= from_iso,
        models.Event.date <= to_iso,
        models.Event.status != "Cancelled"
    ).all()
    events_by_venue = defaultdict(list)
    for ev in events_in_window:
        events_by_venue[ev.venue_id].append(ev)

    venue_results = []
    total_util_sum = 0.0

    for v in venues:
        events = events_by_venue.get(v.id, [])

        booked_hours = sum(event_duration_hours(e.start_time, e.end_time) for e in events)
        util_pct = min(100.0, round((booked_hours / total_operating_hours) * 100.0, 1)) if total_operating_hours > 0 else 0.0

        venue_results.append({
            "id": v.id,
            "name": v.name,
            "capacity": v.capacity,
            "cost_per_day": v.cost_per_day,
            "booked_hours": round(booked_hours, 1),
            "total_operating_hours": round(total_operating_hours, 1),
            "utilization_percent": util_pct,
            "events_count": len(events)
        })
        total_util_sum += util_pct

    overall_venue_util = round(total_util_sum / len(venues), 1) if venues else 0.0

    return {
        "venues": venue_results,
        "overall_utilization_percent": overall_venue_util,
        "days_in_window": days
    }


def get_resource_group(res_type: str) -> str:
    t = (res_type or "").strip().lower()
    if "staff" in t:
        return "Staff"
    elif "transport" in t or "bus" in t:
        return "Transport"
    else:
        return "Equipment"


def get_resource_utilization(db: Session, from_date: datetime.date, to_date: datetime.date) -> Dict[str, Any]:
    """
    Resource utilization = Σ(quantity allocated × event hours) ÷ (total quantity × 12 × days).
    Groups: Venues, Equipment, Staff, Transport.
    """
    days = max(1, (to_date - from_date).days + 1)
    denom_hours_per_unit = 12.0 * days
    from_iso = from_date.isoformat()
    to_iso = to_date.isoformat()

    # Get venue stats first for the Venues card
    venue_stats = get_venue_utilization(db, from_date, to_date)

    resources = db.query(models.Resource).all()

    # Aggregate by groups
    groups = {
        "Venues": {
            "name": "Venues",
            "utilization_percent": venue_stats["overall_utilization_percent"],
            "total_units": len(venue_stats["venues"]),
            "allocated_units": sum(1 for v in venue_stats["venues"] if v["booked_hours"] > 0)
        },
        "Equipment": {
            "name": "Equipment",
            "total_capacity_hours": 0.0,
            "total_used_hours": 0.0,
            "total_units": 0,
            "allocated_units": 0
        },
        "Staff": {
            "name": "Staff",
            "total_capacity_hours": 0.0,
            "total_used_hours": 0.0,
            "total_units": 0,
            "allocated_units": 0
        },
        "Transport": {
            "name": "Transport",
            "total_capacity_hours": 0.0,
            "total_used_hours": 0.0,
            "total_units": 0,
            "allocated_units": 0
        }
    }

    resource_details = []
    all_allocs = db.query(models.EventResourceAllocation).options(
        joinedload(models.EventResourceAllocation.event)
    ).join(models.Event).filter(
        models.Event.date >= from_iso,
        models.Event.date <= to_iso,
        models.Event.status != "Cancelled"
    ).all()
    allocs_by_resource = defaultdict(list)
    for a in all_allocs:
        allocs_by_resource[a.resource_id].append(a)

    for r in resources:
        grp_name = get_resource_group(r.type)
        allocations = allocs_by_resource.get(r.id, [])

        used_hours = 0.0
        for a in allocations:
            evt_hours = event_duration_hours(a.event.start_time, a.event.end_time)
            used_hours += (a.quantity_allocated or 0) * evt_hours

        capacity_hours = (r.total_quantity or 0) * denom_hours_per_unit
        util_pct = min(100.0, round((used_hours / capacity_hours) * 100.0, 1)) if capacity_hours > 0 else 0.0

        if grp_name in groups:
            groups[grp_name]["total_capacity_hours"] += capacity_hours
            groups[grp_name]["total_used_hours"] += used_hours
            groups[grp_name]["total_units"] += (r.total_quantity or 0)
            groups[grp_name]["allocated_units"] += sum(a.quantity_allocated or 0 for a in allocations)

        resource_details.append({
            "id": r.id,
            "name": r.name,
            "type": r.type,
            "group": grp_name,
            "total_quantity": r.total_quantity,
            "available_quantity": r.available_quantity,
            "allocated_in_window": len(allocations),
            "used_hours": round(used_hours, 1),
            "utilization_percent": util_pct
        })

    # Finalize percentage for Equipment, Staff, Transport
    for key in ["Equipment", "Staff", "Transport"]:
        cap = groups[key]["total_capacity_hours"]
        used = groups[key]["total_used_hours"]
        pct = min(100.0, round((used / cap) * 100.0, 1)) if cap > 0 else 0.0
        groups[key]["utilization_percent"] = pct
        del groups[key]["total_capacity_hours"]
        del groups[key]["total_used_hours"]

    cards = [
        groups["Venues"],
        groups["Equipment"],
        groups["Staff"],
        groups["Transport"]
    ]

    return {
        "cards": cards,
        "resources": resource_details,
        "days_in_window": days
    }


def get_unused_resources(db: Session, from_date: datetime.date, to_date: datetime.date) -> List[Dict[str, Any]]:
    """
    Unused resources: resources with no allocation in the window (list name, idle units).
    """
    from_iso = from_date.isoformat()
    to_iso = to_date.isoformat()

    resources = db.query(models.Resource).all()
    used_resource_ids = {
        row[0]
        for row in db.query(models.EventResourceAllocation.resource_id).join(models.Event).filter(
            models.Event.date >= from_iso,
            models.Event.date <= to_iso,
            models.Event.status != "Cancelled"
        ).distinct().all()
    }
    unused = []

    for r in resources:
        if r.id not in used_resource_ids:
            unused.append({
                "id": r.id,
                "name": r.name,
                "type": r.type,
                "total_quantity": r.total_quantity,
                "available_quantity": r.available_quantity,
                "idle_units": r.total_quantity
            })

    return unused


def get_optimization_alerts(
    db: Session,
    from_date: datetime.date,
    to_date: datetime.date,
    precomputed_res_util: Optional[Dict[str, Any]] = None,
    precomputed_unused: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Severity critical, warning, info:
    - critical: venue demand above capacity (event expected attendees or registrations > capacity)
    - warning:
        - venue fill at 95% or more
        - equipment with 2 or fewer available units or 20% or less of total
        - group utilization at 85% or more
    - info: unused resources
    """
    alerts = []
    today = clock.today()
    from_iso = from_date.isoformat()
    to_iso = to_date.isoformat()
    cache_key = ("alerts", clock.today().isoformat(), get_current_db_path(), from_iso, to_iso)
    if precomputed_res_util is None and precomputed_unused is None:
        cached = _OPT_CACHE.get(cache_key)
        if cached is not None:
            return cached

    # 1. Critical & Warning for upcoming events / venue fill (fast raw SQL, zero ORM hydration)
    today_iso = today.isoformat()
    ev_rows = db.execute(
        text(
            "SELECT e.id, e.name, e.expected_attendees, v.id, v.name, v.capacity, "
            "COALESCE((SELECT COUNT(*) FROM attendees a WHERE a.event_id = e.id AND a.status = 'Confirmed'), 0) "
            "FROM events e LEFT JOIN venues v ON v.id = e.venue_id "
            "WHERE e.date >= :today_iso AND e.status != 'Cancelled'"
        ),
        {"today_iso": today_iso},
    ).fetchall()

    for ev_id, ev_name, ev_exp, v_id, v_name, v_cap_raw, reg_count in ev_rows:
        if v_id is None:
            continue
        v_cap = v_cap_raw or 1
        demand = max(ev_exp or 0, int(reg_count or 0))

        if demand > v_cap:
            alerts.append({
                "severity": "critical",
                "type": "venue_overbooked",
                "title": f"{v_name} Overbooked",
                "message": f"{v_name} Overbooked: Requested {demand}, Capacity {v_cap} for {ev_name}",
                "event_id": ev_id,
                "venue_id": v_id
            })
        elif (demand / v_cap) >= 0.95:
            fill_pct = round((demand / v_cap) * 100, 1)
            alerts.append({
                "severity": "warning",
                "type": "venue_near_capacity",
                "title": f"{v_name} Near Capacity",
                "message": f"{v_name} near capacity: {demand}/{v_cap} ({fill_pct}%) for {ev_name}",
                "event_id": ev_id,
                "venue_id": v_id
            })

    # 2. Resource stock warnings (Equipment with <= 2 units or <= 20% total)
    res_rows = db.execute(
        text("SELECT id, name, type, total_quantity, available_quantity FROM resources")
    ).fetchall()
    for r_id, r_name, r_type, r_tot, r_avail in res_rows:
        grp = get_resource_group(r_type)
        if grp == "Equipment":
            avail = r_avail or 0
            tot = r_tot or 1
            pct = (avail / tot) * 100.0
            if avail <= 2 or pct <= 20.0:
                alerts.append({
                    "severity": "warning",
                    "type": "low_resource_stock",
                    "title": f"{r_name} Low Stock",
                    "message": f"{r_name} Low: only {avail} units available ({round(pct, 1)}% of total)",
                    "resource_id": r_id
                })

    # 3. Group utilization >= 85%
    res_util = precomputed_res_util if precomputed_res_util is not None else get_resource_utilization(db, from_date, to_date)
    for card in res_util["cards"]:
        if card["utilization_percent"] >= 85.0:
            alerts.append({
                "severity": "warning",
                "type": "high_group_utilization",
                "title": f"High {card['name']} Utilization",
                "message": f"{card['name']} high utilization: {card['utilization_percent']}% in operating window",
                "group": card["name"]
            })

    # 4. Info alerts: Unused resources
    unused = precomputed_unused if precomputed_unused is not None else get_unused_resources(db, from_date, to_date)
    if unused:
        names = ", ".join(u["name"] for u in unused[:3])
        if len(unused) > 3:
            names += f" and {len(unused) - 3} more"
        alerts.append({
            "severity": "info",
            "type": "unused_resources",
            "title": "Unused Resources Detected",
            "message": f"Unused Resources: {len(unused)} resources with no allocations in window ({names})",
            "count": len(unused),
            "items": [u["name"] for u in unused]
        })

    if precomputed_res_util is None and precomputed_unused is None:
        _OPT_CACHE.set(cache_key, alerts)
    return alerts


def get_optimization_summary(
    db: Session,
    from_date: datetime.date,
    to_date: datetime.date,
    days: int
) -> Dict[str, Any]:
    """Cached 30s wrapper combining cards, unused resources, alerts, and suggestions."""
    cache_key = (
        "opt_summary",
        clock.today().isoformat(),
        get_current_db_path(),
        from_date.isoformat(),
        to_date.isoformat(),
    )
    def _build_opt_summary():
        base_key = ("opt_base", clock.today().isoformat(), get_current_db_path(), from_date.isoformat(), to_date.isoformat())
        base_data = _OPT_CACHE.get_or_compute(
            base_key,
            lambda: {
                "res_util": get_resource_utilization(db, from_date, to_date),
                "unused": get_unused_resources(db, from_date, to_date),
            },
        )
        res_util = base_data["res_util"]
        unused = base_data["unused"]
        alerts = get_optimization_alerts(
            db, from_date, to_date, precomputed_res_util=res_util, precomputed_unused=unused
        )
        suggestions_data = get_right_sizing_suggestions(db)

        return {
            "cards": res_util["cards"],
            "unused_resources_count": len(unused),
            "unused_resources": unused,
            "alerts_count": len(alerts),
            "alerts_by_severity": {
                "critical": sum(1 for a in alerts if a["severity"] == "critical"),
                "warning": sum(1 for a in alerts if a["severity"] == "warning"),
                "info": sum(1 for a in alerts if a["severity"] == "info")
            },
            "optimization_result": {
                "improvement_percent": suggestions_data["optimization_result_percent"],
                "message": suggestions_data["message"]
            },
            "days_in_window": days,
            "from": from_date.isoformat(),
            "to": to_date.isoformat()
        }

    return _OPT_CACHE.get_or_compute(cache_key, _build_opt_summary)


def find_resource_conflict(db: Session, date: str, start: str, end: str, resource_id: int, exclude_event_id: Optional[int] = None):
    """Reuse exact same conflict logic as main.py."""
    allocs = db.query(models.EventResourceAllocation).filter(
        models.EventResourceAllocation.resource_id == resource_id
    ).all()
    for a in allocs:
        other = a.event
        if not other or other.id == exclude_event_id or other.status == "Cancelled":
            continue
        if other.date == date and has_time_overlap(start, end, other.start_time, other.end_time):
            return a
    return None


def recommend_resources(
    db: Session,
    date: str,
    start_time: str,
    end_time: str,
    expected_attendees: int,
    requested_resources: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Recommendation algorithm (3.6):
    - Venue candidates: not under Maintenance, capacity >= attendees, no overlapping event.
      Score = 0.5 * fit + 0.3 * cost + 0.2 * balance
      where fit = 1 - |fill - 0.75| / 0.75 (clamped 0..1),
            cost = 1 - venue_cost / max_venue_cost,
            balance = 1 - venue_utilization / 100.
      Ties broken deterministically by venue id.
      Plain-language reasons. If none fits, return next 3 free slots in next 3 days.
    - Resources:
      Available ONLY if it satisfies EXACTLY the same rules as POST /api/check-resource.
      Return matches, available units, and substitutes of the same type when short.
    """
    # 1. Venue recommendations
    all_venues = db.query(models.Venue).all()
    max_venue_cost = max((v.cost_per_day or 1.0) for v in all_venues) if all_venues else 1.0

    today = clock.today()
    from_date = today - datetime.timedelta(days=90)
    venue_util_map = {
        v["id"]: v["utilization_percent"]
        for v in get_venue_utilization(db, from_date, today)["venues"]
    }

    candidates = []
    for v in all_venues:
        if v.availability == "Under Maintenance":
            continue
        if v.capacity < expected_attendees:
            continue

        # Check conflict with existing non-cancelled events on that date/time
        conflict_event = db.query(models.Event).filter(
            models.Event.venue_id == v.id,
            models.Event.date == date,
            models.Event.status != "Cancelled"
        ).all()

        has_conflict = any(has_time_overlap(start_time, end_time, e.start_time, e.end_time) for e in conflict_event)
        if has_conflict:
            continue

        fill = expected_attendees / float(v.capacity) if v.capacity > 0 else 0.0
        fit = max(0.0, min(1.0, 1.0 - abs(fill - 0.75) / 0.75))
        cost_ratio = (v.cost_per_day or 0.0) / max_venue_cost if max_venue_cost > 0 else 0.0
        cost = max(0.0, 1.0 - cost_ratio)
        v_util = venue_util_map.get(v.id, 0.0)
        balance = max(0.0, 1.0 - (v_util / 100.0))

        score = round(0.5 * fit + 0.3 * cost + 0.2 * balance, 4)
        pct_full = int(round(fill * 100))
        pct_used = int(round(v_util))
        cost_str = f"₹{int(v.cost_per_day):,}"

        reason = (
            f"Fits {expected_attendees} guests at {pct_full}% full, "
            f"free {start_time} to {end_time}, {cost_str} per day, used {pct_used}% this quarter"
        )

        candidates.append({
            "venue_id": v.id,
            "name": v.name,
            "capacity": v.capacity,
            "cost_per_day": v.cost_per_day,
            "fill_percent": pct_full,
            "quarterly_utilization_percent": pct_used,
            "score": score,
            "reason": reason
        })

    # Sort deterministically: highest score first, ties broken by id
    candidates.sort(key=lambda c: (-c["score"], c["venue_id"]))

    next_available_slots = []
    if not candidates:
        # Generate next 3 free slots in next 3 days
        req_date = parse_date(date)
        standard_slots = [("09:00", "13:00"), ("14:00", "18:00"), ("10:00", "16:00")]
        found = 0
        for day_offset in range(1, 4):
            if found >= 3:
                break
            slot_date = (req_date + datetime.timedelta(days=day_offset)).isoformat()
            for v in all_venues:
                if v.availability == "Under Maintenance" or v.capacity < expected_attendees:
                    continue
                for st, et in standard_slots:
                    evts = db.query(models.Event).filter(
                        models.Event.venue_id == v.id,
                        models.Event.date == slot_date,
                        models.Event.status != "Cancelled"
                    ).all()
                    if not any(has_time_overlap(st, et, e.start_time, e.end_time) for e in evts):
                        next_available_slots.append({
                            "venue_id": v.id,
                            "venue_name": v.name,
                            "date": slot_date,
                            "start_time": st,
                            "end_time": et,
                            "capacity": v.capacity
                        })
                        found += 1
                        if found >= 3:
                            break
                if found >= 3:
                    break

    # 2. Resource recommendations & availability checks
    resource_recommendations = []
    if requested_resources:
        all_res = db.query(models.Resource).all()
        res_by_name = {r.name.lower(): r for r in all_res}
        res_by_type = {}
        for r in all_res:
            res_by_type.setdefault(r.type.lower(), []).append(r)

        for req in requested_resources:
            req_name = str(req.get("name") or "").strip().lower()
            req_type = str(req.get("type") or "").strip().lower()
            qty = int(req.get("quantity") or 1)

            # Match resource by name or type
            matched_resource = res_by_name.get(req_name)
            if not matched_resource and req_type in res_by_type:
                matched_resource = res_by_type[req_type][0]

            if not matched_resource:
                resource_recommendations.append({
                    "requested": req,
                    "matched": False,
                    "available": False,
                    "message": "No matching resource found."
                })
                continue

            r = matched_resource
            conflict = find_resource_conflict(db, date, start_time, end_time, r.id)
            has_conf = conflict is not None
            has_stock = qty <= (r.available_quantity or 0)
            is_avail = (not has_conf) and has_stock

            if has_conf:
                status_msg = f"{r.name} already allocated during this period."
            elif not has_stock:
                status_msg = f"Cannot allocate {qty} units. Only {r.available_quantity} available."
            else:
                status_msg = f"{r.name} available: {r.available_quantity} units free."

            # Find substitutes of same type if not available or short
            substitutes = []
            if not is_avail:
                for candidate_sub in all_res:
                    if candidate_sub.id != r.id and candidate_sub.type == r.type:
                        sub_conf = find_resource_conflict(db, date, start_time, end_time, candidate_sub.id)
                        if not sub_conf and candidate_sub.available_quantity >= qty:
                            substitutes.append({
                                "id": candidate_sub.id,
                                "name": candidate_sub.name,
                                "type": candidate_sub.type,
                                "available_quantity": candidate_sub.available_quantity
                            })

            substitutes.sort(key=lambda s: s["id"])

            resource_recommendations.append({
                "requested": req,
                "matched": True,
                "resource_id": r.id,
                "name": r.name,
                "type": r.type,
                "requested_quantity": qty,
                "available_quantity": r.available_quantity,
                "conflict": has_conf,
                "available": is_avail,
                "message": status_msg,
                "substitutes": substitutes
            })

    return {
        "ranked_venues": candidates,
        "next_available_slots": next_available_slots,
        "resource_recommendations": resource_recommendations
    }


def get_right_sizing_suggestions(db: Session) -> Dict[str, Any]:
    """
    Right-sizing suggestions:
    Looks at upcoming events whose venue fill is below 40% or above 95%
    and suggests a free, better-fitting venue with the new fill rate and the cost difference.
    "Optimization result" = average venue fill improvement in percentage points.
    """
    today = clock.today()
    cache_key = ("opt_suggestions", today.isoformat(), get_current_db_path())
    cached = _OPT_CACHE.get(cache_key)
    if cached is not None:
        return cached

    today_iso = today.isoformat()
    upcoming_rows = db.execute(
        text(
            "SELECT e.id, e.name, e.date, e.start_time, e.end_time, e.expected_attendees, "
            "v.id, v.name, v.capacity, v.cost_per_day, "
            "COALESCE((SELECT COUNT(*) FROM attendees a WHERE a.event_id = e.id AND a.status = 'Confirmed'), 0) "
            "FROM events e LEFT JOIN venues v ON v.id = e.venue_id "
            "WHERE e.date >= :today_iso AND e.status != 'Cancelled'"
        ),
        {"today_iso": today_iso},
    ).fetchall()

    venue_rows = db.execute(
        text(
            "SELECT id, name, capacity, cost_per_day FROM venues "
            "WHERE availability != 'Under Maintenance'"
        )
    ).fetchall()

    events_by_venue_date = defaultdict(list)
    if upcoming_rows:
        date_rows = db.execute(
            text(
                "SELECT id, venue_id, date, start_time, end_time FROM events "
                "WHERE date >= :today_iso AND status != 'Cancelled' AND venue_id IS NOT NULL"
            ),
            {"today_iso": today_iso},
        ).fetchall()
        for d_id, d_vid, d_date, d_st, d_et in date_rows:
            events_by_venue_date[(d_vid, d_date)].append((d_id, d_st, d_et))

    suggestions = []
    fill_improvements = []

    for evt_id, evt_name, evt_date, evt_st, evt_et, evt_exp, cur_v_id, cur_v_name, cur_v_cap, cur_v_cost, reg_count in upcoming_rows:
        if cur_v_id is None:
            continue
        cur_cap = cur_v_cap or 1
        attendees = max(evt_exp or 0, int(reg_count or 0))
        cur_fill = attendees / float(cur_cap)

        if cur_fill < 0.40 or cur_fill > 0.95:
            best_alt = None
            best_diff = abs(cur_fill - 0.75)

            for alt_id, alt_name, alt_cap, alt_cost in venue_rows:
                if alt_id == cur_v_id or alt_cap < attendees:
                    continue
                conf = [o for o in events_by_venue_date.get((alt_id, evt_date), []) if o[0] != evt_id]
                if any(has_time_overlap(evt_st, evt_et, o[1], o[2]) for o in conf):
                    continue

                alt_fill = attendees / float(alt_cap)
                alt_diff = abs(alt_fill - 0.75)
                if alt_diff < best_diff:
                    best_diff = alt_diff
                    best_alt = (alt_id, alt_name, alt_cap, alt_cost)

            if best_alt:
                alt_id, alt_name, alt_cap, alt_cost = best_alt
                new_fill = attendees / float(alt_cap)
                cur_fill_pct = round(cur_fill * 100, 1)
                new_fill_pct = round(new_fill * 100, 1)
                cost_diff = (alt_cost or 0.0) - (cur_v_cost or 0.0)
                improvement_pp = round(abs(new_fill_pct - cur_fill_pct), 1)
                fill_improvements.append(improvement_pp)

                action = "Downsize" if cur_fill < 0.40 else "Upsize"
                cost_note = f"₹{abs(int(cost_diff)):,} {'saving' if cost_diff < 0 else 'extra'}"

                suggestions.append({
                    "event_id": evt_id,
                    "event_name": evt_name,
                    "date": evt_date,
                    "expected_attendees": attendees,
                    "current_venue": {
                        "id": cur_v_id,
                        "name": cur_v_name,
                        "capacity": cur_v_cap,
                        "cost_per_day": cur_v_cost,
                        "fill_percent": cur_fill_pct
                    },
                    "suggested_venue": {
                        "id": alt_id,
                        "name": alt_name,
                        "capacity": alt_cap,
                        "cost_per_day": alt_cost,
                        "fill_percent": new_fill_pct
                    },
                    "action": action,
                    "fill_improvement_percentage_points": improvement_pp,
                    "cost_difference": cost_diff,
                    "reason": (
                        f"{action} from {cur_v_name} ({cur_fill_pct}% full) to {alt_name} "
                        f"({new_fill_pct}% full) for {attendees} attendees with {cost_note}."
                    )
                })

    avg_improvement = round(sum(fill_improvements) / len(fill_improvements), 1) if fill_improvements else 0.0

    result = {
        "suggestions": suggestions,
        "optimization_result_percent": avg_improvement,
        "message": f"{int(round(avg_improvement))}% improved utilization" if avg_improvement > 0 else "Optimal venue utilization"
    }
    _OPT_CACHE.set(cache_key, result)
    return result


def get_utilization_trend(db: Session, from_date: datetime.date, to_date: datetime.date) -> List[Dict[str, Any]]:
    """
    Monthly utilization trend per group (Venues, Equipment, Staff, Transport).
    Batches window queries cleanly and caches for 30s with write invalidation.
    """
    from_iso = from_date.isoformat()
    to_iso = to_date.isoformat()
    cache_key = ("opt_trend", clock.today().isoformat(), get_current_db_path(), from_iso, to_iso)
    cached = _OPT_CACHE.get(cache_key)
    if cached is not None:
        return cached

    # Find distinct months in window
    months = []
    curr = datetime.date(from_date.year, from_date.month, 1)
    while curr <= to_date:
        months.append(curr.strftime("%Y-%m"))
        if curr.month == 12:
            curr = datetime.date(curr.year + 1, 1, 1)
        else:
            curr = datetime.date(curr.year, curr.month + 1, 1)

    trend = []
    venues = db.query(models.Venue).all()
    resources = db.query(models.Resource).all()

    window_events = db.query(models.Event).filter(
        models.Event.venue_id.isnot(None),
        models.Event.date >= from_iso,
        models.Event.date <= to_iso,
        models.Event.status != "Cancelled"
    ).all()
    events_by_venue_month = defaultdict(list)
    for ev in window_events:
        if ev.date:
            events_by_venue_month[(ev.venue_id, ev.date[:7])].append(ev)

    window_allocs = db.query(models.EventResourceAllocation).options(
        joinedload(models.EventResourceAllocation.event)
    ).join(models.Event).filter(
        models.Event.date >= from_iso,
        models.Event.date <= to_iso,
        models.Event.status != "Cancelled"
    ).all()
    allocs_by_res_month = defaultdict(list)
    for a in window_allocs:
        if a.event and a.event.date:
            allocs_by_res_month[(a.resource_id, a.event.date[:7])].append(a)

    for ym in months:
        m_start = datetime.date.fromisoformat(f"{ym}-01")
        if m_start.month == 12:
            m_end = datetime.date(m_start.year + 1, 1, 1) - datetime.timedelta(days=1)
        else:
            m_end = datetime.date(m_start.year, m_start.month + 1, 1) - datetime.timedelta(days=1)

        win_s = max(from_date, m_start)
        win_e = min(to_date, m_end)
        m_days = max(1, (win_e - win_s).days + 1)
        m_op_hours = 12.0 * m_days
        ws_iso = win_s.isoformat()
        we_iso = win_e.isoformat()

        v_util_sum = 0.0
        for v in venues:
            evts = [
                e for e in events_by_venue_month.get((v.id, ym), [])
                if ws_iso <= e.date <= we_iso
            ]
            b_hrs = sum(event_duration_hours(e.start_time, e.end_time) for e in evts)
            v_util_sum += min(100.0, (b_hrs / m_op_hours) * 100.0) if m_op_hours > 0 else 0.0
        v_pct = round(v_util_sum / len(venues), 1) if venues else 0.0

        group_data = {"Equipment": [0.0, 0.0], "Staff": [0.0, 0.0], "Transport": [0.0, 0.0]}
        for r in resources:
            grp = get_resource_group(r.type)
            allocs = [
                a for a in allocs_by_res_month.get((r.id, ym), [])
                if ws_iso <= a.event.date <= we_iso
            ]
            used_hrs = sum((a.quantity_allocated or 0) * event_duration_hours(a.event.start_time, a.event.end_time) for a in allocs)
            cap_hrs = (r.total_quantity or 0) * m_op_hours
            if grp in group_data:
                group_data[grp][0] += used_hrs
                group_data[grp][1] += cap_hrs

        eq_pct = round((group_data["Equipment"][0] / group_data["Equipment"][1]) * 100.0, 1) if group_data["Equipment"][1] > 0 else 0.0
        st_pct = round((group_data["Staff"][0] / group_data["Staff"][1]) * 100.0, 1) if group_data["Staff"][1] > 0 else 0.0
        tr_pct = round((group_data["Transport"][0] / group_data["Transport"][1]) * 100.0, 1) if group_data["Transport"][1] > 0 else 0.0

        trend.append({
            "month": ym,
            "venues_utilization": v_pct,
            "equipment_utilization": eq_pct,
            "staff_utilization": st_pct,
            "transport_utilization": tr_pct
        })

    _OPT_CACHE.set(cache_key, trend)
    return trend
