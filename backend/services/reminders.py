import datetime
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func

import clock
import models
from services.notification_service import send, retry_failed
from services.money import from_paise, format_inr


def run_reminders(db: Session, now: Optional[Any] = None) -> Dict[str, Any]:
    """
    Executes the reminder workflow for 24h and 1h windows, staff reminders,
    skipping cancelled attendees and cancelled or past events.
    Honours `now` parameter for simulated clocks in tests and automation triggers.
    """
    if now is None:
        now_dt = clock.now()
    elif isinstance(now, str):
        # Parse ISO or standard string
        try:
            now_dt = datetime.datetime.fromisoformat(now)
        except Exception:
            now_dt = datetime.datetime.strptime(now, "%Y-%m-%d %H:%M:%S")
    else:
        now_dt = now

    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")

    events = db.query(models.Event).filter(models.Event.status != "Cancelled").all()
    created_count = 0

    for ev in events:
        try:
            ev_start_dt = datetime.datetime.strptime(f"{ev.date} {ev.start_time}", "%Y-%m-%d %H:%M")
        except Exception:
            continue

        # Skip events that have already started / ended in the past relative to now_dt
        if ev_start_dt <= now_dt:
            continue

        venue_name = ev.venue.name if ev.venue else "Main Hall"

        # --- Window 1: 24 Hours Before ---
        sched_24h = ev_start_dt - datetime.timedelta(hours=24)
        if now_dt >= sched_24h:
            sched_24h_str = sched_24h.strftime("%Y-%m-%d %H:%M:%S")

            # 1. Attendees (Confirmed only)
            for att in ev.attendees:
                if att.status == "Confirmed":
                    att_ctx = {
                        "attendee_name": att.full_name,
                        "event_name": ev.name,
                        "start_time": ev.start_time,
                        "ticket_id": att.ticket_id,
                        "venue_name": venue_name,
                        "event_id": ev.id
                    }
                    d_key = f"reminder:24h:{ev.id}:{att.id}"
                    sent = send(
                        db=db,
                        template_key="event_reminder_24h",
                        recipients=[att],
                        context=att_ctx,
                        channels=["in_app", "email"],
                        scheduled_for=sched_24h_str,
                        dedupe_key=d_key,
                        event_id=ev.id
                    )
                    # Override sent_at to now_str if now was simulated
                    for n in sent:
                        if n.sent_at:
                            n.sent_at = now_str
                    if sent:
                        db.commit()
                        created_count += len(sent)

            # 2. Assigned Vendors
            for va in ev.vendor_assignments:
                if va.vendor:
                    v_ctx = {
                        "recipient_name": va.vendor.contact_person,
                        "event_name": ev.name,
                        "event_date": ev.date,
                        "start_time": ev.start_time,
                        "end_time": ev.end_time,
                        "venue_name": venue_name,
                        "event_id": ev.id
                    }
                    d_key = f"reminder:24h:{ev.id}:vendor:{va.vendor_id}"
                    sent = send(
                        db=db,
                        template_key="assignment",
                        recipients=[va.vendor],
                        context=v_ctx,
                        channels=["in_app", "email"],
                        scheduled_for=sched_24h_str,
                        dedupe_key=d_key,
                        event_id=ev.id
                    )
                    for n in sent:
                        if n.sent_at:
                            n.sent_at = now_str
                    if sent:
                        db.commit()
                        created_count += len(sent)

            # 3. Organizers and Admins (Staff reminder with metrics)
            reg_count = db.query(func.count(models.Attendee.id)).filter(
                models.Attendee.event_id == ev.id,
                models.Attendee.status == "Confirmed"
            ).scalar() or 0

            pend_count = db.query(func.count(models.Expense.id)).filter(
                models.Expense.event_id == ev.id,
                models.Expense.status == "Pending"
            ).scalar() or 0

            pend_amt_paise = db.query(
                func.coalesce(func.sum(models.Expense.amount_paise), 0)
            ).filter(
                models.Expense.event_id == ev.id,
                models.Expense.status == "Pending"
            ).scalar() or 0
            pend_amt_str = format_inr(from_paise(pend_amt_paise))

            admins_orgs = db.query(models.User).filter(
                models.User.role.in_(["Admin", "Organizer"]),
                models.User.is_active == True
            ).all()

            for staff in admins_orgs:
                staff_ctx = {
                    "recipient_name": staff.name,
                    "event_name": ev.name,
                    "event_date": ev.date,
                    "start_time": ev.start_time,
                    "end_time": ev.end_time,
                    "registered_count": reg_count,
                    "pending_expenses_count": pend_count,
                    "pending_expenses_amount": pend_amt_str,
                    "event_id": ev.id
                }
                d_key = f"reminder:24h:{ev.id}:staff:{staff.id}"
                sent = send(
                    db=db,
                    template_key="event_reminder_staff",
                    recipients=[staff],
                    context=staff_ctx,
                    channels=["in_app", "email"],
                    scheduled_for=sched_24h_str,
                    dedupe_key=d_key,
                    event_id=ev.id
                )
                for n in sent:
                    if n.sent_at:
                        n.sent_at = now_str
                if sent:
                    db.commit()
                    created_count += len(sent)

        # --- Window 2: 1 Hour Before ---
        sched_1h = ev_start_dt - datetime.timedelta(hours=1)
        if now_dt >= sched_1h:
            sched_1h_str = sched_1h.strftime("%Y-%m-%d %H:%M:%S")

            for att in ev.attendees:
                if att.status == "Confirmed":
                    att_ctx = {
                        "attendee_name": att.full_name,
                        "event_name": ev.name,
                        "start_time": ev.start_time,
                        "ticket_id": att.ticket_id,
                        "venue_name": venue_name,
                        "event_id": ev.id
                    }
                    d_key = f"reminder:1h:{ev.id}:{att.id}"
                    sent = send(
                        db=db,
                        template_key="event_reminder_1h",
                        recipients=[att],
                        context=att_ctx,
                        channels=["in_app", "email"],
                        scheduled_for=sched_1h_str,
                        dedupe_key=d_key,
                        event_id=ev.id
                    )
                    for n in sent:
                        if n.sent_at:
                            n.sent_at = now_str
                    if sent:
                        db.commit()
                        created_count += len(sent)

    return {
        "status": "success",
        "reminders_created": created_count,
        "simulated_now": now_str
    }
