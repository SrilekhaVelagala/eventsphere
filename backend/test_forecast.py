import os
import sys
import tempfile
import datetime
from fastapi.testclient import TestClient

# 1. Setup isolated temporary database for test_forecast.py
temp_dir = tempfile.gettempdir()
temp_db_path = os.path.join(temp_dir, f"test_fc_{os.getpid()}_{datetime.datetime.now().strftime('%H%M%S%f')}.db")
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
from services.forecast_service import compute_ols_linear_regression, compute_backtest_mape, clear_forecast_cache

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
        db.add_all([admin_u, org_u])
        db.commit()

        # Venues
        v1 = models.Venue(id=1, name="Auditorium", location="North", capacity=500, availability="Available", cost_per_day=30000.0)
        v2 = models.Venue(id=2, name="Hall B", location="South", capacity=150, availability="Available", cost_per_day=12000.0)
        db.add_all([v1, v2])

        # Resources: 1 resource with very low stock to trigger shortfall (e.g. 1 unit)
        r1 = models.Resource(id=1, name="Standard Projector", type="Equipment", total_quantity=1, available_quantity=1, status="Available")
        r2 = models.Resource(id=2, name="Wireless Microphone", type="Equipment", total_quantity=20, available_quantity=20, status="Available")
        db.add_all([r1, r2])
        db.commit()

        # Seed 1 event initially (to test low-data fallback first)
        e1 = models.Event(
            id=1,
            name="Single Past Event",
            type="Workshop",
            date=days_from_today(-400),
            start_time="09:00",
            end_time="17:00",
            expected_attendees=100,
            budget=15000.0,
            status="Completed",
            venue_id=2
        )
        db.add(e1)
        db.commit()

        # Budget & Expense
        eb = models.EventBudget(event_id=1, total_paise=1500000)
        exp = models.Expense(
            event_id=1, category="Venue", description="Hall rent",
            amount_paise=1200000, expense_date=days_from_today(-400),
            requested_by_user_id=1, status="Approved"
        )
        db.add_all([eb, exp])
        db.commit()

        # Attendees
        for k in range(80):
            att = models.Attendee(
                full_name=f"Attendee {k}",
                email=f"att{k}@test.com",
                phone="9876543210",
                category="General",
                event_id=1,
                ticket_id=f"TICK{k:04d}",
                status="Confirmed",
                registered_at=days_from_today(-405) + " 10:00:00"
            )
            db.add(att)
            db.flush()
            rec = models.AttendanceRecord(
                attendee_id=att.id,
                event_id=1,
                checked_in_at=days_from_today(-400) + " 09:30:00",
                status="Present"
            )
            db.add(rec)
        db.commit()
        clear_forecast_cache()
    finally:
        db.close()


def test_ols_known_series():
    # Known series: y = 10 + 2 * x (for x = 0, 1, 2, 3, 4 -> y = 10, 12, 14, 16, 18)
    series = [10.0, 12.0, 14.0, 16.0, 18.0]
    a, b, rmse, r2 = compute_ols_linear_regression(series)
    passed = (abs(a - 10.0) < 1e-4 and abs(b - 2.0) < 1e-4 and abs(rmse) < 1e-4 and abs(r2 - 1.0) < 1e-4)
    record("OLS Linear Regression on Known Linear Series", passed, f"a={a}, b={b}, rmse={rmse}, r2={r2}")


