import os
import sys
import tempfile
import datetime
from fastapi.testclient import TestClient

# 1. Setup isolated temporary database for test_integration_m4.py
temp_dir = tempfile.gettempdir()
temp_db_path = os.path.join(temp_dir, f"test_integ_m4_{os.getpid()}_{datetime.datetime.now().strftime('%H%M%S%f')}.db")
os.environ["EVENTSPHERE_DB"] = temp_db_path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clock
import database
database.rebind_engine(temp_db_path)
from database import engine, SessionLocal, Base
Base.metadata.create_all(bind=engine)

# Seed default seed and demo history into this isolated test db
import seed
seed.seed_database()
import seed_history
seed_history.seed_history()

from main import app
from test_helpers import get_auth_token, days_from_today, techfest_date
from services.analytics_service import clear_analytics_cache
import models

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


def test_events_count_equality():
    clear_analytics_cache()
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Total events from /api/events
    r_evts = client.get("/api/events", headers=headers)
    assert r_evts.status_code == 200
    events_list = r_evts.json()
    total_events_api = len(events_list)

    # 2. Total events from /api/analytics/dashboard covering full date range
    from_all = days_from_today(-800)
    to_all = days_from_today(300)
    r_dash = client.get(f"/api/analytics/dashboard?from={from_all}&to={to_all}", headers=headers)
    assert r_dash.status_code == 200
    dash_data = r_dash.json()
    dash_total_events = dash_data["cards"]["total_events"]["value"]

    passed = (total_events_api == dash_total_events and total_events_api > 0)
    record("Events Count: /api/events equals /api/analytics/dashboard (Full Range)", passed, f"api={total_events_api}, dash={dash_total_events}")


def test_registrations_trend_sums_equal_registered_attendees():
    clear_analytics_cache()
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    r_dash = client.get("/api/analytics/dashboard", headers=headers)
    assert r_dash.status_code == 200
    dash_data = r_dash.json()

    card_reg_attendees = dash_data["cards"]["registered_attendees"]["value"]
    # In registrations_trend, active confirmed registrations = registrations - cancellations
    trend_regs_active = sum(p["registrations"] - p["cancellations"] for p in dash_data["registrations_trend"])

    r_trend = client.get("/api/analytics/registrations-trend", headers=headers)
    assert r_trend.status_code == 200
    direct_trend_active = sum(p["registrations"] - p["cancellations"] for p in r_trend.json())

    passed = (card_reg_attendees == trend_regs_active == direct_trend_active and card_reg_attendees > 0)
    record("Registrations Trend Active Sum Equals Registered Attendees Card", passed, f"card={card_reg_attendees}, trend_active={trend_regs_active}, direct_active={direct_trend_active}")


def test_budget_numbers_equal_finance_summary_and_reconcile():
    clear_analytics_cache()
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    db = SessionLocal()
    evt = db.query(models.Event).filter(models.Event.status == "Completed").first()
    db.close()
    assert evt is not None

    # Compare /api/analytics/dashboard and /api/finance/summary for the same event_id
    from_all = days_from_today(-800)
    to_all = days_from_today(300)
    r_dash = client.get(f"/api/analytics/dashboard?from={from_all}&to={to_all}&event_id={evt.id}", headers=headers)
    assert r_dash.status_code == 200
    cards = r_dash.json()["cards"]

    dash_total_budget = cards["total_budget"]["value"]
    dash_approved_exp = cards["approved_expenses"]["value"]
    dash_pending_exp = cards["pending_expenses"]["value"]
    dash_remaining_bgt = cards["remaining_budget"]["value"]
    dash_util = cards["utilization_percent"]["value"]

    r_fin = client.get(f"/api/finance/summary?event_id={evt.id}", headers=headers)
    assert r_fin.status_code == 200
    fin_data = r_fin.json()

    fin_total_budget = fin_data["total_budget"]
    fin_approved_exp = fin_data["approved_expenses"]
    fin_pending_exp = fin_data["pending_expenses"]
    fin_remaining_bgt = fin_data["remaining_budget"]
    fin_util = fin_data["utilization_percent"]

    numbers_match = (
        dash_total_budget == fin_total_budget and
        dash_approved_exp == fin_approved_exp and
        dash_pending_exp == fin_pending_exp and
        dash_remaining_bgt == fin_remaining_bgt and
        dash_util == fin_util
    )

    r_rec = client.get(f"/api/finance/reconcile?event_id={evt.id}", headers=headers)
    assert r_rec.status_code == 200
    rec_data = r_rec.json()
    is_reconciled = (rec_data.get("reconciled") is True or rec_data.get("reconciled_percent", 100.0) == 100.0)

    passed = numbers_match and is_reconciled
    record("Budget Numbers Equal /api/finance/summary and Reconcile 100%", passed, f"match={numbers_match}, dash_bgt={dash_total_budget}, fin_bgt={fin_total_budget}, reconciled={is_reconciled}")


