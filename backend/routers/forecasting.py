from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from database import get_db
import models
from auth_deps import require_roles, get_current_user
from services import forecast_service


router = APIRouter(
    prefix="/api/forecast",
    tags=["Operational Forecasting"]
)


class ForecastRunRequest(BaseModel):
    months: Optional[int] = Field(default=6, ge=1, le=12)


@router.get(
    "/summary",
    summary="Get forecast summary cards and insights",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def get_forecast_summary(
    months: int = Query(6, ge=1, le=12),
    db: Session = Depends(get_db)
):
    return forecast_service.get_forecast_summary(db, horizon_months=months)


@router.get(
    "/attendance",
    summary="Get historical and forecast monthly attendance series",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def get_attendance_forecast(
    months: int = Query(6, ge=1, le=12),
    db: Session = Depends(get_db)
):
    return forecast_service.get_attendance_forecast(db, horizon_months=months)


@router.get(
    "/events",
    summary="Get upcoming forecasted events with estimated attendees based on historical category ratios",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def get_forecast_events(
    db: Session = Depends(get_db)
):
    return forecast_service.get_expected_attendees_per_upcoming_event(db)


@router.get(
    "/resources",
    summary="Get monthly resource and equipment demand forecast with shortfall detection",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def get_resource_demand_forecast(
    months: int = Query(6, ge=1, le=12),
    db: Session = Depends(get_db)
):
    return forecast_service.get_resource_demand_forecast(db, horizon_months=months)


@router.post(
    "/run",
    summary="Trigger operational forecasting analysis and persist run log",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def run_forecast_analysis(
    req: Optional[ForecastRunRequest] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    horizon = req.months if req else 6
    return forecast_service.run_forecast_analysis(
        db=db,
        horizon_months=horizon,
        user_id=current_user.id,
        username=current_user.name or current_user.username
    )


@router.get(
    "/integrations",
    summary="Check integration connectivity and latency across all operational subsystems",
    dependencies=[Depends(require_roles("Admin", "Organizer"))]
)
def get_forecast_integrations(
    db: Session = Depends(get_db)
):
    return forecast_service.get_integration_status(db)
