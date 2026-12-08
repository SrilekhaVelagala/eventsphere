import os
import io
import csv
import json
import zipfile
import datetime
from typing import Dict, Any, List, Generator, Tuple

from sqlalchemy.orm import Session
from sqlalchemy import func, case, or_

import clock
import config
import models
from services.money import from_paise, format_inr

# ReportLab imports
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from reportlab.pdfgen import canvas
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.piecharts import Pie


class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas that computes total page count dynamically
    and draws 'Page X of Y' on every page footer.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_footer(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_footer(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748b"))
        width, height = self._pagesize
        # Left footer
        self.drawString(36, 20, "EventSphere – Smart Event Management & Analytics")
        # Right footer
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(width - 36, 20, page_str)
        # Top rule
        self.setStrokeColor(colors.HexColor("#e2e8f0"))
        self.setLineWidth(0.5)
        self.line(36, 32, width - 36, 32)
        self.restoreState()


def sanitize_csv_cell(val: Any) -> Any:
    """
    Protects against CSV Formula Injection (=, +, @, \\t, \\r, or - followed by non-digit/non-space).
    Numeric values and negative numbers stay unescaped; None becomes empty string "".
    """
    if val is None:
        return ""
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return val
    s = str(val)
    if not s:
        return ""
    if s[0] in ("=", "+", "@", "\t", "\r"):
        return "'" + s
    if s[0] == "-" and len(s) > 1 and not (s[1].isdigit() or s[1] == " "):
        return "'" + s
    return s


def parse_date_filters(filters: dict) -> Tuple[str, str]:
    from_date = filters.get("from")
    to_date = filters.get("to")
    return from_date, to_date


# ==========================================
# 1. EVENT PERFORMANCE REPORT
# ==========================================

def get_event_performance_data(db: Session, filters: dict) -> dict:
    from_date, to_date = parse_date_filters(filters)
    event_id = filters.get("event_id")
    venue_id = filters.get("venue_id")
    category = filters.get("category")

    query = db.query(models.Event)
    if from_date:
        query = query.filter(models.Event.date >= from_date)
    if to_date:
        query = query.filter(models.Event.date <= to_date)
    if event_id:
        query = query.filter(models.Event.id == int(event_id))
    if venue_id:
        query = query.filter(models.Event.venue_id == int(venue_id))
    if category:
        query = query.filter(models.Event.type == category)

    events = query.order_by(models.Event.date.desc(), models.Event.id.desc()).all()
    now_dt = clock.now()

    rows = []
    tot_expected = 0
    tot_registered = 0
    tot_checked_in = 0
    tot_budget_paise = 0
    tot_approved_paise = 0
    tot_sponsorship_paise = 0

    for ev in events:
        # Calculate event status per 3.2
        if ev.status == "Cancelled":
            calc_status = "Cancelled"
        else:
            try:
                end_dt = datetime.datetime.strptime(f"{ev.date} {ev.end_time or '17:00'}", "%Y-%m-%d %H:%M")
                calc_status = "Completed" if end_dt < now_dt else "Upcoming"
            except Exception:
                calc_status = "Completed" if ev.date < clock.today().isoformat() else "Upcoming"

        # Registrations & Check-ins
        reg_count = db.query(func.count(models.Attendee.id)).filter(
            models.Attendee.event_id == ev.id,
            models.Attendee.status == "Confirmed"
        ).scalar() or 0

        checkin_count = db.query(func.count(models.AttendanceRecord.id)).filter(
            models.AttendanceRecord.event_id == ev.id
        ).scalar() or 0

        att_rate = round((checkin_count / reg_count * 100.0), 1) if reg_count > 0 else 0.0

        # Budget & Expenses
        eb = db.query(models.EventBudget).filter(models.EventBudget.event_id == ev.id).first()
        b_paise = eb.total_paise if eb else int((ev.budget or 0) * 100)

        app_paise = db.query(func.coalesce(func.sum(models.Expense.amount_paise), 0)).filter(
            models.Expense.event_id == ev.id,
            models.Expense.status == "Approved"
        ).scalar() or 0

        spons_paise = db.query(func.coalesce(func.sum(models.Sponsor.amount_paise), 0)).filter(
            models.Sponsor.event_id == ev.id,
            models.Sponsor.payment_status == "Received"
        ).scalar() or 0

        util_pct = round((app_paise / b_paise * 100.0), 1) if b_paise > 0 else 0.0
        cost_per_att = round((app_paise / 100.0 / checkin_count), 2) if checkin_count > 0 else 0.0

        tot_expected += (ev.expected_attendees or 0)
        tot_registered += reg_count
        tot_checked_in += checkin_count
        tot_budget_paise += b_paise
        tot_approved_paise += app_paise
        tot_sponsorship_paise += spons_paise

        venue_name = ev.venue.name if ev.venue else "TBD"

        rows.append({
            "event": ev.name,
            "date": ev.date,
            "category": ev.type,
            "venue": venue_name,
            "status": calc_status,
            "expected_attendees": ev.expected_attendees or 0,
            "registered": reg_count,
            "checked_in": checkin_count,
            "attendance_rate_pct": att_rate,
            "budget": round(b_paise / 100.0, 2),
            "approved_expenses": round(app_paise / 100.0, 2),
            "utilization_pct": util_pct,
            "sponsorship": round(spons_paise / 100.0, 2),
            "cost_per_attendee": cost_per_att
        })

    overall_att_rate = round((tot_checked_in / tot_registered * 100.0), 1) if tot_registered > 0 else 0.0
    overall_util_pct = round((tot_approved_paise / tot_budget_paise * 100.0), 1) if tot_budget_paise > 0 else 0.0
    overall_cost_per_att = round((tot_approved_paise / 100.0 / tot_checked_in), 2) if tot_checked_in > 0 else 0.0

    summary = {
        "total_events": len(events),
        "total_expected_attendees": tot_expected,
        "total_registered": tot_registered,
        "total_checked_in": tot_checked_in,
        "attendance_rate_pct": overall_att_rate,
        "total_budget": round(tot_budget_paise / 100.0, 2),
        "total_approved_expenses": round(tot_approved_paise / 100.0, 2),
        "utilization_pct": overall_util_pct,
        "total_sponsorship": round(tot_sponsorship_paise / 100.0, 2),
        "cost_per_attendee": overall_cost_per_att
    }

    columns = [
        "Event", "Date", "Category", "Venue", "Status",
        "Expected Attendees", "Registered", "Checked In", "Attendance Rate (%)",
        "Budget (INR)", "Approved Expenses (INR)", "Utilization (%)",
        "Sponsorship (INR)", "Cost Per Attendee (INR)"
    ]

    return {
        "report_type": "event_performance",
        "title": "Event Performance Report",
        "filters": filters,
        "columns": columns,
        "rows": rows,
        "summary": summary
    }


# ==========================================
# 2. ATTENDEE REGISTRATIONS REPORT
# ==========================================

def get_attendee_registrations_data(db: Session, filters: dict, is_admin_or_org: bool = True, limit_rows: int = None) -> dict:
    from_date, to_date = parse_date_filters(filters)
    event_id = filters.get("event_id")
    venue_id = filters.get("venue_id")
    category = filters.get("category")

    filter_clauses = []
    if from_date:
        filter_clauses.append(models.Event.date >= from_date)
    if to_date:
        filter_clauses.append(models.Event.date <= to_date)
    if event_id:
        filter_clauses.append(models.Attendee.event_id == int(event_id))
    if venue_id:
        filter_clauses.append(models.Event.venue_id == int(venue_id))
    if category:
        filter_clauses.append(or_(models.Attendee.category == category, models.Event.type == category))

    query = db.query(
        models.Attendee.id,
        models.Attendee.ticket_id,
        models.Attendee.full_name,
        models.Attendee.email,
        models.Attendee.category,
        models.Attendee.status,
        models.Attendee.registered_at,
        models.Event.name.label("event_name"),
        models.AttendanceRecord.checked_in_at
    ).join(
        models.Event, models.Attendee.event_id == models.Event.id
    ).outerjoin(
        models.AttendanceRecord, models.AttendanceRecord.attendee_id == models.Attendee.id
    )
    if filter_clauses:
        query = query.filter(*filter_clauses)

    rows = []
    category_summary = {}
    daily_summary = {}

    if limit_rows is not None:
        # Compute exact summary totals in SQL so capped PDF exports avoid hydrating all 10k+ ORM rows
        agg = db.query(
            func.count(models.Attendee.id).label("total"),
            func.sum(case((models.Attendee.status == "Confirmed", 1), else_=0)).label("confirmed"),
            func.sum(case((models.Attendee.status != "Confirmed", 1), else_=0)).label("cancelled"),
            func.count(models.AttendanceRecord.id).label("checked_in"),
        ).join(
            models.Event, models.Attendee.event_id == models.Event.id
        ).outerjoin(
            models.AttendanceRecord, models.AttendanceRecord.attendee_id == models.Attendee.id
        )
        if filter_clauses:
            agg = agg.filter(*filter_clauses)
        agg_row = agg.first()
        total_regs = int((agg_row.total or 0) if agg_row else 0)
        tot_confirmed = int((agg_row.confirmed or 0) if agg_row else 0)
        tot_cancelled = int((agg_row.cancelled or 0) if agg_row else 0)
        tot_checked_in = int((agg_row.checked_in or 0) if agg_row else 0)
        attendees = query.order_by(models.Attendee.id.desc()).limit(limit_rows + 1).all()
    else:
        attendees = query.order_by(models.Attendee.id.desc()).all()
        total_regs = len(attendees)
        tot_confirmed = 0
        tot_cancelled = 0
        tot_checked_in = 0

    for att in attendees:
        if limit_rows is None:
            is_conf = (att.status == "Confirmed")
            if is_conf:
                tot_confirmed += 1
            else:
                tot_cancelled += 1
            if att.checked_in_at:
                tot_checked_in += 1

        cat = att.category or "General"
        category_summary[cat] = category_summary.get(cat, 0) + 1

        reg_day = (att.registered_at or "")[:10]
        if reg_day:
            daily_summary[reg_day] = daily_summary.get(reg_day, 0) + 1

        # Email is shown only to Admin / Organizer (RBAC requirement)
        email_val = att.email if is_admin_or_org else "REDACTED"

        rows.append({
            "ticket_id": att.ticket_id,
            "name": att.full_name,
            "email": email_val,
            "category": cat,
            "event": att.event_name or "",
            "registration_status": att.status,
            "registered_at": att.registered_at or "",
            "checked_in_at": att.checked_in_at or ""
        })

    att_rate = round((tot_checked_in / tot_confirmed * 100.0), 1) if tot_confirmed > 0 else 0.0

    summary = {
        "total_registrations": total_regs,
        "confirmed": tot_confirmed,
        "cancelled": tot_cancelled,
        "checked_in": tot_checked_in,
        "attendance_rate_pct": att_rate,
        "by_category": category_summary,
        "by_day": dict(sorted(daily_summary.items()))
    }

    columns = [
        "Ticket ID", "Name", "Email", "Category",
        "Event", "Registration Status", "Registered At", "Checked In At"
    ]

    return {
        "report_type": "attendee_registrations",
        "title": "Attendee Registrations Report",
        "filters": filters,
        "columns": columns,
        "rows": rows,
        "summary": summary
    }


# ==========================================
# 3. BUDGET & EXPENSES REPORT
# ==========================================

def get_budget_data(db: Session, filters: dict) -> dict:
    from_date, to_date = parse_date_filters(filters)
    event_id = filters.get("event_id")
    venue_id = filters.get("venue_id")
    category = filters.get("category")

    query = db.query(models.Event)
    if from_date:
        query = query.filter(models.Event.date >= from_date)
    if to_date:
        query = query.filter(models.Event.date <= to_date)
    if event_id:
        query = query.filter(models.Event.id == int(event_id))
    if venue_id:
        query = query.filter(models.Event.venue_id == int(venue_id))
    if category:
        query = query.filter(models.Event.type == category)

    events = query.order_by(models.Event.date.desc(), models.Event.id.desc()).all()

    rows = []
    tot_budget_paise = 0
    tot_approved_paise = 0
    tot_pending_paise = 0
    tot_rejected_paise = 0
    tot_spons_all_paise = 0
    tot_spons_rec_paise = 0
    cat_spend_paise = {}

    for ev in events:
        eb = db.query(models.EventBudget).filter(models.EventBudget.event_id == ev.id).first()
        b_paise = eb.total_paise if eb else int((ev.budget or 0) * 100)

        # Expense breakdown
        exp_rows = db.query(
            models.Expense.status,
            models.Expense.category,
            func.coalesce(func.sum(models.Expense.amount_paise), 0)
        ).filter(models.Expense.event_id == ev.id).group_by(models.Expense.status, models.Expense.category).all()

        app_p = 0
        pen_p = 0
        rej_p = 0
        ev_cat_spend = {}
        for st, c, amt in exp_rows:
            if st == "Approved":
                app_p += amt
                ev_cat_spend[c] = ev_cat_spend.get(c, 0) + amt
                cat_spend_paise[c] = cat_spend_paise.get(c, 0) + amt
            elif st == "Pending":
                pen_p += amt
            elif st == "Rejected":
                rej_p += amt

        # Sponsorships
        spons_rows = db.query(
            models.Sponsor.payment_status,
            func.coalesce(func.sum(models.Sponsor.amount_paise), 0)
        ).filter(models.Sponsor.event_id == ev.id).group_by(models.Sponsor.payment_status).all()

        s_total = 0
        s_rec = 0
        for pst, samt in spons_rows:
            s_total += samt
            if pst == "Received":
                s_rec += samt

        rem_paise = max(0, b_paise - app_p)
        util_pct = round((app_p / b_paise * 100.0), 1) if b_paise > 0 else 0.0

        tot_budget_paise += b_paise
        tot_approved_paise += app_p
        tot_pending_paise += pen_p
        tot_rejected_paise += rej_p
        tot_spons_all_paise += s_total
        tot_spons_rec_paise += s_rec

        # Category spend string e.g. "Venue: 50000.00; Catering: 20000.00" (empty string if none)
        cat_str = "; ".join([f"{k}: {v/100.0:.2f}" for k, v in ev_cat_spend.items()]) if ev_cat_spend else ""

        rows.append({
            "event": ev.name,
            "total_budget": round(b_paise / 100.0, 2),
            "approved": round(app_p / 100.0, 2),
            "pending": round(pen_p / 100.0, 2),
            "rejected": round(rej_p / 100.0, 2),
            "remaining": round(rem_paise / 100.0, 2),
            "utilization_pct": util_pct,
            "sponsorship_total": round(s_total / 100.0, 2),
            "sponsorship_received": round(s_rec / 100.0, 2),
            "category_expenses": cat_str
        })

    tot_rem_paise = max(0, tot_budget_paise - tot_approved_paise)
    overall_util = round((tot_approved_paise / tot_budget_paise * 100.0), 1) if tot_budget_paise > 0 else 0.0

    summary = {
        "total_budget": round(tot_budget_paise / 100.0, 2),
        "total_approved": round(tot_approved_paise / 100.0, 2),
        "total_pending": round(tot_pending_paise / 100.0, 2),
        "total_rejected": round(tot_rejected_paise / 100.0, 2),
        "total_remaining": round(tot_rem_paise / 100.0, 2),
        "utilization_pct": overall_util,
        "total_sponsorship": round(tot_spons_all_paise / 100.0, 2),
        "sponsorship_received": round(tot_spons_rec_paise / 100.0, 2),
        "approved_by_category": {k: round(v / 100.0, 2) for k, v in cat_spend_paise.items()}
    }

    columns = [
        "Event", "Total Budget (INR)", "Approved (INR)", "Pending (INR)",
        "Rejected (INR)", "Remaining (INR)", "Utilization (%)",
        "Sponsorship Total (INR)", "Sponsorship Received (INR)", "Expenses by Category (INR)"
    ]

    return {
        "report_type": "budget",
        "title": "Budget & Financial Report",
        "filters": filters,
        "columns": columns,
        "rows": rows,
        "summary": summary
    }


# ==========================================
# 4. VENDOR PERFORMANCE REPORT
# ==========================================

def get_vendor_performance_data(db: Session, filters: dict) -> dict:
    from_date, to_date = parse_date_filters(filters)
    event_id = filters.get("event_id")
    category = filters.get("category")

    vendors = db.query(models.Vendor).order_by(models.Vendor.company_name.asc()).all()
    today = clock.today()

    rows = []
    tot_assignments = 0
    tot_confirmed_assigns = 0
    tot_completed_assigns = 0
    tot_expenses_count = 0
    tot_approved_expenses_count = 0
    tot_approved_amt_paise = 0

    for v in vendors:
        va_query = db.query(models.EventVendorAssignment).join(models.Event, models.EventVendorAssignment.event_id == models.Event.id).filter(
            models.EventVendorAssignment.vendor_id == v.id
        )
        if from_date:
            va_query = va_query.filter(models.Event.date >= from_date)
        if to_date:
            va_query = va_query.filter(models.Event.date <= to_date)
        if event_id:
            va_query = va_query.filter(models.Event.id == int(event_id))
        if category:
            va_query = va_query.filter(models.Event.type == category)

        assignments = va_query.all()
        n_assign = len(assignments)

        n_conf = sum(1 for a in assignments if a.service_status in ("Confirmed", "Completed"))
        n_comp = sum(1 for a in assignments if a.service_status == "Completed")

        conf_pct = round((n_conf / n_assign * 100.0), 1) if n_assign > 0 else 0.0
        comp_pct = round((n_comp / n_assign * 100.0), 1) if n_assign > 0 else 0.0

        # Expenses submitted for this vendor
        exp_query = db.query(models.Expense).filter(models.Expense.vendor_id == v.id)
        if from_date:
            exp_query = exp_query.filter(models.Expense.expense_date >= from_date)
        if to_date:
            exp_query = exp_query.filter(models.Expense.expense_date <= to_date)
        if event_id:
            exp_query = exp_query.filter(models.Expense.event_id == int(event_id))

        expenses = exp_query.all()
        n_exp = len(expenses)
        app_exp = [e for e in expenses if e.status == "Approved"]
        n_app_exp = len(app_exp)
        app_amt_paise = sum(e.amount_paise for e in app_exp)

        app_pct = round((n_app_exp / n_exp * 100.0), 1) if n_exp > 0 else 0.0

        # Contract days left (plain integer or empty string if missing)
        days_left_val: Any = ""
        if getattr(v, "contract_end", None):
            try:
                c_end = datetime.date.fromisoformat(str(v.contract_end)[:10])
                diff = (c_end - today).days
                days_left_val = max(0, diff)
            except Exception:
                days_left_val = ""

        tot_assignments += n_assign
        tot_confirmed_assigns += n_conf
        tot_completed_assigns += n_comp
        tot_expenses_count += n_exp
        tot_approved_expenses_count += n_app_exp
        tot_approved_amt_paise += app_amt_paise

        contract_st = getattr(v, "contract_status", None) or getattr(v, "status", "Active") or "Active"
        services_offered = getattr(v, "service_category", None) or getattr(v, "service_type", "Services")

        rows.append({
            "vendor": v.company_name,
            "services": services_offered,
            "assignments": n_assign,
            "confirmed_pct": conf_pct,
            "completed_pct": comp_pct,
            "expense_requests": n_exp,
            "approved_pct": app_pct,
            "approved_amount": round(app_amt_paise / 100.0, 2),
            "contract_status": contract_st,
            "days_left": days_left_val
        })

    overall_conf = round((tot_confirmed_assigns / tot_assignments * 100.0), 1) if tot_assignments > 0 else 0.0
    overall_comp = round((tot_completed_assigns / tot_assignments * 100.0), 1) if tot_assignments > 0 else 0.0
    overall_app_exp = round((tot_approved_expenses_count / tot_expenses_count * 100.0), 1) if tot_expenses_count > 0 else 0.0

    summary = {
        "total_vendors": len(vendors),
        "total_assignments": tot_assignments,
        "confirmed_pct": overall_conf,
        "completed_pct": overall_comp,
        "total_expense_requests": tot_expenses_count,
        "approved_pct": overall_app_exp,
        "total_approved_amount": round(tot_approved_amt_paise / 100.0, 2)
    }

    columns = [
        "Vendor", "Services", "Assignments", "Confirmed (%)", "Completed (%)",
        "Expense Requests", "Approved (%)", "Approved Amount (INR)",
        "Contract Status", "Days Left"
    ]

    return {
        "report_type": "vendor_performance",
        "title": "Vendor Performance Report",
        "filters": filters,
        "columns": columns,
        "rows": rows,
        "summary": summary
    }


# ==========================================
# DISPATCHER
# ==========================================

def get_report_data(report_type: str, db: Session, filters: dict, is_admin_or_org: bool = True, limit_rows: int = None) -> dict:
    if report_type in ("event_performance", "events"):
        return get_event_performance_data(db, filters)
    elif report_type in ("attendee_registrations", "attendees"):
        return get_attendee_registrations_data(db, filters, is_admin_or_org, limit_rows=limit_rows)
    elif report_type in ("budget", "finances"):
        return get_budget_data(db, filters)
    elif report_type in ("vendor_performance", "vendors"):
        return get_vendor_performance_data(db, filters)
    else:
        raise ValueError(f"Unknown report type: {report_type}")


# ==========================================
# CSV GENERATOR (Streaming, BOM, Injection Safe)
# ==========================================

def generate_csv_stream(data: dict) -> Generator[bytes, None, None]:
    """
    Streams CSV bytes starting with UTF-8 BOM followed immediately by the column header row,
    plain numeric cells (no unit/% suffixes), empty missing cells, sanitized text cells, and totals.
    """
    output = io.StringIO()
    # Write UTF-8 BOM for Excel compatibility
    yield "\ufeff".encode("utf-8")

    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)

    # 1. Column header row on line 1 (no # title / metadata lines)
    columns = data.get("columns", [])
    writer.writerow([sanitize_csv_cell(c) for c in columns])
    output.seek(0)
    yield output.read().encode("utf-8")
    output.seek(0)
    output.truncate(0)

    # 2. Data rows
    rows = data.get("rows", [])
    report_type = data.get("report_type")

    row_counter = 0
    for r in rows:
        if report_type in ("event_performance", "events"):
            row_vals = [
                r.get("event"), r.get("date"), r.get("category"), r.get("venue"), r.get("status"),
                r.get("expected_attendees"), r.get("registered"), r.get("checked_in"),
                f"{r.get('attendance_rate_pct'):.1f}",
                f"{r.get('budget'):.2f}", f"{r.get('approved_expenses'):.2f}",
                f"{r.get('utilization_pct'):.1f}", f"{r.get('sponsorship'):.2f}",
                f"{r.get('cost_per_attendee'):.2f}"
            ]
        elif report_type in ("attendee_registrations", "attendees"):
            checked_in_val = r.get("checked_in_at")
            if checked_in_val == "-":
                checked_in_val = ""
            row_vals = [
                r.get("ticket_id"), r.get("name"), r.get("email"), r.get("category"),
                r.get("event"), r.get("registration_status"), r.get("registered_at"),
                checked_in_val
            ]
        elif report_type in ("budget", "finances"):
            row_vals = [
                r.get("event"), f"{r.get('total_budget'):.2f}", f"{r.get('approved'):.2f}",
                f"{r.get('pending'):.2f}", f"{r.get('rejected'):.2f}", f"{r.get('remaining'):.2f}",
                f"{r.get('utilization_pct'):.1f}", f"{r.get('sponsorship_total'):.2f}",
                f"{r.get('sponsorship_received'):.2f}", r.get("category_expenses")
            ]
        elif report_type in ("vendor_performance", "vendors"):
            dl = r.get("days_left")
            if dl == "-" or dl is None:
                dl = ""
            row_vals = [
                r.get("vendor"), r.get("services"), r.get("assignments"),
                f"{r.get('confirmed_pct'):.1f}", f"{r.get('completed_pct'):.1f}",
                r.get("expense_requests"), f"{r.get('approved_pct'):.1f}",
                f"{r.get('approved_amount'):.2f}", r.get("contract_status"), dl
            ]
        else:
            row_vals = list(r.values())

        writer.writerow([sanitize_csv_cell(val) for val in row_vals])
        row_counter += 1
        if row_counter % 250 == 0:
            output.seek(0)
            yield output.read().encode("utf-8")
            output.seek(0)
            output.truncate(0)

    if output.tell() > 0:
        output.seek(0)
        yield output.read().encode("utf-8")
        output.seek(0)
        output.truncate(0)

    # 3. Summary / Totals row
    summary = data.get("summary", {})
    if summary:
        writer.writerow([])
        if report_type in ("event_performance", "events"):
            tot_row = [
                "TOTAL / AVERAGE", "", "", "", summary.get('total_events'),
                summary.get("total_expected_attendees"), summary.get("total_registered"),
                summary.get("total_checked_in"), f"{summary.get('attendance_rate_pct'):.1f}",
                f"{summary.get('total_budget'):.2f}", f"{summary.get('total_approved_expenses'):.2f}",
                f"{summary.get('utilization_pct'):.1f}", f"{summary.get('total_sponsorship'):.2f}",
                f"{summary.get('cost_per_attendee'):.2f}"
            ]
        elif report_type in ("attendee_registrations", "attendees"):
            tot_row = [
                "TOTALS", summary.get('total_registrations'),
                f"Confirmed: {summary.get('confirmed')}", f"Cancelled: {summary.get('cancelled')}",
                "", "", "", summary.get('checked_in')
            ]
        elif report_type in ("budget", "finances"):
            tot_row = [
                "TOTALS", f"{summary.get('total_budget'):.2f}", f"{summary.get('total_approved'):.2f}",
                f"{summary.get('total_pending'):.2f}", f"{summary.get('total_rejected'):.2f}",
                f"{summary.get('total_remaining'):.2f}", f"{summary.get('utilization_pct'):.1f}",
                f"{summary.get('total_sponsorship'):.2f}", f"{summary.get('sponsorship_received'):.2f}", ""
            ]
        elif report_type in ("vendor_performance", "vendors"):
            tot_row = [
                "TOTALS", f"{summary.get('total_vendors')} Vendors", summary.get("total_assignments"),
                f"{summary.get('confirmed_pct'):.1f}", f"{summary.get('completed_pct'):.1f}",
                summary.get("total_expense_requests"), f"{summary.get('approved_pct'):.1f}",
                f"{summary.get('total_approved_amount'):.2f}", "", ""
            ]
        else:
            tot_row = ["TOTALS"]

        writer.writerow([sanitize_csv_cell(val) for val in tot_row])
        output.seek(0)
        yield output.read().encode("utf-8")
        output.seek(0)
        output.truncate(0)


def generate_csv_bytes(data: dict) -> bytes:
    """Collects streaming CSV generator into complete bytes."""
    return b"".join(generate_csv_stream(data))


# ==========================================
# PDF GENERATOR (ReportLab A4 Landscape)
# ==========================================

def generate_pdf_bytes(data: dict, user_name: str = "Admin") -> bytes:
    """
    Generates styled A4 Landscape PDF with title, metadata table,
    ReportLab chart, paginated table with 2,000-row limit, totals row, and Page X of Y canvas.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=45
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0f172a")
    )
    meta_style = ParagraphStyle(
        "DocMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#334155")
    )
    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#1e293b")
    )
    header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=10,
        textColor=colors.white
    )
    totals_style = ParagraphStyle(
        "TableTotals",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#0f172a")
    )

    story = []

    # 1. Header & Title
    story.append(Paragraph(data.get("title", "EventSphere Report"), title_style))
    story.append(Spacer(1, 8))

    # 2. Metadata / Filters Block
    filters = data.get("filters", {})
    f_period = f"{filters.get('from', 'Start')} to {filters.get('to', 'Present')}"
    f_event = f"Event ID: {filters.get('event_id')}" if filters.get("event_id") else "All Events"
    f_venue = f"Venue ID: {filters.get('venue_id')}" if filters.get("venue_id") else "All Venues"
    f_cat = f"Category: {filters.get('category')}" if filters.get("category") else "All Categories"

    gen_time = clock.now().strftime("%Y-%m-%d %H:%M:%S")

    meta_table_data = [
        [
            Paragraph(f"<b>Filter Period:</b> {f_period}", meta_style),
            Paragraph(f"<b>Event Filter:</b> {f_event}", meta_style),
            Paragraph(f"<b>Generated By:</b> {user_name}", meta_style),
        ],
        [
            Paragraph(f"<b>Venue Filter:</b> {f_venue}", meta_style),
            Paragraph(f"<b>Category Filter:</b> {f_cat}", meta_style),
            Paragraph(f"<b>Generated At:</b> {gen_time}", meta_style),
        ]
    ]
    meta_table = Table(meta_table_data, colWidths=[250, 250, 260])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#f1f5f9")),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # 3. Chart where simple (Bar chart of top 5 events or categories)
    report_type = data.get("report_type")
    rows = data.get("rows", [])
    if rows and len(rows) > 0:
        try:
            if report_type in ("event_performance", "events"):
                d = Drawing(760, 100)
                bc = VerticalBarChart()
                bc.x = 40
                bc.y = 15
                bc.height = 70
                bc.width = 700
                top_slice = rows[:6]
                bc.data = [[r.get("registered", 0) for r in top_slice], [r.get("checked_in", 0) for r in top_slice]]
                bc.categoryAxis.categoryNames = [r.get("event", "")[:12] for r in top_slice]
                bc.categoryAxis.labels.fontSize = 7
                bc.categoryAxis.labels.dy = -10
                bc.bars[0].fillColor = colors.HexColor("#3b82f6")
                bc.bars[1].fillColor = colors.HexColor("#10b981")
                d.add(bc)
                story.append(d)
                story.append(Spacer(1, 8))
            elif report_type in ("budget", "finances"):
                d = Drawing(760, 100)
                bc = VerticalBarChart()
                bc.x = 60
                bc.y = 15
                bc.height = 70
                bc.width = 680
                top_slice = rows[:6]
                bc.data = [[r.get("total_budget", 0) for r in top_slice], [r.get("approved", 0) for r in top_slice]]
                bc.categoryAxis.categoryNames = [r.get("event", "")[:12] for r in top_slice]
                bc.categoryAxis.labels.fontSize = 7
                bc.categoryAxis.labels.dy = -10
                bc.bars[0].fillColor = colors.HexColor("#6366f1")
                bc.bars[1].fillColor = colors.HexColor("#ef4444")
                d.add(bc)
                story.append(d)
                story.append(Spacer(1, 8))
        except Exception:
            pass  # Fallback gracefully if chart data is irregular

    # 4. Limit to 2,000 rows with note if exceeded
    summary = data.get("summary", {})
    total_available = summary.get("total_registrations", len(rows)) if report_type in ("attendee_registrations", "attendees") else len(rows)
    limit_note = None
    if len(rows) > 2000 or total_available > 2000:
        limit_note = f"Showing first 2,000 of {total_available:,} rows. Use CSV for the full data."
        display_rows = rows[:2000]
    else:
        display_rows = rows

    if limit_note:
        story.append(Paragraph(f"<b>Note:</b> {limit_note}", ParagraphStyle('LimitNote', parent=styles['Normal'], textColor=colors.HexColor('#b91c1c'), fontSize=8)))
        story.append(Spacer(1, 6))

    # 5. Table Construction (plain strings + single ROWBACKGROUNDS command for fast rendering)
    columns = data.get("columns", [])
    num_cols = max(1, len(columns))
    page_width = 769  # Landscape A4 printable width (841.89 - 72)

    if report_type in ("attendee_registrations", "attendees") and num_cols == 8:
        col_widths = [72, 110, 145, 65, 130, 67, 90, 90]
    elif report_type in ("event_performance", "events") and num_cols == 14:
        col_widths = [95, 52, 54, 72, 52, 46, 46, 44, 48, 56, 56, 46, 56, 46]
    elif report_type in ("budget", "finances") and num_cols == 10:
        col_widths = [110, 66, 64, 62, 62, 66, 56, 70, 70, 143]
    elif report_type in ("vendor_performance", "vendors") and num_cols == 10:
        col_widths = [105, 110, 56, 56, 56, 62, 56, 76, 68, 54]
        scale = page_width / sum(col_widths)
        col_widths = [round(w * scale, 1) for w in col_widths]
    else:
        col_widths = [page_width / num_cols] * num_cols

    # Use short readable header labels so plain table headers wrap neatly with Paragraphs
    table_data = [[Paragraph(str(c), header_style) for c in columns]]

    if not display_rows:
        empty_row = [Paragraph("<i>No data found for the selected filters.</i>", cell_style)] + [""] * (num_cols - 1)
        table_data.append(empty_row)
    else:
        for r in display_rows:
            if report_type in ("event_performance", "events"):
                row_vals = [
                    str(r.get("event") or "")[:20], str(r.get("date") or ""), str(r.get("category") or "")[:12],
                    str(r.get("venue") or "")[:16], str(r.get("status") or ""),
                    str(r.get("expected_attendees")), str(r.get("registered")), str(r.get("checked_in")),
                    f"{r.get('attendance_rate_pct'):.1f}%",
                    f"{r.get('budget'):.2f}", f"{r.get('approved_expenses'):.2f}",
                    f"{r.get('utilization_pct'):.1f}%", f"{r.get('sponsorship'):.2f}",
                    f"{r.get('cost_per_attendee'):.2f}"
                ]
            elif report_type in ("attendee_registrations", "attendees"):
                row_vals = [
                    str(r.get("ticket_id") or "")[:16], str(r.get("name") or "")[:24],
                    str(r.get("email") or "")[:30], str(r.get("category") or "")[:14],
                    str(r.get("event") or "")[:26], str(r.get("registration_status") or "")[:12],
                    str(r.get("registered_at") or "")[:16], str(r.get("checked_in_at") or "-")[:16]
                ]
            elif report_type in ("budget", "finances"):
                row_vals = [
                    str(r.get("event") or "")[:22], f"{r.get('total_budget'):.2f}", f"{r.get('approved'):.2f}",
                    f"{r.get('pending'):.2f}", f"{r.get('rejected'):.2f}", f"{r.get('remaining'):.2f}",
                    f"{r.get('utilization_pct'):.1f}%", f"{r.get('sponsorship_total'):.2f}",
                    f"{r.get('sponsorship_received'):.2f}", str(r.get("category_expenses") or "")[:32]
                ]
            elif report_type in ("vendor_performance", "vendors"):
                dl = r.get("days_left")
                dl_str = "-" if (dl is None or dl == "") else str(dl)
                row_vals = [
                    str(r.get("vendor") or "")[:22], str(r.get("services") or "")[:22], str(r.get("assignments")),
                    f"{r.get('confirmed_pct'):.1f}%", f"{r.get('completed_pct'):.1f}%",
                    str(r.get("expense_requests")), f"{r.get('approved_pct'):.1f}%",
                    f"{r.get('approved_amount'):.2f}", str(r.get("contract_status") or ""), dl_str
                ]
            else:
                row_vals = [str(v or "")[:28] for v in r.values()]

            table_data.append(row_vals)

    # Totals Row
    if summary and display_rows:
        if report_type in ("event_performance", "events"):
            tot_vals = [
                "TOTALS", "", "", "", f"{summary.get('total_events')} Evts",
                str(summary.get("total_expected_attendees")), str(summary.get("total_registered")),
                str(summary.get("total_checked_in")), f"{summary.get('attendance_rate_pct'):.1f}%",
                f"{summary.get('total_budget'):.2f}", f"{summary.get('total_approved_expenses'):.2f}",
                f"{summary.get('utilization_pct'):.1f}%", f"{summary.get('total_sponsorship'):.2f}",
                f"{summary.get('cost_per_attendee'):.2f}"
            ]
        elif report_type in ("attendee_registrations", "attendees"):
            tot_vals = [
                "TOTALS", f"{summary.get('total_registrations')}",
                f"Conf: {summary.get('confirmed')}", f"Canc: {summary.get('cancelled')}",
                "", "", "", f"Checked In: {summary.get('checked_in')}"
            ]
        elif report_type in ("budget", "finances"):
            tot_vals = [
                "TOTALS", f"{summary.get('total_budget'):.2f}", f"{summary.get('total_approved'):.2f}",
                f"{summary.get('total_pending'):.2f}", f"{summary.get('total_rejected'):.2f}",
                f"{summary.get('total_remaining'):.2f}", f"{summary.get('utilization_pct'):.1f}%",
                f"{summary.get('total_sponsorship'):.2f}", f"{summary.get('sponsorship_received'):.2f}", ""
            ]
        elif report_type in ("vendor_performance", "vendors"):
            tot_vals = [
                "TOTALS", f"{summary.get('total_vendors')} Vend", str(summary.get("total_assignments")),
                f"{summary.get('confirmed_pct'):.1f}%", f"{summary.get('completed_pct'):.1f}%",
                str(summary.get("total_expense_requests")), f"{summary.get('approved_pct'):.1f}%",
                f"{summary.get('total_approved_amount'):.2f}", "", ""
            ]
        else:
            tot_vals = ["TOTALS"] + [""] * (num_cols - 1)

        table_data.append(tot_vals)

    t = Table(table_data, repeatRows=1, colWidths=col_widths)
    t_style = [
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 2.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
        ('LEFTPADDING', (0, 0), (-1, -1), 3),
        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
    ]
    if not display_rows:
        t_style.append(('SPAN', (0, 1), (-1, 1)))
        t_style.append(('ALIGN', (0, 1), (-1, 1), 'CENTER'))
    else:
        body_end = -2 if (summary and display_rows) else -1
        t_style.extend([
            ('FONTNAME', (0, 1), (-1, body_end), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, body_end), 7),
            ('TEXTCOLOR', (0, 1), (-1, body_end), colors.HexColor("#1e293b")),
            ('ROWBACKGROUNDS', (0, 1), (-1, body_end), [colors.white, colors.HexColor("#f8fafc")]),
        ])

    # Bottom totals style
    if summary and display_rows:
        t_style.extend([
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, -1), (-1, -1), 7),
            ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor("#0f172a")),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor("#e2e8f0")),
            ('LINEABOVE', (0, -1), (-1, -1), 1.0, colors.HexColor("#0f172a")),
            ('LINEBELOW', (0, -1), (-1, -1), 1.0, colors.HexColor("#0f172a")),
        ])

    t.setStyle(TableStyle(t_style))
    story.append(t)

    doc.build(story, canvasmaker=NumberedCanvas)
    return buffer.getvalue()


# ==========================================
# REPORT LOGGING & DISK PERSISTENCE
# ==========================================

def save_and_log_report(
    db: Session,
    report_type: str,
    format_type: str,
    content_bytes: bytes,
    filename: str,
    parameters: dict,
    user_id: int = None,
    user_name: str = "Admin"
) -> models.GeneratedReport:
    """
    Saves the generated file to config.REPORTS_DIR and logs entry into generated_reports table.
    """
    reports_dir = os.path.abspath(config.REPORTS_DIR)
    os.makedirs(reports_dir, exist_ok=True)

    # Unique file on disk
    file_path = os.path.join(reports_dir, filename)
    with open(file_path, "wb") as f:
        f.write(content_bytes)

    file_size = len(content_bytes)

    report_record = models.GeneratedReport(
        name=filename,
        report_type=report_type,
        format=format_type,
        parameters=json.dumps(parameters) if parameters else None,
        file_path=file_path,
        file_size=file_size,
        generated_by_user_id=user_id,
        generated_by=user_name,
        generated_at=clock.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    db.add(report_record)
    db.commit()
    db.refresh(report_record)
    return report_record


# ==========================================
# ZIP EXPORT ALL (4 CSVs)
# ==========================================

def generate_zip_export(db: Session, filters: dict, user_id: int = None, user_name: str = "Admin") -> Tuple[bytes, str]:
    """
    Generates all 4 CSV reports, bundles them into a ZIP archive, saves to REPORTS_DIR and logs.
    """
    today_str = clock.today().isoformat()
    zip_buffer = io.BytesIO()

    report_types = [
        ("event_performance", f"Event_Performance_{today_str}.csv"),
        ("attendee_registrations", f"Attendee_Registrations_{today_str}.csv"),
        ("budget", f"Budget_Report_{today_str}.csv"),
        ("vendor_performance", f"Vendor_Performance_{today_str}.csv"),
    ]

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for r_type, fname in report_types:
            data = get_report_data(r_type, db, filters, is_admin_or_org=True)
            csv_bytes = generate_csv_bytes(data)
            zip_file.writestr(fname, csv_bytes)

    zip_bytes = zip_buffer.getvalue()
    zip_filename = f"EventSphere_All_Reports_{today_str}.zip"

    save_and_log_report(
        db=db,
        report_type="all_reports",
        format_type="zip",
        content_bytes=zip_bytes,
        filename=zip_filename,
        parameters=filters,
        user_id=user_id,
        user_name=user_name
    )

    return zip_bytes, zip_filename
