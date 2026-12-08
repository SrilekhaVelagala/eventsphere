from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

import models
from database import get_db
from auth_deps import require_roles
from services.reminders import run_reminders
from services.notification_service import retry_failed

router = APIRouter(tags=["Automation"])


class RunRemindersRequest(BaseModel):
    now: Optional[str] = None


@router.post("/api/automation/run-reminders")
def run_reminders_endpoint(
    body: Optional[RunRemindersRequest] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin"))
):
    simulated_now = body.now if body else None
    result = run_reminders(db, now=simulated_now)
    return result


@router.post("/api/automation/retry-failed")
def retry_failed_endpoint(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin"))
):
    count = retry_failed(db)
    return {"status": "success", "retried_success_count": count}
