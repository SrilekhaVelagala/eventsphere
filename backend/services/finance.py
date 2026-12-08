from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func, text
from fastapi import HTTPException, status
from decimal import Decimal, ROUND_HALF_UP

import models
import clock
from services.money import to_paise, from_paise, format_inr

EXPENSE_CATEGORIES = [
    "Venue",
    "Catering",
    "Staffing",
    "Marketing",
    "Logistics",
    "Equipment"
]

SPONSOR_CATEGORIES = [
    "Title",
    "Gold",
    "Silver",
    "Bronze",
    "In-kind"
]


def set_event_budget(
    db: Session,
    event_id: int,
    paise: int,
    user: Optional[models.User],
    notes: Optional[str] = None
) -> models.EventBudget:
    """
    Sets or updates the budget for an event.
    Keeps event_budgets and events.budget mirrored in the same transaction.
    Validation:
      - Event must exist (404 'Event not found')
      - Budget cannot be less than already approved expenses:
        'Budget cannot be less than the approved expenses (₹X).'
    """
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")

    approved_paise = db.query(
        func.coalesce(func.sum(models.Expense.amount_paise), 0)
    ).filter(
        models.Expense.event_id == event_id,
        models.Expense.status == "Approved"
    ).scalar() or 0

    if paise < approved_paise:
        approved_rupees = from_paise(approved_paise)
        formatted_val = format_inr(approved_rupees)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Budget cannot be less than the approved expenses (₹{formatted_val})."
        )

    eb = db.query(models.EventBudget).filter(models.EventBudget.event_id == event_id).first()
    now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")

    if not eb:
        eb = models.EventBudget(
            event_id=event_id,
            total_paise=paise,
            notes=notes,
            updated_at=now_str,
            updated_by_user_id=user.id if user else None
        )
        db.add(eb)
    else:
        eb.total_paise = paise
        if notes is not None:
            eb.notes = notes
        eb.updated_at = now_str
        eb.updated_by_user_id = user.id if user else None

    # Mirror to events.budget as float rupees
    event.budget = from_paise(paise)

    db.commit()
    db.refresh(eb)
    db.refresh(event)
    return eb


def get_event_budget_metrics(db: Session, event_id: int) -> Dict[str, Any]:
    """
    Calculates detailed budget, expense and sponsorship metrics for a single event.
    """
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")

    eb = db.query(models.EventBudget).filter(models.EventBudget.event_id == event_id).first()
    total_budget_paise = eb.total_paise if eb else int(round((event.budget or 0.0) * 100))

    approved_paise = db.query(
        func.coalesce(func.sum(models.Expense.amount_paise), 0)
    ).filter(
        models.Expense.event_id == event_id,
        models.Expense.status == "Approved"
    ).scalar() or 0

    pending_paise = db.query(
        func.coalesce(func.sum(models.Expense.amount_paise), 0)
    ).filter(
        models.Expense.event_id == event_id,
        models.Expense.status == "Pending"
    ).scalar() or 0

    approved_count = db.query(func.count(models.Expense.id)).filter(
        models.Expense.event_id == event_id,
        models.Expense.status == "Approved"
    ).scalar() or 0

    pending_count = db.query(func.count(models.Expense.id)).filter(
        models.Expense.event_id == event_id,
        models.Expense.status == "Pending"
    ).scalar() or 0

    rejected_count = db.query(func.count(models.Expense.id)).filter(
        models.Expense.event_id == event_id,
        models.Expense.status == "Rejected"
    ).scalar() or 0

    remaining_budget_paise = total_budget_paise - approved_paise

    if total_budget_paise > 0:
        utilization_percent = round((approved_paise / total_budget_paise) * 100.0, 1)
    else:
        utilization_percent = 0.0

    sponsorship_total_paise = db.query(
        func.coalesce(func.sum(models.Sponsor.amount_paise), 0)
    ).filter(
        models.Sponsor.event_id == event_id
    ).scalar() or 0

    sponsorship_received_paise = db.query(
        func.coalesce(func.sum(models.Sponsor.amount_paise), 0)
    ).filter(
        models.Sponsor.event_id == event_id,
        models.Sponsor.payment_status == "Received"
    ).scalar() or 0

    sponsorship_pledged_paise = sponsorship_total_paise - sponsorship_received_paise

    # By category breakdown
    cat_rows = db.query(
        models.Expense.category,
        models.Expense.status,
        func.coalesce(func.sum(models.Expense.amount_paise), 0)
    ).filter(
        models.Expense.event_id == event_id,
        models.Expense.status.in_(["Approved", "Pending"])
    ).group_by(models.Expense.category, models.Expense.status).all()

    cat_map = {(row[0], row[1]): row[2] for row in cat_rows}

    by_category = [
        {
            "category": cat,
            "approved": from_paise(cat_map.get((cat, "Approved"), 0)),
            "pending": from_paise(cat_map.get((cat, "Pending"), 0)),
        }
        for cat in EXPENSE_CATEGORIES
    ]

    return {
        "event_id": event.id,
        "event_name": event.name,
        "total_budget": from_paise(total_budget_paise),
        "approved_expenses": from_paise(approved_paise),
        "pending_expenses": from_paise(pending_paise),
        "pending_count": pending_count,
        "approved_count": approved_count,
        "rejected_count": rejected_count,
        "remaining_budget": from_paise(remaining_budget_paise),
        "utilization_percent": utilization_percent,
        "sponsorship_total": from_paise(sponsorship_total_paise),
        "sponsorship_received": from_paise(sponsorship_received_paise),
        "sponsorship_pledged": from_paise(sponsorship_pledged_paise),
        "by_category": by_category
    }


