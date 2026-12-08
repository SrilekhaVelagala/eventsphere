import os
import sys
import datetime
import logging
import clock
import config
import database
from database import Base, get_current_db_path
import models
from auth import hash_password, DEFAULT_PASSWORD

logger = logging.getLogger("eventsphere")


def seed_database():
    seed_passwords = config.resolve_seed_passwords(default_fallback=DEFAULT_PASSWORD)

    # 1. Reset database
    database.engine.dispose()
    db_path = get_current_db_path()
    removed = False
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
            for suffix in ("-wal", "-shm"):
                sidecar = db_path + suffix
                if os.path.exists(sidecar):
                    os.remove(sidecar)
            print("Removed existing eventsphere.db")
            removed = True
        except Exception as e:
            print(f"Could not remove eventsphere.db directly ({e}), dropping all tables directly...")

    if not removed:
        from sqlalchemy import text
        with database.engine.connect() as conn:
            conn.execute(text("PRAGMA foreign_keys = OFF;"))
            tbls = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")).fetchall()
            for (tbl_name,) in tbls:
                conn.execute(text(f'DROP TABLE IF EXISTS "{tbl_name}";'))
            conn.commit()

    Base.metadata.create_all(bind=database.engine)
    with database.engine.begin() as _conn:
        models.ensure_attendees_fts(_conn)

    db = database.SessionLocal()

    try:
        today = clock.today()

        # 2. Seed Venues (Milestone 1)
        venues = [
            models.Venue(name="Main Auditorium", location="Chennai", capacity=1500, availability="Available", cost_per_day=75000.0),
            models.Venue(name="Seminar Hall A", location="Chennai", capacity=200, availability="Available", cost_per_day=20000.0),
            models.Venue(name="Convention Hall", location="Chennai", capacity=800, availability="Available", cost_per_day=60000.0),
        ]
        db.add_all(venues)
        db.commit()
        print("Seeded 3 venues.")

        # 3. Seed Resources (Milestone 1)
        resources = [
            models.Resource(name="Projector", type="Equipment", total_quantity=10, available_quantity=10, status="Available"),
            models.Resource(name="Microphone", type="Equipment", total_quantity=20, available_quantity=15, status="Available"),
            models.Resource(name="Security Staff", type="Staff", total_quantity=30, available_quantity=30, status="Available"),
            models.Resource(name="Bus", type="Transport", total_quantity=5, available_quantity=5, status="Available"),
        ]
        db.add_all(resources)
        db.commit()
        print("Seeded 4 resources.")

        # 4. Seed TechFest 2026 Event
        techfest = models.Event(
            name="TechFest 2026",
            type="Conference",
            date=(today + datetime.timedelta(days=14)).isoformat(),
            start_time="10:00",
            end_time="13:00",
            expected_attendees=1000,
            budget=500000.0,
            status="Planned",
            venue_id=venues[0].id
        )
        db.add(techfest)
        db.commit()
        db.refresh(techfest)
        print("Seeded TechFest 2026 event.")

        # 5. Seed Allocations & Update resource available quantities
        alloc_data = [
            (resources[0], 5),   # Projector: 10 - 5 = 5
            (resources[1], 10),  # Microphone: 15 - 10 = 5
            (resources[2], 20),  # Security Staff: 30 - 20 = 10
            (resources[3], 2),   # Bus: 5 - 2 = 3
        ]
        for res, qty in alloc_data:
            alloc = models.EventResourceAllocation(
                event_id=techfest.id,
                resource_id=res.id,
                quantity_allocated=qty
            )
            db.add(alloc)
            res.available_quantity -= qty
            res.status = "In Use" if res.available_quantity == 0 else "Available"

        db.commit()
        print("Seeded TechFest resource allocations and updated resource quantities.")

        # 6. Seed 5 Vendors (Milestone 2)
        v_technova = models.Vendor(
            company_name="TechNova Solutions",
            contact_person="Sarah Mitchell",
            email="sarah@technova.com",
            phone="9876543210",
            address="101 Innovation Blvd, Chennai",
            service_category="AV Equipment, IT Support",
            status="Active",
            contract_id="CNT-2026-001",
            contract_status="Active",
            contract_start=(today - datetime.timedelta(days=30)).isoformat(),
            contract_end=(today + datetime.timedelta(days=335)).isoformat(),
            payment_terms="Net 30",
            contract_terms="Full AV setup, on-site support technician.",
            renewal_terms="Annual review"
        )
        v_bloom = models.Vendor(
            company_name="Bloom Events Co.",
            contact_person="Daniel Kim",
            email="daniel@bloomevents.com",
            phone="9876543211",
            address="45 Flora St, Chennai",
            service_category="Decor, Floral",
            status="Active",
            contract_id="CNT-2026-014",
            contract_status="Active",
            contract_start=(today - datetime.timedelta(days=15)).isoformat(),
            contract_end=(today + datetime.timedelta(days=350)).isoformat(),
            payment_terms="Net 15",
            contract_terms="Stage decoration, entrance floral arches.",
            renewal_terms="Annual review"
        )
        v_quickbite = models.Vendor(
            company_name="QuickBite Catering",
            contact_person="Maria Lopez",
            email="maria@quickbite.com",
            phone="9876543212",
            address="12 Food Park, Chennai",
            service_category="Catering, Beverages",
            status="Active",
            contract_id="CNT-2026-022",
            contract_status="Active",
            contract_start=(today - datetime.timedelta(days=60)).isoformat(),
            contract_end=(today + datetime.timedelta(days=20)).isoformat(),  # Ends in 20 days
            payment_terms="Net 30",
            contract_terms="Lunch buffet, tea & coffee breaks.",
            renewal_terms="Quarterly review"
        )
        v_securefirst = models.Vendor(
            company_name="SecureFirst Security",
            contact_person="James Wilson",
            email="james@securefirst.com",
            phone="9876543213",
            address="88 Guard Road, Chennai",
            service_category="Security, Crowd Control",
            status="Pending",
            contract_id="CNT-2026-035",
            contract_status="Pending",
            contract_start=(today + datetime.timedelta(days=10)).isoformat(),
            contract_end=(today + datetime.timedelta(days=375)).isoformat(),
            payment_terms="Net 30",
            contract_terms="Security personnel and baggage screening.",
            renewal_terms="Annual review"
        )
        v_greenprint = models.Vendor(
            company_name="GreenPrint Media",
            contact_person="Emily Davis",
            email="emily@greenprint.com",
            phone="9876543214",
            address="33 Press Ave, Chennai",
            service_category="Printing, Branding",
            status="Active",
            contract_id="CNT-2026-041",
            contract_status="Active",
            contract_start=(today - datetime.timedelta(days=45)).isoformat(),
            contract_end=(today + datetime.timedelta(days=320)).isoformat(),
            payment_terms="Net 30",
            contract_terms="Badges, event lanyards, stage banners.",
            renewal_terms="Annual review"
        )

        db.add_all([v_technova, v_bloom, v_quickbite, v_securefirst, v_greenprint])
        db.commit()
        db.refresh(v_technova)
        db.refresh(v_quickbite)
        print("Seeded 5 vendors.")

        # 7. Seed 4 Demo Users (with email, vendor_id, hashed password, is_active, must_change_password=False)
        users = [
            models.User(
                username="admin",
                password=hash_password(seed_passwords["admin"]),
                role="Admin",
                name="System Administrator",
                email="admin@eventsphere.com",
                vendor_id=None,
                is_active=True,
                must_change_password=False
            ),
            models.User(
                username="organizer",
                password=hash_password(seed_passwords["organizer"]),
                role="Organizer",
                name="Event Organizer",
                email="organizer@eventsphere.com",
                vendor_id=None,
                is_active=True,
                must_change_password=False
            ),
            models.User(
                username="vendor",
                password=hash_password(seed_passwords["vendor"]),
                role="Vendor",
                name="Vendor User",
                email="vendor@eventsphere.com",
                vendor_id=v_technova.id,
                is_active=True,
                must_change_password=False
            ),
            models.User(
                username="attendee",
                password=hash_password(seed_passwords["attendee"]),
                role="Attendee",
                name="Attendee User",
                email="attendee@email.com",
                vendor_id=None,
                is_active=True,
                must_change_password=False
            ),
        ]
        db.add_all(users)
        db.commit()
        print("Seeded 4 demo users.")

        # 8. Assign TechNova and QuickBite to TechFest 2026
        assign1 = models.EventVendorAssignment(
            event_id=techfest.id,
            vendor_id=v_technova.id,
            assigned_date=today.isoformat(),
            service_status="Confirmed",
            notes="Main auditorium AV & streaming setup"
        )
        assign2 = models.EventVendorAssignment(
            event_id=techfest.id,
            vendor_id=v_quickbite.id,
            assigned_date=today.isoformat(),
            service_status="Confirmed",
            notes="High-tea and snack counters"
        )
        db.add_all([assign1, assign2])
        db.commit()
        print("Assigned TechNova and QuickBite to TechFest 2026.")

        # 9. Seed Registrations for TechFest (EVT1001 to EVT1004)
        now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")
        priya = models.Attendee(
            full_name="Priya Sharma",
            email="priya@email.com",
            phone="9876543210",
            category="General",
            event_id=techfest.id,
            ticket_id="EVT1001",
            status="Confirmed",
            registered_at=now_str
        )
        arjun = models.Attendee(
            full_name="Arjun Patel",
            email="arjun@email.com",
            phone="9876543211",
            category="VIP",
            event_id=techfest.id,
            ticket_id="EVT1002",
            status="Confirmed",
            registered_at=now_str
        )
        deepa = models.Attendee(
            full_name="Deepa Nair",
            email="deepa@email.com",
            phone="9876543212",
            category="Speaker",
            event_id=techfest.id,
            ticket_id="EVT1003",
            status="Confirmed",
            registered_at=now_str
        )
        att_user = models.Attendee(
            full_name="Attendee User",
            email="attendee@email.com",
            phone="9876543215",
            category="General",
            event_id=techfest.id,
            ticket_id="EVT1004",
            status="Confirmed",
            registered_at=now_str
        )
        db.add_all([priya, arjun, deepa, att_user])
        db.commit()
        db.refresh(priya)
        print("Seeded 4 attendees (EVT1001-EVT1004).")

        # 10. Priya Sharma checked in (for duplicate check-in demo)
        priya_checkin = models.AttendanceRecord(
            attendee_id=priya.id,
            event_id=techfest.id,
            checked_in_at=now_str,
            status="Present"
        )
        db.add(priya_checkin)
        db.commit()
        print("Priya Sharma checked in.")

        # 11. Seed Logins for Seeded Vendors and Attendees
        # username = email (lower case), password = DEFAULT_PASSWORD, must_change_password = True
        # Skip any email that already belongs to a user (e.g. attendee@email.com)
        existing_user_emails = {u.email.lower() for u in db.query(models.User).all() if u.email}
        existing_usernames = {u.username.lower() for u in db.query(models.User).all() if u.username}

        seeded_vendors = [v_technova, v_bloom, v_quickbite, v_securefirst, v_greenprint]
        for v in seeded_vendors:
            v_email = v.email.strip().lower()
            if v_email not in existing_user_emails and v_email not in existing_usernames:
                v_user = models.User(
                    username=v_email,
                    name=v.contact_person,
                    email=v_email,
                    role="Vendor",
                    vendor_id=v.id,
                    password=hash_password(seed_passwords["default"]),
                    is_active=True,
                    must_change_password=True,
                    created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S")
                )
                db.add(v_user)
                existing_user_emails.add(v_email)
                existing_usernames.add(v_email)

        seeded_attendees = [priya, arjun, deepa, att_user]
        for att in seeded_attendees:
            att_email = att.email.strip().lower()
            if att_email not in existing_user_emails and att_email not in existing_usernames:
                a_user = models.User(
                    username=att_email,
                    name=att.full_name,
                    email=att_email,
                    role="Attendee",
                    vendor_id=None,
                    password=hash_password(seed_passwords["default"]),
                    is_active=True,
                    must_change_password=True,
                    created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S")
                )
                db.add(a_user)
                existing_user_emails.add(att_email)
                existing_usernames.add(att_email)

        db.commit()
        print("Seeded vendor and attendee logins with default passwords.")

        # 11b. Seed notifications for attendees (registration confirmations so bell is not empty)
        from services.notification_service import notify_hook
        for a in [priya, arjun, deepa, att_user]:
            notify_hook("registration_confirmed", attendee=a, event=techfest, db=db)
        print("Seeded attendee registration notifications.")

        # 12. Seed Finance & Sponsorship Data for TechFest 2026 (Milestone 3)
        from services.finance import set_event_budget
        from services.money import to_paise

        org_user = db.query(models.User).filter(models.User.username == "organizer").first()
        v_user = db.query(models.User).filter(models.User.username == "vendor").first()
        qb_user = db.query(models.User).filter(models.User.email == v_quickbite.email).first()

        # Event Budget ₹5,00,000
        set_event_budget(db, techfest.id, 50000000, org_user, notes="TechFest 2026 sanctioned budget")

        # Approved expenses: Venue ₹75,000, Catering ₹1,20,000, Marketing ₹40,000, Equipment ₹60,000
        approved_expenses = [
            models.Expense(
                event_id=techfest.id,
                category="Venue",
                description="Main Auditorium venue booking fee",
                amount_paise=7500000,
                expense_date=today.isoformat(),
                vendor_id=None,
                requested_by_user_id=org_user.id,
                status="Approved",
                decided_by_user_id=org_user.id,
                decided_at=now_str,
                decision_note="Approved as per event plan",
                created_at=now_str,
                updated_at=now_str
            ),
            models.Expense(
                event_id=techfest.id,
                category="Catering",
                description="Attendee buffet lunch and refreshment service",
                amount_paise=12000000,
                expense_date=today.isoformat(),
                vendor_id=v_quickbite.id,
                requested_by_user_id=org_user.id,
                status="Approved",
                decided_by_user_id=org_user.id,
                decided_at=now_str,
                decision_note="Approved catering package",
                created_at=now_str,
                updated_at=now_str
            ),
            models.Expense(
                event_id=techfest.id,
                category="Marketing",
                description="Social media campaigns and promotional banners",
                amount_paise=4000000,
                expense_date=today.isoformat(),
                vendor_id=v_greenprint.id,
                requested_by_user_id=org_user.id,
                status="Approved",
                decided_by_user_id=org_user.id,
                decided_at=now_str,
                decision_note="Marketing budget approved",
                created_at=now_str,
                updated_at=now_str
            ),
            models.Expense(
                event_id=techfest.id,
                category="Equipment",
                description="Stage lighting and sound reinforcement systems",
                amount_paise=6000000,
                expense_date=today.isoformat(),
                vendor_id=v_technova.id,
                requested_by_user_id=org_user.id,
                status="Approved",
                decided_by_user_id=org_user.id,
                decided_at=now_str,
                decision_note="AV equipment contract approved",
                created_at=now_str,
                updated_at=now_str
            ),
        ]

        # Pending requests: Equipment ₹25,000 by TechNova, Logistics ₹30,000 by QuickBite
        pending_expenses = [
            models.Expense(
                event_id=techfest.id,
                category="Equipment",
                description="Live streaming and 4K recording gear request",
                amount_paise=2500000,
                expense_date=today.isoformat(),
                vendor_id=v_technova.id,
                requested_by_user_id=v_user.id,
                status="Pending",
                decided_by_user_id=None,
                decided_at=None,
                decision_note=None,
                created_at=now_str,
                updated_at=now_str
            ),
            models.Expense(
                event_id=techfest.id,
                category="Logistics",
                description="Refrigerated transport for food supplies",
                amount_paise=3000000,
                expense_date=today.isoformat(),
                vendor_id=v_quickbite.id,
                requested_by_user_id=qb_user.id if qb_user else org_user.id,
                status="Pending",
                decided_by_user_id=None,
                decided_at=None,
                decision_note=None,
                created_at=now_str,
                updated_at=now_str
            ),
        ]

        # Rejected expense: Staffing ₹50,000 by QuickBite with exact note
        rejected_expense = models.Expense(
            event_id=techfest.id,
            category="Staffing",
            description="Extra serving staff for evening banquet",
            amount_paise=5000000,
            expense_date=today.isoformat(),
            vendor_id=v_quickbite.id,
            requested_by_user_id=qb_user.id if qb_user else org_user.id,
            status="Rejected",
            decided_by_user_id=org_user.id,
            decided_at=now_str,
            decision_note="Staffing is covered by the venue contract.",
            created_at=now_str,
            updated_at=now_str
        )

        db.add_all(approved_expenses + pending_expenses + [rejected_expense])

        # Sponsors: Acme Corp ₹2,00,000 Gold Received, Beta Systems ₹1,50,000 Silver Pledged
        sponsors = [
            models.Sponsor(
                event_id=techfest.id,
                name="Acme Corp",
                contact_person="Rohan Mehta",
                email="rohan@acme.com",
                phone="9876501111",
                amount_paise=20000000,
                category="Gold",
                payment_status="Received",
                received_at=now_str,
                created_at=now_str
            ),
            models.Sponsor(
                event_id=techfest.id,
                name="Beta Systems",
                contact_person="Kavya Rao",
                email="kavya@betasystems.com",
                phone="9876502222",
                amount_paise=15000000,
                category="Silver",
                payment_status="Pledged",
                received_at=None,
                created_at=now_str
            ),
        ]
        db.add_all(sponsors)
        db.commit()
        print("Seeded finance & sponsorship data for TechFest 2026.")

        print("Database seeding completed successfully!")
    finally:
        db.close()

if __name__ == "__main__":
    try:
        seed_database()
    except ValueError as exc:
        logger.error("%s", exc)
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