def test_report_totals_equal_dashboard_totals():
    clear_analytics_cache()
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    from_d = days_from_today(-180)
    to_d = days_from_today(30)

    # Dashboard totals for this window
    r_dash = client.get(f"/api/analytics/dashboard?from={from_d}&to={to_d}", headers=headers)
    assert r_dash.status_code == 200
    dash_cards = r_dash.json()["cards"]

    dash_events = dash_cards["total_events"]["value"]
    dash_registered = dash_cards["registered_attendees"]["value"]
    dash_checked_in = dash_cards["checked_in"]["value"]
    dash_budget = dash_cards["total_budget"]["value"]
    dash_approved = dash_cards["approved_expenses"]["value"]

    # Event performance JSON report for the same window
    r_rep = client.get(f"/api/reports/event_performance?from={from_d}&to={to_d}&format=json", headers=headers)
    assert r_rep.status_code == 200
    rep_summary = r_rep.json()["summary"]

    rep_events = rep_summary["total_events"]
    rep_registered = rep_summary["total_registered"]
    rep_checked_in = rep_summary["total_checked_in"]
    rep_budget = rep_summary["total_budget"]
    rep_approved = rep_summary["total_approved_expenses"]

    passed = (
        dash_events == rep_events and
        dash_registered == rep_registered and
        dash_checked_in == rep_checked_in and
        dash_budget == rep_budget and
        dash_approved == rep_approved
    )
    record("Report Summary Totals Equal Analytics Dashboard Totals", passed, f"dash=({dash_events},{dash_registered},{dash_checked_in},{dash_budget},{dash_approved}), rep=({rep_events},{rep_registered},{rep_checked_in},{rep_budget},{rep_approved})")


def test_recommendation_agrees_with_check_resource():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    db = SessionLocal()
    # Create a fresh temporary event on day +45 to test check-resource and recommend side-by-side
    test_date = days_from_today(45)
    test_evt = models.Event(
        name="Integration Test Event",
        type="Conference",
        date=test_date,
        start_time="10:00",
        end_time="14:00",
        expected_attendees=100,
        budget=50000.0,
        status="Planned",
        venue_id=1
    )
    db.add(test_evt)
    db.commit()
    db.refresh(test_evt)

    res = db.query(models.Resource).filter(models.Resource.available_quantity > 0).first()
    db.close()

    assert res is not None

    # Case A: Available resource check (1 unit)
    chk_res = client.post("/api/check-resource", json={
        "event_id": test_evt.id,
        "resource_id": res.id,
        "quantity": 1
    }, headers=headers)
    assert chk_res.status_code == 200
    chk_data = chk_res.json()

    rec_res = client.post("/api/optimization/recommend", json={
        "date": test_date,
        "start_time": "10:00",
        "end_time": "14:00",
        "expected_attendees": 100,
        "resources": [{"name": res.name, "quantity": 1}]
    }, headers=headers)
    assert rec_res.status_code == 200
    rec_data = rec_res.json()
    opt_item = rec_data["resource_recommendations"][0]

    chk_available = not chk_data.get("conflict", False)
    opt_available = opt_item.get("available", False)

    case_a_passed = (chk_available == opt_available == True)

    # Case B: Exceed available quantity check
    excess_qty = res.available_quantity + 50
    chk_excess = client.post("/api/check-resource", json={
        "event_id": test_evt.id,
        "resource_id": res.id,
        "quantity": excess_qty
    }, headers=headers)
    assert chk_excess.status_code == 200

    rec_excess = client.post("/api/optimization/recommend", json={
        "date": test_date,
        "start_time": "10:00",
        "end_time": "14:00",
        "expected_attendees": 100,
        "resources": [{"name": res.name, "quantity": excess_qty}]
    }, headers=headers)
    assert rec_excess.status_code == 200
    opt_excess_item = rec_excess.json()["resource_recommendations"][0]

    case_b_passed = (chk_excess.json()["conflict"] == True and opt_excess_item["available"] == False)

    passed = case_a_passed and case_b_passed
    record("Optimization Recommendation Agrees with /api/check-resource", passed, f"case_a={case_a_passed}, case_b={case_b_passed}")


def test_forecast_upcoming_events_agree_with_events_api():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    today_iso = clock.today().isoformat()

    # GET /api/events upcoming
    r_evts = client.get("/api/events", headers=headers)
    assert r_evts.status_code == 200
    all_events = r_evts.json()
    upcoming_api_ids = {e["id"] for e in all_events if e["date"] >= today_iso and e["status"] != "Cancelled"}

    # GET /api/forecast/events
    r_fc = client.get("/api/forecast/events", headers=headers)
    assert r_fc.status_code == 200
    forecast_events = r_fc.json()
    forecast_ids = {e["event_id"] for e in forecast_events}

    passed = (upcoming_api_ids == forecast_ids and len(forecast_ids) > 0)
    record("Forecast Upcoming Events Agree with /api/events", passed, f"api_upcoming_count={len(upcoming_api_ids)}, forecast_events_count={len(forecast_ids)}")


def test_forecast_integrations_all_connected():
    token = get_auth_token("Admin", client)
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/forecast/integrations", headers=headers)
    passed = False
    detail = ""
    if res.status_code == 200:
        data = res.json()
        if data["status"] == "All Systems Operational":
            if all(i["status"] == "Connected" and i["latency_ms"] >= 0 for i in data["integrations"]):
                passed = True
            else:
                detail = f"Not all connected: {data['integrations']}"
        else:
            detail = f"Status not operational: {data['status']}"
    else:
        detail = f"Status {res.status_code}: {res.text}"
    record("Forecast Subsystems Integration Status All Connected", passed, detail)


def run_all():
    print("=" * 60)
    print("RUNNING MILESTONE 4 INTEGRATION TEST SUITE (test_integration_m4.py)")
    print("=" * 60)

    test_events_count_equality()
    test_registrations_trend_sums_equal_registered_attendees()
    test_budget_numbers_equal_finance_summary_and_reconcile()
    test_report_totals_equal_dashboard_totals()
    test_recommendation_agrees_with_check_resource()
    test_forecast_upcoming_events_agree_with_events_api()
    test_forecast_integrations_all_connected()

    print("=" * 60)
    passed_count = sum(1 for _, st, _ in results if st == "PASS")
    total_count = len(results)
    print(f"MILESTONE 4 INTEGRATION TESTS COMPLETE: {passed_count}/{total_count} PASSED")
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
