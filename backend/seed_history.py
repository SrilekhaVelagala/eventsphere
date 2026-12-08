import os
import sys
import random
import datetime
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clock
from database import SessionLocal
import models
from services.money import to_paise


def get_or_create_core_resources(db: Session) -> dict:
    """Finds or creates core resource objects for realistic allocation."""
    res_dict = {}
    for r in db.query(models.Resource).all():
        name_lower = r.name.lower()
        if "projector" in name_lower and "projector" not in res_dict:
            res_dict["projector"] = r
        elif "microphone" in name_lower and "microphone" not in res_dict:
            res_dict["microphone"] = r
        elif "security" in name_lower and "security" not in res_dict:
            res_dict["security"] = r
        elif ("bus" in name_lower or "transport" in name_lower) and "bus" not in res_dict:
            res_dict["bus"] = r

    if "projector" not in res_dict:
        r = models.Resource(name="Projector", type="Equipment", total_quantity=10, available_quantity=10, status="Available")
        db.add(r)
        db.flush()
        res_dict["projector"] = r
    if "microphone" not in res_dict:
        r = models.Resource(name="Microphone", type="Equipment", total_quantity=20, available_quantity=20, status="Available")
        db.add(r)
        db.flush()
        res_dict["microphone"] = r
    if "security" not in res_dict:
        r = models.Resource(name="Security Staff", type="Staff", total_quantity=30, available_quantity=30, status="Available")
        db.add(r)
        db.flush()
        res_dict["security"] = r
    if "bus" not in res_dict:
        r = models.Resource(name="Shuttle Buses", type="Transport", total_quantity=6, available_quantity=6, status="Available")
        db.add(r)
        db.flush()
        res_dict["bus"] = r

    return res_dict


def top_up_history_allocations_and_vendors(db: Session) -> int:
    """
    Top-up mode: Ensures existing historical events have realistic resource
    allocations (projectors, microphones, security staff, buses) and vendor
    assignments (1 to 3 active vendors with Confirmed/Completed for past, Assigned/Confirmed for upcoming)
    without duplicating rows or touching attendees/events.
    """
    hist_events = db.query(models.Event).filter(models.Event.name.like("Hist: %")).all()
    if not hist_events:
        return 0
    core_res = get_or_create_core_resources(db)
    vendors = db.query(models.Vendor).all()
    active_vendors = [v for v in vendors if getattr(v, "status", "Active") == "Active"] or vendors

    count_updated = 0
    today = clock.today()
    # Use deterministic local pseudo-random sequence for top-up
    rng = random.Random(4242)

    for evt in hist_events:
        if evt.status == "Cancelled":
            continue

        evt_date = datetime.date.fromisoformat(evt.date)
        is_upcoming = (evt_date >= today)

        # 1. Resource Allocations
        existing_alloc_res_ids = {
            a.resource_id for a in db.query(models.EventResourceAllocation).filter_by(event_id=evt.id).all()
        }

        if is_upcoming:
            alloc_specs = [
                ("projector", rng.randint(1, 2)),
                ("microphone", rng.randint(2, 4)),
                ("security", rng.randint(2, 6)),
                ("bus", rng.randint(1, 2)),
            ]
        else:
            alloc_specs = [
                ("projector", rng.randint(1, 3)),
                ("microphone", rng.randint(2, 6)),
                ("security", rng.randint(4, 12)),
                ("bus", rng.randint(1, 3)),
            ]

        for key, qty in alloc_specs:
            res = core_res.get(key)
            if res and res.id not in existing_alloc_res_ids:
                alloc = models.EventResourceAllocation(
                    event_id=evt.id,
                    resource_id=res.id,
                    quantity_allocated=min(qty, res.total_quantity)
                )
                db.add(alloc)
                existing_alloc_res_ids.add(res.id)

        # 2. Vendor Assignments (1 to 3 active vendors)
        existing_vas = db.query(models.EventVendorAssignment).filter_by(event_id=evt.id).all()
        existing_vendor_ids = {v.vendor_id for v in existing_vas}
        if len(existing_vendor_ids) < 1 and active_vendors:
            chosen_k = min(len(active_vendors), rng.randint(1, 3))
            chosen = rng.sample(active_vendors, k=chosen_k)
            for v in chosen:
                if v.id not in existing_vendor_ids:
                    st = rng.choice(["Assigned", "Confirmed"]) if is_upcoming else rng.choice(["Confirmed", "Completed"])
                    va = models.EventVendorAssignment(
                        event_id=evt.id,
                        vendor_id=v.id,
                        assigned_date=evt.date,
                        service_status=st,
                        notes=f"Service {st.lower()} for {evt.name}"
                    )
                    db.add(va)
                    existing_vendor_ids.add(v.id)

        count_updated += 1

    # Stock condition: ensure every resource has at least 3 units free and non-negative
    for r in db.query(models.Resource).all():
        if r.available_quantity < 3:
            r.available_quantity = min(3, r.total_quantity)

    db.commit()
    return count_updated


