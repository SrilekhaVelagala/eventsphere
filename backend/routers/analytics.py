from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any, List

from database import get_db
import models
from auth_deps import require_roles
from services import analytics_service

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/dashboard", response_model=Dict[str, Any])
def get_dashboard(
    from_date: Optional[str] = Query(None, alias="from", description="ISO start date YYYY-MM-DD"),
    to_date: Optional[str] = Query(None, alias="to", description="ISO end date YYYY-MM-DD"),
    event_id: Optional[int] = Query(None, description="Optional event ID filter"),
    no_cache: bool = Query(False, description="Bypass in-memory cache for live consistency tests"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    """
    Returns full interactive dashboard analytics: summary cards with previous-period change %,
    event timeline, registration trends, budget utilization, category distribution, and upcoming events.
    Restricted to Admin and Organizer roles.
    """
    return analytics_service.get_dashboard_analytics(
        db,
        from_date_str=from_date,
        to_date_str=to_date,
        event_id=event_id,
        no_cache=no_cache
    )


@router.get("/events-timeline", response_model=List[Dict[str, Any]])
def get_timeline(
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
    event_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    """
    Returns event statistics timeline grouped by month (created, completed, upcoming, cancelled).
    """
    from_iso, to_iso, _, _ = analytics_service.parse_and_validate_dates(from_date, to_date)
    return analytics_service.get_events_timeline(db, from_iso, to_iso, event_id=event_id)


@router.get("/registrations-trend", response_model=List[Dict[str, Any]])
def get_trend(
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
    event_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    """
    Returns attendee registration trends (registrations, cancellations, check-ins) grouped by period.
    """
    from_iso, to_iso, _, _ = analytics_service.parse_and_validate_dates(from_date, to_date)
    return analytics_service.get_registrations_trend(db, from_iso, to_iso, event_id=event_id)


@router.get("/budget-utilization", response_model=Dict[str, Any])
def get_budget(
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
    event_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    """
    Returns budget utilization metrics: used, pending, remaining, percent, breakdown by category and top events.
    """
    from_iso, to_iso, _, _ = analytics_service.parse_and_validate_dates(from_date, to_date)
    return analytics_service.get_budget_utilization(db, from_iso, to_iso, event_id=event_id)


@router.get("/category-distribution", response_model=List[Dict[str, Any]])
def get_category_dist(
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
    event_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    """
    Returns event category distribution (category, event count, attendee count, percentage).
    """
    from_iso, to_iso, _, _ = analytics_service.parse_and_validate_dates(from_date, to_date)
    return analytics_service.get_category_distribution(db, from_iso, to_iso, event_id=event_id)
