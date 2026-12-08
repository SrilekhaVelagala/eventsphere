import os
import sys
import tempfile
import datetime
from fastapi.testclient import TestClient

# 1. Setup isolated temporary database for test_optimization.py
temp_dir = tempfile.gettempdir()
temp_db_path = os.path.join(temp_dir, f"test_opt_{os.getpid()}_{datetime.datetime.now().strftime('%H%M%S%f')}.db")
os.environ["EVENTSPHERE_DB"] = temp_db_path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clock
from database import engine, SessionLocal, Base, rebind_engine
rebind_engine(temp_db_path)
Base.metadata.create_all(bind=engine)

from main import app
from test_helpers import get_auth_token, days_from_today, techfest_date
import models
from auth import hash_password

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
        # Users
        admin_u = models.User(username="admin", name="Admin User", email="admin@test.com", role="Admin", password=hash_password("admin123"), is_active=True)
        org_u = models.User(username="organizer", name="Org User", email="org@test.com", role="Organizer", password=hash_password("org123"), is_active=True)
        ven_u = models.User(username="vendor", name="Ven User", email="ven@test.com", role="Vendor", password=hash_password("vendor123"), is_active=True)
        att_u = models.User(username="attendee", name="Att User", email="att@test.com", role="Attendee", password=hash_password("att123"), is_active=True)
        db.add_all([admin_u, org_u, ven_u, att_u])
        db.commit()

        # Venues
        v1 = models.Venue(id=1, name="Grand Hall", location="Center", capacity=1000, availability="Available", cost_per_day=50000.0)
        v2 = models.Venue(id=2, name="Small Room", location="East Wing", capacity=100, availability="Available", cost_per_day=10000.0)
        v3 = models.Venue(id=3, name="Repair Shop", location="Basement", capacity=50, availability="Under Maintenance", cost_per_day=5000.0)
        db.add_all([v1, v2, v3])

        # Resources
        # r1: Equipment, low stock
        r1 = models.Resource(id=1, name="4K Projector", type="Equipment", total_quantity=10, available_quantity=2, status="Available")
        # r2: Equipment, healthy stock
        r2 = models.Resource(id=2, name="Wireless Mic", type="Equipment", total_quantity=20, available_quantity=15, status="Available")
        # r3: Staff
        r3 = models.Resource(id=3, name="Security Guard", type="Staff", total_quantity=10, available_quantity=8, status="Available")
        # r4: Transport, completely unused
        r4 = models.Resource(id=4, name="Mini Bus", type="Transport", total_quantity=4, available_quantity=4, status="Available")
        db.add_all([r1, r2, r3, r4])
        db.commit()

        # Events:
        # Event 1: Completed, in Grand Hall, 6 hours duration (10:00 to 16:00) on day -10
        # Expected 600 attendees, checked in 550
        e1 = models.Event(
            id=1,
            name="Past Summit",
            type="Conference",
            date=days_from_today(-10),
            start_time="10:00",
            end_time="16:00",
            expected_attendees=600,
            budget=20000.0,
            status="Completed",
            venue_id=1
        )
        # Event 2: Upcoming, in Grand Hall, day +5, 20 attendees (severely underutilized: 20/1000 = 2% < 40%)
        e2 = models.Event(
            id=2,
            name="Tiny Workshop",
            type="Workshop",
            date=days_from_today(5),
            start_time="09:00",
            end_time="12:00",
            expected_attendees=20,
            budget=5000.0,
            status="Planned",
            venue_id=1
        )
        # Event 3: Upcoming, in Small Room, day +10, 110 attendees (overbooked: 110/100 > 100%)
        e3 = models.Event(
            id=3,
            name="Crowded Seminar",
            type="Seminar",
            date=days_from_today(10),
            start_time="13:00",
            end_time="17:00",
            expected_attendees=110,
            budget=10000.0,
            status="Planned",
            venue_id=2
        )
        db.add_all([e1, e2, e3])
        db.commit()

        # Allocations for Event 1:
        # 4 units of Projector (6 hours)
        # 6 units of Security Guard (6 hours)
        a1 = models.EventResourceAllocation(event_id=1, resource_id=1, quantity_allocated=4)
        a2 = models.EventResourceAllocation(event_id=1, resource_id=3, quantity_allocated=6)
        db.add_all([a1, a2])
        db.commit()
    finally:
        db.close()


