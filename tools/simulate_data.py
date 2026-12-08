import os
import sys
import argparse
import random
import datetime

# Add backend directory to sys.path
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import clock

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import models
from auth import hash_password, DEFAULT_PASSWORD


FIRST_NAMES = [
    "Aarav", "Aditi", "Rohan", "Priya", "Rahul", "Ananya", "Vikram", "Sneha",
    "Arjun", "Pooja", "Varun", "Neha", "Karan", "Kavya", "Siddharth", "Divya",
    "Gaurav", "Meera", "Manish", "Ishita", "Suresh", "Ritu", "Amit", "Deepa",
    "Nikhil", "Shweta", "Rajesh", "Tanvi", "Sunil", "Anjali", "Sanjay", "Preeti",
    "Akash", "Swati", "Mohit", "Nisha", "Harsh", "Simran", "Vikas", "Monika"
]

LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Gupta", "Singh", "Kumar", "Iyer",
    "Joshi", "Nair", "Mehta", "Bhat", "Chopra", "Das", "Saxena", "Malhotra",
    "Rao", "Mishra", "Deshmukh", "Pandey", "Agarwal", "Bose", "Kulkarni", "Ghosh"
]

EVENT_TYPES = ["Conference", "Workshop", "Concert", "Exhibition", "Seminar"]


