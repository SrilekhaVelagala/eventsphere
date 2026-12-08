import os
import sys
import datetime
import random
import subprocess
import clock

# Seed database before running tests
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "seed.py")], capture_output=True)

from fastapi.testclient import TestClient
from main import app
from test_helpers import get_authenticated_client, techfest_date, days_from_today
from services.money import to_paise, from_paise, format_inr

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


print("=" * 60)
print("RUNNING MILESTONE 3 FINANCE TEST SUITE")
print("=" * 60)

# Helper: TechFest ID
events_res = admin_c.get("/api/events")
events_list = events_res.json()
tf_event = next(e for e in events_list if e["name"] == "TechFest 2026")
tf_id = tf_event["id"]
tf_dt = techfest_date(admin_c)
future_dt = days_from_today(25)

# --- Test 1: Deck Example 1 (Budget ₹50,000, Total Expenses ₹20,000, Remaining ₹30,000) ---
ev1 = admin_c.post("/api/events", json={
    "name": "Deck Demo Event",
    "type": "Seminar",
    "date": future_dt,
    "start_time": "14:00",
    "end_time": "17:00",
    "expected_attendees": 100,
    "budget": 50000.0,
    "venue_id": 2
}).json()
ev1_id = ev1["id"]

# Add approved expense of ₹20,000
exp1 = admin_c.post("/api/expenses", json={
    "event_id": ev1_id,
    "category": "Venue",
    "description": "Hall deposit",
    "amount": 20000.0,
    "expense_date": future_dt
})

m1 = admin_c.get(f"/api/events/{ev1_id}/budget").json()
t1_ok = (
    exp1.status_code == 201
    and m1["total_budget"] == 50000.0
    and m1["approved_expenses"] == 20000.0
    and m1["remaining_budget"] == 30000.0
    and m1["utilization_percent"] == 40.0
)
record(
    "Deck Example 1: Budget 50k, Expenses 20k, Remaining 30k (40% util)",
    f"Event budget 50000, expense 20000 on event {ev1_id}",
    "budget=50000.0, approved=20000.0, remaining=30000.0, util=40.0",
    f"budget={m1.get('total_budget')}, approved={m1.get('approved_expenses')}, remaining={m1.get('remaining_budget')}, util={m1.get('utilization_percent')}",
    t1_ok
)

# --- Test 2: Deck Example 2 (Sponsor A ₹20,000 + Sponsor B ₹15,000 = ₹35,000) ---
spA = admin_c.post("/api/sponsors", json={
    "event_id": ev1_id,
    "name": "Sponsor A",
    "amount": 20000.0,
    "category": "Gold",
    "payment_status": "Received"
})
spB = admin_c.post("/api/sponsors", json={
    "event_id": ev1_id,
    "name": "Sponsor B",
    "amount": 15000.0,
    "category": "Silver",
    "payment_status": "Pledged"
})
sp_data = admin_c.get(f"/api/events/{ev1_id}/sponsorship").json()
t2_ok = (
    spA.status_code == 201 and spB.status_code == 201
    and sp_data["total_sponsorship"] == 35000.0
    and sp_data["received"] == 20000.0
    and sp_data["pledged"] == 15000.0
    and sp_data["sponsors_count"] == 2
)
record(
    "Deck Example 2: Sponsor A 20k + Sponsor B 15k = 35k total sponsorship",
    "Sponsor A 20000 Received + Sponsor B 15000 Pledged",
    "total=35000.0, received=20000.0, pledged=15000.0, count=2",
    f"total={sp_data.get('total_sponsorship')}, rec={sp_data.get('received')}, pled={sp_data.get('pledged')}, count={sp_data.get('sponsors_count')}",
    t2_ok
)

# --- Test 3: Decimal precision and exact rounding (33.33 * 3 = 99.99 paise without float drift) ---
ev_dec = admin_c.post("/api/events", json={
    "name": "Decimal Precision Event",
    "type": "Workshop",
    "date": days_from_today(26),
    "start_time": "09:00",
    "end_time": "12:00",
    "expected_attendees": 50,
    "budget": 1000.0,
    "venue_id": 2
}).json()
ev_dec_id = ev_dec["id"]

