import os
import sys
import subprocess
import clock

# Ensure backend directory is in path and seed fresh DB before testing
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

subprocess.run([sys.executable, os.path.join(backend_dir, "seed.py")], cwd=backend_dir, capture_output=True)

from fastapi.testclient import TestClient
from main import app
from test_helpers import get_authenticated_client, techfest_date, days_from_today
from services.money import format_inr

admin_c = get_authenticated_client("Admin")
org_c = get_authenticated_client("Organizer")
vendor_c = get_authenticated_client("Vendor")
att_c = get_authenticated_client("Attendee")

results = []
case_num = 1


def record(name, inp, expected, actual, passed):
    global case_num
    status = "PASS" if passed else "FAIL"
    results.append({
        "num": case_num,
        "name": name,
        "input": str(inp).replace("|", "\\|").replace("\n", " "),
        "expected": str(expected).replace("|", "\\|").replace("\n", " "),
        "actual": str(actual).replace("|", "\\|").replace("\n", " "),
        "result": status
    })
    print(f"[{status}] Case {case_num:02d}: {name}")
    if not passed:
        print(f"       Expected: {expected}")
        print(f"       Actual:   {actual}")
    case_num += 1


print("=" * 65)
print("RUNNING MILESTONE 3 END-TO-END INTEGRATION TEST SUITE")
print("=" * 65)

# -------------------------------------------------------------------------
# Step 1: Create an Event
# -------------------------------------------------------------------------
event_date = days_from_today(10)
create_ev_res = admin_c.post("/api/events", json={
    "name": "M3 Grand Integration Summit",
    "type": "Conference",
    "date": event_date,
    "start_time": "10:00",
    "end_time": "17:00",
    "expected_attendees": 250,
    "venue_id": 1,
    "budget": 0
})
ev_ok = create_ev_res.status_code in (200, 201)
ev_data = create_ev_res.json() if ev_ok else {}
event_id = ev_data.get("id")

record(
    "Step 1: Create Event via API",
    f"name='M3 Grand Integration Summit', date={event_date}, venue_id=1",
    "Status 200/201 and valid event ID",
    f"Status {create_ev_res.status_code}, event_id={event_id}",
    ev_ok and event_id is not None
)

# -------------------------------------------------------------------------
# Step 2: Set a 50,000 Budget
# -------------------------------------------------------------------------
set_bud_res = org_c.put(f"/api/events/{event_id}/budget", json={
    "total_budget": 50000.0,
    "notes": "Initial operational summit budget"
})
bud_ok = set_bud_res.status_code == 200 and set_bud_res.json().get("total_budget") == 50000.0

# Verify mirrored events.budget
ev_get_res = admin_c.get(f"/api/events/{event_id}")
mirror_ok = ev_get_res.status_code == 200 and ev_get_res.json().get("budget") == 50000.0

record(
    "Step 2: Set ₹50,000 Event Budget",
    f"PUT /api/events/{event_id}/budget with total_budget=50000.0",
    "total_budget=50000.0 and mirrored events.budget=50000.0",
    f"budget={set_bud_res.json().get('total_budget')}, mirrored={ev_get_res.json().get('budget')}",
    bud_ok and mirror_ok
)

# -------------------------------------------------------------------------
# Step 3: Assign Vendor to Event
# -------------------------------------------------------------------------
assign_res = admin_c.post("/api/vendors/assign", json={
    "event_id": event_id,
    "vendor_id": 1,
    "service_status": "Confirmed",
    "notes": "Full AV streaming setup"
})
assign_ok = assign_res.status_code in (200, 201)
record(
    "Step 3: Assign Vendor (TechNova) to Event",
    f"POST /api/vendors/assign event_id={event_id}, vendor_id=1",
    "Status 200/201",
    f"Status {assign_res.status_code}",
    assign_ok
)

# -------------------------------------------------------------------------
# Step 4: Vendor Requests a 20,000 Expense
# -------------------------------------------------------------------------
req_exp_res = vendor_c.post("/api/expenses", json={
    "event_id": event_id,
    "category": "Equipment",
    "description": "High-fidelity audio mixers and wireless microphones",
    "amount": 20000.0,
    "expense_date": days_from_today(2)
})
exp_data = req_exp_res.json() if req_exp_res.status_code in (200, 201) else {}
expense_id = exp_data.get("id")
exp_status = exp_data.get("status")

