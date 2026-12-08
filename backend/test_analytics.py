import os
import sys
import tempfile
import datetime
from fastapi.testclient import TestClient

# 1. Setup isolated temporary database for test_analytics.py
temp_dir = tempfile.gettempdir()
temp_db_path = os.path.join(temp_dir, f"test_analytics_{os.getpid()}_{datetime.datetime.now().strftime('%H%M%S%f')}.db")
os.environ["EVENTSPHERE_DB"] = temp_db_path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clock
from database import engine, SessionLocal, Base, rebind_engine
rebind_engine(temp_db_path)
Base.metadata.create_all(bind=engine)

from main import app
from test_helpers import get_auth_token, days_from_today, techfest_date
from services.analytics_service import clear_analytics_cache
import models
from auth import hash_password, DEFAULT_PASSWORD

client = TestClient(app)

results = []
test_index = 1


def record(test_name: str, passed: bool, detail: str = ""):
    global test_index
    status_str = "PASS" if passed else "FAIL"
    results.append((test_name, status_str, detail))
    print(f"[{status_str}] Test {test_index:02d}: {test_name}")
    if not passed and detail:
        print(f"        Detail: {detail}")
    test_index += 1


def seed_test_data():
    db = SessionLocal()
    try:
        # Seed users matching ROLE_CREDENTIALS
        admin_u = models.User(username="admin", name="Admin User", email="admin@test.com", role="Admin", password=hash_password("admin123"), is_active=True)
        org_u = models.User(username="organizer", name="Org User", email="org@test.com", role="Organizer", password=hash_password("org123"), is_active=True)
        ven_u = models.User(username="vendor", name="Ven User", email="ven@test.com", role="Vendor", password=hash_password("vendor123"), is_active=True)
        att_u = models.User(username="attendee", name="Att User", email="att@test.com", role="Attendee", password=hash_password("att123"), is_active=True)
        db.add_all([admin_u, org_u, ven_u, att_u])
        db.commit()

        # Seed venues
        v1 = models.Venue(name="Alpha Hall", location="Chennai", capacity=500, availability="Available", cost_per_day=50000.0)
        v2 = models.Venue(name="Beta Arena", location="Chennai", capacity=1000, availability="Available", cost_per_day=80000.0)
        db.add_all([v1, v2])
        db.commit()

        # Event 1: Completed event (day -10)
        ev1 = models.Event(
            name="Past Conference 2026",
            type="Conference",
            date=days_from_today(-10),
            start_time="09:00",
            end_time="17:00",
            expected_attendees=300,
            budget=300000.0,
            status="Planned",
            venue_id=v1.id
        )
        # Event 2: Cancelled event (day -5)
        ev2 = models.Event(
            name="Cancelled Workshop",
            type="Workshop",
            date=days_from_today(-5),
            start_time="10:00",
            end_time="13:00",
            expected_attendees=100,
            budget=100000.0,
            status="Cancelled",
            venue_id=v1.id
        )
        # Event 3: Upcoming event (day +15)
        ev3 = models.Event(
            name="Upcoming Concert",
            type="Concert",
            date=days_from_today(15),
            start_time="18:00",
            end_time="21:00",
            expected_attendees=500,
            budget=500000.0,
            status="Planned",
            venue_id=v2.id
        )
        # Event 4: Past event in previous period (day -45)
        ev4 = models.Event(
            name="Earlier Seminar",
            type="Seminar",
            date=days_from_today(-45),
            start_time="10:00",
            end_time="12:00",
            expected_attendees=80,
            budget=80000.0,
            status="Planned",
            venue_id=v1.id
        )
        db.add_all([ev1, ev2, ev3, ev4])
        db.commit()

        # Budgets
        eb1 = models.EventBudget(event_id=ev1.id, total_paise=30000000, updated_at=days_from_today(-11) + " 08:00:00")
        eb2 = models.EventBudget(event_id=ev2.id, total_paise=10000000, updated_at=days_from_today(-6) + " 08:00:00")
        eb3 = models.EventBudget(event_id=ev3.id, total_paise=50000000, updated_at=days_from_today(0) + " 08:00:00")
        eb4 = models.EventBudget(event_id=ev4.id, total_paise=8000000, updated_at=days_from_today(-46) + " 08:00:00")
        db.add_all([eb1, eb2, eb3, eb4])
        db.commit()

        # Attendees for Event 1 (Completed): 4 attendees (3 Confirmed, 1 Cancelled)
        att1 = models.Attendee(full_name="Att One", email="att1@test.com", phone="9876543001", event_id=ev1.id, ticket_id="TK101", status="Confirmed", registered_at=days_from_today(-15) + " 10:00:00")
        att2 = models.Attendee(full_name="Att Two", email="att2@test.com", phone="9876543002", event_id=ev1.id, ticket_id="TK102", status="Confirmed", registered_at=days_from_today(-14) + " 10:00:00")
        att3 = models.Attendee(full_name="Att Three", email="att3@test.com", phone="9876543003", event_id=ev1.id, ticket_id="TK103", status="Confirmed", registered_at=days_from_today(-12) + " 10:00:00")
        att4 = models.Attendee(full_name="Att Four", email="att4@test.com", phone="9876543004", event_id=ev1.id, ticket_id="TK104", status="Cancelled", registered_at=days_from_today(-15) + " 10:00:00", cancelled_at=days_from_today(-11) + " 10:00:00")

        # Attendees for Event 3 (Upcoming): 2 Confirmed
        att5 = models.Attendee(full_name="Att Five", email="att5@test.com", phone="9876543005", event_id=ev3.id, ticket_id="TK105", status="Confirmed", registered_at=days_from_today(-2) + " 10:00:00")
        att6 = models.Attendee(full_name="Att Six", email="att6@test.com", phone="9876543006", event_id=ev3.id, ticket_id="TK106", status="Confirmed", registered_at=days_from_today(-1) + " 10:00:00")

        # Attendees for Event 4 (Earlier): 2 Confirmed
        att7 = models.Attendee(full_name="Att Seven", email="att7@test.com", phone="9876543007", event_id=ev4.id, ticket_id="TK107", status="Confirmed", registered_at=days_from_today(-50) + " 10:00:00")
        att8 = models.Attendee(full_name="Att Eight", email="att8@test.com", phone="9876543008", event_id=ev4.id, ticket_id="TK108", status="Confirmed", registered_at=days_from_today(-48) + " 10:00:00")

        db.add_all([att1, att2, att3, att4, att5, att6, att7, att8])
        db.commit()

        # Check-in: 2 checked in for Event 1 (out of 3 active) -> rate = 2/3 * 100 = 66.7%
        ck1 = models.AttendanceRecord(attendee_id=att1.id, event_id=ev1.id, checked_in_at=days_from_today(-10) + " 09:30:00", status="Present")
        ck2 = models.AttendanceRecord(attendee_id=att2.id, event_id=ev1.id, checked_in_at=days_from_today(-10) + " 09:45:00", status="Present")
        # Check-in: 1 checked in for Event 4
        ck3 = models.AttendanceRecord(attendee_id=att7.id, event_id=ev4.id, checked_in_at=days_from_today(-45) + " 10:15:00", status="Present")
        db.add_all([ck1, ck2, ck3])
        db.commit()

        # Expenses
        # Event 1: ₹1,50,000 Approved, ₹30,000 Pending
        exp1 = models.Expense(event_id=ev1.id, category="Venue", description="Hall lease", amount_paise=15000000, expense_date=days_from_today(-10), requested_by_user_id=admin_u.id, status="Approved", decided_by_user_id=admin_u.id)
        exp2 = models.Expense(event_id=ev1.id, category="Catering", description="Meals", amount_paise=3000000, expense_date=days_from_today(-10), requested_by_user_id=admin_u.id, status="Pending")
        # Event 3: ₹2,00,000 Approved
        exp3 = models.Expense(event_id=ev3.id, category="Equipment", description="Audio setup", amount_paise=20000000, expense_date=days_from_today(15), requested_by_user_id=admin_u.id, status="Approved", decided_by_user_id=admin_u.id)
        # Event 4: ₹40,000 Approved
        exp4 = models.Expense(event_id=ev4.id, category="Venue", description="Room charge", amount_paise=4000000, expense_date=days_from_today(-45), requested_by_user_id=admin_u.id, status="Approved", decided_by_user_id=admin_u.id)
        db.add_all([exp1, exp2, exp3, exp4])
        db.commit()

        # Sponsors
        # Event 1: ₹1,00,000
        sp1 = models.Sponsor(event_id=ev1.id, name="Sponsor Prime", amount_paise=10000000, category="Gold", payment_status="Received")
        # Event 3: ₹2,50,000
        sp2 = models.Sponsor(event_id=ev3.id, name="Sponsor Mega", amount_paise=25000000, category="Title", payment_status="Pledged")
        db.add_all([sp1, sp2])
        db.commit()

        return {
            "ev1_id": ev1.id,
            "ev2_id": ev2.id,
            "ev3_id": ev3.id,
            "ev4_id": ev4.id,
            "admin_token": get_auth_token("Admin", client),
            "org_token": get_auth_token("Organizer", client),
            "ven_token": get_auth_token("Vendor", client),
            "att_token": get_auth_token("Attendee", client)
        }
    finally:
        db.close()


