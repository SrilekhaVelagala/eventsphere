import os
import sys
import random
import datetime
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clock
from database import SessionLocal
import models
from services.finance import set_event_budget
from services.money import to_paise
from services.cache_utils import invalidate_all_read_caches


FIRST_NAMES = [
    "Aarav", "Aditi", "Rohan", "Pooja", "Vikram", "Ananya", "Karan", "Divya",
    "Rahul", "Neha", "Siddharth", "Ishaan", "Meera", "Arjun", "Tanvi", "Varun",
    "Rhea", "Manish", "Shreya", "Naveen", "Karthik", "Sneha", "Nikhil", "Kavya",
]
LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Iyer", "Nair", "Mehta", "Chopra",
    "Gupta", "Deshmukh", "Bose", "Kulkarni", "Menon", "Joshi", "Bhat", "Saxena",
]
CATEGORIES = ["General", "VIP", "Speaker", "Student"]


def _bulk_add_attendees(
    db: Session,
    rng: random.Random,
    event: models.Event,
    confirmed_count: int,
    cancelled_count: int,
    checked_in_count: int,
    ticket_prefix: str,
    reg_window_days_before: int,
    checkin_today: bool = False,
) -> int:
    """Safely add deterministic attendees + attendance_records for an event."""
    today = clock.today()
    now_dt = clock.now()
    event_date = datetime.date.fromisoformat(event.date)
    total_to_add = confirmed_count + cancelled_count

    existing_tickets = {
        r[0]
        for r in db.query(models.Attendee.ticket_id)
        .filter(models.Attendee.ticket_id.like(f"{ticket_prefix}%"))
        .all()
    }

    added_attendees = []
    seq = 1
    for idx in range(total_to_add):
        while f"{ticket_prefix}{seq:04d}" in existing_tickets:
            seq += 1
        t_id = f"{ticket_prefix}{seq:04d}"
        existing_tickets.add(t_id)

        fn = rng.choice(FIRST_NAMES)
        ln = rng.choice(LAST_NAMES)
        full_name = f"{fn} {ln}"
        email = f"{fn.lower()}.{ln.lower()}.{t_id.lower()}@demo.eventsphere.in"
        phone = f"98{rng.randint(10000000, 99999999)}"
        cat = rng.choices(CATEGORIES, weights=[65, 15, 10, 10], k=1)[0]

        days_prior = rng.randint(1, max(2, reg_window_days_before))
        reg_dt = min(
            now_dt,
            datetime.datetime.combine(
                event_date - datetime.timedelta(days=days_prior),
                datetime.time(rng.randint(9, 19), rng.randint(0, 59)),
            ),
        )
        reg_str = reg_dt.strftime("%Y-%m-%d %H:%M:%S")

        is_cancelled = idx >= confirmed_count
        status_val = "Cancelled" if is_cancelled else "Confirmed"
        cancelled_str = None
        if is_cancelled:
            canc_dt = min(now_dt, reg_dt + datetime.timedelta(days=1))
            cancelled_str = canc_dt.strftime("%Y-%m-%d %H:%M:%S")

        att = models.Attendee(
            full_name=full_name,
            email=email,
            phone=phone,
            category=cat,
            event_id=event.id,
            ticket_id=t_id,
            status=status_val,
            registered_at=reg_str,
            cancelled_at=cancelled_str,
        )
        added_attendees.append((att, is_cancelled))

    db.add_all([a for a, _ in added_attendees])
    db.flush()

    confirmed_rows = [a for a, is_canc in added_attendees if not is_canc]
    ci_target = min(checked_in_count, len(confirmed_rows))
    if ci_target > 0:
        ci_date = today if checkin_today else event_date
        ci_records = []
        for att in confirmed_rows[:ci_target]:
            ci_dt = min(
                now_dt,
                datetime.datetime.combine(
                    ci_date,
                    datetime.time(rng.randint(8, max(8, min(16, now_dt.hour))), rng.randint(0, 59)),
                ),
            )
            ci_records.append(
                models.AttendanceRecord(
                    attendee_id=att.id,
                    event_id=event.id,
                    checked_in_at=ci_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    status="Present",
                )
            )
        db.add_all(ci_records)

    return len(added_attendees)


