from sqlalchemy import Column, Integer, String, Float, Text, ForeignKey, Boolean, UniqueConstraint, BigInteger, Index, event, text
from sqlalchemy.orm import relationship
from database import Base
import datetime
import clock


class Venue(Base):
    __tablename__ = "venues"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    location = Column(String(100), nullable=False)
    capacity = Column(Integer, nullable=False)
    cost_per_day = Column(Float, nullable=False)
    availability = Column(String(20), default="Available")
    description = Column(Text, nullable=True)

    events = relationship("Event", back_populates="venue")


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        Index("ix_events_date", "date"),
        Index("ix_events_status_date", "status", "date"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    type = Column(String(50), nullable=False)
    date = Column(String(50), nullable=False)
    start_time = Column(String(10), default="09:00")
    end_time = Column(String(10), default="17:00")
    expected_attendees = Column(Integer, default=0)
    budget = Column(Float, default=0.0)
    status = Column(String(20), default="Planned")
    description = Column(Text, nullable=True)

    venue_id = Column(Integer, ForeignKey("venues.id"), nullable=True)
    venue = relationship("Venue", back_populates="events")

    allocations = relationship("EventResourceAllocation", back_populates="event", cascade="all, delete-orphan")
    attendees = relationship("Attendee", back_populates="event", cascade="all, delete-orphan")
    vendor_assignments = relationship("EventVendorAssignment", back_populates="event", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="event", cascade="all, delete-orphan")
    budget_rel = relationship("EventBudget", back_populates="event", uselist=False, cascade="all, delete-orphan")
    expenses = relationship("Expense", back_populates="event", cascade="all, delete-orphan")
    sponsors = relationship("Sponsor", back_populates="event", cascade="all, delete-orphan")


class Resource(Base):
    __tablename__ = "resources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    type = Column(String(50), nullable=False)
    total_quantity = Column(Integer, nullable=False)
    available_quantity = Column(Integer, nullable=False)
    status = Column(String(20), default="Available")
    description = Column(Text, nullable=True)

    allocations = relationship("EventResourceAllocation", back_populates="resource", cascade="all, delete-orphan")


class EventResourceAllocation(Base):
    __tablename__ = "event_resource_allocations"
    __table_args__ = (
        Index("ix_alloc_event_resource", "event_id", "resource_id"),
        Index("ix_alloc_resource_id", "resource_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False)
    resource_id = Column(Integer, ForeignKey("resources.id"), nullable=False)
    quantity_allocated = Column(Integer, nullable=False)

    event = relationship("Event", back_populates="allocations")
    resource = relationship("Resource", back_populates="allocations")


class Vendor(Base):
    __tablename__ = "vendors"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(100), nullable=False)
    contact_person = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    phone = Column(String(20), nullable=False)
    address = Column(String(200), nullable=True)
    service_category = Column(String(100), nullable=False)
    status = Column(String(20), default="Pending")  # Pending | Active | Inactive
    contract_id = Column(String(30), nullable=True)
    contract_status = Column(String(30), default="None")  # None | Pending | Active | Expired
    contract_start = Column(String(30), nullable=True)
    contract_end = Column(String(30), nullable=True)
    payment_terms = Column(String(100), nullable=True)
    contract_terms = Column(Text, nullable=True)
    renewal_terms = Column(String(100), nullable=True)

    assignments = relationship("EventVendorAssignment", back_populates="vendor", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="vendor", cascade="all, delete-orphan")
    users = relationship("User", back_populates="vendor")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    password = Column(String(200), nullable=False)  # salt$hash
    role = Column(String(20), nullable=False)  # Admin, Organizer, Vendor, Attendee
    name = Column(String(100), nullable=False)
    email = Column(String(100), nullable=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    must_change_password = Column(Boolean, default=False, nullable=False)
    created_at = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d %H:%M:%S"))

    vendor = relationship("Vendor", back_populates="users")


class Attendee(Base):
    __tablename__ = "attendees"
    __table_args__ = (
        Index("ix_attendees_lookup", "event_id", "email", "ticket_id", "status"),
        Index("ix_attendees_full_name", "full_name"),
        Index("ix_attendees_email", "email"),
        Index("ix_attendees_status", "status"),
        Index("ix_attendees_event_status", "event_id", "status"),
        Index("ix_attendees_event_status_reg", "event_id", "status", "registered_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=False)
    category = Column(String(30), default="General")  # General, VIP, Speaker, Sponsor, Volunteer, Guest
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False)
    ticket_id = Column(String(20), unique=True, index=True, nullable=False)
    status = Column(String(20), default="Confirmed")  # Confirmed | Cancelled
    registered_at = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d %H:%M:%S"))
    cancelled_at = Column(String(30), nullable=True)

    event = relationship("Event", back_populates="attendees")
    check_in = relationship("AttendanceRecord", back_populates="attendee", uselist=False, cascade="all, delete-orphan")


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        Index("ix_attendance_records_event_id", "event_id"),
        Index("ix_attendance_records_event_status_ci", "event_id", "status", "checked_in_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    attendee_id = Column(Integer, ForeignKey("attendees.id"), unique=True, nullable=False)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False)
    checked_in_at = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d %H:%M:%S"))
    status = Column(String(20), default="Present")

    attendee = relationship("Attendee", back_populates="check_in")
    event = relationship("Event")


class EventVendorAssignment(Base):
    __tablename__ = "event_vendor_assignments"
    __table_args__ = (
        UniqueConstraint("event_id", "vendor_id", name="uq_event_vendor"),
        Index("ix_vendor_assignments_event_vendor", "event_id", "vendor_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False)
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=False)
    assigned_date = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d"))
    service_status = Column(String(20), default="Assigned")  # Assigned | Confirmed | Completed
    notes = Column(Text, nullable=True)

    event = relationship("Event", back_populates="vendor_assignments")
    vendor = relationship("Vendor", back_populates="assignments")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_filter", "recipient_user_id", "status", "template_key", "dedupe_key"),
        Index("ix_notifications_vendor_id", "vendor_id"),
        Index("ix_notifications_recipient_email", "recipient_email"),
    )

    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=True)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=True)
    type = Column(String(50), nullable=True)  # Assignment | Schedule Change | Contract Update | Payment Reminder | Contract Reminder
    message = Column(Text, nullable=False)
    created_at = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d %H:%M:%S"))
    is_read = Column(Boolean, default=False)

    recipient_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    recipient_email = Column(String(100), nullable=True)
    channel = Column(String(20), default="in_app")  # in_app | email
    template_key = Column(String(50), nullable=True)
    title = Column(String(200), nullable=True)
    status = Column(String(20), default="Sent")  # Queued | Sent | Failed
    attempts = Column(Integer, default=1)
    last_error = Column(Text, nullable=True)
    scheduled_for = Column(String(30), nullable=True)
    sent_at = Column(String(30), nullable=True)
    dedupe_key = Column(String(150), unique=True, nullable=True)

    vendor = relationship("Vendor", back_populates="notifications")
    event = relationship("Event", back_populates="notifications")
    recipient_user = relationship("User", foreign_keys=[recipient_user_id])


# ==========================================
# MILESTONE 3: BUDGET, EXPENSE & SPONSOR MODELS
# ==========================================

class EventBudget(Base):
    __tablename__ = "event_budgets"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), unique=True, nullable=False)
    total_paise = Column(BigInteger, default=0, nullable=False)
    notes = Column(Text, nullable=True)
    updated_at = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    event = relationship("Event", back_populates="budget_rel")
    updated_by = relationship("User", foreign_keys=[updated_by_user_id])


class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (
        Index("ix_expenses_event_status", "event_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False)
    category = Column(String(50), nullable=False)  # Venue, Catering, Staffing, Marketing, Logistics, Equipment
    description = Column(String(255), nullable=False)
    amount_paise = Column(BigInteger, nullable=False)
    expense_date = Column(String(30), nullable=False)
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=True)
    requested_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(String(20), default="Approved", nullable=False)  # Pending | Approved | Rejected
    decided_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    decided_at = Column(String(30), nullable=True)
    decision_note = Column(Text, nullable=True)
    created_at = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d %H:%M:%S"))
    updated_at = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d %H:%M:%S"))

    event = relationship("Event", back_populates="expenses")
    vendor = relationship("Vendor")
    requested_by = relationship("User", foreign_keys=[requested_by_user_id])
    decided_by = relationship("User", foreign_keys=[decided_by_user_id])


class Sponsor(Base):
    __tablename__ = "sponsors"
    __table_args__ = (
        Index("ix_sponsors_event_id", "event_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False)
    name = Column(String(100), nullable=False)
    contact_person = Column(String(100), nullable=True)
    email = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=True)
    amount_paise = Column(BigInteger, nullable=False)
    category = Column(String(30), nullable=False)  # Title | Gold | Silver | Bronze | In-kind
    payment_status = Column(String(20), default="Pledged", nullable=False)  # Pledged | Received
    received_at = Column(String(30), nullable=True)
    created_at = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d %H:%M:%S"))

    event = relationship("Event", back_populates="sponsors")


# ==========================================
# MILESTONE 4: GENERATED REPORTS MODEL
# ==========================================

class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    report_type = Column(String(50), nullable=False)  # event_performance | attendee_registrations | budget | vendor_performance | all_reports
    format = Column(String(10), nullable=False)  # json | csv | pdf | zip
    parameters = Column(Text, nullable=True)  # JSON-encoded query filters
    file_path = Column(String(500), nullable=False)
    file_size = Column(BigInteger, default=0, nullable=False)
    generated_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    generated_by = Column(String(100), nullable=True)
    generated_at = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d %H:%M:%S"))

    user = relationship("User", foreign_keys=[generated_by_user_id])


# ==========================================
# MILESTONE 4: FORECAST RUNS MODEL
# ==========================================

class ForecastRun(Base):
    __tablename__ = "forecast_runs"

    id = Column(Integer, primary_key=True, index=True)
    method = Column(String(100), default="OLS Linear Regression", nullable=False)
    confidence = Column(String(50), default="Medium", nullable=False)  # High | Medium | Low
    parameters = Column(Text, nullable=True)  # JSON-encoded parameters e.g. {"months": 6}
    summary = Column(Text, nullable=True)  # JSON-encoded summary cards/insights
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by = Column(String(100), nullable=True)
    created_at = Column(String(30), default=lambda: clock.now().strftime("%Y-%m-%d %H:%M:%S"))

    user = relationship("User", foreign_keys=[created_by_user_id])


def ensure_attendees_fts(connection) -> bool:
    """Creates FTS5 trigram index + sync triggers on attendees when SQLite FTS5 is available."""
    try:
        has_tbl = connection.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='attendees_fts'")
        ).first()
        if not has_tbl:
            connection.execute(text(
                "CREATE VIRTUAL TABLE attendees_fts USING fts5("
                "full_name, email, ticket_id, phone, "
                "content='attendees', content_rowid='id', tokenize='trigram')"
            ))
            connection.execute(text("INSERT INTO attendees_fts(attendees_fts) VALUES('rebuild')"))
        connection.execute(text(
            "CREATE TRIGGER IF NOT EXISTS attendees_fts_ai AFTER INSERT ON attendees BEGIN "
            "INSERT INTO attendees_fts(rowid, full_name, email, ticket_id, phone) "
            "VALUES (new.id, new.full_name, new.email, new.ticket_id, new.phone); END;"
        ))
        connection.execute(text(
            "CREATE TRIGGER IF NOT EXISTS attendees_fts_ad AFTER DELETE ON attendees BEGIN "
            "INSERT INTO attendees_fts(attendees_fts, rowid, full_name, email, ticket_id, phone) "
            "VALUES ('delete', old.id, old.full_name, old.email, old.ticket_id, old.phone); END;"
        ))
        connection.execute(text(
            "CREATE TRIGGER IF NOT EXISTS attendees_fts_au AFTER UPDATE ON attendees BEGIN "
            "INSERT INTO attendees_fts(attendees_fts, rowid, full_name, email, ticket_id, phone) "
            "VALUES ('delete', old.id, old.full_name, old.email, old.ticket_id, old.phone); "
            "INSERT INTO attendees_fts(rowid, full_name, email, ticket_id, phone) "
            "VALUES (new.id, new.full_name, new.email, new.ticket_id, new.phone); END;"
        ))
        return True
    except Exception:
        return False


@event.listens_for(Attendee.__table__, "after_create")
def _create_attendees_fts_after_table(target, connection, **kw):
    ensure_attendees_fts(connection)


@event.listens_for(Attendee.__table__, "before_drop")
def _drop_attendees_fts_before_drop(target, connection, **kw):
    try:
        from services.cache_utils import reset_ticket_seq_cache
        reset_ticket_seq_cache()
    except Exception:
        pass
    try:
        connection.execute(text("DROP TRIGGER IF EXISTS attendees_fts_ai"))
        connection.execute(text("DROP TRIGGER IF EXISTS attendees_fts_ad"))
        connection.execute(text("DROP TRIGGER IF EXISTS attendees_fts_au"))
        connection.execute(text("DROP TABLE IF EXISTS attendees_fts"))
    except Exception:
        pass



