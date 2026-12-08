"""
Notification and Reminder templates for EventSphere.
Provides subject and body templates with placeholder formatting.
"""

TEMPLATES = {
    "registration_confirmed": {
        "subject": "Registration Confirmed: {event_name}",
        "body": "Hello {attendee_name},\nYour registration for {event_name} on {event_date} is confirmed! Ticket ID: {ticket_id}."
    },
    "registration_cancelled": {
        "subject": "Registration Cancelled: {event_name}",
        "body": "Hello {attendee_name},\nYour registration for {event_name} (Ticket ID: {ticket_id}) has been cancelled."
    },
    "event_schedule_changed": {
        "subject": "Schedule Update: {event_name}",
        "body": "Hello {recipient_name},\nThe schedule for {event_name} has changed. New date/time: {event_date} from {start_time} to {end_time} at {venue_name}."
    },
    "event_reminder_24h": {
        "subject": "Reminder: {event_name} is tomorrow",
        "body": "Hello {attendee_name},\nReminder that {event_name} starts tomorrow at {start_time}. Your ticket ID is {ticket_id}. Venue: {venue_name}."
    },
    "event_reminder_1h": {
        "subject": "Reminder: {event_name} starts in 1 hour",
        "body": "Hello {attendee_name},\n{event_name} begins in 1 hour ({start_time}) at {venue_name}. Please have your ticket {ticket_id} ready for check-in."
    },
    "event_reminder_staff": {
        "subject": "Staff Reminder: {event_name} (Tomorrow)",
        "body": "Hello {recipient_name},\nStaff briefing for {event_name} on {event_date} ({start_time}-{end_time}). Confirmed attendees: {registered_count}. Pending expense requests: {pending_expenses_count} (₹{pending_expenses_amount})."
    },
    "expense_submitted": {
        "subject": "New Expense Request: {event_name}",
        "body": "A new expense request has been submitted by {vendor_name} for ₹{amount} ({category}: {description}) on event {event_name}."
    },
    "expense_approved": {
        "subject": "Expense Approved: {event_name}",
        "body": "The expense request for ₹{amount} ({category}: {description}) on event {event_name} has been approved.\nNote: {decision_note}"
    },
    "expense_rejected": {
        "subject": "Expense Rejected: {event_name}",
        "body": "The expense request for ₹{amount} ({category}: {description}) on event {event_name} has been rejected.\nReason: {decision_note}"
    },
    # Vendor legacy / compatibility templates
    "assignment": {
        "subject": "Assignment: {event_name}",
        "body": "You have been assigned to event {event_name} on {event_date} ({start_time}-{end_time})."
    },
    "schedule_change": {
        "subject": "Schedule Change: {event_name}",
        "body": "Schedule changed for {event_name}: new time is {event_date} {start_time}-{end_time}."
    },
    "contract_update": {
        "subject": "Contract Update",
        "body": "Contract status updated for {vendor_name}."
    },
    "payment_reminder": {
        "subject": "Payment Reminder",
        "body": "{message}"
    },
    "contract_reminder": {
        "subject": "Contract Reminder",
        "body": "{message}"
    }
}


class SafeDict(dict):
    def __missing__(self, key):
        return f"{{{key}}}"


def render_template(template_key: str, context: dict) -> tuple[str, str]:
    """
    Renders the subject and body for the given template_key using the provided context dictionary.
    Returns (subject, body).
    """
    tmpl = TEMPLATES.get(template_key, {
        "subject": "Notification",
        "body": "{message}"
    })

    safe_ctx = SafeDict(context or {})
    try:
        subject = tmpl["subject"].format_map(safe_ctx)
    except Exception:
        subject = tmpl.get("subject", "Notification")

    try:
        body = tmpl["body"].format_map(safe_ctx)
    except Exception:
        body = tmpl.get("body", "")

    return subject, body