def get_finance_summary(db: Session, event_id: Optional[int] = None) -> Dict[str, Any]:
    """
    Returns aggregated financial summary across all events or for a single event.
    """
    if event_id:
        single = get_event_budget_metrics(db, event_id)
        confirmed_attendees = db.query(func.count(models.Attendee.id)).filter(
            models.Attendee.event_id == event_id,
            models.Attendee.status == "Confirmed"
        ).scalar() or 0

        return {
            "total_events": 1,
            "registered_attendees": confirmed_attendees,
            "total_budget": single["total_budget"],
            "approved_expenses": single["approved_expenses"],
            "pending_expenses": single["pending_expenses"],
            "remaining_budget": single["remaining_budget"],
            "utilization_percent": single["utilization_percent"],
            "sponsorship_total": single["sponsorship_total"],
            "sponsorship_received": single["sponsorship_received"],
            "sponsorship_pledged": single["sponsorship_pledged"],
            "approved_count": single["approved_count"],
            "pending_count": single["pending_count"],
            "rejected_count": single["rejected_count"],
            "by_category": single["by_category"]
        }

    scalar_row = db.execute(
        text(
            "SELECT "
            "(SELECT COUNT(*) FROM events), "
            "(SELECT COUNT(*) FROM attendees WHERE status = 'Confirmed'), "
            "(SELECT COALESCE(SUM(total_paise), 0) FROM event_budgets)"
        )
    ).first()
    total_events = int(scalar_row[0] or 0) if scalar_row else 0
    confirmed_attendees = int(scalar_row[1] or 0) if scalar_row else 0
    total_budget_paise = int(scalar_row[2] or 0) if scalar_row else 0

    # Single grouped Expense query computing status totals, counts, and category breakdown
    exp_grouped = db.query(
        models.Expense.status,
        models.Expense.category,
        func.count(models.Expense.id),
        func.coalesce(func.sum(models.Expense.amount_paise), 0)
    ).group_by(models.Expense.status, models.Expense.category).all()

    approved_paise = 0
    pending_paise = 0
    approved_count = 0
    pending_count = 0
    rejected_count = 0
    cat_map = {}

    for st, cat, cnt, amt in exp_grouped:
        if st == "Approved":
            approved_paise += amt
            approved_count += cnt
            cat_map[(cat, "Approved")] = cat_map.get((cat, "Approved"), 0) + amt
        elif st == "Pending":
            pending_paise += amt
            pending_count += cnt
            cat_map[(cat, "Pending")] = cat_map.get((cat, "Pending"), 0) + amt
        elif st == "Rejected":
            rejected_count += cnt

    remaining_budget_paise = total_budget_paise - approved_paise
    utilization_percent = round((approved_paise / total_budget_paise) * 100.0, 1) if total_budget_paise > 0 else 0.0

    # Single grouped Sponsor query
    spons_grouped = db.query(
        models.Sponsor.payment_status,
        func.coalesce(func.sum(models.Sponsor.amount_paise), 0)
    ).group_by(models.Sponsor.payment_status).all()

    sponsorship_total_paise = 0
    sponsorship_received_paise = 0
    for pst, samt in spons_grouped:
        sponsorship_total_paise += samt
        if pst == "Received":
            sponsorship_received_paise += samt
    sponsorship_pledged_paise = sponsorship_total_paise - sponsorship_received_paise

    by_category = [
        {
            "category": cat,
            "approved": from_paise(cat_map.get((cat, "Approved"), 0)),
            "pending": from_paise(cat_map.get((cat, "Pending"), 0)),
        }
        for cat in EXPENSE_CATEGORIES
    ]

    return {
        "total_events": total_events,
        "registered_attendees": confirmed_attendees,
        "total_budget": from_paise(total_budget_paise),
        "approved_expenses": from_paise(approved_paise),
        "pending_expenses": from_paise(pending_paise),
        "remaining_budget": from_paise(remaining_budget_paise),
        "utilization_percent": utilization_percent,
        "sponsorship_total": from_paise(sponsorship_total_paise),
        "sponsorship_received": from_paise(sponsorship_received_paise),
        "sponsorship_pledged": from_paise(sponsorship_pledged_paise),
        "approved_count": approved_count,
        "pending_count": pending_count,
        "rejected_count": rejected_count,
        "by_category": by_category
    }