def test_low_data_fallback():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    # Currently only 1 past event in 1 month -> < 3 historical months
    res = client.get("/api/forecast/summary?months=6", headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        data = res.json()
        if data["method"] == "Historical Average" and data["confidence"] == "Low":
            passed = True
        else:
            detail = f"Expected Historical Average/Low, got method={data.get('method')}, confidence={data.get('confidence')}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("Low-Data Fallback (< 3 historical months)", passed, detail)

    att_res = client.get("/api/forecast/attendance?months=6", headers=headers)
    passed_msg = False
    if att_res.status_code == 200:
        att_data = att_res.json()
        if att_data.get("message") == "Not enough historical data to forecast. Showing averages only.":
            passed_msg = True
        else:
            detail = f"Unexpected message: {att_data.get('message')}"
    else:
        detail = f"Status {att_res.status_code}: {att_res.text}"
    record("Low-Data Fallback Message Verification", passed_msg, detail)


def seed_multi_month_history():
    """Add completed events across 12 consecutive months to test OLS forecasting and backtest MAPE."""
    db = SessionLocal()
    try:
        today = clock.today()
        # Seed 1 event per month for the last 12 months with steady growth: 100, 110, 120, ..., 210
        for m in range(12, 0, -1):
            y = today.year
            mo = today.month - m
            while mo <= 0:
                mo += 12
                y -= 1
            date_str = f"{y:04d}-{mo:02d}-15"
            attendee_count = 100 + (12 - m) * 10  # 100, 110, 120, ... 210

            evt = models.Event(
                name=f"Historical Series {13 - m}",
                type="Conference",
                date=date_str,
                start_time="09:00",
                end_time="17:00",
                expected_attendees=attendee_count,
                budget=float(attendee_count * 500),
                status="Completed",
                venue_id=1
            )
            db.add(evt)
            db.flush()

            eb = models.EventBudget(event_id=evt.id, total_paise=attendee_count * 50000)
            exp = models.Expense(
                event_id=evt.id, category="Catering", description="Lunch",
                amount_paise=attendee_count * 40000, expense_date=date_str,
                requested_by_user_id=1, status="Approved"
            )
            db.add_all([eb, exp])

            # Allocations: allocate 3 units of Projector (which only has total_quantity=1 -> will cause shortfall)
            alloc = models.EventResourceAllocation(event_id=evt.id, resource_id=1, quantity_allocated=3)
            db.add(alloc)

            for k in range(attendee_count):
                att = models.Attendee(
                    full_name=f"Att M{m}_{k}",
                    email=f"att_m{m}_{k}@test.com",
                    phone="9876543210",
                    category="General",
                    event_id=evt.id,
                    ticket_id=f"T{13-m:02d}{k:03d}",
                    status="Confirmed",
                    registered_at=f"{date_str} 08:00:00"
                )
                db.add(att)
                db.flush()
                rec = models.AttendanceRecord(
                    attendee_id=att.id,
                    event_id=evt.id,
                    checked_in_at=f"{date_str} 09:30:00",
                    status="Present"
                )
                db.add(rec)

        # Seed an upcoming event for expected attendees test
        up_evt = models.Event(
            name="Upcoming Major Summit",
            type="Conference",
            date=days_from_today(20),
            start_time="10:00",
            end_time="16:00",
            expected_attendees=200,
            budget=100000.0,
            status="Planned",
            venue_id=1
        )
        db.add(up_evt)
        db.flush()

        # Add 30 confirmed registrations for upcoming event
        for k in range(30):
            att = models.Attendee(
                full_name=f"Upcoming Att {k}",
                email=f"up_att_{k}@test.com",
                phone="9876543210",
                category="General",
                event_id=up_evt.id,
                ticket_id=f"UP{k:04d}",
                status="Confirmed",
                registered_at=days_from_today(0) + " 10:00:00"
            )
            db.add(att)

        db.commit()
        clear_forecast_cache()
    finally:
        db.close()


def test_ols_attendance_forecast_and_backtest():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/forecast/attendance?months=6", headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        data = res.json()
        if data["method"] == "OLS Linear Regression" and data["confidence"] in ("High", "Medium"):
            mape = data.get("backtest_mape")
            if mape is not None and mape <= 25.0:
                if len(data["forecast_series"]) == 6:
                    passed = True
                else:
                    detail = f"Expected 6 forecast points, got {len(data['forecast_series'])}"
            else:
                detail = f"MAPE expected <= 25.0%, got {mape}"
        else:
            detail = f"Unexpected method/confidence: {data.get('method')}, {data.get('confidence')}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("OLS Attendance Forecast & Backtest MAPE <= 25%", passed, detail)


def test_expected_attendees_upcoming_event():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/forecast/events", headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        events = res.json()
        target = next((e for e in events if e["name"] == "Upcoming Major Summit"), None)
        if target:
            # Check formula: max(confirmed, min(capacity, expected * ratio))
            # confirmed = 30, expected = 200, capacity = 500, ratio is ~1.0
            if target["forecast_expected_attendees"] >= 30 and target["forecast_expected_attendees"] <= 500:
                passed = True
            else:
                detail = f"Forecast expected attendees out of bounds: {target['forecast_expected_attendees']}"
        else:
            detail = f"Upcoming Major Summit not found in {events}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("Expected Attendees per Upcoming Event Formula", passed, detail)


def test_resource_shortfall_detection():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/forecast/resources?months=6", headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        items = res.json()
        proj = next((r for r in items if r["name"] == "Standard Projector"), None)
        # Standard Projector had 3 units allocated per event but only total_quantity=1 -> shortfall!
        if proj and proj["status"] == "shortfall" and proj["shortfall_units"] > 0:
            passed = True
        else:
            detail = f"Standard Projector shortfall not detected: {proj}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("Resource Shortfall Detection", passed, detail)


def test_budget_estimate_calculation():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/forecast/summary?months=6", headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        data = res.json()
        budget_card = data["cards"]["estimated_budget"]
        # Spend per attendee rupees should be ~400
        if budget_card["spend_per_attendee_rupees"] > 0 and budget_card["value_rupees"] > 0:
            passed = True
        else:
            detail = f"Invalid budget card values: {budget_card}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("Budget Estimate Calculation", passed, detail)


def test_integrations_endpoint():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/forecast/integrations", headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        data = res.json()
        if data["status"] in ("All Systems Operational", "Degraded"):
            services = [i["service"] for i in data["integrations"]]
            if "Event Management API" in services and "Registration API" in services and "Budget System" in services and "Analytics Engine" in services:
                if all(i["status"] == "Connected" for i in data["integrations"]):
                    passed = True
                else:
                    detail = f"Some services not connected: {data['integrations']}"
            else:
                detail = f"Missing core services: {services}"
        else:
            detail = f"Unexpected overall status: {data.get('status')}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("Integrations Status Endpoint (All 4 Subsystems)", passed, detail)


def test_forecast_run_logging():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    res = client.post("/api/forecast/run", json={"months": 6}, headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        data = res.json()
        if data.get("run_id") and data.get("method") and data.get("summary"):
            # Verify row in DB
            db = SessionLocal()
            run_in_db = db.query(models.ForecastRun).filter_by(id=data["run_id"]).first()
            if run_in_db and run_in_db.method == data["method"]:
                passed = True
            else:
                detail = f"ForecastRun not found in database: id={data.get('run_id')}"
            db.close()
        else:
            detail = f"Unexpected run response: {data}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("Forecast Run Execution & Database Logging (forecast_runs)", passed, detail)


def run_all():
    print("=" * 60)
    print("RUNNING OPERATIONAL FORECASTING TEST SUITE (test_forecast.py)")
    print("=" * 60)
    seed_test_data()

    test_ols_known_series()
    test_low_data_fallback()

    seed_multi_month_history()

    test_ols_attendance_forecast_and_backtest()
    test_expected_attendees_upcoming_event()
    test_resource_shortfall_detection()
    test_budget_estimate_calculation()
    test_integrations_endpoint()
    test_forecast_run_logging()

    print("=" * 60)
    passed_count = sum(1 for _, st, _ in results if st == "PASS")
    total_count = len(results)
    print(f"FORECASTING TESTS COMPLETE: {passed_count}/{total_count} PASSED")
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