def test_hand_computed_utilization_formulas():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    from_d = days_from_today(-10)
    to_d = days_from_today(0)
    # Window: 11 days (day -10 to day 0 inclusive)
    # Operating window: 12 hours/day * 11 days = 132.0 hours
    # Grand Hall has Event 1: 10:00 to 16:00 = 6.0 hours
    # Grand Hall util = 6.0 / 132.0 * 100 = 4.545... -> 4.5%
    # Small Room has 0 booked hours in window -> 0.0%
    # Repair shop has 0 booked hours in window -> 0.0%
    # Overall venue util = (4.5 + 0.0 + 0.0) / 3 = 1.5%

    res = client.get(f"/api/optimization/summary?from={from_d}&to={to_d}", headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        data = res.json()
        cards = {c["name"]: c for c in data["cards"]}
        v_util = cards["Venues"]["utilization_percent"]
        # Expected around 1.5%
        if 1.0 <= v_util <= 2.0:
            passed = True
        else:
            detail = f"Expected venue utilization ~1.5%, got {v_util}%"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("Venue Utilization Formula (Hand-Computed)", passed, detail)


def test_unused_and_overbooked_detection():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    from_d = days_from_today(-30)
    to_d = days_from_today(0)

    # 1. Unused resource: Mini Bus (resource 4) has 0 allocations
    res = client.get(f"/api/optimization/summary?from={from_d}&to={to_d}", headers=headers)
    passed_unused = False
    detail = ""
    if res.status_code == 200:
        data = res.json()
        unused_names = [u["name"] for u in data["unused_resources"]]
        if "Mini Bus" in unused_names:
            passed_unused = True
        else:
            detail = f"Mini Bus not in unused list: {unused_names}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("Unused Resource Detection", passed_unused, detail)

    # 2. Overbooked venue alert: Event 3 has 110 attendees in Small Room (capacity 100) -> critical
    # Low stock alert: 4K Projector has 2 available units <= 2 -> warning
    alerts_res = client.get(f"/api/optimization/alerts?from={from_d}&to={to_d}", headers=headers)
    passed_alerts = False
    if alerts_res.status_code == 200:
        alerts = alerts_res.json()
        has_crit = any(a["severity"] == "critical" and "Overbooked" in a["message"] for a in alerts)
        has_warn_stock = any(a["severity"] == "warning" and "4K Projector Low" in a["message"] for a in alerts)
        has_info_unused = any(a["severity"] == "info" and "Unused Resources" in a["message"] for a in alerts)
        if has_crit and has_warn_stock and has_info_unused:
            passed_alerts = True
        else:
            detail = f"Missing expected alert types. Alerts found: {[a['title'] for a in alerts]}"
    else:
        detail = f"Status {alerts_res.status_code}: {alerts_res.text}"
    record("Alerts Detection (Critical, Warning, Info)", passed_alerts, detail)


def test_recommendation_and_check_resource_consistency():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    rec_payload = {
        "date": days_from_today(15),
        "start_time": "10:00",
        "end_time": "14:00",
        "expected_attendees": 80,
        "resources": [
            {"name": "Wireless Mic", "quantity": 5},
            {"name": "4K Projector", "quantity": 8}  # Projector only has 2 available -> insufficient!
        ]
    }
    rec_res = client.post("/api/optimization/recommend", json=rec_payload, headers=headers)
    passed = False
    detail = ""
    if rec_res.status_code == 200:
        rec_data = rec_res.json()
        res_recs = {r["name"]: r for r in rec_data["resource_recommendations"]}

        mic_rec = res_recs.get("Wireless Mic")
        proj_rec = res_recs.get("4K Projector")

        # Mic: 5 requested <= 15 available -> available=True
        # Proj: 8 requested > 2 available -> available=False, with message matching check-resource
        if mic_rec and mic_rec["available"] and proj_rec and not proj_rec["available"]:
            if "Cannot allocate 8 units. Only 2 available." in proj_rec["message"]:
                passed = True
            else:
                detail = f"Unexpected projector message: {proj_rec['message']}"
        else:
            detail = f"Mic or Projector availability mismatch: mic={mic_rec}, proj={proj_rec}"
    else:
        detail = f"Status {rec_res.status_code}: {rec_res.text}"
    record("Recommendation Consistency with check-resource", passed, detail)


def test_deterministic_ranking():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    rec_payload = {
        "date": days_from_today(20),
        "start_time": "09:00",
        "end_time": "12:00",
        "expected_attendees": 75  # Fits Small Room (100 cap, 75% fill - optimal fit!) better than Grand Hall (1000 cap, 7.5% fill)
    }
    res1 = client.post("/api/optimization/recommend", json=rec_payload, headers=headers)
    res2 = client.post("/api/optimization/recommend", json=rec_payload, headers=headers)

    passed = False
    detail = ""
    if res1.status_code == 200 and res2.status_code == 200:
        d1 = res1.json()
        d2 = res2.json()
        # Small Room should be ranked higher due to optimal 75% fill fit
        if d1["ranked_venues"] and d1["ranked_venues"][0]["name"] == "Small Room":
            # Deterministic check: both calls produce identical order and scores
            if d1["ranked_venues"] == d2["ranked_venues"]:
                passed = True
            else:
                detail = "Non-deterministic ranking across multiple identical requests"
        else:
            detail = f"Expected Small Room ranked first, got: {[v['name'] for v in d1['ranked_venues']]}"
    else:
        detail = f"Status: {res1.status_code}"
    record("Deterministic Venue Ranking with Scoring Formula", passed, detail)


def test_no_fit_fallback_slots():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    rec_payload = {
        "date": days_from_today(25),
        "start_time": "09:00",
        "end_time": "17:00",
        "expected_attendees": 5000  # No venue has 5000 capacity
    }
    res = client.post("/api/optimization/recommend", json=rec_payload, headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        d = res.json()
        if len(d["ranked_venues"]) == 0 and len(d["next_available_slots"]) == 0:
            # 5000 cannot fit any venue even on other days
            passed = True
        else:
            detail = f"Unexpected venues returned for 5000 attendees: {d}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("No Fitting Venue Handling", passed, detail)


def test_right_sizing_suggestions():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/optimization/suggestions", headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        data = res.json()
        # Event 2 (Tiny Workshop: 20 attendees in Grand Hall 1000 cap) should have a downsize suggestion to Small Room
        suggs = data["suggestions"]
        tiny_sugg = next((s for s in suggs if s["event_name"] == "Tiny Workshop"), None)
        if tiny_sugg and tiny_sugg["action"] == "Downsize" and tiny_sugg["suggested_venue"]["name"] == "Small Room":
            if data["optimization_result_percent"] > 0:
                passed = True
            else:
                detail = f"Optimization result percent not positive: {data['optimization_result_percent']}"
        else:
            detail = f"Tiny Workshop downsize suggestion not found: {suggs}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("Right-Sizing Suggestions (Downsize / Upsize)", passed, detail)


def test_date_range_validation():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    # from date after to date
    res = client.get(f"/api/optimization/summary?from={days_from_today(10)}&to={days_from_today(5)}", headers=headers)
    passed = (res.status_code == 400 and res.json().get("detail") == "Invalid date range: the start date must be before the end date.")
    record("Date Range Validation (from > to returns 400)", passed, res.text if not passed else "")


def run_all():
    print("=" * 60)
    print("RUNNING OPTIMIZATION ENGINE TEST SUITE (test_optimization.py)")
    print("=" * 60)
    seed_test_data()

    test_hand_computed_utilization_formulas()
    test_unused_and_overbooked_detection()
    test_recommendation_and_check_resource_consistency()
    test_deterministic_ranking()
    test_no_fit_fallback_slots()
    test_right_sizing_suggestions()
    test_date_range_validation()

    print("=" * 60)
    passed_count = sum(1 for _, st, _ in results if st == "PASS")
    total_count = len(results)
    print(f"OPTIMIZATION TESTS COMPLETE: {passed_count}/{total_count} PASSED")
    print("=" * 60)

    # Cleanup temp db
    try:
        if os.path.exists(temp_db_path):
            os.remove(temp_db_path)
    except Exception:
        pass

    return passed_count == total_count


if __name__ == "__main__":
    success = run_all()
    sys.exit(0 if success else 1)