for _ in range(3):
    r_dec = admin_c.post("/api/expenses", json={
        "event_id": ev_dec_id,
        "category": "Logistics",
        "description": "Stationery pack",
        "amount": 33.33,
        "expense_date": days_from_today(26)
    })
    assert r_dec.status_code == 201

m_dec = admin_c.get(f"/api/events/{ev_dec_id}/budget").json()
t3_ok = (m_dec["approved_expenses"] == 99.99 and m_dec["remaining_budget"] == 900.01)
record(
    "Decimal precision: three expenses of 33.33 sum to exactly 99.99",
    "Three POST /api/expenses of amount 33.33",
    "approved=99.99, remaining=900.01",
    f"approved={m_dec.get('approved_expenses')}, remaining={m_dec.get('remaining_budget')}",
    t3_ok
)

# Reject invalid amounts: NaN, 3 decimal places, negative, zero, > 10 crore
r_nan = admin_c.post("/api/expenses", json={"event_id": ev_dec_id, "category": "Logistics", "description": "NaN", "amount": "invalid"})
r_3dec = admin_c.post("/api/expenses", json={"event_id": ev_dec_id, "category": "Logistics", "description": "3 dec", "amount": 10.555})
r_zero = admin_c.post("/api/expenses", json={"event_id": ev_dec_id, "category": "Logistics", "description": "Zero", "amount": 0})
r_huge = admin_c.post("/api/expenses", json={"event_id": ev_dec_id, "category": "Logistics", "description": "Huge", "amount": 100000001})

t4_ok = (
    r_nan.status_code == 400 and r_nan.json()["detail"] == "Enter a valid amount."
    and r_3dec.status_code == 400 and r_3dec.json()["detail"] == "Enter a valid amount."
    and r_zero.status_code == 400 and r_zero.json()["detail"] == "Amount must be greater than zero."
    and r_huge.status_code == 400 and r_huge.json()["detail"] == "Enter a valid amount."
)
record(
    "Amount validation: reject NaN, 3 decimals, zero, > 10 crore with exact messages",
    "Invalid amount payloads",
    "400 'Enter a valid amount.' / 'Amount must be greater than zero.'",
    f"nan={r_nan.status_code}, 3dec={r_3dec.status_code}, zero={r_zero.status_code}, huge={r_huge.status_code}",
    t4_ok
)

# --- Test 5: Full Expense Approval Lifecycle with notes ---
# Vendor submits pending expense request for TechFest
r_v_exp = vendor_c.post("/api/expenses", json={
    "event_id": tf_id,
    "category": "Equipment",
    "description": "HDMI distribution amplifier",
    "amount": 5000.0,
    "expense_date": tf_dt
})
v_exp_data = r_v_exp.json()
exp_pending_id = v_exp_data.get("id")

t5_ok = (
    r_v_exp.status_code == 201
    and v_exp_data["status"] == "Pending"
    and v_exp_data["amount"] == 5000.0
)
record(
    "Vendor submits expense request: status is Pending",
    f"Vendor POST /api/expenses for TechFest {tf_id}",
    "201 Created with status=Pending",
    f"status={r_v_exp.status_code}, exp_status={v_exp_data.get('status')}",
    t5_ok
)

# Reject without a reason is blocked
r_rej_noreason = admin_c.post(f"/api/expenses/{exp_pending_id}/reject", json={"reason": ""})
t6_ok = (
    r_rej_noreason.status_code == 400
    and r_rej_noreason.json()["detail"] == "A reason is required to reject an expense."
)
record(
    "Reject expense without reason is refused with exact message",
    f"POST /api/expenses/{exp_pending_id}/reject with empty reason",
    "400 'A reason is required to reject an expense.'",
    f"status={r_rej_noreason.status_code}, detail='{r_rej_noreason.json().get('detail')}'",
    t6_ok
)

