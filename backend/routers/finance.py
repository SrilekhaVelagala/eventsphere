from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional, List
import clock
import models
import schemas
from database import get_db
from auth_deps import get_current_user, require_roles
from services.money import to_paise, from_paise, format_inr
from services.finance import (
    set_event_budget,
    get_event_budget_metrics,
    get_finance_summary,
    reconcile_finance,
    EXPENSE_CATEGORIES
)
from services.notification_service import notify_hook
from services.cache_utils import invalidate_all_read_caches

router = APIRouter(tags=["Finance"])


def format_expense(exp: models.Expense) -> dict:
    return {
        "id": exp.id,
        "event_id": exp.event_id,
        "event_name": exp.event.name if exp.event else None,
        "category": exp.category,
        "description": exp.description,
        "amount": from_paise(exp.amount_paise),
        "amount_paise": exp.amount_paise,
        "expense_date": exp.expense_date,
        "vendor_id": exp.vendor_id,
        "vendor_name": exp.vendor.company_name if exp.vendor else None,
        "requested_by_user_id": exp.requested_by_user_id,
        "requested_by_name": exp.requested_by.name if exp.requested_by else None,
        "status": exp.status,
        "decided_by_user_id": exp.decided_by_user_id,
        "decided_by_name": exp.decided_by.name if exp.decided_by else None,
        "decided_at": exp.decided_at,
        "decision_note": exp.decision_note,
        "created_at": exp.created_at,
        "updated_at": exp.updated_at
    }


# ==========================================
# BUDGET ENDPOINTS
# ==========================================