def seed_live_demo(db: Session = None) -> dict:
    """
    Idempotently adds an ongoing event for today and near-term upcoming events (+3d, +6d),
    plus realistic partial registrations for existing upcoming flagship events, without
    deleting or resetting any existing records.
    """
    close_db = False
    if db is None:
        db = SessionLocal()
        close_db = True

    rng = random.Random(20261203)
    today = clock.today()
    now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")

    summary = {"events_added": 0, "attendees_added": 0, "allocations_added": 0}

    try:
        venues_by_name = {v.name: v for v in db.query(models.Venue).all()}
        resources_by_name = {r.name: r for r in db.query(models.Resource).all()}
        vendors = [v for v in db.query(models.Vendor).all() if v.status == "Active"]
        org_user = (
            db.query(models.User).filter_by(username="organizer").first()
            or db.query(models.User).filter(models.User.role.in_(["Admin", "Organizer"])).first()
        )
        actor_id = org_user.id if org_user else 1

        specs = [
            {
                "name": "Winter Tech & Innovation Expo",
                "type": "Exhibition",
                "date": today.isoformat(),
                "start_time": "08:00",
                "end_time": "22:00",
                "status": "In Progress",
                "venue_name": "Convention Hall",
                "expected_attendees": 520,
                "budget_rupees": 650000.0,
                "confirmed": 410,
                "cancelled": 14,
                "checked_in": 265,
                "checkin_today": True,
                "ticket_prefix": "LIVEEXP",
                "allocations": [
                    ("Projector", 3),
                    ("Microphone", 6),
                    ("Security Staff", 10),
                    ("Bus", 2),
                    ("Registration Desk Laptops", 4),
                ],
                "expenses": [
                    ("Venue", "Convention Hall full-day expo floor lease", 180000, "Approved"),
                    ("Equipment", "Exhibition booth AV & LED display rigging", 135000, "Approved"),
                    ("Catering", "All-day delegate coffee & lunch stations", 110000, "Approved"),
                    ("Marketing", "Live event photography & digital signage", 45000, "Pending"),
                ],
                "sponsors": [
                    ("CloudScale India", "Rohan Kapoor", "rohan@cloudscale.in", "Title", 250000, "Received"),
                    ("FinServe Labs", "Meera Iyer", "meera@finservelabs.in", "Gold", 125000, "Received"),
                ],
            },
            {
                "name": "Full-Stack Cloud Hackathon",
                "type": "Workshop",
                "date": (today + datetime.timedelta(days=3)).isoformat(),
                "start_time": "09:00",
                "end_time": "18:00",
                "status": "Planned",
                "venue_name": "Seminar Hall A",
                "expected_attendees": 160,
                "budget_rupees": 180000.0,
                "confirmed": 118,
                "cancelled": 6,
                "checked_in": 0,
                "checkin_today": False,
                "ticket_prefix": "LIVEHCK",
                "allocations": [
                    ("Projector", 2),
                    ("Microphone", 4),
                    ("Security Staff", 4),
                    ("Registration Desk Laptops", 3),
                ],
                "expenses": [
                    ("Venue", "Seminar Hall A full-day reservation", 20000, "Approved"),
                    ("Catering", "Hackathon meals & midnight snacks", 55000, "Approved"),
                    ("Equipment", "High-speed Wi-Fi routers & power strips", 28000, "Pending"),
                ],
                "sponsors": [
                    ("DevCloud Systems", "Ankit Verma", "ankit@devcloud.io", "Gold", 90000, "Received"),
                ],
            },
            {
                "name": "Enterprise Security & AI Briefing",
                "type": "Seminar",
                "date": (today + datetime.timedelta(days=6)).isoformat(),
                "start_time": "10:00",
                "end_time": "16:30",
                "status": "Planned",
                "venue_name": "Main Auditorium",
                "expected_attendees": 450,
                "budget_rupees": 420000.0,
                "confirmed": 310,
                "cancelled": 12,
                "checked_in": 0,
                "checkin_today": False,
                "ticket_prefix": "LIVESEC",
                "allocations": [
                    ("Projector", 3),
                    ("Microphone", 8),
                    ("Security Staff", 8),
                    ("Bus", 2),
                    ("Wireless Lapel & Headset Mics", 4),
                ],
                "expenses": [
                    ("Venue", "Main Auditorium executive setup", 75000, "Approved"),
                    ("Staffing", "Guest keynote speaker travel & honorarium", 95000, "Approved"),
                    ("Catering", "Executive luncheon & networking tea", 80000, "Approved"),
                    ("Marketing", "Printed delegate handbooks & badges", 35000, "Pending"),
                ],
                "sponsors": [
                    ("CyberShield Corp", "Neha Kulkarni", "neha@cybershield.com", "Title", 180000, "Received"),
                    ("QuantumEdge AI", "Vikram Joshi", "vikram@quantumedge.ai", "Silver", 85000, "Pledged"),
                ],
            },
        ]

        for spec in specs:
            existing_ev = db.query(models.Event).filter_by(name=spec["name"]).first()
            if existing_ev:
                continue

            venue = venues_by_name.get(spec["venue_name"])
            ev = models.Event(
                name=spec["name"],
                type=spec["type"],
                date=spec["date"],
                start_time=spec["start_time"],
                end_time=spec["end_time"],
                expected_attendees=spec["expected_attendees"],
                budget=spec["budget_rupees"],
                status=spec["status"],
                venue_id=venue.id if venue else None,
            )
            db.add(ev)
            db.commit()
            db.refresh(ev)
            summary["events_added"] += 1

            if org_user:
                set_event_budget(
                    db,
                    ev.id,
                    to_paise(spec["budget_rupees"]),
                    org_user,
                    notes=f"Authorized budget for {spec['name']}",
                )
            else:
                db.add(
                    models.EventBudget(
                        event_id=ev.id,
                        total_paise=to_paise(spec["budget_rupees"]),
                        updated_at=now_str,
                        updated_by_user_id=actor_id,
                    )
                )
                db.commit()

            for res_name, qty in spec["allocations"]:
                res = resources_by_name.get(res_name)
                if res:
                    db.add(
                        models.EventResourceAllocation(
                            event_id=ev.id,
                            resource_id=res.id,
                            quantity_allocated=min(qty, res.total_quantity),
                        )
                    )
                    summary["allocations_added"] += 1

            for idx_v, v in enumerate(vendors[:2]):
                db.add(
                    models.EventVendorAssignment(
                        event_id=ev.id,
                        vendor_id=v.id,
                        assigned_date=today.isoformat(),
                        service_status="Confirmed",
                        notes=f"Assigned {v.service_category} for {spec['name']}",
                    )
                )

            for cat, desc, amt_r, exp_status in spec["expenses"]:
                v_obj = vendors[0] if vendors else None
                db.add(
                    models.Expense(
                        event_id=ev.id,
                        category=cat,
                        description=desc,
                        amount_paise=to_paise(amt_r),
                        expense_date=today.isoformat(),
                        vendor_id=v_obj.id if v_obj else None,
                        requested_by_user_id=actor_id,
                        status=exp_status,
                        decided_by_user_id=actor_id if exp_status == "Approved" else None,
                        decided_at=now_str if exp_status == "Approved" else None,
                        decision_note="Approved for live event operations" if exp_status == "Approved" else None,
                        created_at=now_str,
                        updated_at=now_str,
                    )
                )

            for sp_name, sp_contact, sp_email, sp_cat, sp_amt_r, sp_status in spec["sponsors"]:
                db.add(
                    models.Sponsor(
                        event_id=ev.id,
                        name=sp_name,
                        contact_person=sp_contact,
                        email=sp_email,
                        phone="9876509900",
                        amount_paise=to_paise(sp_amt_r),
                        category=sp_cat,
                        payment_status=sp_status,
                        received_at=now_str if sp_status == "Received" else None,
                        created_at=now_str,
                    )
                )

            added = _bulk_add_attendees(
                db=db,
                rng=rng,
                event=ev,
                confirmed_count=spec["confirmed"],
                cancelled_count=spec["cancelled"],
                checked_in_count=spec["checked_in"],
                ticket_prefix=spec["ticket_prefix"],
                reg_window_days_before=14,
                checkin_today=spec["checkin_today"],
            )
            summary["attendees_added"] += added
            db.commit()

        # Safely top up low-registration upcoming flagship events so Upcoming Events table looks realistic
        topup_targets = [
            ("TechFest 2026", 340, 12, "LIVETF"),
            ("Global AI & Cloud Summit 2026", 280, 10, "LIVEAI"),
            ("Startup Pitch & Demo Day", 110, 4, "LIVESP"),
            ("Annual Design & Media Expo", 360, 15, "LIVEDM"),
        ]
        for ev_name, target_confirmed, canc_cnt, prefix in topup_targets:
            ev = db.query(models.Event).filter_by(name=ev_name).first()
            if not ev:
                continue
            current_confirmed = (
                db.query(models.Attendee)
                .filter(models.Attendee.event_id == ev.id, models.Attendee.status == "Confirmed")
                .count()
            )
            if current_confirmed < 50:
                needed = max(0, target_confirmed - current_confirmed)
                added = _bulk_add_attendees(
                    db=db,
                    rng=rng,
                    event=ev,
                    confirmed_count=needed,
                    cancelled_count=canc_cnt,
                    checked_in_count=0,
                    ticket_prefix=prefix,
                    reg_window_days_before=21,
                    checkin_today=False,
                )
                summary["attendees_added"] += added

            # Ensure resource allocations exist for flagship upcoming events
            existing_allocs = (
                db.query(models.EventResourceAllocation)
                .filter_by(event_id=ev.id)
                .count()
            )
            if existing_allocs == 0:
                for res_name, qty in [("Projector", 2), ("Microphone", 4), ("Security Staff", 6), ("Bus", 1)]:
                    res = resources_by_name.get(res_name)
                    if res:
                        db.add(
                            models.EventResourceAllocation(
                                event_id=ev.id,
                                resource_id=res.id,
                                quantity_allocated=min(qty, res.total_quantity),
                            )
                        )
                        summary["allocations_added"] += 1
            db.commit()

        invalidate_all_read_caches()
        return summary
    finally:
        if close_db:
            db.close()


if __name__ == "__main__":
    res = seed_live_demo()
    print("Live demo seed summary:", res)