# Approve the pending expense
r_app = org_c.post(f"/api/expenses/{exp_pending_id}/approve", json={"note": "Approved by Organizer"})
app_data = r_app.json()
t7_ok = (
    r_app.status_code == 200
    and app_data["status"] == "Approved"
    and app_data["decision_note"] == "Approved by Organizer"
)
record(
    "Organizer approves pending expense: status becomes Approved with decision_note",
    f"POST /api/expenses/{exp_pending_id}/approve",
    "200 OK, status=Approved",
    f"status={r_app.status_code}, exp_status={app_data.get('status')}, note='{app_data.get('decision_note')}'",
    t7_ok
)

# Attempting to re-approve an already approved expense fails
r_reapp = admin_c.post(f"/api/expenses/{exp_pending_id}/approve", json={})
t8_ok = (
    r_reapp.status_code == 400
    and r_reapp.json()["detail"] == "Only pending expenses can be approved."
)
record(
    "Approving an already approved expense fails with exact message",
    f"POST /api/expenses/{exp_pending_id}/approve on approved expense",
    "400 'Only pending expenses can be approved.'",
    f"status={r_reapp.status_code}, detail='{r_reapp.json().get('detail')}'",
    t8_ok
)

# Vendor submits another request to test rejection flow
r_v_exp2 = vendor_c.post("/api/expenses", json={
    "event_id": tf_id,
    "category": "Equipment",
    "description": "Unnecessary cable kit",
    "amount": 2000.0,
    "expense_date": tf_dt
})
exp2_id = r_v_exp2.json()["id"]

# Reject with reason
r_rej = admin_c.post(f"/api/expenses/{exp2_id}/reject", json={"reason": "Already available in inventory"})
rej_data = r_rej.json()
t9_ok = (
    r_rej.status_code == 200
    and rej_data["status"] == "Rejected"
    and rej_data["decision_note"] == "Already available in inventory"
)
record(
    "Admin rejects expense with reason: status becomes Rejected with decision_note",
    f"POST /api/expenses/{exp2_id}/reject with reason",
    "200 OK, status=Rejected",
    f"status={r_rej.status_code}, exp_status={rej_data.get('status')}",
    t9_ok
)

# Attempting to re-reject fails
r_rerej = admin_c.post(f"/api/expenses/{exp2_id}/reject", json={"reason": "Repeat"})
t10_ok = (
    r_rerej.status_code == 400
    and r_rerej.json()["detail"] == "Only pending expenses can be rejected."
)
record(
    "Rejecting an already rejected expense fails with exact message",
    f"POST /api/expenses/{exp2_id}/reject on rejected expense",
    "400 'Only pending expenses can be rejected.'",
    f"status={r_rerej.status_code}, detail='{r_rerej.json().get('detail')}'",
    t10_ok
)

# --- Test 11: Vendor isolation and role permissions ---
# Vendor gets only own expenses
users_all = admin_c.get("/api/users").json()
v_user_obj = next(u for u in users_all if u["username"] == "vendor")
v_user_id = v_user_obj["id"]
v_list = vendor_c.get("/api/expenses").json()
t11_ok = len(v_list) > 0 and all(e["requested_by_user_id"] == v_user_id for e in v_list)
record(
    "Vendor sees only own expense requests in GET /api/expenses",
    "Vendor GET /api/expenses",
    f"All returned expenses have requested_by_user_id == {v_user_id}",
    f"count={len(v_list)}, all_own={t11_ok}",
    t11_ok
)

# Vendor cannot approve expenses
r_v_app = vendor_c.post(f"/api/expenses/{exp_pending_id}/approve", json={})
t12_ok = (
    r_v_app.status_code == 403
    and r_v_app.json()["detail"] == "You do not have permission to do this."
)
record(
    "Vendor cannot approve expenses (403)",
    f"Vendor POST /api/expenses/{exp_pending_id}/approve",
    "403 'You do not have permission to do this.'",
    f"status={r_v_app.status_code}",
    t12_ok
)

# Vendor cannot request expense for unassigned event
r_unassigned = vendor_c.post("/api/expenses", json={
    "event_id": ev1_id,
    "category": "Catering",
    "description": "Lunch box",
    "amount": 1000.0
})
t13_ok = (
    r_unassigned.status_code == 403
    and r_unassigned.json()["detail"] == "You can only request expenses for events you are assigned to."
)
record(
    "Vendor cannot request expense for unassigned event (403 exact msg)",
    f"Vendor POST /api/expenses for unassigned event {ev1_id}",
    "403 'You can only request expenses for events you are assigned to.'",
    f"status={r_unassigned.status_code}, detail='{r_unassigned.json().get('detail')}'",
    t13_ok
)