record(
    "Step 4: Vendor Submits ₹20,000 Expense Request",
    "Vendor POST /api/expenses with amount=20000.0",
    "Status 200/201, status='Pending', amount=20000.0",
    f"Status {req_exp_res.status_code}, expense_id={expense_id}, status={exp_status}",
    req_exp_res.status_code in (200, 201) and exp_status == "Pending" and exp_data.get("amount") == 20000.0
)

# -------------------------------------------------------------------------
# Step 5: Organizer Approves (Remaining is 30,000)
# -------------------------------------------------------------------------
appr_res = org_c.post(f"/api/expenses/{expense_id}/approve", json={
    "decision_note": "Approved per AV technical specification"
})
appr_data = appr_res.json() if appr_res.status_code == 200 else {}
appr_ok = appr_res.status_code == 200 and appr_data.get("status") == "Approved"

# Check budget metrics: budget 50,000, approved 20,000, remaining 30,000
bud_metrics_res = org_c.get(f"/api/events/{event_id}/budget")
bm = bud_metrics_res.json() if bud_metrics_res.status_code == 200 else {}

bud_remaining_ok = (
    bm.get("total_budget") == 50000.0 and
    bm.get("approved_expenses") == 20000.0 and
    bm.get("remaining_budget") == 30000.0 and
    bm.get("utilization_percent") == 40.0
)

record(
    "Step 5: Organizer Approves Expense (Remaining ₹30,000)",
    f"POST /api/expenses/{expense_id}/approve",
    "approved_expenses=20000.0, remaining_budget=30000.0, utilization=40.0%",
    f"approved={bm.get('approved_expenses')}, remaining={bm.get('remaining_budget')}, util={bm.get('utilization_percent')}%",
    appr_ok and bud_remaining_ok
)

# -------------------------------------------------------------------------
# Step 6: Add Sponsors of 20,000 and 15,000 (Total 35,000)
# -------------------------------------------------------------------------
sp1_res = org_c.post("/api/sponsors", json={
    "event_id": event_id,
    "name": "Innovate Global Labs",
    "amount": 20000.0,
    "category": "Gold",
    "contact_person": "Siddharth Verma",
    "email": "siddharth@innovate.com",
    "phone": "9876503333",
    "payment_status": "Received"
})
sp2_res = org_c.post("/api/sponsors", json={
    "event_id": event_id,
    "name": "Apex Cloud Systems",
    "amount": 15000.0,
    "category": "Silver",
    "contact_person": "Ananya Sen",
    "email": "ananya@apexcloud.com",
    "phone": "9876504444",
    "payment_status": "Pledged"
})

sp_summary_res = org_c.get(f"/api/events/{event_id}/sponsorship")
sp_sum = sp_summary_res.json() if sp_summary_res.status_code == 200 else {}
sp_ok = (
    sp1_res.status_code in (200, 201) and
    sp2_res.status_code in (200, 201) and
    sp_sum.get("total") == 35000.0 and
    sp_sum.get("received") == 20000.0 and
    sp_sum.get("pledged") == 15000.0 and
    sp_sum.get("sponsors_count") == 2
)

record(
    "Step 6: Add Sponsors ₹20,000 + ₹15,000 (Total ₹35,000)",
    "Sponsors: Innovate (20000 Recv) + Apex (15000 Pledged)",
    "total=35000.0, received=20000.0, pledged=15000.0, count=2",
    f"total={sp_sum.get('total')}, received={sp_sum.get('received')}, pledged={sp_sum.get('pledged')}, count={sp_sum.get('sponsors_count')}",
    sp_ok
)

# -------------------------------------------------------------------------
# Step 7: Attendee Registers and Gets Confirmation Notification
# -------------------------------------------------------------------------
att_reg_res = admin_c.post("/api/attendees", json={
    "event_id": event_id,
    "full_name": "Rohan Deshmukh",
    "email": "rohan.deshmukh@example.com",
    "phone": "9876505555",
    "category": "General"
})
att_data = att_reg_res.json() if att_reg_res.status_code in (200, 201) else {}
ticket_id = att_data.get("ticket_id")

# Verify registration notification created
notifs_res = admin_c.get(f"/api/notifications/log?event_id={event_id}&template=registration_confirmed")
notif_list = notifs_res.json() if notifs_res.status_code == 200 else []
notif_confirmed = any(n.get("recipient_email") == "rohan.deshmukh@example.com" for n in notif_list)