def seed_additional_demo_data(db: Session):
    """
    Seeds additional demo venues, resources, vendors, and events that were
    previously in seed.py, keeping seed.py strictly to 3 venues, 4 resources, and 1 event.
    Idempotent: checks for existence before adding.
    """
    from auth import hash_password, DEFAULT_PASSWORD
    import config
    seed_default_password = config.resolve_seed_passwords(default_fallback=DEFAULT_PASSWORD)["default"]
    from services.notification_service import notify_hook
    from services.finance import set_event_budget

    today = clock.today()
    now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. Additional Venues
    if not db.query(models.Venue).filter_by(name="Open Air Amphitheatre").first():
        v_amphi = models.Venue(
            name="Open Air Amphitheatre",
            location="South Campus, Chennai",
            capacity=2500,
            cost_per_day=90000.0,
            availability="Available",
            description="Tier-seated open amphitheatre with acoustic stage and broadcast canopy."
        )
        v_boardroom = models.Venue(
            name="Executive Boardroom & Lounge",
            location="Tech Park Tower B, Chennai",
            capacity=60,
            cost_per_day=18000.0,
            availability="Available",
            description="Executive meeting hall with 4K video conferencing and private dining."
        )
        db.add_all([v_amphi, v_boardroom])
        db.commit()

    # 2. Additional Resources
    if not db.query(models.Resource).filter_by(name="LED Video Wall Display").first():
        extra_resources = [
            models.Resource(name="LED Video Wall Display", type="Equipment", total_quantity=4, available_quantity=4, status="Available"),
            models.Resource(name="Wireless Lapel & Headset Mics", type="Equipment", total_quantity=16, available_quantity=16, status="Available"),
            models.Resource(name="Registration Desk Laptops", type="Equipment", total_quantity=10, available_quantity=10, status="Available"),
            models.Resource(name="VIP Transport Shuttle Vans", type="Transport", total_quantity=4, available_quantity=4, status="Available"),
        ]
        db.add_all(extra_resources)
        db.commit()

    # 3. Additional Vendors
    existing_user_emails = {u.email.strip().lower() for u in db.query(models.User).all() if u.email}
    existing_usernames = {u.username.strip().lower() for u in db.query(models.User).all() if u.username}

    v_soundwave = db.query(models.Vendor).filter_by(company_name="SoundWave Pro Audio").first()
    if not v_soundwave:
        v_soundwave = models.Vendor(
            company_name="SoundWave Pro Audio",
            contact_person="Rajesh Verma",
            email="rajesh@soundwave.com",
            phone="9876543220",
            address="77 Acoustic Lane, Chennai",
            service_category="AV Equipment, Stage Acoustics",
            status="Active",
            contract_id="CNT-2026-052",
            contract_status="Active",
            contract_start=(today - datetime.timedelta(days=20)).isoformat(),
            contract_end=(today + datetime.timedelta(days=340)).isoformat(),
            payment_terms="Net 30",
            contract_terms="Concert-grade sound arrays and stage lighting support.",
            renewal_terms="Annual review"
        )
        v_pixelcraft = models.Vendor(
            company_name="PixelCraft Studios",
            contact_person="Ananya Sen",
            email="ananya@pixelcraft.com",
            phone="9876543221",
            address="19 Media City, Chennai",
            service_category="Photography, Live Broadcast",
            status="Active",
            contract_id="CNT-2026-060",
            contract_status="Active",
            contract_start=(today - datetime.timedelta(days=10)).isoformat(),
            contract_end=(today + datetime.timedelta(days=355)).isoformat(),
            payment_terms="Net 15",
            contract_terms="4K multi-camera streaming and event recap documentary.",
            renewal_terms="Annual review"
        )
        db.add_all([v_soundwave, v_pixelcraft])
        db.commit()
        db.refresh(v_soundwave)
        db.refresh(v_pixelcraft)

        for extra_v in [v_soundwave, v_pixelcraft]:
            ev_email = extra_v.email.strip().lower()
            if ev_email not in existing_user_emails and ev_email not in existing_usernames:
                vu = models.User(
                    username=ev_email,
                    name=extra_v.contact_person,
                    email=ev_email,
                    role="Vendor",
                    vendor_id=extra_v.id,
                    password=hash_password(seed_default_password),
                    is_active=True,
                    must_change_password=True,
                    created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S")
                )
                db.add(vu)
                existing_user_emails.add(ev_email)
                existing_usernames.add(ev_email)
        db.commit()

    # 4. Additional Events
    if not db.query(models.Event).filter_by(name="Global AI & Cloud Summit 2026").first():
        v_conv = db.query(models.Venue).filter_by(name="Convention Hall").first()
        v_boardroom = db.query(models.Venue).filter_by(name="Executive Boardroom & Lounge").first()
        v_amphi = db.query(models.Venue).filter_by(name="Open Air Amphitheatre").first()

        v_technova = db.query(models.Vendor).filter_by(company_name="TechNova AV Solutions").first()
        v_quickbite = db.query(models.Vendor).filter_by(company_name="QuickBite Catering").first()
        v_greenprint = db.query(models.Vendor).filter_by(company_name="GreenPrint Badges").first()
        v_soundwave = db.query(models.Vendor).filter_by(company_name="SoundWave Pro Audio").first()
        v_pixelcraft = db.query(models.Vendor).filter_by(company_name="PixelCraft Studios").first()

        org_user = db.query(models.User).filter_by(username="organizer").first()

        ev_ai = models.Event(
            name="Global AI & Cloud Summit 2026",
            type="Conference",
            date=(today + datetime.timedelta(days=22)).isoformat(),
            start_time="09:30",
            end_time="17:30",
            expected_attendees=600,
            budget=800000.0,
            status="Planned",
            venue_id=v_conv.id if v_conv else None
        )
        ev_startup = models.Event(
            name="Startup Pitch & Demo Day",
            type="Seminar",
            date=(today + datetime.timedelta(days=28)).isoformat(),
            start_time="14:00",
            end_time="19:00",
            expected_attendees=180,
            budget=250000.0,
            status="Planned",
            venue_id=v_boardroom.id if v_boardroom else None
        )
        ev_design = models.Event(
            name="Annual Design & Media Expo",
            type="Exhibition",
            date=(today + datetime.timedelta(days=42)).isoformat(),
            start_time="10:00",
            end_time="18:00",
            expected_attendees=1200,
            budget=600000.0,
            status="Planned",
            venue_id=v_amphi.id if v_amphi else None
        )
        db.add_all([ev_ai, ev_startup, ev_design])
        db.commit()
        db.refresh(ev_ai)
        db.refresh(ev_startup)
        db.refresh(ev_design)

        if org_user:
            set_event_budget(db, ev_ai.id, 80000000, org_user, notes="AI Summit authorized budget")
            set_event_budget(db, ev_startup.id, 25000000, org_user, notes="Startup Pitch Day sanctioned budget")
            set_event_budget(db, ev_design.id, 60000000, org_user, notes="Design & Media Expo sanctioned budget")

        # Vendor assignments
        va_list = []
        if v_technova:
            va_list.append(models.EventVendorAssignment(event_id=ev_ai.id, vendor_id=v_technova.id, assigned_date=today.isoformat(), service_status="Confirmed", notes="Cloud demo lab connectivity"))
        if v_soundwave:
            va_list.append(models.EventVendorAssignment(event_id=ev_ai.id, vendor_id=v_soundwave.id, assigned_date=today.isoformat(), service_status="Confirmed", notes="Main stage audio & translation mics"))
        if v_quickbite:
            va_list.append(models.EventVendorAssignment(event_id=ev_startup.id, vendor_id=v_quickbite.id, assigned_date=today.isoformat(), service_status="Confirmed", notes="Investor networking high-tea"))
        if v_pixelcraft:
            va_list.append(models.EventVendorAssignment(event_id=ev_design.id, vendor_id=v_pixelcraft.id, assigned_date=today.isoformat(), service_status="Confirmed", notes="4K live coverage and media pavilion"))
        if va_list:
            db.add_all(va_list)
            db.commit()

        # Expenses
        extra_expenses = [
            models.Expense(
                event_id=ev_ai.id, category="Venue", description="Convention Hall full-day facility lease",
                amount_paise=12000000, expense_date=today.isoformat(), vendor_id=None, requested_by_user_id=org_user.id if org_user else None,
                status="Approved", decided_by_user_id=org_user.id if org_user else None, decided_at=now_str, decision_note="Approved as per venue rate",
                created_at=now_str, updated_at=now_str
            ),
            models.Expense(
                event_id=ev_ai.id, category="Staffing", description="Keynote speakers travel & lodging allowance",
                amount_paise=15000000, expense_date=today.isoformat(), vendor_id=None, requested_by_user_id=org_user.id if org_user else None,
                status="Approved", decided_by_user_id=org_user.id if org_user else None, decided_at=now_str, decision_note="Approved keynote budget",
                created_at=now_str, updated_at=now_str
            ),
            models.Expense(
                event_id=ev_ai.id, category="Catering", description="Delegates buffet lunch and refreshment service",
                amount_paise=14000000, expense_date=today.isoformat(), vendor_id=v_quickbite.id if v_quickbite else None, requested_by_user_id=org_user.id if org_user else None,
                status="Approved", decided_by_user_id=org_user.id if org_user else None, decided_at=now_str, decision_note="Approved catering package",
                created_at=now_str, updated_at=now_str
            ),
            models.Expense(
                event_id=ev_ai.id, category="Equipment", description="Dual high-lumen laser projectors & sound setup",
                amount_paise=8000000, expense_date=today.isoformat(), vendor_id=v_soundwave.id if v_soundwave else None, requested_by_user_id=org_user.id if org_user else None,
                status="Approved", decided_by_user_id=org_user.id if org_user else None, decided_at=now_str, decision_note="Approved AV package",
                created_at=now_str, updated_at=now_str
            ),
            models.Expense(
                event_id=ev_ai.id, category="Marketing", description="AI Hackathon trophies and developer swag kits",
                amount_paise=4500000, expense_date=today.isoformat(), vendor_id=v_greenprint.id if v_greenprint else None, requested_by_user_id=org_user.id if org_user else None,
                status="Pending", decided_by_user_id=None, decided_at=None, decision_note=None,
                created_at=now_str, updated_at=now_str
            ),
            models.Expense(
                event_id=ev_startup.id, category="Logistics", description="Founder pitch pods and branded stage backdrops",
                amount_paise=3500000, expense_date=today.isoformat(), vendor_id=None, requested_by_user_id=org_user.id if org_user else None,
                status="Approved", decided_by_user_id=org_user.id if org_user else None, decided_at=now_str, decision_note="Approved setup cost",
                created_at=now_str, updated_at=now_str
            ),
            models.Expense(
                event_id=ev_startup.id, category="Catering", description="Investor networking coffee, mocktails & hors d'oeuvres",
                amount_paise=4000000, expense_date=today.isoformat(), vendor_id=v_quickbite.id if v_quickbite else None, requested_by_user_id=org_user.id if org_user else None,
                status="Approved", decided_by_user_id=org_user.id if org_user else None, decided_at=now_str, decision_note="Approved networking menu",
                created_at=now_str, updated_at=now_str
            ),
            models.Expense(
                event_id=ev_startup.id, category="Equipment", description="Multi-cam stream and audio recording for investor reels",
                amount_paise=3000000, expense_date=today.isoformat(), vendor_id=v_technova.id if v_technova else None, requested_by_user_id=org_user.id if org_user else None,
                status="Approved", decided_by_user_id=org_user.id if org_user else None, decided_at=now_str, decision_note="Approved streaming gear",
                created_at=now_str, updated_at=now_str
            ),
            models.Expense(
                event_id=ev_design.id, category="Logistics", description="Creator pavilion exhibition booth framing & trusses",
                amount_paise=15000000, expense_date=today.isoformat(), vendor_id=None, requested_by_user_id=org_user.id if org_user else None,
                status="Approved", decided_by_user_id=org_user.id if org_user else None, decided_at=now_str, decision_note="Approved pavilion setup",
                created_at=now_str, updated_at=now_str
            ),
            models.Expense(
                event_id=ev_design.id, category="Equipment", description="Outdoor high-brightness LED display matrix",
                amount_paise=12000000, expense_date=today.isoformat(), vendor_id=v_soundwave.id if v_soundwave else None, requested_by_user_id=org_user.id if org_user else None,
                status="Approved", decided_by_user_id=org_user.id if org_user else None, decided_at=now_str, decision_note="Approved outdoor LED panels",
                created_at=now_str, updated_at=now_str
            ),
        ]
        db.add_all(extra_expenses)

        # Sponsors
        extra_sponsors = [
            models.Sponsor(
                event_id=ev_ai.id, name="Microsoft Azure", contact_person="Siddharth Rao",
                email="siddharth@azure.com", phone="9876503301", amount_paise=30000000,
                category="Title", payment_status="Received", received_at=now_str, created_at=now_str
            ),
            models.Sponsor(
                event_id=ev_ai.id, name="NVIDIA Developer Program", contact_person="Elena Rostova",
                email="elena@nvidia.com", phone="9876503302", amount_paise=20000000,
                category="Gold", payment_status="Pledged", received_at=None, created_at=now_str
            ),
            models.Sponsor(
                event_id=ev_startup.id, name="Sequoia Early-Stage Fund", contact_person="Tarun Chawla",
                email="tarun@sequoia.com", phone="9876503303", amount_paise=15000000,
                category="Title", payment_status="Received", received_at=now_str, created_at=now_str
            ),
            models.Sponsor(
                event_id=ev_startup.id, name="Angel Investors Guild", contact_person="Ritu Saxena",
                email="ritu@angelguild.com", phone="9876503304", amount_paise=7500000,
                category="Silver", payment_status="Pledged", received_at=None, created_at=now_str
            ),
            models.Sponsor(
                event_id=ev_design.id, name="Adobe Creative Cloud", contact_person="Maya Krishnan",
                email="maya@adobe.com", phone="9876503305", amount_paise=25000000,
                category="Gold", payment_status="Received", received_at=now_str, created_at=now_str
            ),
            models.Sponsor(
                event_id=ev_design.id, name="Wacom Creators Network", contact_person="Kenji Sato",
                email="kenji@wacom.com", phone="9876503306", amount_paise=10000000,
                category="Bronze", payment_status="Received", received_at=now_str, created_at=now_str
            ),
        ]
        db.add_all(extra_sponsors)

        # Attendees & Logins
        extra_attendees = [
            models.Attendee(
                full_name="Karthik Sundaram", email="karthik.s@email.com", phone="9876543230",
                category="VIP", event_id=ev_ai.id, ticket_id="EVT1005", status="Confirmed", registered_at=now_str
            ),
            models.Attendee(
                full_name="Sneha Sengupta", email="sneha.s@email.com", phone="9876543231",
                category="General", event_id=ev_ai.id, ticket_id="EVT1006", status="Confirmed", registered_at=now_str
            ),
            models.Attendee(
                full_name="Vikramaditya Bose", email="vikram.b@email.com", phone="9876543232",
                category="Speaker", event_id=ev_startup.id, ticket_id="EVT1007", status="Confirmed", registered_at=now_str
            ),
            models.Attendee(
                full_name="Meera Nambiar", email="meera.n@email.com", phone="9876543233",
                category="General", event_id=ev_design.id, ticket_id="EVT1008", status="Confirmed", registered_at=now_str
            ),
        ]
        db.add_all(extra_attendees)
        db.commit()

        for att in extra_attendees:
            att_email = att.email.strip().lower()
            if att_email not in existing_user_emails and att_email not in existing_usernames:
                a_user = models.User(
                    username=att_email,
                    name=att.full_name,
                    email=att_email,
                    role="Attendee",
                    vendor_id=None,
                    password=hash_password(seed_default_password),
                    is_active=True,
                    must_change_password=True,
                    created_at=clock.now().strftime("%Y-%m-%d %H:%M:%S")
                )
                db.add(a_user)
                existing_user_emails.add(att_email)
                existing_usernames.add(att_email)
            notify_hook("registration_confirmed", attendee=att, event=att.event, db=db)
        db.commit()