# Attendee gets 403 on budgets, expenses, sponsors
r_att_b = att_c.get("/api/budgets")
r_att_e = att_c.get("/api/expenses")
r_att_s = att_c.get("/api/sponsors")
r_att_sum = att_c.get("/api/finance/summary")
r_att_rec = att_c.get("/api/finance/reconcile")
t14_ok = all(r.status_code == 403 for r in [r_att_b, r_att_e, r_att_s, r_att_sum, r_att_rec])
record(
    "Attendee is forbidden from all finance/budget/sponsor endpoints (403)",
    "Attendee GET /api/budgets, /expenses, /sponsors, /summary, /reconcile",
    "403 Forbidden on all 5 endpoints",
    f"statuses={[r.status_code for r in [r_att_b, r_att_e, r_att_s, r_att_sum, r_att_rec]]}",
    t14_ok
)

# --- Test 15: Budget ceiling, over-budget block & Admin override ---
# ev1 currently has budget 50000, approved 20000, remaining 30000.
# Adding 35000 would exceed budget by 5,000
r_over = org_c.post("/api/expenses", json={
    "event_id": ev1_id,
    "category": "Marketing",
    "description": "Billboards",
    "amount": 35000.0,
    "expense_date": future_dt
})
t15_ok = (
    r_over.status_code == 400
    and r_over.json()["detail"] == "This expense would exceed the event budget by ₹5,000."
)
record(
    "Over-budget expense addition is blocked with exact excess amount",
    f"POST /api/expenses 35000 when remaining is 30000",
    "400 'This expense would exceed the event budget by ₹5,000.'",
    f"status={r_over.status_code}, detail='{r_over.json().get('detail')}'",
    t15_ok
)

# Admin can pass allow_over_budget=true to override
r_override = admin_c.post("/api/expenses?allow_over_budget=true", json={
    "event_id": ev1_id,
    "category": "Marketing",
    "description": "Billboards approved by leadership",
    "amount": 35000.0,
    "expense_date": future_dt
})
t16_ok = (
    r_override.status_code == 201
    and r_override.json()["status"] == "Approved"
)
record(
    "Admin override with allow_over_budget=true succeeds",
    "Admin POST /api/expenses?allow_over_budget=true (35000)",
    "201 Created with status=Approved",
    f"status={r_override.status_code}",
    t16_ok
)

# Now approved on ev1 is 20000 + 35000 = 55000. Attempting to lower budget below 55000 is blocked
r_low_b = admin_c.put(f"/api/events/{ev1_id}/budget", json={"total_budget": 50000.0})
t17_ok = (
    r_low_b.status_code == 400
    and r_low_b.json()["detail"] == "Budget cannot be less than the approved expenses (₹55,000)."
)
record(
    "Setting budget below approved expenses is blocked with exact message",
    f"PUT /api/events/{ev1_id}/budget 50000 when approved is 55000",
    "400 'Budget cannot be less than the approved expenses (₹55,000).'",
    f"status={r_low_b.status_code}, detail='{r_low_b.json().get('detail')}'",
    t17_ok
)

# --- Test 18: Adding approved expense to zero-budget event is blocked ---
ev_nobudget = admin_c.post("/api/events", json={
    "name": "Zero Budget Event",
    "type": "Meetup",
    "date": days_from_today(27),
    "start_time": "10:00",
    "end_time": "12:00",
    "expected_attendees": 20,
    "budget": 0.0,
    "venue_id": 2
}).json()
r_nob = admin_c.post("/api/expenses", json={
    "event_id": ev_nobudget["id"],
    "category": "Catering",
    "description": "Snacks",
    "amount": 500.0
})
t18_ok = (
    r_nob.status_code == 400
    and r_nob.json()["detail"] == "Set a budget for this event before adding expenses."
)
record(
    "Adding approved expense when event budget is zero is blocked with exact message",
    "POST /api/expenses on event with budget 0",
    "400 'Set a budget for this event before adding expenses.'",
    f"status={r_nob.status_code}, detail='{r_nob.json().get('detail')}'",
    t18_ok
)

