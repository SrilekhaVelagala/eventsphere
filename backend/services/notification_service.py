import os
import smtplib
import random
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Optional, Any, Union
from sqlalchemy.orm import Session
from sqlalchemy import func, text

import clock
import config
import models
from database import SessionLocal
from services.templates import render_template
from services.money import from_paise, format_inr

# Injected failure rate for stress testing (e.g. 0.03 for 3%)
INJECTED_FAILURE_RATE = float(os.getenv("NOTIFY_INJECT_FAILURE_RATE", "0.0"))


def set_injected_failure_rate(rate: float):
    global INJECTED_FAILURE_RATE
    INJECTED_FAILURE_RATE = rate


def _deliver_email_simulated(notif: models.Notification, outbox_dir: str):
    os.makedirs(outbox_dir, exist_ok=True)
    filename = f"{clock.now().strftime('%Y%m%d_%H%M%S')}_{notif.id}.txt"
    filepath = os.path.join(outbox_dir, filename)
    content = (
        f"To: {notif.recipient_email}\n"
        f"Subject: {notif.title}\n"
        f"Date: {clock.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"Channel: simulated\n\n"
        f"{notif.message}\n"
    )
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)


def _deliver_email_smtp(notif: models.Notification):
    host = os.getenv("SMTP_HOST", "localhost")
    port = int(os.getenv("SMTP_PORT", "25"))
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASSWORD")
    from_addr = os.getenv("SMTP_FROM", "notifications@eventsphere.com")

    msg = MIMEMultipart()
    msg["From"] = from_addr
    msg["To"] = notif.recipient_email
    msg["Subject"] = notif.title or "Notification"
    msg.attach(MIMEText(notif.message, "plain"))

    with smtplib.SMTP(host, port, timeout=10) as server:
        if user and password:
            server.login(user, password)
        server.sendmail(from_addr, [notif.recipient_email], msg.as_string())


def deliver_notification(notif: models.Notification, db: Session, commit: bool = True) -> bool:
    """
    Attempts to deliver a single notification row.
    Updates attempts, status (Sent or Failed), last_error, sent_at.
    Returns True if successfully sent, False otherwise.
    """
    notif.attempts = (notif.attempts or 0) + 1
    now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")

    # Check for test failure injection
    if INJECTED_FAILURE_RATE > 0.0:
        if random.random() < INJECTED_FAILURE_RATE:
            notif.status = "Failed"
            notif.last_error = "Injected network delivery failure (simulation)"
            if commit:
                db.commit()
            return False

    if notif.channel == "in_app":
        notif.status = "Sent"
        notif.sent_at = now_str
        if commit:
            db.commit()
        return True

    # channel == "email"
    mode = os.getenv("NOTIFY_EMAIL_MODE", "simulated").lower()
    try:
        if mode == "smtp":
            _deliver_email_smtp(notif)
        else:
            outbox_dir = os.path.abspath(config.OUTBOX_DIR)
            _deliver_email_simulated(notif, outbox_dir)

        notif.status = "Sent"
        notif.sent_at = now_str
        notif.last_error = None
        if commit:
            db.commit()
        return True
    except Exception as e:
        notif.status = "Failed"
        notif.last_error = str(e)
        if commit:
            db.commit()
        return False


def send(
    db: Session,
    template_key: str,
    recipients: List[Any],
    context: dict,
    channels: Optional[List[str]] = None,
    scheduled_for: Optional[str] = None,
    dedupe_key: Optional[str] = None,
    event_id: Optional[int] = None
) -> List[models.Notification]:
    """
    Creates one row per recipient per channel, fills the template, sends,
    and tracks Queued -> Sent / Failed with sent_at.
    Idempotent when dedupe_key is provided.
    """
    if channels is None:
        channels = ["in_app", "email"]

    now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")
    ev_id = event_id or context.get("event_id")

    # Normalize recipient list into list of dicts
    target_recipients = []
    for r in recipients:
        if isinstance(r, models.User):
            target_recipients.append({
                "user_id": r.id,
                "email": r.email,
                "name": r.name,
                "vendor_id": r.vendor_id
            })
        elif isinstance(r, models.Attendee):
            # Find matching user by email if exists
            u_row = db.execute(
                text("SELECT id FROM users WHERE LOWER(email) = :em LIMIT 1"),
                {"em": (r.email or "").strip().lower()},
            ).first()
            target_recipients.append({
                "user_id": u_row[0] if u_row else None,
                "email": r.email,
                "name": r.full_name,
                "vendor_id": None
            })
        elif isinstance(r, models.Vendor):
            # Find users for this vendor
            v_users = db.query(models.User).filter(models.User.vendor_id == r.id).all()
            if v_users:
                for vu in v_users:
                    target_recipients.append({
                        "user_id": vu.id,
                        "email": vu.email,
                        "name": vu.name,
                        "vendor_id": r.id
                    })
            else:
                target_recipients.append({
                    "user_id": None,
                    "email": r.email,
                    "name": r.contact_person,
                    "vendor_id": r.id
                })
        elif isinstance(r, dict):
            target_recipients.append({
                "user_id": r.get("user_id"),
                "email": r.get("email"),
                "name": r.get("name") or r.get("recipient_name"),
                "vendor_id": r.get("vendor_id")
            })

    created_notifications = []

    for rec in target_recipients:
        # Clone context per recipient to personalize name
        rec_ctx = dict(context or {})
        if rec.get("name"):
            rec_ctx.setdefault("recipient_name", rec["name"])
            rec_ctx.setdefault("attendee_name", rec["name"])

        subject, body = render_template(template_key, rec_ctx)

        for ch in channels:
            # Skip email if recipient has no email address
            if ch == "email" and not rec.get("email"):
                continue

            # Idempotency dedupe check
            d_key = None
            if dedupe_key:
                rec_id_str = str(rec["user_id"]) if rec.get("user_id") else (rec.get("email") or "anon")
                d_key = f"{dedupe_key}:{ch}:{rec_id_str}"
                existing = db.query(models.Notification).filter(
                    models.Notification.dedupe_key == d_key
                ).first()
                if existing:
                    continue  # Idempotent skip

            notif = models.Notification(
                vendor_id=rec.get("vendor_id"),
                event_id=ev_id,
                type=template_key,
                message=body,
                created_at=now_str,
                is_read=False,
                recipient_user_id=rec.get("user_id"),
                recipient_email=rec.get("email"),
                channel=ch,
                template_key=template_key,
                title=subject,
                status="Queued",
                attempts=0,
                last_error=None,
                scheduled_for=scheduled_for or now_str,
                sent_at=None,
                dedupe_key=d_key
            )
            db.add(notif)
            db.flush()

            # Deliver immediately without redundant per-channel commits
            deliver_notification(notif, db, commit=False)
            created_notifications.append(notif)

    if created_notifications:
        db.commit()

    return created_notifications


