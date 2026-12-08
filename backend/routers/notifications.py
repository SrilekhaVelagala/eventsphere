from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, or_, case, text
from typing import Optional, List
import datetime

import clock
import models
from database import get_db
from auth_deps import get_current_user, require_roles

router = APIRouter(tags=["Notifications"])


def format_notification(n: models.Notification) -> dict:
    return {
        "id": n.id,
        "recipient_user_id": n.recipient_user_id,
        "recipient_email": n.recipient_email,
        "vendor_id": n.vendor_id,
        "event_id": n.event_id,
        "event_name": n.event.name if n.event else None,
        "type": n.type,
        "title": n.title or n.type or "Notification",
        "message": n.message,
        "channel": n.channel,
        "template_key": n.template_key,
        "status": n.status,
        "attempts": n.attempts,
        "last_error": n.last_error,
        "scheduled_for": n.scheduled_for,
        "sent_at": n.sent_at,
        "created_at": n.created_at,
        "is_read": n.is_read
    }


# ==========================================
# FIXED ROUTES (MUST BE DECLARED BEFORE /{id})
# ==========================================

@router.get("/api/notifications/me")
def get_my_notifications(
    unread_only: bool = Query(False),
    limit: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    conds = ["n.recipient_user_id = :uid"]
    params = {"uid": current_user.id}
    if current_user.email:
        email_clean = current_user.email.strip()
        email_lower = email_clean.lower()
        params["em_lower"] = email_lower
        if email_clean == email_lower:
            conds.append("n.recipient_email = :em_lower")
        else:
            params["em_clean"] = email_clean
            conds.append("(n.recipient_email = :em_lower OR n.recipient_email = :em_clean)")
    if current_user.vendor_id:
        params["vid"] = current_user.vendor_id
        conds.append("n.vendor_id = :vid")
    where_sql = "(" + " OR ".join(conds) + ")"

    select_sql = (
        "SELECT n.id, n.recipient_user_id, n.recipient_email, n.vendor_id, n.event_id, "
        "e.name AS event_name, n.type, n.title, n.message, n.channel, n.template_key, "
        "n.status, n.attempts, n.last_error, n.scheduled_for, n.sent_at, n.created_at, n.is_read "
        "FROM notifications n LEFT JOIN events e ON e.id = n.event_id "
    )

    if limit is None or limit <= 0:
        rows = db.execute(
            text(f"{select_sql} WHERE {where_sql} ORDER BY n.id DESC"),
            params,
        ).fetchall()
        total_all = len(rows)
        unread_count = sum(1 for r in rows if not r[17])
        if unread_only:
            rows = [r for r in rows if not r[17]]
            total = unread_count
        else:
            total = total_all
    else:
        cnt_row = db.execute(
            text(
                f"SELECT COUNT(*), COALESCE(SUM(CASE WHEN is_read = 0 THEN 1 ELSE 0 END), 0) "
                f"FROM notifications n WHERE {where_sql}"
            ),
            params,
        ).first()
        total_all = int(cnt_row[0] or 0) if cnt_row else 0
        unread_count = int(cnt_row[1] or 0) if cnt_row else 0
        extra = " AND n.is_read = 0" if unread_only else ""
        total = unread_count if unread_only else total_all
        params["lim"] = limit
        rows = db.execute(
            text(f"{select_sql} WHERE {where_sql}{extra} ORDER BY n.id DESC LIMIT :lim"),
            params,
        ).fetchall()

    formatted = [
        {
            "id": r[0],
            "recipient_user_id": r[1],
            "recipient_email": r[2],
            "vendor_id": r[3],
            "event_id": r[4],
            "event_name": r[5],
            "type": r[6],
            "title": r[7] or r[6] or "Notification",
            "message": r[8],
            "channel": r[9],
            "template_key": r[10],
            "status": r[11],
            "attempts": r[12],
            "last_error": r[13],
            "scheduled_for": r[14],
            "sent_at": r[15],
            "created_at": r[16],
            "is_read": bool(r[17]),
        }
        for r in rows
    ]

    return JSONResponse(
        content={
            "notifications": formatted,
            "unread_count": unread_count,
            "total": total,
        }
    )


@router.put("/api/notifications/read-all")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    conditions = [models.Notification.recipient_user_id == current_user.id]
    if current_user.email:
        conditions.append(func.lower(models.Notification.recipient_email) == func.lower(current_user.email))
    if current_user.vendor_id:
        conditions.append(models.Notification.vendor_id == current_user.vendor_id)

    unread_notifs = db.query(models.Notification).filter(
        or_(*conditions),
        models.Notification.is_read == False
    ).all()

    for n in unread_notifs:
        n.is_read = True
    db.commit()

    return {"status": "success", "marked_read": len(unread_notifs)}


@router.get("/api/notifications/log")
def get_notification_log(
    response: Response,
    status: Optional[str] = None,
    template: Optional[str] = None,
    channel: Optional[str] = None,
    event_id: Optional[int] = None,
    page: Optional[int] = None,
    page_size: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    query = db.query(models.Notification)

    if status:
        query = query.filter(models.Notification.status == status)
    if template:
        query = query.filter(models.Notification.template_key == template)
    if channel:
        query = query.filter(models.Notification.channel == channel)
    if event_id:
        query = query.filter(models.Notification.event_id == event_id)

    total_count = query.count()
    response.headers["X-Total-Count"] = str(total_count)

    query = query.order_by(models.Notification.id.desc())

    if page is not None and page_size is not None:
        items = query.offset((page - 1) * page_size).limit(page_size).all()
    else:
        items = query.all()

    return [format_notification(n) for n in items]


@router.get("/api/notifications/metrics")
def get_notification_metrics(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    total = db.query(func.count(models.Notification.id)).scalar() or 0
    sent = db.query(func.count(models.Notification.id)).filter(models.Notification.status == "Sent").scalar() or 0
    failed = db.query(func.count(models.Notification.id)).filter(models.Notification.status == "Failed").scalar() or 0
    queued = db.query(func.count(models.Notification.id)).filter(models.Notification.status == "Queued").scalar() or 0

    if (sent + failed) > 0:
        delivery_rate_percent = round((sent / (sent + failed)) * 100.0, 1)
    else:
        delivery_rate_percent = 100.0

    # Reminders: template starting with event_reminder or dedupe_key starting with reminder:
    reminder_rows = db.query(models.Notification).filter(
        or_(
            models.Notification.template_key.like("event_reminder%"),
            models.Notification.dedupe_key.like("reminder:%")
        )
    ).all()

    reminders_total = len(reminder_rows)
    reminders_on_time = 0

    for r in reminder_rows:
        if r.status == "Sent" and r.sent_at and r.scheduled_for:
            try:
                sent_dt = datetime.datetime.strptime(r.sent_at, "%Y-%m-%d %H:%M:%S")
                sched_dt = datetime.datetime.strptime(r.scheduled_for, "%Y-%m-%d %H:%M:%S")
                diff_sec = (sent_dt - sched_dt).total_seconds()
                # On time if sent_at - scheduled_for <= 5 minutes (300 seconds)
                if diff_sec <= 300:
                    reminders_on_time += 1
            except Exception:
                pass

    if reminders_total > 0:
        on_time_percent = round((reminders_on_time / reminders_total) * 100.0, 1)
    else:
        on_time_percent = 100.0

    # Counts by template
    template_counts = {}
    tmpl_rows = db.query(
        models.Notification.template_key,
        func.count(models.Notification.id)
    ).group_by(models.Notification.template_key).all()

    for k, cnt in tmpl_rows:
        template_counts[k or "unspecified"] = cnt

    return {
        "total": total,
        "sent": sent,
        "failed": failed,
        "queued": queued,
        "delivery_rate_percent": delivery_rate_percent,
        "reminders_total": reminders_total,
        "reminders_on_time": reminders_on_time,
        "on_time_percent": on_time_percent,
        "by_template": template_counts
    }


# ==========================================
# PARAMETERIZED ROUTES (/{id})
# ==========================================

@router.put("/api/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    notif = db.query(models.Notification).filter(models.Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")

    is_owner = (
        (notif.recipient_user_id == current_user.id) or
        (current_user.email and notif.recipient_email and notif.recipient_email.lower() == current_user.email.lower()) or
        (current_user.vendor_id and notif.vendor_id == current_user.vendor_id) or
        (current_user.role in ("Admin", "Organizer"))
    )

    if not is_owner:
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return format_notification(notif)
