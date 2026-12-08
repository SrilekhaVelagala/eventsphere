from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from database import get_db
import models
from auth_deps import require_roles
from services import optimization_service


router = APIRouter(
    prefix="/api/optimization",
    tags=["Resource Optimization"]
)


class ResourceItem(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    quantity: int = Field(default=1, ge=1)


class RecommendationRequest(BaseModel):
    date: str
    start_time: str
    end_time: str
    expected_attendees: int = Field(..., ge=1)
    resources: Optional[List[Dict[str, Any]]] = None


@router.get(
    "/summary",
    summary="Get resource utilization summary cards and high-level optimization metrics",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def get_optimization_summary(
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
    db: Session = Depends(get_db)
):
    f_date, t_date, days = optimization_service.get_date_window(from_date, to_date)
    return optimization_service.get_optimization_summary(db, f_date, t_date, days)


@router.get(
    "/alerts",
    summary="Get optimization alerts (overbooked venues, low stock equipment, unused resources)",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def get_optimization_alerts(
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
    db: Session = Depends(get_db)
):
    f_date, t_date, _ = optimization_service.get_date_window(from_date, to_date)
    return optimization_service.get_optimization_alerts(db, f_date, t_date)


@router.get(
    "/utilization-trend",
    summary="Get monthly resource utilization trend per category",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def get_utilization_trend(
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
    db: Session = Depends(get_db)
):
    f_date, t_date, _ = optimization_service.get_date_window(from_date, to_date)
    return optimization_service.get_utilization_trend(db, f_date, t_date)


@router.post(
    "/recommend",
    summary="Recommend ranked venues and verify resource availability with reasons",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def recommend_resources(
    req: RecommendationRequest,
    db: Session = Depends(get_db)
):
    return optimization_service.recommend_resources(
        db=db,
        date=req.date,
        start_time=req.start_time,
        end_time=req.end_time,
        expected_attendees=req.expected_attendees,
        requested_resources=req.resources
    )


@router.get(
    "/suggestions",
    summary="Get right-sizing venue suggestions for upcoming events with low or near-capacity fill",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def get_right_sizing_suggestions(
    db: Session = Depends(get_db)
):
    return optimization_service.get_right_sizing_suggestions(db)