def retry_failed(db: Session) -> int:
    """
    Retries failed notifications up to 3 attempts.
    Returns the count of successfully delivered retries.
    """
    failed_rows = db.query(models.Notification).filter(
        models.Notification.status == "Failed",
        models.Notification.attempts < 3
    ).all()

    success_count = 0
    for notif in failed_rows:
        ok = deliver_notification(notif, db)
        if ok:
            success_count += 1

    return success_count


def notify_hook(event_name: str, **ctx):
    """
    Real trigger handler for finance, attendee, and schedule events.
    """
    db = ctx.get("db")
    close_db = False
    if not db:
        db = SessionLocal()
        close_db = True

    try:
        if event_name == "registration_confirmed":
            attendee = ctx.get("attendee")
            event = ctx.get("event")
            if attendee and event:
                context = {
                    "attendee_name": attendee.full_name,
                    "event_name": event.name,
                    "event_date": event.date,
                    "ticket_id": attendee.ticket_id,
                    "event_id": event.id
                }
                send(db, "registration_confirmed", [attendee], context, channels=["in_app", "email"], event_id=event.id)

        elif event_name == "registration_cancelled":
            attendee = ctx.get("attendee")
            event = ctx.get("event")
            if attendee:
                context = {
                    "attendee_name": attendee.full_name,
                    "event_name": event.name if event else "Event",
                    "ticket_id": attendee.ticket_id,
                    "event_id": event.id if event else None
                }
                send(db, "registration_cancelled", [attendee], context, channels=["in_app", "email"], event_id=event.id if event else None)

        elif event_name == "event_schedule_changed":
            event = ctx.get("event")
            if event:
                venue_name = event.venue.name if event.venue else "TBD"
                context = {
                    "event_name": event.name,
                    "event_date": event.date,
                    "start_time": event.start_time,
                    "end_time": event.end_time,
                    "venue_name": venue_name,
                    "event_id": event.id
                }
                # Recipients: confirmed attendees + assigned vendors
                recipients = []
                for att in event.attendees:
                    if att.status == "Confirmed":
                        recipients.append(att)
                for va in event.vendor_assignments:
                    if va.vendor:
                        recipients.append(va.vendor)

                send(db, "event_schedule_changed", recipients, context, channels=["in_app", "email"], event_id=event.id)

        elif event_name == "expense_submitted":
            expense = ctx.get("expense")
            if expense:
                event = expense.event
                ev_name = event.name if event else "Event"
                v_name = expense.vendor.company_name if expense.vendor else (expense.requested_by.name if expense.requested_by else "Vendor")
                amt_str = format_inr(from_paise(expense.amount_paise))
                context = {
                    "event_name": ev_name,
                    "vendor_name": v_name,
                    "amount": amt_str,
                    "category": expense.category,
                    "description": expense.description,
                    "event_id": expense.event_id
                }
                # Recipients: all active Admins and Organizers
                admins_and_orgs = db.query(models.User).filter(
                    models.User.role.in_(["Admin", "Organizer"]),
                    models.User.is_active == True
                ).all()
                send(db, "expense_submitted", admins_and_orgs, context, channels=["in_app", "email"], event_id=expense.event_id)

        elif event_name in ("expense_approved", "expense_rejected"):
            expense = ctx.get("expense")
            if expense:
                event = expense.event
                ev_name = event.name if event else "Event"
                amt_str = format_inr(from_paise(expense.amount_paise))
                context = {
                    "event_name": ev_name,
                    "amount": amt_str,
                    "category": expense.category,
                    "description": expense.description,
                    "decision_note": expense.decision_note or "",
                    "event_id": expense.event_id
                }
                tmpl = "expense_approved" if event_name == "expense_approved" else "expense_rejected"
                # Recipients: the requester user AND all Organizers and Admins
                recipients = []
                if expense.requested_by:
                    recipients.append(expense.requested_by)
                admins_and_orgs = db.query(models.User).filter(
                    models.User.role.in_(["Admin", "Organizer"]),
                    models.User.is_active == True
                ).all()
                for u in admins_and_orgs:
                    if not any(r.id == u.id for r in recipients if hasattr(r, "id")):
                        recipients.append(u)

                send(db, tmpl, recipients, context, channels=["in_app", "email"], event_id=expense.event_id)

    finally:
        if close_db:
            db.close()