# --- Test 19: events.budget mirrors event_budgets table for all events ---
ev_all = admin_c.get("/api/events").json()
b_all = admin_c.get("/api/budgets").json()
mirror_ok = True
for ev in ev_all:
    b_match = next((b for b in b_all if b["event_id"] == ev["id"]), None)
    if b_match:
        if abs((ev["budget"] or 0.0) - b_match["total_budget"]) > 0.01:
            mirror_ok = False
record(
    "Mirroring check: events.budget equals event_budgets.total_paise across all events",
    "Compare GET /api/events with GET /api/budgets",
    "All events.budget match budget table",
    f"all_match={mirror_ok}",
    mirror_ok
)

# --- Test 20: GET /api/finance/reconcile check ---
rec_resp = admin_c.get("/api/finance/reconcile")
rec_data = rec_resp.json()
t20_ok = (
    rec_resp.status_code == 200
    and rec_data["consistent"] is True
    and rec_data["consistency_percent"] == 100.0
)
record(
    "Reconciliation endpoint /api/finance/reconcile reports 100% consistency",
    "GET /api/finance/reconcile",
    "consistent=True, consistency_percent=100.0",
    f"consistent={rec_data.get('consistent')}, pct={rec_data.get('consistency_percent')}",
    t20_ok
)

# --- Test 21: 300-Operation Randomized Stress Test Asserting 100% Financial Consistency ---
print("\nRunning 300 randomized financial operations...")
rnd = random.Random(42)  # Deterministic seed for reproducibility
categories = ["Venue", "Catering", "Staffing", "Marketing", "Logistics", "Equipment"]
sponsor_categories = ["Title", "Gold", "Silver", "Bronze", "In-kind"]

# Create a dedicated testing event with substantial budget
test_ev = admin_c.post("/api/events", json={
    "name": "Stress Test Event",
    "type": "Conference",
    "date": days_from_today(28),
    "start_time": "09:00",
    "end_time": "18:00",
    "expected_attendees": 500,
    "budget": 2000000.0,
    "venue_id": 3
}).json()
st_id = test_ev["id"]

active_expense_ids = []
active_sponsor_ids = []