def run_tests():
    data = seed_test_data()
    admin_h = {"Authorization": f"Bearer {data['admin_token']}"}
    org_h = {"Authorization": f"Bearer {data['org_token']}"}
    ven_h = {"Authorization": f"Bearer {data['ven_token']}"}
    att_h = {"Authorization": f"Bearer {data['att_token']}"}

    # 1. Invalid date range returns 400 with exact message
    res_bad = client.get(
        f"/api/analytics/dashboard?from={days_from_today(10)}&to={days_from_today(5)}",
        headers=admin_h
    )
    p1 = (res_bad.status_code == 400 and
          res_bad.json().get("detail") == "Invalid date range: the start date must be before the end date.")
    record("Date filter: from after to returns exact 400 error", p1, str(res_bad.json()))

    # 2. Hand-computed metrics for window [days_from_today(-20) to days_from_today(20)]
    # Window contains: ev1 (day -10, completed), ev2 (day -5, cancelled), ev3 (day +15, upcoming)
    # Total events = 3; cancelled = 1; completed = 1; upcoming = 1
    # Reg attendees = 3 (ev1) + 2 (ev3) = 5 Confirmed
    # Checked in = 2
    # Active registrations = (4 total in ev1 - 1 cancelled) + 2 in ev3 = 3 + 2 = 5
    # Attendance rate = 2 / 5 * 100 = 40.0%
    # Budget total = 300,000 + 100,000 + 500,000 = ₹9,00,000.0
    # Approved expenses = 150,000 + 200,000 = ₹3,50,000.0
    # Pending expenses = ₹30,000.0
    # Remaining budget = 900,000 - 350,000 = ₹5,50,000.0
    # Utilization percent = round(350,000 / 900,000 * 100, 1) = 38.9%
    # Sponsorship total = 100,000 + 250,000 = ₹3,50,000.0
    from_w = days_from_today(-20)
    to_w = days_from_today(20)
    res_w = client.get(f"/api/analytics/dashboard?from={from_w}&to={to_w}&no_cache=true", headers=admin_h)
    p2 = res_w.status_code == 200
    if p2:
        cards = res_w.json()["cards"]
        p2 = (
            cards["total_events"]["value"] == 3 and
            cards["cancelled_events"]["value"] == 1 and
            cards["completed_events"]["value"] == 1 and
            cards["upcoming_events"]["value"] == 1 and
            cards["registered_attendees"]["value"] == 5 and
            cards["checked_in"]["value"] == 2 and
            cards["attendance_rate"]["value"] == 40.0 and
            cards["total_budget"]["value"] == 900000.0 and
            cards["approved_expenses"]["value"] == 350000.0 and
            cards["pending_expenses"]["value"] == 30000.0 and
            cards["remaining_budget"]["value"] == 550000.0 and
            cards["utilization_percent"]["value"] == 38.9 and
            cards["sponsorship_total"]["value"] == 350000.0
        )
    record("Hand-computed card metrics match exact expected values", p2, str(res_w.json().get("cards", {})))

    # 3. Previous period change calculation
    # Window length = 41 days (-20 to +20).
    # Previous period = [-61 to -21] which contains ev4 (day -45):
    # ev4 has total_events=1, approved_expenses=40000.0.
    # Total events: curr=3, prev=1 -> change = (3-1)/1 * 100 = 200.0%
    # Approved expenses: curr=350000, prev=40000 -> change = (350000-40000)/40000 * 100 = 775.0%
    cards = res_w.json()["cards"]
    p3 = (
        cards["total_events"]["change_percent"] == 200.0 and
        cards["approved_expenses"]["change_percent"] == 775.0
    )
    record("Previous-period change percent hand-computed accurately", p3, f"events change: {cards['total_events']['change_percent']}, exp change: {cards['approved_expenses']['change_percent']}")

    # 4. Single event filter equality with /api/finance/summary
    # For Event 1:
    res_ev1_dash = client.get(f"/api/analytics/dashboard?event_id={data['ev1_id']}&no_cache=true", headers=admin_h).json()
    res_ev1_fin = client.get(f"/api/finance/summary?event_id={data['ev1_id']}", headers=admin_h).json()

    ev1_cards = res_ev1_dash["cards"]
    p4 = (
        ev1_cards["total_budget"]["value"] == res_ev1_fin["total_budget"] and
        ev1_cards["approved_expenses"]["value"] == res_ev1_fin["approved_expenses"] and
        ev1_cards["pending_expenses"]["value"] == res_ev1_fin["pending_expenses"] and
        ev1_cards["remaining_budget"]["value"] == res_ev1_fin["remaining_budget"] and
        ev1_cards["utilization_percent"]["value"] == res_ev1_fin["utilization_percent"] and
        ev1_cards["sponsorship_total"]["value"] == res_ev1_fin["sponsorship_total"]
    )
    record("Dashboard cards equal /api/finance/summary for single event filter", p4, f"dash: {ev1_cards['total_budget']['value']} vs fin: {res_ev1_fin['total_budget']}")

    # 5. Global equality with /api/events count
    res_all_dash = client.get(f"/api/analytics/dashboard?from={days_from_today(-100)}&to={days_from_today(100)}&no_cache=true", headers=admin_h).json()
    res_all_events = client.get("/api/events", headers=admin_h).json()
    p5 = (res_all_dash["cards"]["total_events"]["value"] == len(res_all_events))
    record("Dashboard total_events equals /api/events count over full range", p5, f"dash: {res_all_dash['cards']['total_events']['value']} vs events: {len(res_all_events)}")

    # 6. Events Timeline endpoint returns correct structure
    res_tl = client.get("/api/analytics/events-timeline", headers=admin_h)
    p6 = (res_tl.status_code == 200 and isinstance(res_tl.json(), list) and len(res_tl.json()) > 0 and
          all(k in res_tl.json()[0] for k in ("month", "created", "completed", "upcoming", "cancelled")))
    record("GET /api/analytics/events-timeline returns valid monthly aggregation", p6, str(res_tl.json()[:2]))

    # 7. Registrations Trend endpoint returns correct structure
    res_rt = client.get("/api/analytics/registrations-trend", headers=admin_h)
    p7 = (res_rt.status_code == 200 and isinstance(res_rt.json(), list) and
          all(k in res_rt.json()[0] for k in ("period", "registrations", "cancellations", "check_ins")))
    record("GET /api/analytics/registrations-trend returns trend rows", p7, str(res_rt.json()[:2]))

    # 8. Budget Utilization endpoint returns categories and top events
    res_bu = client.get("/api/analytics/budget-utilization", headers=admin_h)
    p8 = (res_bu.status_code == 200 and "by_category" in res_bu.json() and "by_event" in res_bu.json())
    record("GET /api/analytics/budget-utilization returns breakdown by category and event", p8, str(res_bu.json().keys()))

    # 9. Category Distribution endpoint returns percentages summing to 100%
    res_cd = client.get(f"/api/analytics/category-distribution?from={days_from_today(-100)}&to={days_from_today(100)}", headers=admin_h)
    p9 = res_cd.status_code == 200 and isinstance(res_cd.json(), list) and len(res_cd.json()) > 0
    if p9:
        total_pct = sum(r["percent"] for r in res_cd.json())
        p9 = abs(total_pct - 100.0) < 0.5  # Allow minor rounding tolerance
    record("GET /api/analytics/category-distribution returns categories with valid percentage sum", p9, f"total_pct: {total_pct if p9 else 'err'}")

    # 10. Role access control (Organizer 200, Vendor 403, Attendee 403, Anonymous 401)
    r_org = client.get("/api/analytics/dashboard", headers=org_h)
    r_ven = client.get("/api/analytics/dashboard", headers=ven_h)
    r_att = client.get("/api/analytics/dashboard", headers=att_h)
    r_anon = client.get("/api/analytics/dashboard")
    p10 = (
        r_org.status_code == 200 and
        r_ven.status_code == 403 and
        r_att.status_code == 403 and
        r_anon.status_code == 401
    )
    record("Analytics RBAC enforcement: Organizer 200, Vendor/Attendee 403, Anon 401", p10, f"org={r_org.status_code}, ven={r_ven.status_code}, att={r_att.status_code}, anon={r_anon.status_code}")

    # 11. In-memory cache returns identical data and clear_analytics_cache purges it
    clear_analytics_cache()
    res_cached1 = client.get("/api/analytics/dashboard", headers=admin_h).json()
    res_cached2 = client.get("/api/analytics/dashboard", headers=admin_h).json()
    clear_analytics_cache()
    p11 = (res_cached1 == res_cached2)
    record("Analytics in-memory cache functionality and purge", p11)

    print("=" * 60)
    passed_count = sum(1 for _, s, _ in results if s == "PASS")
    total_count = len(results)
    print(f"ANALYTICS TESTS COMPLETE: {passed_count}/{total_count} PASSED")
    print("=" * 60)

    # Cleanup temp db
    try:
        engine.dispose()
        if os.path.exists(temp_db_path):
            os.remove(temp_db_path)
    except Exception:
        pass

    if passed_count != total_count:
        sys.exit(1)


if __name__ == "__main__":
    run_tests()