def simulate_perf_data(events_count: int = 200, attendees_count: int = 10000, db_path: str = "backend/perf.db"):
    random.seed(42)

    db_abs_path = os.path.abspath(db_path)
    for ext in ["", "-wal", "-shm"]:
        p = db_abs_path + ext
        if os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass

    os.makedirs(os.path.dirname(db_abs_path), exist_ok=True)
    db_url = f"sqlite:///{db_abs_path}"

    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False},
        execution_options={"sqlite_raw_colnames": True}
    )

    models.Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    print(f"[Simulate Data] Creating database at: {db_abs_path}")
    print(f"[Simulate Data] Target: {events_count} events, {attendees_count} attendees...")

    # 1. Standard Users
    users = [
        models.User(
            username="admin",
            password=hash_password("admin123"),
            role="Admin",
            name="System Administrator",
            email="admin@eventsphere.com",
            vendor_id=None,
            is_active=True,
            must_change_password=False
        ),
        models.User(
            username="organizer",
            password=hash_password("org123"),
            role="Organizer",
            name="Event Organizer",
            email="organizer@eventsphere.com",
            vendor_id=None,
            is_active=True,
            must_change_password=False
        ),
        models.User(
            username="vendor",
            password=hash_password("vendor123"),
            role="Vendor",
            name="Vendor User",
            email="vendor@eventsphere.com",
            vendor_id=1,
            is_active=True,
            must_change_password=False
        ),
        models.User(
            username="attendee",
            password=hash_password("att123"),
            role="Attendee",
            name="Attendee User",
            email="attendee@example.com",
            vendor_id=None,
            is_active=True,
            must_change_password=False
        )
    ]
    db.add_all(users)
    db.commit()

    # 2. Venues
    venues = [
        models.Venue(name="Grand Auditorium", location="Campus Central", capacity=1200, cost_per_day=45000.0, availability="Available"),
        models.Venue(name="Conference Hall A", location="Block 3", capacity=350, cost_per_day=20000.0, availability="Available"),
        models.Venue(name="Open Air Amphitheatre", location="North Grounds", capacity=2500, cost_per_day=60000.0, availability="Available"),
        models.Venue(name="Seminar Hall 1", location="Academic Block", capacity=150, cost_per_day=12000.0, availability="Available"),
        models.Venue(name="Exhibition Pavilion", location="East Wing", capacity=800, cost_per_day=35000.0, availability="Available"),
    ]
    db.add_all(venues)
    db.commit()

    # 3. Resources
    resources = [
        models.Resource(name="4K Projector", type="Equipment", total_quantity=30, available_quantity=30),
        models.Resource(name="Wireless Microphone Set", type="AV Equipment", total_quantity=80, available_quantity=80),
        models.Resource(name="Security Personnel Team", type="Staff", total_quantity=50, available_quantity=50),
        models.Resource(name="Campus Shuttle Bus", type="Transport", total_quantity=20, available_quantity=20),
    ]
    db.add_all(resources)
    db.commit()

    # 4. Vendors
    vendors = [
        models.Vendor(company_name="TechNova AV Solutions", service_category="Audio/Visual & Lighting", contact_person="Rohan Verma", phone="9876543210", email="rohan@technova.com", status="Active", contract_end=(clock.today() + datetime.timedelta(days=180)).isoformat()),
        models.Vendor(company_name="Royal Caterers", service_category="Food & Catering", contact_person="Sunita Patel", phone="9876543211", email="sunita@royalcaterers.com", status="Active", contract_end=(clock.today() + datetime.timedelta(days=120)).isoformat()),
        models.Vendor(company_name="SafeGuard Security", service_category="Event Security", contact_person="Amit Singh", phone="9876543212", email="amit@safeguard.com", status="Active", contract_end=(clock.today() + datetime.timedelta(days=200)).isoformat()),
    ]
    db.add_all(vendors)
    db.commit()

    # 5. Events
    today = clock.today()
    events = []
    # 170 completed past events, 30 upcoming events
    past_count = int(events_count * 0.85)
    upcoming_count = events_count - past_count

    for i in range(past_count):
        days_ago = (past_count - i) * 4 + random.randint(0, 3)
        evt_date = today - datetime.timedelta(days=days_ago)
        etype = random.choice(EVENT_TYPES)
        venues_pool = venues
        ven = random.choice(venues_pool)

        status_str = "Cancelled" if random.random() < 0.05 else "Completed"
        exp_att = random.randint(40, 150)
        events.append(models.Event(
            name=f"{etype} Series {i+1}",
            date=evt_date.isoformat(),
            start_time="09:00",
            end_time="17:00",
            venue_id=ven.id,
            description=f"Simulated event {i+1} for performance testing.",
            type=etype,
            expected_attendees=exp_att,
            status=status_str
        ))

    for i in range(upcoming_count):
        days_ahead = (i + 1) * 6 + random.randint(1, 4)
        evt_date = today + datetime.timedelta(days=days_ahead)
        etype = random.choice(EVENT_TYPES)
        ven = random.choice(venues)
        events.append(models.Event(
            name=f"Upcoming {etype} 2026 #{i+1}",
            date=evt_date.isoformat(),
            start_time="10:00",
            end_time="18:00",
            venue_id=ven.id,
            description=f"Upcoming simulated event {i+1}.",
            type=etype,
            expected_attendees=random.randint(50, 200),
            status="Scheduled"
        ))

    db.add_all(events)
    db.commit()

    # Re-query events to get their IDs
    db_events = db.query(models.Event).order_by(models.Event.id.asc()).all()
    event_ids = [e.id for e in db_events]
    completed_event_ids = [e.id for e in db_events if e.status == "Completed"]

    # 6. Budgets & Expenses for events
    budgets = []
    expenses = []
    for e in db_events:
        total_b = random.randint(50000, 300000) * 100  # in paise
        budgets.append(models.EventBudget(event_id=e.id, total_paise=total_b, updated_by_user_id=1))
        if e.status == "Completed":
            # Approved expenses
            exp_amt = int(total_b * random.uniform(0.5, 0.85))
            expenses.append(models.Expense(
                event_id=e.id,
                category="Logistics",
                description="Logistics & Production",
                amount_paise=exp_amt,
                expense_date=e.date,
                requested_by_user_id=1,
                status="Approved",
                created_at=f"{e.date} 10:00:00"
            ))

    db.add_all(budgets)
    db.add_all(expenses)
    db.commit()

    # 7. Bulk Attendees (10,000 attendees)
    print("[Simulate Data] Generating 10,000 attendees and tickets...")
    attendees_data = []
    attendance_records_data = []

    # Distribute 10,000 attendees across the 200 events
    per_event_base = attendees_count // events_count
    remaining = attendees_count % events_count

    att_counter = 1
    for idx, e in enumerate(db_events):
        e_attendees_count = per_event_base + (1 if idx < remaining else 0)
        is_completed = e.status == "Completed"

        for _ in range(e_attendees_count):
            fname = random.choice(FIRST_NAMES)
            lname = random.choice(LAST_NAMES)
            full_name = f"{fname} {lname}"
            email = f"user_{att_counter}_{fname.lower()}@example.com"
            phone = f"98{random.randint(10000000, 99999999)}"
            category = random.choice(["General", "General", "General", "VIP", "Speaker", "Student"])
            t_id = f"EVT{100000 + att_counter}"
            status = "Cancelled" if random.random() < 0.04 else "Confirmed"

            attendees_data.append({
                "id": att_counter,
                "full_name": full_name,
                "email": email,
                "phone": phone,
                "category": category,
                "event_id": e.id,
                "ticket_id": t_id,
                "status": status,
                "registered_at": f"{e.date} 08:30:00",
                "cancelled_at": f"{e.date} 12:00:00" if status == "Cancelled" else None
            })

            # Check-in for completed events if Confirmed
            if is_completed and status == "Confirmed" and random.random() < 0.82:
                attendance_records_data.append({
                    "attendee_id": att_counter,
                    "event_id": e.id,
                    "checked_in_at": f"{e.date} 09:{random.randint(10, 59):02d}:00",
                    "status": "Present"
                })

            att_counter += 1

    # Bulk insert attendees
    print("[Simulate Data] Bulk inserting attendees...")
    db.bulk_insert_mappings(models.Attendee, attendees_data)
    db.commit()

    # Bulk insert attendance records
    print(f"[Simulate Data] Bulk inserting {len(attendance_records_data)} attendance check-in records...")
    db.bulk_insert_mappings(models.AttendanceRecord, attendance_records_data)
    db.commit()

    # 8. Notifications
    print("[Simulate Data] Seeding notifications...")
    notifs = []
    for i in range(1, 150):
        notifs.append(models.Notification(
            recipient_user_id=1,
            type="System Alert",
            title=f"Notification #{i}",
            message=f"Performance test notification message #{i}",
            created_at=today.isoformat(),
            is_read=(i % 3 == 0)
        ))
    db.add_all(notifs)
    db.commit()

    db.close()
    print("[Simulate Data] Database simulation complete! 10,000 attendees seeded successfully.\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Simulate large dataset for EventSphere performance tests")
    parser.add_argument("--events", type=int, default=200, help="Number of events (default: 200)")
    parser.add_argument("--attendees", type=int, default=10000, help="Number of attendees (default: 10000)")
    parser.add_argument("--db", type=str, default="backend/perf.db", help="Target SQLite database path")
    args = parser.parse_args()

    simulate_perf_data(events_count=args.events, attendees_count=args.attendees, db_path=args.db)
