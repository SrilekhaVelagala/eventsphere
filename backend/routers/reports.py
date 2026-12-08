import os
import re
import datetime
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response, StreamingResponse, FileResponse
from sqlalchemy.orm import Session

import clock
import config
import models
from database import SessionLocal
from auth_deps import get_db, require_roles
from services import report_service

router = APIRouter(prefix="/api/reports", tags=["Reports"])

VALID_REPORT_TYPES = {
    "event_performance": "Event_Performance",
    "events": "Event_Performance",
    "attendee_registrations": "Attendee_Registrations",
    "attendees": "Attendee_Registrations",
    "budget": "Budget_Report",
    "finances": "Budget_Report",
    "vendor_performance": "Vendor_Performance",
    "vendors": "Vendor_Performance",
}

VALID_FORMATS = {"json", "csv", "pdf"}


def validate_date_range(from_date: Optional[str], to_date: Optional[str]):
    """Validates that from_date <= to_date."""
    if from_date and to_date:
        try:
            d_from = datetime.date.fromisoformat(from_date)
            d_to = datetime.date.fromisoformat(to_date)
            if d_from > d_to:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid date range: the start date must be before the end date."
                )
        except ValueError:
            pass  # Let service handle or query ignore malformed dates


# ==========================================
# 0. EXISTING REPORTS SUMMARY
# ==========================================