@router.get("/api/budgets")
def list_budgets(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    events = db.query(models.Event).all()
    return [get_event_budget_metrics(db, ev.id) for ev in events]


@router.get("/api/finance/summary")
def get_summary(
    event_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    return get_finance_summary(db, event_id=event_id)


@router.get("/api/finance/reconcile")
def get_reconcile(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    return reconcile_finance(db)


@router.get("/api/events/{event_id}/budget")
def get_event_budget_endpoint(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    return get_event_budget_metrics(db, event_id)


@router.put("/api/events/{event_id}/budget")
def update_event_budget_endpoint(
    event_id: int,
    req: schemas.BudgetUpdateRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    paise = to_paise(req.total_budget)
    set_event_budget(db, event_id, paise, current_user, notes=req.notes)
    invalidate_all_read_caches()
    return get_event_budget_metrics(db, event_id)


# ==========================================
# EXPENSE ENDPOINTS
# ==========================================

@router.get("/api/expenses")
def list_expenses(
    response: Response,
    event_id: Optional[int] = None,
    status: Optional[str] = None,
    category: Optional[str] = None,
    page: Optional[int] = None,
    page_size: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role == "Attendee":
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to do this."
        )

    query = db.query(models.Expense)

    if current_user.role == "Vendor":
        query = query.filter(models.Expense.requested_by_user_id == current_user.id)

    if event_id:
        query = query.filter(models.Expense.event_id == event_id)
    if status:
        query = query.filter(models.Expense.status == status)
    if category:
        query = query.filter(models.Expense.category == category)

    total_count = query.count()
    response.headers["X-Total-Count"] = str(total_count)

    query = query.order_by(models.Expense.id.desc())

    if page is not None and page_size is not None:
        expenses = query.offset((page - 1) * page_size).limit(page_size).all()
    else:
        expenses = query.all()

    return [format_expense(e) for e in expenses]


@router.get("/api/expenses/{expense_id}")
def get_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role == "Attendee":
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    expense = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")

    if current_user.role == "Vendor" and expense.requested_by_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    return format_expense(expense)


@router.post("/api/expenses", status_code=201)
def create_expense(
    req: schemas.ExpenseCreateRequest,
    allow_over_budget: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role == "Attendee":
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    event = db.query(models.Event).filter(models.Event.id == req.event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    if req.category not in EXPENSE_CATEGORIES:
        raise HTTPException(status_code=400, detail="Select a valid expense category.")

    if not req.description or not req.description.strip():
        raise HTTPException(status_code=400, detail="Description is required.")

    amount_paise = to_paise(req.amount)
    now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")
    exp_date = req.expense_date or clock.now().strftime("%Y-%m-%d")

    if current_user.role == "Vendor":
        if not current_user.vendor_id:
            raise HTTPException(
                status_code=403,
                detail="You can only request expenses for events you are assigned to."
            )
        assignment = db.query(models.EventVendorAssignment).filter(
            models.EventVendorAssignment.event_id == req.event_id,
            models.EventVendorAssignment.vendor_id == current_user.vendor_id
        ).first()
        if not assignment:
            raise HTTPException(
                status_code=403,
                detail="You can only request expenses for events you are assigned to."
            )

        status_val = "Pending"
        decided_by_id = None
        decided_at_val = None
        vendor_id = current_user.vendor_id
    else:
        # Admin or Organizer: immediately Approved within budget
        eb = db.query(models.EventBudget).filter(models.EventBudget.event_id == req.event_id).first()
        total_budget_paise = eb.total_paise if eb else int(round((event.budget or 0.0) * 100))

        if total_budget_paise <= 0:
            raise HTTPException(
                status_code=400,
                detail="Set a budget for this event before adding expenses."
            )

        current_approved = db.query(
            func.coalesce(func.sum(models.Expense.amount_paise), 0)
        ).filter(
            models.Expense.event_id == req.event_id,
            models.Expense.status == "Approved"
        ).scalar() or 0

        if current_approved + amount_paise > total_budget_paise:
            if not (current_user.role == "Admin" and allow_over_budget):
                excess_rupees = from_paise(current_approved + amount_paise - total_budget_paise)
                raise HTTPException(
                    status_code=400,
                    detail=f"This expense would exceed the event budget by ₹{format_inr(excess_rupees)}."
                )

        status_val = "Approved"
        decided_by_id = current_user.id
        decided_at_val = now_str
        vendor_id = req.vendor_id

    expense = models.Expense(
        event_id=req.event_id,
        category=req.category,
        description=req.description.strip(),
        amount_paise=amount_paise,
        expense_date=exp_date,
        vendor_id=vendor_id,
        requested_by_user_id=current_user.id,
        status=status_val,
        decided_by_user_id=decided_by_id,
        decided_at=decided_at_val,
        decision_note=None,
        created_at=now_str,
        updated_at=now_str
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)
    invalidate_all_read_caches()

    if status_val == "Pending":
        notify_hook("expense_submitted", expense=expense)
    elif status_val == "Approved":
        notify_hook("expense_approved", expense=expense)

    return format_expense(expense)


@router.put("/api/expenses/{expense_id}")
def update_expense(
    expense_id: int,
    req: schemas.ExpenseUpdateRequest,
    allow_over_budget: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role == "Attendee":
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    expense = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")

    if current_user.role == "Vendor":
        if expense.requested_by_user_id != current_user.id or expense.status != "Pending":
            raise HTTPException(
                status_code=403,
                detail="You can only change your own pending requests."
            )

    if req.category is not None:
        if req.category not in EXPENSE_CATEGORIES:
            raise HTTPException(status_code=400, detail="Select a valid expense category.")
        expense.category = req.category

    if req.description is not None:
        if not req.description.strip():
            raise HTTPException(status_code=400, detail="Description is required.")
        expense.description = req.description.strip()

    if req.amount is not None:
        new_paise = to_paise(req.amount)
        if expense.status == "Approved":
            eb = db.query(models.EventBudget).filter(models.EventBudget.event_id == expense.event_id).first()
            total_budget_paise = eb.total_paise if eb else int(round((expense.event.budget or 0.0) * 100))

            other_approved = db.query(
                func.coalesce(func.sum(models.Expense.amount_paise), 0)
            ).filter(
                models.Expense.event_id == expense.event_id,
                models.Expense.status == "Approved",
                models.Expense.id != expense.id
            ).scalar() or 0

            if other_approved + new_paise > total_budget_paise:
                if not (current_user.role == "Admin" and allow_over_budget):
                    excess_rupees = from_paise(other_approved + new_paise - total_budget_paise)
                    raise HTTPException(
                        status_code=400,
                        detail=f"This expense would exceed the event budget by ₹{format_inr(excess_rupees)}."
                    )
        expense.amount_paise = new_paise

    if req.expense_date is not None:
        expense.expense_date = req.expense_date

    expense.updated_at = clock.now().strftime("%Y-%m-%d %H:%M:%S")
    db.commit()
    db.refresh(expense)
    invalidate_all_read_caches()
    return format_expense(expense)


@router.delete("/api/expenses/{expense_id}", status_code=204)
def delete_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if current_user.role == "Attendee":
        raise HTTPException(status_code=403, detail="You do not have permission to do this.")

    expense = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")

    if current_user.role == "Vendor":
        if expense.requested_by_user_id != current_user.id or expense.status != "Pending":
            raise HTTPException(
                status_code=403,
                detail="You can only change your own pending requests."
            )

    db.delete(expense)
    db.commit()
    invalidate_all_read_caches()
    return None


@router.post("/api/expenses/{expense_id}/approve")
def approve_expense(
    expense_id: int,
    body: Optional[schemas.ExpenseApproveRequest] = None,
    allow_over_budget: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    expense = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")

    if expense.status != "Pending":
        raise HTTPException(status_code=400, detail="Only pending expenses can be approved.")

    eb = db.query(models.EventBudget).filter(models.EventBudget.event_id == expense.event_id).first()
    total_budget_paise = eb.total_paise if eb else int(round((expense.event.budget or 0.0) * 100))

    if total_budget_paise <= 0:
        raise HTTPException(status_code=400, detail="Set a budget for this event before adding expenses.")

    current_approved = db.query(
        func.coalesce(func.sum(models.Expense.amount_paise), 0)
    ).filter(
        models.Expense.event_id == expense.event_id,
        models.Expense.status == "Approved"
    ).scalar() or 0

    if current_approved + expense.amount_paise > total_budget_paise:
        if not (current_user.role == "Admin" and allow_over_budget):
            excess_rupees = from_paise(current_approved + expense.amount_paise - total_budget_paise)
            raise HTTPException(
                status_code=400,
                detail=f"This expense would exceed the event budget by ₹{format_inr(excess_rupees)}."
            )

    now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")
    expense.status = "Approved"
    expense.decided_by_user_id = current_user.id
    expense.decided_at = now_str
    if body and (body.decision_note or body.note):
        expense.decision_note = body.decision_note or body.note
    expense.updated_at = now_str

    db.commit()
    db.refresh(expense)
    invalidate_all_read_caches()
    notify_hook("expense_approved", expense=expense)
    return format_expense(expense)


@router.post("/api/expenses/{expense_id}/reject")
def reject_expense(
    expense_id: int,
    body: Optional[schemas.ExpenseRejectRequest] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    expense = db.query(models.Expense).filter(models.Expense.id == expense_id).first()
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")

    if expense.status != "Pending":
        raise HTTPException(status_code=400, detail="Only pending expenses can be rejected.")

    reason = ""
    if body and (body.reason or body.decision_note):
        reason = (body.reason or body.decision_note).strip()

    if not reason:
        raise HTTPException(status_code=400, detail="A reason is required to reject an expense.")

    now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")
    expense.status = "Rejected"
    expense.decided_by_user_id = current_user.id
    expense.decided_at = now_str
    expense.decision_note = reason
    expense.updated_at = now_str

    db.commit()
    db.refresh(expense)
    invalidate_all_read_caches()
    notify_hook("expense_rejected", expense=expense)
    return format_expense(expense)