def seed_history(db: Session = None) -> bool:
    """
    Seeds deterministic historical demo data for Milestone 4 analytics, reporting, and forecasting.
    Idempotent: if history events already exist, runs top-up mode and does nothing to events/attendees.
    Uses clock.today() and random.seed(42).
    """
    close_db = False
    if db is None:
        db = SessionLocal()
        close_db = True

    try:
        # Seed additional demo data (venues, resources, events) moved from seed.py
        seed_additional_demo_data(db)

        # Idempotency check: see if any historical event exists
        existing_hist = db.query(models.Event).filter(models.Event.name.like("Hist: %")).first()
        if existing_hist:
            print("Historical demo data already exists, running top-up mode for allocations & vendors...")
            top_up_count = top_up_history_allocations_and_vendors(db)
            print(f"Top-up completed for {top_up_count} events.")
            return False

        random.seed(42)
        today = clock.today()
        now_dt = clock.now()
        now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")

        # Ensure base venues exist
        venues = db.query(models.Venue).all()
        if not venues:
            venues = [
                models.Venue(name="Main Auditorium", location="Chennai", capacity=1500, availability="Available", cost_per_day=75000.0),
                models.Venue(name="Seminar Hall A", location="Chennai", capacity=200, availability="Available", cost_per_day=20000.0),
                models.Venue(name="Convention Hall", location="Chennai", capacity=800, availability="Available", cost_per_day=60000.0),
            ]
            db.add_all(venues)
            db.commit()

        # Ensure resources exist
        resources = db.query(models.Resource).all()
        # Ensure vendors exist
        vendors = db.query(models.Vendor).all()
        # Ensure admin / organizer user for expense audit fields
        admin_or_org = db.query(models.User).filter(models.User.role.in_(["Admin", "Organizer"])).first()
        admin_user_id = admin_or_org.id if admin_or_org else 1

        categories = ["Conference", "Workshop", "Concert", "Exhibition", "Seminar"]

        event_templates = [
            ("AI & Data Summit", "Conference", 1200, 120000000),
            ("Web Architecture Masterclass", "Workshop", 150, 15000000),
            ("Symphony Under Stars", "Concert", 1400, 180000000),
            ("Global Robotics Expo", "Exhibition", 800, 95000000),
            ("FinTech Leadership Forum", "Seminar", 180, 25000000),
            ("Cloud Native Con", "Conference", 1000, 110000000),
            ("FullStack React Lab", "Workshop", 120, 12000000),
            ("Fusion Beats Live", "Concert", 750, 85000000),
            ("Industrial Design Expo", "Exhibition", 600, 70000000),
            ("Cybersecurity Symposium", "Seminar", 190, 22000000),
            ("Biotech Horizons", "Conference", 500, 60000000),
            ("DevOps Hands-on Workshop", "Workshop", 100, 10000000),
            ("Acoustic Night", "Concert", 350, 45000000),
            ("Green Energy Showcase", "Exhibition", 500, 55000000),
            ("Venture Capital Forum", "Seminar", 160, 20000000),
            ("Mobile Dev Conference", "Conference", 700, 75000000),
            ("UI/UX Design Intensive", "Workshop", 90, 9000000),
            ("Rockfest Indie Night", "Concert", 1100, 130000000),
            ("EduTech Fair", "Exhibition", 650, 65000000),
            ("HealthTech Summit", "Seminar", 175, 24000000),
            ("Quantum Computing Colloquium", "Conference", 400, 50000000),
            ("Game Dev Hack Lab", "Workshop", 110, 11000000),
            ("Classical Ragas Gala", "Concert", 600, 70000000),
            ("Smart Cities Pavilion", "Exhibition", 700, 80000000),
            ("Supply Chain Roundtable", "Seminar", 140, 18000000),
            ("Agile Leadership Conclave", "Conference", 550, 65000000),
            ("Python for Data Science", "Workshop", 130, 13000000),
            ("Jazz & Soul Evening", "Concert", 450, 50000000),
            ("Future Mobility Expo", "Exhibition", 750, 85000000),
            ("Digital Governance Summit", "Seminar", 180, 23000000),
        ]

        upcoming_templates = [
            ("NextGen AI Developer Day", "Conference", 800, 90000000),
            ("Microservices Bootcamp", "Workshop", 140, 14000000),
            ("Spring Classical Symphony", "Concert", 1200, 150000000),
            ("Agritech Innovation Fair", "Exhibition", 600, 65000000),
            ("AI Ethics & Policy Forum", "Seminar", 170, 22000000),
            ("Open Source Festival", "Conference", 950, 105000000),
        ]

        ticket_counter = 10000
        first_names = ["Aarav", "Aditi", "Rohan", "Pooja", "Vikram", "Ananya", "Karan", "Divya", "Rahul", "Neha",
                       "Siddharth", "Ishaan", "Meera", "Arjun", "Tanvi", "Varun", "Rhea", "Manish", "Shreya", "Naveen"]
        last_names = ["Sharma", "Verma", "Patel", "Reddy", "Iyer", "Nair", "Mehta", "Chopra", "Gupta", "Deshmukh",
                      "Bose", "Kulkarni", "Menon", "Joshi", "Bhat", "Saxena", "Kapoor", "Pillai", "Chawla", "Sen"]

        def random_person():
            fn = random.choice(first_names)
            ln = random.choice(last_names)
            return f"{fn} {ln}", f"{fn.lower()}.{ln.lower()}{random.randint(10, 9999)}@histdemo.com"

        # 1. Seed 30 Completed Events (distributed across 24 calendar months with mild upward trend)
        month_event_counts = [1] * 24
        for m_idx in [3, 7, 11, 15, 19, 23]:
            month_event_counts[m_idx] = 2

        event_month_map = []
        for m, cnt in enumerate(month_event_counts, 1):
            for sub in range(cnt):
                event_month_map.append((m, sub, cnt))

        for i, (name, cat, expected, budget_paise) in enumerate(event_templates):
            m, sub, cnt = event_month_map[i]
            months_ago = 25 - m
            y = today.year
            mo = today.month - months_ago
            while mo <= 0:
                mo += 12
                y -= 1
            day = 10 if sub == 0 else 22
            evt_date = datetime.date(y, mo, day)
            date_str = evt_date.isoformat()

            # Choose venue by capacity
            suitable_venues = [v for v in venues if v.capacity >= expected * 0.7] or venues
            venue = random.choice(suitable_venues)

            # A couple cancelled events
            is_cancelled = (i in (4, 18))
            status = "Cancelled" if is_cancelled else "Completed"

            event = models.Event(
                name=f"Hist: {name}",
                type=cat,
                date=date_str,
                start_time="09:30",
                end_time="17:30",
                expected_attendees=expected,
                budget=float(budget_paise / 100.0),
                status=status,
                description=f"Historical {cat} event: {name}",
                venue_id=venue.id
            )
            db.add(event)
            db.flush()

            # Event Budget
            eb = models.EventBudget(
                event_id=event.id,
                total_paise=budget_paise,
                notes=f"Budget allocated for {name}",
                updated_at=date_str + " 08:00:00"
            )
            db.add(eb)

            # Attendees: monthly target follows mild upward trend with ~10% noise
            monthly_target = round((80 + 4.2 * m) * (1.0 + random.uniform(-0.06, 0.06)))
            if is_cancelled:
                reg_count = random.randint(25, 40)
                checkin_target = 0
            elif i in (3, 19):  # companion event in same month as cancelled
                checkin_target = monthly_target
                reg_count = round(checkin_target / 0.82)
            elif cnt == 1:
                checkin_target = monthly_target
                reg_count = round(checkin_target / 0.82)
            else:
                share = 0.52 if sub == 0 else 0.48
                checkin_target = round(monthly_target * share)
                reg_count = round(checkin_target / 0.82)

            event_attendees = []
            for _ in range(reg_count):
                ticket_counter += 1
                p_name, p_email = random_person()
                # 5% cancellations
                is_att_cancelled = (not is_cancelled) and (random.random() < 0.05)
                att_status = "Cancelled" if is_att_cancelled else ("Cancelled" if is_cancelled else "Confirmed")
                reg_date = (evt_date - datetime.timedelta(days=random.randint(2, 25))).isoformat() + " 10:00:00"

                att = models.Attendee(
                    full_name=p_name,
                    email=p_email,
                    phone=f"98{random.randint(10000000, 99999999)}",
                    category=random.choice(["General", "VIP", "Student", "Speaker"]),
                    event_id=event.id,
                    ticket_id=f"HIST{ticket_counter:05d}",
                    status=att_status,
                    registered_at=reg_date,
                    cancelled_at=(evt_date - datetime.timedelta(days=1)).isoformat() + " 12:00:00" if is_att_cancelled else None
                )
                db.add(att)
                event_attendees.append(att)

            db.flush()

            # Check-ins for completed events
            if not is_cancelled:
                confirmed_atts = [a for a in event_attendees if a.status == "Confirmed"]
                num_to_checkin = min(checkin_target, len(confirmed_atts))
                for att in confirmed_atts[:num_to_checkin]:
                    rec = models.AttendanceRecord(
                        attendee_id=att.id,
                        event_id=event.id,
                        checked_in_at=f"{date_str} {random.randint(9, 11):02d}:{random.randint(10, 55):02d}:00",
                        status="Present"
                    )
                    db.add(rec)

            # Expenses (Approved, Pending, Rejected within budget)
            expense_cats = ["Venue", "Catering", "Staffing", "Marketing", "Logistics", "Equipment"]
            allocated_spent = 0
            # 60% to 80% of budget approved
            target_spend = int(budget_paise * (0.1 if is_cancelled else random.uniform(0.65, 0.82)))
            cat_sample = random.sample(expense_cats, k=min(4, len(expense_cats)))
            per_cat = target_spend // len(cat_sample)

            for exp_cat in cat_sample:
                exp_amt = int(per_cat * random.uniform(0.85, 1.15))
                vendor = random.choice(vendors) if vendors else None
                exp = models.Expense(
                    event_id=event.id,
                    category=exp_cat,
                    description=f"{exp_cat} services for {name}",
                    amount_paise=exp_amt,
                    expense_date=date_str,
                    vendor_id=vendor.id if vendor else None,
                    requested_by_user_id=admin_user_id,
                    status="Approved",
                    decided_by_user_id=admin_user_id,
                    decided_at=f"{date_str} 18:00:00",
                    created_at=f"{date_str} 08:30:00"
                )
                db.add(exp)
                allocated_spent += exp_amt

            # Occasional pending and rejected expense
            if not is_cancelled:
                db.add(models.Expense(
                    event_id=event.id,
                    category="Logistics",
                    description=f"Extra freight for {name}",
                    amount_paise=int(budget_paise * 0.03),
                    expense_date=date_str,
                    requested_by_user_id=admin_user_id,
                    status="Pending",
                    created_at=f"{date_str} 10:00:00"
                ))
                db.add(models.Expense(
                    event_id=event.id,
                    category="Marketing",
                    description=f"Unapproved print ads for {name}",
                    amount_paise=int(budget_paise * 0.05),
                    expense_date=date_str,
                    requested_by_user_id=admin_user_id,
                    status="Rejected",
                    decided_by_user_id=admin_user_id,
                    decided_at=f"{date_str} 11:00:00",
                    decision_note="Exceeded allotted marketing budget",
                    created_at=f"{date_str} 09:00:00"
                ))

            # Sponsors (~70% of events)
            if not is_cancelled and random.random() < 0.70:
                s_amt = int(budget_paise * random.uniform(0.15, 0.40))
                sponsor = models.Sponsor(
                    event_id=event.id,
                    name=f"PartnerCorp {i+1}",
                    contact_person=f"Contact {i+1}",
                    email=f"sponsor{i+1}@partnercorp.com",
                    phone="9876501111",
                    amount_paise=s_amt,
                    category=random.choice(["Title", "Gold", "Silver", "Bronze"]),
                    payment_status="Received",
                    received_at=f"{date_str} 09:00:00",
                    created_at=f"{date_str} 08:00:00"
                )
                db.add(sponsor)

            # Vendor assignments (Completed)
            if vendors and not is_cancelled:
                for v in random.sample(vendors, k=min(2, len(vendors))):
                    va = models.EventVendorAssignment(
                        event_id=event.id,
                        vendor_id=v.id,
                        assigned_date=date_str,
                        service_status="Completed",
                        notes=f"Service delivered for {name}"
                    )
                    db.add(va)

            # Resource Allocations
            if resources and not is_cancelled:
                for r in random.sample(resources, k=min(2, len(resources))):
                    alloc = models.EventResourceAllocation(
                        event_id=event.id,
                        resource_id=r.id,
                        quantity_allocated=max(1, r.total_quantity // 4)
                    )
                    db.add(alloc)

        # 2. Seed 6 Upcoming Events over the next 6 months (day +10 to +170)
        up_step = 160 // len(upcoming_templates)
        for j, (name, cat, expected, budget_paise) in enumerate(upcoming_templates):
            day_offset = 12 + (j * up_step) + random.randint(1, 5)
            evt_date = today + datetime.timedelta(days=day_offset)
            date_str = evt_date.isoformat()

            suitable_venues = [v for v in venues if v.capacity >= expected * 0.7] or venues
            venue = random.choice(suitable_venues)

            event = models.Event(
                name=f"Hist: {name}",
                type=cat,
                date=date_str,
                start_time="10:00",
                end_time="16:00",
                expected_attendees=expected,
                budget=float(budget_paise / 100.0),
                status="Planned",
                description=f"Upcoming {cat} event: {name}",
                venue_id=venue.id
            )
            db.add(event)
            db.flush()

            eb = models.EventBudget(
                event_id=event.id,
                total_paise=budget_paise,
                notes=f"Planned budget for {name}",
                updated_at=now_str
            )
            db.add(eb)

            # Partial registrations (30 to 75 attendees)
            reg_count = random.randint(35, 75)
            for _ in range(reg_count):
                ticket_counter += 1
                p_name, p_email = random_person()
                att = models.Attendee(
                    full_name=p_name,
                    email=p_email,
                    phone=f"98{random.randint(10000000, 99999999)}",
                    category=random.choice(["General", "VIP", "Student"]),
                    event_id=event.id,
                    ticket_id=f"HIST{ticket_counter:05d}",
                    status="Confirmed",
                    registered_at=now_str
                )
                db.add(att)

            # Budget expenses: 1-2 pending or approved expenses
            vendor = random.choice(vendors) if vendors else None
            db.add(models.Expense(
                event_id=event.id,
                category="Venue",
                description=f"Venue advance for {name}",
                amount_paise=int(budget_paise * 0.25),
                expense_date=date_str,
                vendor_id=vendor.id if vendor else None,
                requested_by_user_id=admin_user_id,
                status="Approved",
                decided_by_user_id=admin_user_id,
                decided_at=now_str,
                created_at=now_str
            ))
            db.add(models.Expense(
                event_id=event.id,
                category="Marketing",
                description=f"Digital promotions for {name}",
                amount_paise=int(budget_paise * 0.10),
                expense_date=date_str,
                requested_by_user_id=admin_user_id,
                status="Pending",
                created_at=now_str
            ))

            # Sponsor (Pledged or Received)
            db.add(models.Sponsor(
                event_id=event.id,
                name=f"FuturePartner {j+1}",
                contact_person=f"Sponsor Rep {j+1}",
                email=f"sponsor{j+1}@futurepartner.com",
                phone="9876502222",
                amount_paise=int(budget_paise * 0.20),
                category="Gold",
                payment_status="Pledged",
                created_at=now_str
            ))

            # Vendor assignments (Confirmed)
            if vendors:
                for v in random.sample(vendors, k=min(2, len(vendors))):
                    va = models.EventVendorAssignment(
                        event_id=event.id,
                        vendor_id=v.id,
                        assigned_date=now_str[:10],
                        service_status="Confirmed",
                        notes=f"Vendor confirmed for upcoming {name}"
                    )
                    db.add(va)

        db.commit()

        # Run top-up mode to ensure core resources (projectors, microphones, security, buses)
        # and active vendor assignments are fully populated across all events.
        top_up_history_allocations_and_vendors(db)

        total_hist_events = db.query(models.Event).filter(models.Event.name.like("Hist: %")).count()
        total_hist_atts = db.query(models.Attendee).filter(models.Attendee.ticket_id.like("HIST%")).count()
        print(f"Successfully seeded historical data: {total_hist_events} events, {total_hist_atts} attendees.")
        return True

    finally:
        if close_db:
            db.close()


if __name__ == "__main__":
    seed_history()