record(
    "Step 7: Attendee Registers and Receives Confirmation",
    f"POST /api/attendees with email='rohan.deshmukh@example.com'",
    "Ticket ID generated and registration_confirmed notification recorded",
    f"ticket={ticket_id}, notification_found={notif_confirmed}",
    att_reg_res.status_code in (200, 201) and ticket_id is not None and notif_confirmed
)

# -------------------------------------------------------------------------
# Step 8: Run Reminders with Simulated Clock
# -------------------------------------------------------------------------
# Event is at days_from_today(10) at 10:00. Simulate 24h window at days_from_today(9) 10:00.
sim_clock = f"{days_from_today(9)}T10:00:00"
remind_res = admin_c.post("/api/automation/run-reminders", json={
    "now": sim_clock
})
remind_ok = remind_res.status_code == 200

# Verify metrics
metrics_res = admin_c.get("/api/notifications/metrics")
metrics_data = metrics_res.json() if metrics_res.status_code == 200 else {}
metrics_ok = metrics_data.get("total", 0) > 0 and metrics_data.get("delivery_rate_percent", 0) >= 95.0

record(
    "Step 8: Automated Event Reminders Trigger (Simulated Clock)",
    f"POST /api/automation/run-reminders with now='{sim_clock}'",
    "Status 200 and delivery_rate_percent >= 95%",
    f"Status {remind_res.status_code}, delivery_rate={metrics_data.get('delivery_rate_percent')}%",
    remind_ok and metrics_ok
)

# -------------------------------------------------------------------------
# Step 9: Check Dashboard Financial Summary Numbers
# -------------------------------------------------------------------------
fin_sum_res = org_c.get(f"/api/finance/summary?event_id={event_id}")
fs = fin_sum_res.json() if fin_sum_res.status_code == 200 else {}

dash_ok = (
    fs.get("total_budget") == 50000.0 and
    fs.get("approved_expenses") == 20000.0 and
    fs.get("pending_expenses") == 0.0 and
    fs.get("remaining_budget") == 30000.0 and
    fs.get("utilization_percent") == 40.0 and
    fs.get("sponsorship_total") == 35000.0 and
    fs.get("sponsorship_received") == 20000.0 and
    fs.get("registered_attendees") >= 1
)

record(
    "Step 9: Verify Dashboard Financial Summary Metrics",
    f"GET /api/finance/summary?event_id={event_id}",
    "budget=50000, approved=20000, remaining=30000, util=40%, sponsorship=35000, attendees>=1",
    f"budget={fs.get('total_budget')}, approved={fs.get('approved_expenses')}, remaining={fs.get('remaining_budget')}, util={fs.get('utilization_percent')}%, sponsor={fs.get('sponsorship_total')}",
    dash_ok
)

# -------------------------------------------------------------------------
# Step 10: Finance Reconcile Reports 100% Consistency
# -------------------------------------------------------------------------
rec_res = org_c.get("/api/finance/reconcile")
rec_data = rec_res.json() if rec_res.status_code == 200 else {}

rec_ok = (
    rec_res.status_code == 200 and
    rec_data.get("consistent") is True and
    rec_data.get("consistency_percent") == 100.0 and
    all(check.get("ok") is True for check in rec_data.get("checks", []))
)

record(
    "Step 10: Financial Reconciliation Audit (100% Consistency)",
    "GET /api/finance/reconcile across all line items and ledgers",
    "consistent=True, consistency_percent=100.0, all checks ok",
    f"consistent={rec_data.get('consistent')}, consistency_percent={rec_data.get('consistency_percent')}%, checks={len(rec_data.get('checks', []))}",
    rec_ok
)

# -------------------------------------------------------------------------
# SUMMARY
# -------------------------------------------------------------------------
total_tests = len(results)
passed_tests = sum(1 for r in results if r["result"] == "PASS")

print("\n" + "=" * 65)
print(f"COMPLETE: {passed_tests}/{total_tests} PASSED")
print("=" * 65)

# Append to TEST_REPORT.md
report_md = os.path.join(backend_dir, "TEST_REPORT.md")
with open(report_md, "a", encoding="utf-8") as f:
    f.write(f"\n\n## Milestone 3 End-to-End Integration Suite (`test_integration_m3.py`)\n\n")
    f.write("| Case | Name | Expected | Actual | Result |\n")
    f.write("|---|---|---|---|---|\n")
    for r in results:
        f.write(f"| {r['num']:02d} | {r['name']} | {r['expected']} | {r['actual']} | **{r['result']}** |\n")
    f.write(f"\n**Summary:** {passed_tests}/{total_tests} passed.\n")

if passed_tests != total_tests:
    sys.exit(1)