@router.get("/summary")
def get_report_summary(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    events = db.query(models.Event).all()
    venues = db.query(models.Venue).all()
    resources = db.query(models.Resource).all()
    allocations = db.query(models.EventResourceAllocation).all()
    attendees = db.query(models.Attendee).all()
    assignments = db.query(models.EventVendorAssignment).all()

    today_str = clock.today().isoformat()
    upcoming_events_count = len([e for e in events if e.date >= today_str and e.status not in ("Cancelled", "Completed")])

    free_venues_today = 0
    for v in venues:
        if v.availability != "Maintenance":
            has_booking_today = any(
                e.venue_id == v.id and e.date == today_str and e.status != "Cancelled"
                for e in events
            )
            if not has_booking_today:
                free_venues_today += 1

    total_reg = len(attendees)
    confirmed_reg = len([a for a in attendees if a.status == "Confirmed"])
    cancelled_reg = len([a for a in attendees if a.status == "Cancelled"])
    active_reg = max(0, total_reg - cancelled_reg)

    checked_in_count = sum(1 for a in attendees if a.check_in is not None)
    absent_count = max(0, active_reg - checked_in_count)
    att_rate = round((checked_in_count / active_reg * 100), 1) if active_reg > 0 else 0.0

    return {
        "total_events": len(events),
        "upcoming_events": upcoming_events_count,
        "total_venues": len(venues),
        "available_venues": free_venues_today,
        "total_resources": len(resources),
        "total_resource_items": sum(r.total_quantity for r in resources),
        "available_resource_items": sum(r.available_quantity for r in resources),
        "total_allocations": len(allocations),
        "total_attendees": len(attendees),
        "registrations": {
            "total": total_reg,
            "confirmed": confirmed_reg,
            "cancelled": cancelled_reg,
            "active": active_reg,
        },
        "attendance": {
            "checked_in": checked_in_count,
            "absent": absent_count,
            "rate_percent": att_rate,
        },
        "total_vendors": len(assignments),
    }


# ==========================================
# 1. EXPORT ALL (ZIP ARCHIVE OF ALL 4 CSVs)
# ==========================================

@router.get("/export-all")
def export_all_reports(
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    validate_date_range(from_date, to_date)
    filters = {"from": from_date, "to": to_date}

    user_name = getattr(current_user, "username", "Admin")
    user_id = getattr(current_user, "id", None)

    zip_bytes, zip_filename = report_service.generate_zip_export(
        db=db,
        filters=filters,
        user_id=user_id,
        user_name=user_name
    )

    headers = {
        "Content-Disposition": f'attachment; filename="{zip_filename}"',
        "Content-Type": "application/zip",
        "X-Total-Count": "4"
    }

    return Response(content=zip_bytes, media_type="application/zip", headers=headers)


# ==========================================
# 2. REPORT HISTORY & RE-DOWNLOAD
# ==========================================

@router.get("/history")
def get_report_history(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    reports = db.query(models.GeneratedReport).order_by(models.GeneratedReport.id.desc()).limit(100).all()
    res = []
    for r in reports:
        res.append({
            "id": r.id,
            "name": r.name,
            "type": r.report_type,
            "format": r.format,
            "generated_by": r.generated_by or "System",
            "generated_at": r.generated_at,
            "size": r.file_size
        })
    return res


@router.get("/history/{report_id}/download")
@router.get("/download/{report_id}")
def download_historical_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    if report_id > 2_147_483_647 or report_id < 1:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    report = db.query(models.GeneratedReport).filter(models.GeneratedReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    # Path traversal protection
    real_reports_dir = os.path.abspath(config.REPORTS_DIR)
    real_file_path = os.path.abspath(report.file_path)

    if not real_file_path.startswith(real_reports_dir) or not os.path.exists(real_file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    with open(real_file_path, "rb") as f:
        file_bytes = f.read()

    media_type = "application/octet-stream"
    if report.format == "csv":
        media_type = "text/csv; charset=utf-8"
    elif report.format == "pdf":
        media_type = "application/pdf"
    elif report.format == "zip":
        media_type = "application/zip"

    headers = {
        "Content-Disposition": f'attachment; filename="{report.name}"',
        "Content-Type": media_type
    }

    return Response(content=file_bytes, media_type=media_type, headers=headers)


# ==========================================
# 3. INDIVIDUAL REPORT ENDPOINT
# ==========================================

@router.get("/{report_type}")
def get_report(
    report_type: str,
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
    event_id: Optional[int] = Query(None),
    venue_id: Optional[int] = Query(None),
    category: Optional[str] = Query(None),
    format: str = Query("json"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("Admin", "Organizer"))
):
    # Validate report type
    norm_type = report_type.lower()
    if norm_type not in VALID_REPORT_TYPES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    # Validate format
    norm_format = format.lower()
    if norm_format not in VALID_FORMATS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported report format.")

    # Validate date range
    validate_date_range(from_date, to_date)

    filters = {
        "from": from_date,
        "to": to_date,
        "event_id": event_id,
        "venue_id": venue_id,
        "category": category
    }

    user_name = getattr(current_user, "username", "Admin")
    user_id = getattr(current_user, "id", None)

    # 1. Fetch report data and release read snapshot before CPU-bound formatting
    row_limit = 2000 if (norm_format == "pdf" and norm_type in ("attendee_registrations", "attendees")) else None
    data = report_service.get_report_data(
        report_type=norm_type,
        db=db,
        filters=filters,
        is_admin_or_org=(current_user.role in ("Admin", "Organizer")),
        limit_rows=row_limit
    )
    db.commit()

    # 2. JSON Format
    if norm_format == "json":
        return data

    today_str = clock.today().isoformat()
    base_title = VALID_REPORT_TYPES[norm_type]

    # 3. CSV Format
    if norm_format == "csv":
        csv_filename = f"{base_title}_{today_str}.csv"
        csv_bytes = report_service.generate_csv_bytes(data)

        # Log & persist under REPORTS_DIR
        report_service.save_and_log_report(
            db=db,
            report_type=norm_type,
            format_type="csv",
            content_bytes=csv_bytes,
            filename=csv_filename,
            parameters=filters,
            user_id=user_id,
            user_name=user_name
        )

        headers = {
            "Content-Disposition": f'attachment; filename="{csv_filename}"',
            "Content-Type": "text/csv; charset=utf-8",
            "X-Total-Count": str(len(data.get("rows", [])))
        }

        # Return streaming generator for memory efficiency
        return StreamingResponse(
            report_service.generate_csv_stream(data),
            media_type="text/csv; charset=utf-8",
            headers=headers
        )

    # 4. PDF Format
    if norm_format == "pdf":
        pdf_filename = f"{base_title}_{today_str}.pdf"
        pdf_bytes = report_service.generate_pdf_bytes(data, user_name=user_name)

        # Log & persist under REPORTS_DIR
        report_service.save_and_log_report(
            db=db,
            report_type=norm_type,
            format_type="pdf",
            content_bytes=pdf_bytes,
            filename=pdf_filename,
            parameters=filters,
            user_id=user_id,
            user_name=user_name
        )

        headers = {
            "Content-Disposition": f'attachment; filename="{pdf_filename}"',
            "Content-Type": "application/pdf",
            "X-Total-Count": str(len(data.get("rows", [])))
        }

        return Response(content=pdf_bytes, media_type="application/pdf", headers=headers)