for op_idx in range(300):
    op_type = rnd.choice([
        "add_expense_admin",
        "add_expense_vendor",
        "edit_expense",
        "approve_expense",
        "reject_expense",
        "delete_expense",
        "add_sponsor",
        "edit_sponsor",
        "receive_sponsor",
        "delete_sponsor",
        "update_budget"
    ])

    try:
        if op_type == "add_expense_admin":
            amt = round(rnd.uniform(500, 25000), 2)
            cat = rnd.choice(categories)
            res = admin_c.post("/api/expenses?allow_over_budget=true", json={
                "event_id": st_id,
                "category": cat,
                "description": f"Admin exp {op_idx}",
                "amount": amt,
                "expense_date": days_from_today(28)
            })
            if res.status_code == 201:
                active_expense_ids.append(res.json()["id"])

        elif op_type == "add_expense_vendor":
            # For stress test, assign vendor to st_id first
            admin_c.post("/api/vendors/assign", json={"event_id": st_id, "vendor_id": 1})
            amt = round(rnd.uniform(200, 15000), 2)
            cat = rnd.choice(categories)
            res = vendor_c.post("/api/expenses", json={
                "event_id": st_id,
                "category": cat,
                "description": f"Vendor exp {op_idx}",
                "amount": amt,
                "expense_date": days_from_today(28)
            })
            if res.status_code == 201:
                active_expense_ids.append(res.json()["id"])

        elif op_type == "edit_expense" and active_expense_ids:
            exp_id = rnd.choice(active_expense_ids)
            amt = round(rnd.uniform(100, 10000), 2)
            admin_c.put(f"/api/expenses/{exp_id}?allow_over_budget=true", json={"amount": amt})

        elif op_type == "approve_expense" and active_expense_ids:
            exp_id = rnd.choice(active_expense_ids)
            admin_c.post(f"/api/expenses/{exp_id}/approve?allow_over_budget=true", json={"note": "Approved in stress test"})

        elif op_type == "reject_expense" and active_expense_ids:
            exp_id = rnd.choice(active_expense_ids)
            admin_c.post(f"/api/expenses/{exp_id}/reject", json={"reason": "Rejected in stress test"})

        elif op_type == "delete_expense" and active_expense_ids:
            exp_id = rnd.choice(active_expense_ids)
            r_del = admin_c.delete(f"/api/expenses/{exp_id}")
            if r_del.status_code == 204:
                active_expense_ids.remove(exp_id)

        elif op_type == "add_sponsor":
            amt = round(rnd.uniform(1000, 50000), 2)
            cat = rnd.choice(sponsor_categories)
            res = admin_c.post("/api/sponsors", json={
                "event_id": st_id,
                "name": f"Stress Sponsor {op_idx}",
                "amount": amt,
                "category": cat,
                "payment_status": rnd.choice(["Pledged", "Received"])
            })
            if res.status_code == 201:
                active_sponsor_ids.append(res.json()["id"])

        elif op_type == "edit_sponsor" and active_sponsor_ids:
            sp_id = rnd.choice(active_sponsor_ids)
            amt = round(rnd.uniform(2000, 60000), 2)
            admin_c.put(f"/api/sponsors/{sp_id}", json={"amount": amt})

        elif op_type == "receive_sponsor" and active_sponsor_ids:
            sp_id = rnd.choice(active_sponsor_ids)
            admin_c.put(f"/api/sponsors/{sp_id}/received")

        elif op_type == "delete_sponsor" and active_sponsor_ids:
            sp_id = rnd.choice(active_sponsor_ids)
            r_del = admin_c.delete(f"/api/sponsors/{sp_id}")
            if r_del.status_code == 204:
                active_sponsor_ids.remove(sp_id)

        elif op_type == "update_budget":
            # Set budget above current approved expenses
            cur_metrics = admin_c.get(f"/api/events/{st_id}/budget").json()
            new_b = cur_metrics["approved_expenses"] + round(rnd.uniform(50000, 500000), 2)
            admin_c.put(f"/api/events/{st_id}/budget", json={"total_budget": new_b})

    except Exception as e:
        pass

# Post-stress reconciliation check
post_rec = admin_c.get("/api/finance/reconcile").json()
t21_ok = (post_rec["consistent"] is True and post_rec["consistency_percent"] == 100.0)
record(
    "300-Operation randomized consistency run: /api/finance/reconcile maintains 100% consistency",
    "300 random finance operations across expenses, sponsors, budgets",
    "consistent=True, consistency_percent=100.0",
    f"consistent={post_rec.get('consistent')}, pct={post_rec.get('consistency_percent')}, failed_checks={[c['name'] for c in post_rec.get('checks', []) if not c['ok']]}",
    t21_ok
)

# Append results to TEST_REPORT.md
passed_count = sum(1 for r in results if r["result"] == "PASS")
total_count = len(results)

report_path = os.path.join(os.path.dirname(__file__), "TEST_REPORT.md")
with open(report_path, "a", encoding="utf-8") as f:
    f.write("\n\n## Milestone 3 Finance & Sponsorship Test Report\n\n")
    f.write(f"Ran on: {clock.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    f.write("| # | Test case | Input | Expected | Actual | Result |\n")
    f.write("|---|---|---|---|---|---|\n")
    for r in results:
        f.write(f"| {r['num']:02d} | {r['name']} | {r['input']} | {r['expected']} | {r['actual']} | {r['result']} |\n")
    f.write(f"\n**Total Tests**: {total_count} | **Passed**: {passed_count} | **Failed**: {total_count - passed_count}\n")

print("\n" + "=" * 60)
print(f"FINANCE TESTS COMPLETE: {passed_count}/{total_count} PASSED")
print(f"Report appended to {report_path}")
print("=" * 60)

if passed_count != total_count:
    sys.exit(1)
