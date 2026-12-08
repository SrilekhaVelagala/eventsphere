from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional, List
import re
import clock
import models
import schemas
from database import get_db
from auth_deps import require_roles
from services.money import to_paise, from_paise
from services.finance import SPONSOR_CATEGORIES
from services.notification_service import notify_hook
from services.cache_utils import invalidate_all_read_caches

router = APIRouter(tags=["Sponsors"])

EMAIL_REGEX = re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$")
PHONE_REGEX = re.compile(r"^\d{10}$")


def format_sponsor(sp: models.Sponsor) -> dict:
    return {
        "id": sp.id,
        "event_id": sp.event_id,
        "event_name": sp.event.name if sp.event else None,
        "name": sp.name,
        "contact_person": sp.contact_person,
        "email": sp.email,
        "phone": sp.phone,
        "amount": from_paise(sp.amount_paise),
        "amount_paise": sp.amount_paise,
        "category": sp.category,
        "payment_status": sp.payment_status,
        "received_at": sp.received_at,
        "created_at": sp.created_at
    }


@router.get("/api/sponsors")
def list_sponsors(
    event_id: Optional[int] = None,
    category: Optional[str] = None,
    payment_status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    query = db.query(models.Sponsor)
    if event_id:
        query = query.filter(models.Sponsor.event_id == event_id)
    if category:
        query = query.filter(models.Sponsor.category == category)
    if payment_status:
        query = query.filter(models.Sponsor.payment_status == payment_status)
    sponsors = query.order_by(models.Sponsor.id.desc()).all()
    return [format_sponsor(s) for s in sponsors]


@router.get("/api/events/{event_id}/sponsorship")
def get_event_sponsorship(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    event = db.query(models.Event).filter(models.Event.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    sponsors = db.query(models.Sponsor).filter(models.Sponsor.event_id == event_id).all()
    total_paise = sum(s.amount_paise for s in sponsors)
    received_paise = sum(s.amount_paise for s in sponsors if s.payment_status == "Received")
    pledged_paise = total_paise - received_paise

    return {
        "event_id": event.id,
        "event_name": event.name,
        "total": from_paise(total_paise),
        "total_sponsorship": from_paise(total_paise),
        "received": from_paise(received_paise),
        "pledged": from_paise(pledged_paise),
        "sponsors_count": len(sponsors),
        "sponsors": [format_sponsor(s) for s in sponsors]
    }


@router.post("/api/sponsors", status_code=201)
def create_sponsor(
    req: schemas.SponsorCreateRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    event = db.query(models.Event).filter(models.Event.id == req.event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    if not req.name or not req.name.strip():
        raise HTTPException(status_code=400, detail="Sponsor name is required.")

    amount_paise = to_paise(req.amount)

    if req.category not in SPONSOR_CATEGORIES:
        raise HTTPException(status_code=400, detail="Select a valid sponsorship category.")

    if req.email and not EMAIL_REGEX.match(req.email.strip()):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")

    if req.phone and not PHONE_REGEX.match(req.phone.strip()):
        raise HTTPException(status_code=400, detail="Enter a valid 10-digit phone number.")

    payment_status = "Pledged"
    received_at = None
    if req.payment_status and req.payment_status.strip().capitalize() == "Received":
        payment_status = "Received"
        received_at = clock.now().strftime("%Y-%m-%d %H:%M:%S")

    now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")
    sponsor = models.Sponsor(
        event_id=req.event_id,
        name=req.name.strip(),
        contact_person=req.contact_person.strip() if req.contact_person else None,
        email=req.email.strip() if req.email else None,
        phone=req.phone.strip() if req.phone else None,
        amount_paise=amount_paise,
        category=req.category,
        payment_status=payment_status,
        received_at=received_at,
        created_at=now_str
    )
    db.add(sponsor)
    db.commit()
    db.refresh(sponsor)
    invalidate_all_read_caches()

    notify_hook("sponsor_added", sponsor=sponsor)
    return format_sponsor(sponsor)


@router.get("/api/sponsors/{sponsor_id}")
def get_sponsor(
    sponsor_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    sponsor = db.query(models.Sponsor).filter(models.Sponsor.id == sponsor_id).first()
    if not sponsor:
        raise HTTPException(status_code=404, detail="Sponsor not found")
    return format_sponsor(sponsor)


@router.put("/api/sponsors/{sponsor_id}")
def update_sponsor(
    sponsor_id: int,
    req: schemas.SponsorUpdateRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    sponsor = db.query(models.Sponsor).filter(models.Sponsor.id == sponsor_id).first()
    if not sponsor:
        raise HTTPException(status_code=404, detail="Sponsor not found")

    if req.name is not None:
        if not req.name.strip():
            raise HTTPException(status_code=400, detail="Sponsor name is required.")
        sponsor.name = req.name.strip()

    if req.amount is not None:
        sponsor.amount_paise = to_paise(req.amount)

    if req.category is not None:
        if req.category not in SPONSOR_CATEGORIES:
            raise HTTPException(status_code=400, detail="Select a valid sponsorship category.")
        sponsor.category = req.category

    if req.contact_person is not None:
        sponsor.contact_person = req.contact_person.strip() if req.contact_person else None

    if req.email is not None:
        if req.email and not EMAIL_REGEX.match(req.email.strip()):
            raise HTTPException(status_code=400, detail="Enter a valid email address.")
        sponsor.email = req.email.strip() if req.email else None

    if req.phone is not None:
        if req.phone and not PHONE_REGEX.match(req.phone.strip()):
            raise HTTPException(status_code=400, detail="Enter a valid 10-digit phone number.")
        sponsor.phone = req.phone.strip() if req.phone else None

    if req.payment_status is not None:
        cap = req.payment_status.strip().capitalize()
        if cap in ("Pledged", "Received"):
            sponsor.payment_status = cap
            if cap == "Received" and not sponsor.received_at:
                sponsor.received_at = clock.now().strftime("%Y-%m-%d %H:%M:%S")

    db.commit()
    db.refresh(sponsor)
    invalidate_all_read_caches()
    return format_sponsor(sponsor)


@router.put("/api/sponsors/{sponsor_id}/received")
def mark_sponsor_received(
    sponsor_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    sponsor = db.query(models.Sponsor).filter(models.Sponsor.id == sponsor_id).first()
    if not sponsor:
        raise HTTPException(status_code=404, detail="Sponsor not found")

    sponsor.payment_status = "Received"
    sponsor.received_at = clock.now().strftime("%Y-%m-%d %H:%M:%S")
    db.commit()
    db.refresh(sponsor)
    invalidate_all_read_caches()
    return format_sponsor(sponsor)


@router.delete("/api/sponsors/{sponsor_id}", status_code=204)
def delete_sponsor(
    sponsor_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    sponsor = db.query(models.Sponsor).filter(models.Sponsor.id == sponsor_id).first()
    if not sponsor:
        raise HTTPException(status_code=404, detail="Sponsor not found")

    db.delete(sponsor)
    db.commit()
    invalidate_all_read_caches()
    return None