def reconcile_finance(db: Session) -> Dict[str, Any]:
    """
    Recomputes every total from the line items and compares:
      (a) per-event totals served by the API
      (b) summary totals vs the sum of per-event totals
      (c) events.budget equals the budget table
      (d) remaining = budget - approved
      (e) utilization recalculated
    Returns {consistent, consistency_percent, checks: [{name, expected, actual, ok}]}.
    """
    checks = []

    events = db.query(models.Event).all()
    sum_event_budget = 0.0
    sum_event_approved = 0.0
    sum_event_pending = 0.0
    sum_event_sponsors = 0.0
    sum_event_sponsors_rec = 0.0
    sum_event_app_count = 0
    sum_event_pend_count = 0

    for ev in events:
        eb = db.query(models.EventBudget).filter(models.EventBudget.event_id == ev.id).first()
        eb_total = from_paise(eb.total_paise) if eb else 0.0
        ev_budget = round(ev.budget or 0.0, 2)

        # Check (c): events.budget equals budget table
        c_ok = abs(eb_total - ev_budget) < 0.001
        checks.append({
            "name": f"Event {ev.id} ({ev.name}) events.budget == event_budgets.total",
            "expected": eb_total,
            "actual": ev_budget,
            "ok": c_ok
        })

        # Line items calculation
        app_paise = db.query(
            func.coalesce(func.sum(models.Expense.amount_paise), 0)
        ).filter(
            models.Expense.event_id == ev.id,
            models.Expense.status == "Approved"
        ).scalar() or 0

        pend_paise = db.query(
            func.coalesce(func.sum(models.Expense.amount_paise), 0)
        ).filter(
            models.Expense.event_id == ev.id,
            models.Expense.status == "Pending"
        ).scalar() or 0

        app_count = db.query(func.count(models.Expense.id)).filter(
            models.Expense.event_id == ev.id,
            models.Expense.status == "Approved"
        ).scalar() or 0

        pend_count = db.query(func.count(models.Expense.id)).filter(
            models.Expense.event_id == ev.id,
            models.Expense.status == "Pending"
        ).scalar() or 0

        sp_paise = db.query(
            func.coalesce(func.sum(models.Sponsor.amount_paise), 0)
        ).filter(
            models.Sponsor.event_id == ev.id
        ).scalar() or 0

        sp_rec_paise = db.query(
            func.coalesce(func.sum(models.Sponsor.amount_paise), 0)
        ).filter(
            models.Sponsor.event_id == ev.id,
            models.Sponsor.payment_status == "Received"
        ).scalar() or 0

        # Metrics served by API
        metrics = get_event_budget_metrics(db, ev.id)

        # Check (a): per-event totals served by API match line items
        api_app_ok = abs(metrics["approved_expenses"] - from_paise(app_paise)) < 0.001
        checks.append({
            "name": f"Event {ev.id} API approved expenses == sum of approved line items",
            "expected": from_paise(app_paise),
            "actual": metrics["approved_expenses"],
            "ok": api_app_ok
        })

        api_pend_ok = abs(metrics["pending_expenses"] - from_paise(pend_paise)) < 0.001
        checks.append({
            "name": f"Event {ev.id} API pending expenses == sum of pending line items",
            "expected": from_paise(pend_paise),
            "actual": metrics["pending_expenses"],
            "ok": api_pend_ok
        })

        # Check (d): remaining = budget - approved
        expected_remaining = round(eb_total - from_paise(app_paise), 2)
        rem_ok = abs(metrics["remaining_budget"] - expected_remaining) < 0.001
        checks.append({
            "name": f"Event {ev.id} remaining == budget - approved",
            "expected": expected_remaining,
            "actual": metrics["remaining_budget"],
            "ok": rem_ok
        })

        # Check (e): utilization recalculated
        expected_util = round((app_paise / (eb.total_paise if eb else 1)) * 100.0, 1) if (eb and eb.total_paise > 0) else 0.0
        util_ok = abs(metrics["utilization_percent"] - expected_util) < 0.01
        checks.append({
            "name": f"Event {ev.id} utilization percent recalculated",
            "expected": expected_util,
            "actual": metrics["utilization_percent"],
            "ok": util_ok
        })

        sum_event_budget += eb_total
        sum_event_approved += from_paise(app_paise)
        sum_event_pending += from_paise(pend_paise)
        sum_event_sponsors += from_paise(sp_paise)
        sum_event_sponsors_rec += from_paise(sp_rec_paise)
        sum_event_app_count += app_count
        sum_event_pend_count += pend_count

    # Check (b): summary totals vs sum of per-event totals
    summary = get_finance_summary(db)

    b1_ok = abs(summary["total_budget"] - round(sum_event_budget, 2)) < 0.001
    checks.append({
        "name": "Summary total_budget == sum of per-event budgets",
        "expected": round(sum_event_budget, 2),
        "actual": summary["total_budget"],
        "ok": b1_ok
    })

    b2_ok = abs(summary["approved_expenses"] - round(sum_event_approved, 2)) < 0.001
    checks.append({
        "name": "Summary approved_expenses == sum of per-event approved",
        "expected": round(sum_event_approved, 2),
        "actual": summary["approved_expenses"],
        "ok": b2_ok
    })

    b3_ok = abs(summary["pending_expenses"] - round(sum_event_pending, 2)) < 0.001
    checks.append({
        "name": "Summary pending_expenses == sum of per-event pending",
        "expected": round(sum_event_pending, 2),
        "actual": summary["pending_expenses"],
        "ok": b3_ok
    })

    b4_ok = abs(summary["sponsorship_total"] - round(sum_event_sponsors, 2)) < 0.001
    checks.append({
        "name": "Summary sponsorship_total == sum of per-event sponsorships",
        "expected": round(sum_event_sponsors, 2),
        "actual": summary["sponsorship_total"],
        "ok": b4_ok
    })

    b5_ok = summary["approved_count"] == sum_event_app_count
    checks.append({
        "name": "Summary approved_count == sum of per-event approved counts",
        "expected": sum_event_app_count,
        "actual": summary["approved_count"],
        "ok": b5_ok
    })

    b6_ok = summary["pending_count"] == sum_event_pend_count
    checks.append({
        "name": "Summary pending_count == sum of per-event pending counts",
        "expected": sum_event_pend_count,
        "actual": summary["pending_count"],
        "ok": b6_ok
    })

    total_checks = len(checks)
    passed_checks = sum(1 for c in checks if c["ok"])
    consistent = (passed_checks == total_checks)
    consistency_percent = round((passed_checks / total_checks) * 100.0, 1) if total_checks > 0 else 100.0

    return {
        "consistent": consistent,
        "consistency_percent": consistency_percent,
        "checks": checks
    }
