import os
import sys
import subprocess
import datetime

# Ensure seed runs first before importing app/database so SQLite connection opens seeded file
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "seed.py")], capture_output=True)

from fastapi.testclient import TestClient
from main import app, ACTIVE_TOKENS
from test_helpers import get_authenticated_client, get_auth_token, get_auth_header, days_from_today

client = TestClient(app)

results = []
case_num = 1


def record(role, action, expected, actual, passed):
    global case_num
    status_str = "PASS" if passed else "FAIL"
    results.append({
        "num": case_num,
        "role": role,
        "action": action,
        "expected": str(expected).replace("|", "\\|").replace("\n", " "),
        "actual": str(actual).replace("|", "\\|").replace("\n", " "),
        "result": status_str
    })
    print(f"[{status_str}] Case {case_num:02d} | Role: {role} | Action: {action}")
    if not passed:
        print(f"       Expected: {expected}")
        print(f"       Actual:   {actual}")
    case_num += 1


print("=" * 60)
print("RUNNING RBAC & PERMISSION MATRIX TEST SUITE")
print("=" * 60)

# Tokens for 4 seeded roles
admin_token = get_auth_token("Admin", client)
admin_headers = {"Authorization": f"Bearer {admin_token}"}

org_token = get_auth_token("Organizer", client)
org_headers = {"Authorization": f"Bearer {org_token}"}

vendor_token = get_auth_token("Vendor", client)
vendor_headers = {"Authorization": f"Bearer {vendor_token}"}

att_token = get_auth_token("Attendee", client)
att_headers = {"Authorization": f"Bearer {att_token}"}

# 1. Unauthenticated / Token handling
r = client.get("/api/events")
passed = r.status_code == 401 and r.json().get("detail") == "Login required. Please sign in again."
record("None", "GET /api/events with no token", "401 Login required. Please sign in again.", f"{r.status_code} {r.json()}", passed)

r_v_notok = client.get("/api/venues")
passed = r_v_notok.status_code == 401 and r_v_notok.json().get("detail") == "Login required. Please sign in again."
record("None", "GET /api/venues with no token", "401 Login required. Please sign in again.", f"{r_v_notok.status_code} {r_v_notok.json()}", passed)

r_res_notok = client.get("/api/resources")
passed = r_res_notok.status_code == 401 and r_res_notok.json().get("detail") == "Login required. Please sign in again."
record("None", "GET /api/resources with no token", "401 Login required. Please sign in again.", f"{r_res_notok.status_code} {r_res_notok.json()}", passed)

r_alloc_notok = client.get("/api/allocations")
passed = r_alloc_notok.status_code == 401 and r_alloc_notok.json().get("detail") == "Login required. Please sign in again."
record("None", "GET /api/allocations with no token", "401 Login required. Please sign in again.", f"{r_alloc_notok.status_code} {r_alloc_notok.json()}", passed)

r_att_notok = client.get("/api/attendees")
passed = r_att_notok.status_code == 401 and r_att_notok.json().get("detail") == "Login required. Please sign in again."
record("None", "GET /api/attendees with no token", "401 Login required. Please sign in again.", f"{r_att_notok.status_code} {r_att_notok.json()}", passed)

r = client.get("/api/venues", headers={"Authorization": "Bearer badtoken123"})
passed = r.status_code == 401 and r.json().get("detail") == "Login required. Please sign in again."
record("None", "GET /api/venues with bad token", "401 Login required. Please sign in again.", f"{r.status_code} {r.json()}", passed)

# Logout test
temp_login = client.post("/api/login", json={"username": "organizer", "password": "org123"}).json()
temp_tok = temp_login["token"]
r_logout = client.post("/api/logout", headers={"Authorization": f"Bearer {temp_tok}"})
r_after_logout = client.get("/api/venues", headers={"Authorization": f"Bearer {temp_tok}"})
passed = r_logout.status_code == 200 and r_after_logout.status_code == 401
record("Organizer", "POST /api/logout invalidates token", "200 then subsequent calls 401", f"logout={r_logout.status_code}, after={r_after_logout.status_code}", passed)

# 2. ADMIN permissions
# Create and delete venue
r_v_create = client.post("/api/venues", json={"name": "Perm Venue Admin", "location": "Floor 1", "capacity": 50, "cost_per_day": 1000}, headers=admin_headers)
v_id = r_v_create.json().get("id")
r_v_del = client.delete(f"/api/venues/{v_id}", headers=admin_headers)
passed = r_v_create.status_code == 201 and r_v_del.status_code == 204
record("Admin", "Create and delete venue", "201 then 204", f"create={r_v_create.status_code}, del={r_v_del.status_code}", passed)

# Admin can view resources and allocations
r_adm_res = client.get("/api/resources", headers=admin_headers)
r_adm_alloc = client.get("/api/allocations", headers=admin_headers)
passed = r_adm_res.status_code == 200 and r_adm_alloc.status_code == 200
record("Admin", "GET /api/resources and /api/allocations", "200 OK for both", f"resources={r_adm_res.status_code}, allocations={r_adm_alloc.status_code}", passed)

# 3. ORGANIZER permissions
# Organizer can create event
r_ev = client.post("/api/events", json={
    "name": "Org Perm Event",
    "type": "Meetup",
    "date": days_from_today(30),
    "start_time": "10:00",
    "end_time": "12:00",
    "expected_attendees": 30,
    "budget": 5000,
    "venue_id": 1
}, headers=org_headers)
org_ev_id = r_ev.json().get("id")
passed = r_ev.status_code == 201
record("Organizer", "Create event", "201 Created", f"{r_ev.status_code}", passed)

# Organizer CANNOT delete venue
r_v_del_org = client.delete("/api/venues/1", headers=org_headers)
passed = r_v_del_org.status_code == 403 and r_v_del_org.json().get("detail") == "You do not have permission to do this."
record("Organizer", "DELETE /api/venues/{id}", "403 Forbidden", f"{r_v_del_org.status_code} {r_v_del_org.json()}", passed)

# Organizer CANNOT delete resource
r_res_del_org = client.delete("/api/resources/1", headers=org_headers)
passed = r_res_del_org.status_code == 403 and r_res_del_org.json().get("detail") == "You do not have permission to do this."
record("Organizer", "DELETE /api/resources/{id}", "403 Forbidden", f"{r_res_del_org.status_code} {r_res_del_org.json()}", passed)

# Organizer CANNOT delete attendee (hard delete)
r_att_del_org = client.delete("/api/attendees/1", headers=org_headers)
passed = r_att_del_org.status_code == 403 and r_att_del_org.json().get("detail") == "You do not have permission to do this."
record("Organizer", "DELETE /api/attendees/{id}", "403 Forbidden", f"{r_att_del_org.status_code} {r_att_del_org.json()}", passed)

# Organizer creating vendor forces status to "Pending"
r_vend_create = client.post("/api/vendors", json={
    "company_name": "Org Vendor Co",
    "contact_person": "Org Vendor Guy",
    "service_category": "Catering",
    "email": "orgvendor@example.com",
    "phone": "9876543210",
    "status": "Active"  # Sending Active as Organizer
}, headers=org_headers)
vend_data = r_vend_create.json()
passed = r_vend_create.status_code == 201 and vend_data.get("status") == "Pending"
new_vend_id = vend_data.get("id")
record("Organizer", "POST /api/vendors forces status='Pending'", "status='Pending'", f"status={vend_data.get('status')}", passed)

# Organizer CANNOT approve or change vendor status
r_vend_status = client.put(f"/api/vendors/{new_vend_id}", json={"status": "Active"}, headers=org_headers)
passed = r_vend_status.status_code == 403 and r_vend_status.json().get("detail") == "Only an Admin can approve or change a vendor's status."
record("Organizer", "PUT /api/vendors/{id} change status", "403 Only an Admin can approve or change a vendor's status.", f"{r_vend_status.status_code} {r_vend_status.json()}", passed)

# Organizer CANNOT delete vendor
r_vend_del = client.delete(f"/api/vendors/{new_vend_id}", headers=org_headers)
passed = r_vend_del.status_code == 403 and r_vend_del.json().get("detail") == "You do not have permission to do this."
record("Organizer", "DELETE /api/vendors/{id}", "403 Forbidden", f"{r_vend_del.status_code} {r_vend_del.json()}", passed)

# Organizer CANNOT manage users
r_user_get = client.get("/api/users", headers=org_headers)
passed = r_user_get.status_code == 403
record("Organizer", "GET /api/users", "403 Forbidden", f"{r_user_get.status_code}", passed)

# Organizer can view reports summary
r_rep = client.get("/api/reports/summary", headers=org_headers)
passed = r_rep.status_code == 200
record("Organizer", "GET /api/reports/summary", "200 OK", f"{r_rep.status_code}", passed)

# Organizer can view resources and allocations
r_org_res = client.get("/api/resources", headers=org_headers)
r_org_alloc = client.get("/api/allocations", headers=org_headers)
passed = r_org_res.status_code == 200 and r_org_alloc.status_code == 200
record("Organizer", "GET /api/resources and /api/allocations", "200 OK for both", f"resources={r_org_res.status_code}, allocations={r_org_alloc.status_code}", passed)

# 4. VENDOR permissions
# Vendor sees only assigned events with budget and venue cost stripped
r_vend_ev = client.get("/api/events", headers=vendor_headers)
vend_events = r_vend_ev.json()
passed = r_vend_ev.status_code == 200 and len(vend_events) > 0 and all(e.get("budget") is None for e in vend_events) and all(e.get("venue", {}).get("cost_per_day") is None for e in vend_events if e.get("venue"))
record("Vendor", "GET /api/events assigned only, no budget/costs", "200 with budget=None", f"count={len(vend_events)}, budgets={[e.get('budget') for e in vend_events]}", passed)

# Vendor GET /api/venues strips cost_per_day
r_vend_vn = client.get("/api/venues", headers=vendor_headers)
vend_venues = r_vend_vn.json()
passed = r_vend_vn.status_code == 200 and all(v.get("cost_per_day") is None for v in vend_venues)
record("Vendor", "GET /api/venues strips cost_per_day", "200 with cost_per_day=None", f"costs={[v.get('cost_per_day') for v in vend_venues]}", passed)

# Vendor CANNOT view other vendors' profiles
# Seeded vendor user has vendor_id = 1 (TechNova)
r_other_vend = client.get("/api/vendors/2", headers=vendor_headers)
passed = r_other_vend.status_code == 403 and r_other_vend.json().get("detail") == "You do not have permission to do this."
record("Vendor", "GET /api/vendors/2 (other vendor)", "403 Forbidden", f"{r_other_vend.status_code} {r_other_vend.json()}", passed)

# Vendor can view own profile
r_own_vend = client.get("/api/vendors/1", headers=vendor_headers)
passed = r_own_vend.status_code == 200
record("Vendor", "GET /api/vendors/1 (own vendor)", "200 OK", f"{r_own_vend.status_code}", passed)

# Vendor CANNOT create event
r_vend_ev_create = client.post("/api/events", json={"name": "Bad", "type": "Workshop", "date": days_from_today(20), "start_time": "10:00", "end_time": "12:00", "expected_attendees": 10}, headers=vendor_headers)
passed = r_vend_ev_create.status_code == 403
record("Vendor", "POST /api/events", "403 Forbidden", f"{r_vend_ev_create.status_code}", passed)

# Vendor CANNOT view attendee list
r_vend_att = client.get("/api/attendees", headers=vendor_headers)
passed = r_vend_att.status_code == 403
record("Vendor", "GET /api/attendees", "403 Forbidden", f"{r_vend_att.status_code}", passed)

# Vendor CANNOT access reports summary
r_vend_rep = client.get("/api/reports/summary", headers=vendor_headers)
passed = r_vend_rep.status_code == 403
record("Vendor", "GET /api/reports/summary", "403 Forbidden", f"{r_vend_rep.status_code}", passed)

# Vendor CANNOT access resources or allocations
r_vend_res = client.get("/api/resources", headers=vendor_headers)
r_vend_alloc = client.get("/api/allocations", headers=vendor_headers)
passed = (
    r_vend_res.status_code == 403 and r_vend_res.json().get("detail") == "You do not have permission to do this." and
    r_vend_alloc.status_code == 403 and r_vend_alloc.json().get("detail") == "You do not have permission to do this."
)
record("Vendor", "GET /api/resources and /api/allocations", "403 Forbidden for both", f"resources={r_vend_res.status_code}, allocations={r_vend_alloc.status_code}", passed)

# 5. ATTENDEE permissions
# Attendee sees non-cancelled events with budget=None
r_att_ev = client.get("/api/events", headers=att_headers)
att_events = r_att_ev.json()
passed = r_att_ev.status_code == 200 and len(att_events) > 0 and all(e.get("budget") is None for e in att_events) and all(e.get("status") != "Cancelled" for e in att_events)
record("Attendee", "GET /api/events non-cancelled only, budget=None", "200 with budget=None", f"count={len(att_events)}, budgets={[e.get('budget') for e in att_events]}", passed)

# Attendee GET /api/venues strips cost_per_day
r_att_vn = client.get("/api/venues", headers=att_headers)
att_venues = r_att_vn.json()
passed = r_att_vn.status_code == 200 and all(v.get("cost_per_day") is None for v in att_venues)
record("Attendee", "GET /api/venues strips cost_per_day", "200 with cost_per_day=None", f"costs={[v.get('cost_per_day') for v in att_venues]}", passed)

# Attendee sees ONLY own registrations (seeded with EVT1004, email attendee@email.com)
r_my_regs = client.get("/api/attendees", headers=att_headers)
my_regs = r_my_regs.json()
passed = r_my_regs.status_code == 200 and len(my_regs) > 0 and all(a.get("email") == "attendee@email.com" for a in my_regs)
record("Attendee", "GET /api/attendees returns only own registrations", "200 with only own email", f"count={len(my_regs)} emails={[a.get('email') for a in my_regs]}", passed)

# Attendee can register self for a new event (org_ev_id) matching account email attendee@email.com
r_reg_self = client.post("/api/attendees", json={
    "full_name": "Attendee User",
    "email": "attendee@email.com",
    "phone": "9876543210",
    "category": "General",
    "event_id": org_ev_id
}, headers=att_headers)
att_ticket_id = r_reg_self.json().get("ticket_id")
att_reg_id = r_reg_self.json().get("id")
passed = r_reg_self.status_code == 201 and att_ticket_id is not None
record("Attendee", "Register self (email matches account)", "201 Created with ticket_id", f"{r_reg_self.status_code} ticket={att_ticket_id}", passed)

# Attendee CANNOT register someone else
r_reg_other = client.post("/api/attendees", json={
    "full_name": "Someone Else",
    "email": "someone_else@example.com",
    "phone": "9876543210",
    "category": "General",
    "event_id": org_ev_id
}, headers=att_headers)
passed = r_reg_other.status_code == 403 and r_reg_other.json().get("detail") == "You can only register yourself."
record("Attendee", "Register another email", "403 You can only register yourself.", f"{r_reg_other.status_code} {r_reg_other.json()}", passed)

# Attendee can verify own ticket (both seeded EVT1004 and new att_ticket_id)
r_ver_own = client.get(f"/api/tickets/verify/{att_ticket_id}", headers=att_headers)
passed = r_ver_own.status_code == 200 and r_ver_own.json().get("valid") is True
record("Attendee", "Verify own ticket", "200 valid=True", f"{r_ver_own.status_code} valid={r_ver_own.json().get('valid')}", passed)

# Attendee CANNOT verify someone else's ticket (EVT1001 Priya Sharma)
r_ver_other = client.get("/api/tickets/verify/EVT1001", headers=att_headers)
passed = r_ver_other.status_code == 403 and r_ver_other.json().get("detail") == "You do not have permission to do this."
record("Attendee", "Verify another person's ticket", "403 Forbidden", f"{r_ver_other.status_code} {r_ver_other.json()}", passed)

# Attendee CANNOT cancel another person's registration (id=1 Priya Sharma)
r_canc_other = client.put("/api/attendees/1/cancel", headers=att_headers)
passed = r_canc_other.status_code == 403 and r_canc_other.json().get("detail") == "You do not have permission to do this."
record("Attendee", "Cancel another person's registration", "403 Forbidden", f"{r_canc_other.status_code} {r_canc_other.json()}", passed)

# Attendee can cancel own registration
r_canc_own = client.put(f"/api/attendees/{att_reg_id}/cancel", headers=att_headers)
passed = r_canc_own.status_code == 200 and r_canc_own.json().get("status") == "Cancelled"
record("Attendee", "Cancel own registration", "200 status=Cancelled", f"{r_canc_own.status_code}", passed)

# Attendee CANNOT check-in
r_att_checkin = client.post("/api/attendance/check-in", json={"ticket_id": att_ticket_id}, headers=att_headers)
passed = r_att_checkin.status_code == 403
record("Attendee", "POST /api/attendance/check-in", "403 Forbidden", f"{r_att_checkin.status_code}", passed)

# Attendee CANNOT view attendance stats
r_att_stats = client.get("/api/attendance/stats", headers=att_headers)
passed = r_att_stats.status_code == 403
record("Attendee", "GET /api/attendance/stats", "403 Forbidden", f"{r_att_stats.status_code}", passed)

# Attendee CANNOT view reports
r_att_rep = client.get("/api/reports/summary", headers=att_headers)
passed = r_att_rep.status_code == 403
record("Attendee", "GET /api/reports/summary", "403 Forbidden", f"{r_att_rep.status_code}", passed)

# Attendee CANNOT create venue or resource
r_att_vc = client.post("/api/venues", json={"name": "Bad", "location": "X", "capacity": 10}, headers=att_headers)
r_att_rc = client.post("/api/resources", json={"name": "Bad", "type": "X", "total_quantity": 10}, headers=att_headers)
passed = r_att_vc.status_code == 403 and r_att_rc.status_code == 403
record("Attendee", "Create venue & resource", "403 Forbidden for both", f"venue={r_att_vc.status_code}, resource={r_att_rc.status_code}", passed)

# Attendee CANNOT access resources or allocations
r_att_res = client.get("/api/resources", headers=att_headers)
r_att_alloc = client.get("/api/allocations", headers=att_headers)
passed = (
    r_att_res.status_code == 403 and r_att_res.json().get("detail") == "You do not have permission to do this." and
    r_att_alloc.status_code == 403 and r_att_alloc.json().get("detail") == "You do not have permission to do this."
)
record("Attendee", "GET /api/resources and /api/allocations", "403 Forbidden for both", f"resources={r_att_res.status_code}, allocations={r_att_alloc.status_code}", passed)

# ==========================================
# MILESTONE 3: FINANCE & SPONSOR PERMISSION TESTS
# ==========================================

# Anonymous (no token) on finance endpoints -> 401
anon_budgets = client.get("/api/budgets")
anon_summary = client.get("/api/finance/summary")
anon_reconcile = client.get("/api/finance/reconcile")
anon_expenses = client.get("/api/expenses")
anon_sponsors = client.get("/api/sponsors")

passed = all(
    r.status_code == 401 and r.json().get("detail") == "Login required. Please sign in again."
    for r in [anon_budgets, anon_summary, anon_reconcile, anon_expenses, anon_sponsors]
)
record("Anonymous", "GET finance & sponsor endpoints without token", "401 'Login required. Please sign in again.'", f"budgets={anon_budgets.status_code}, summary={anon_summary.status_code}, exp={anon_expenses.status_code}", passed)

# Attendee on finance & sponsors -> 403
att_b = client.get("/api/budgets", headers=att_headers)
att_ev_b = client.get("/api/events/1/budget", headers=att_headers)
att_put_b = client.put("/api/events/1/budget", json={"total_budget": 10000}, headers=att_headers)
att_exp = client.get("/api/expenses", headers=att_headers)
att_post_exp = client.post("/api/expenses", json={"event_id": 1, "category": "Venue", "description": "Att exp", "amount": 100}, headers=att_headers)
att_spon = client.get("/api/sponsors", headers=att_headers)
att_sum = client.get("/api/finance/summary", headers=att_headers)
att_rec = client.get("/api/finance/reconcile", headers=att_headers)

passed = all(
    r.status_code == 403 and r.json().get("detail") == "You do not have permission to do this."
    for r in [att_b, att_ev_b, att_put_b, att_exp, att_post_exp, att_spon, att_sum, att_rec]
)
record("Attendee", "Access finance, budget, expense, sponsor endpoints", "403 'You do not have permission to do this.'", f"b={att_b.status_code}, exp={att_exp.status_code}, spon={att_spon.status_code}, sum={att_sum.status_code}", passed)

# Vendor on Budgets, Sponsors, Finance Summary & Reconcile -> 403
vend_b = client.get("/api/budgets", headers=vendor_headers)
vend_ev_b = client.get("/api/events/1/budget", headers=vendor_headers)
vend_put_b = client.put("/api/events/1/budget", json={"total_budget": 10000}, headers=vendor_headers)
vend_spon = client.get("/api/sponsors", headers=vendor_headers)
vend_post_spon = client.post("/api/sponsors", json={"event_id": 1, "name": "Sp", "amount": 100, "category": "Gold"}, headers=vendor_headers)
vend_sum = client.get("/api/finance/summary", headers=vendor_headers)
vend_rec = client.get("/api/finance/reconcile", headers=vendor_headers)

passed = all(
    r.status_code == 403 and r.json().get("detail") == "You do not have permission to do this."
    for r in [vend_b, vend_ev_b, vend_put_b, vend_spon, vend_post_spon, vend_sum, vend_rec]
)
record("Vendor", "Access budgets, sponsors, finance summary & reconcile", "403 'You do not have permission to do this.'", f"b={vend_b.status_code}, spon={vend_spon.status_code}, sum={vend_sum.status_code}, rec={vend_rec.status_code}", passed)

# Vendor CAN access GET /api/expenses (own only) and POST /api/expenses (pending, assigned)
vend_exp = client.get("/api/expenses", headers=vendor_headers)
vend_add_exp = client.post("/api/expenses", json={
    "event_id": 1,
    "category": "Equipment",
    "description": "Vendor perm test cable",
    "amount": 1200.0
}, headers=vendor_headers)

passed = (
    vend_exp.status_code == 200 and
    vend_add_exp.status_code == 201 and
    vend_add_exp.json().get("status") == "Pending"
)
record("Vendor", "GET & POST /api/expenses for assigned event", "200 for GET, 201 Created with status=Pending for POST", f"get={vend_exp.status_code}, post={vend_add_exp.status_code}, exp_status={vend_add_exp.json().get('status')}", passed)

vend_new_id = vend_add_exp.json().get("id")

# Vendor CANNOT approve or reject expenses -> 403
vend_app = client.post(f"/api/expenses/{vend_new_id}/approve", json={}, headers=vendor_headers)
vend_rej = client.post(f"/api/expenses/{vend_new_id}/reject", json={"reason": "Reject"}, headers=vendor_headers)
passed = (
    vend_app.status_code == 403 and vend_app.json().get("detail") == "You do not have permission to do this." and
    vend_rej.status_code == 403 and vend_rej.json().get("detail") == "You do not have permission to do this."
)
record("Vendor", "POST /api/expenses/{id}/approve and /reject", "403 'You do not have permission to do this.'", f"app={vend_app.status_code}, rej={vend_rej.status_code}", passed)

# Admin & Organizer CAN access budgets, summary, reconcile, sponsors, approve, reject
org_b = client.get("/api/budgets", headers=org_headers)
org_sum = client.get("/api/finance/summary", headers=org_headers)
org_rec = client.get("/api/finance/reconcile", headers=org_headers)
org_spon = client.get("/api/sponsors", headers=org_headers)
org_app = client.post(f"/api/expenses/{vend_new_id}/approve", json={"note": "Approved in perm test"}, headers=org_headers)

passed = (
    org_b.status_code == 200 and
    org_sum.status_code == 200 and
    org_rec.status_code == 200 and
    org_spon.status_code == 200 and
    org_app.status_code == 200 and org_app.json().get("status") == "Approved"
)
record("Organizer", "Access budgets, summary, reconcile, sponsors & approve expense", "200 OK across all, expense status=Approved", f"b={org_b.status_code}, sum={org_sum.status_code}, rec={org_rec.status_code}, app={org_app.status_code}", passed)

# ==========================================
# MILESTONE 3 DAY 5: NOTIFICATION & AUTOMATION PERMISSION TESTS
# ==========================================

# Anonymous on notification & automation endpoints -> 401
anon_me = client.get("/api/notifications/me")
anon_read_all = client.put("/api/notifications/read-all")
anon_log = client.get("/api/notifications/log")
anon_metrics = client.get("/api/notifications/metrics")
anon_run_rem = client.post("/api/automation/run-reminders", json={})
anon_retry = client.post("/api/automation/retry-failed")

passed = all(
    r.status_code == 401 and r.json().get("detail") == "Login required. Please sign in again."
    for r in [anon_me, anon_read_all, anon_log, anon_metrics, anon_run_rem, anon_retry]
)
record("Anonymous", "Access notification and automation endpoints without token", "401 'Login required. Please sign in again.'", f"me={anon_me.status_code}, log={anon_log.status_code}, auto={anon_run_rem.status_code}", passed)

# All authenticated roles can access /notifications/me and /notifications/read-all
all_me_ok = True
all_me_details = []
for r_name, hdrs in [("Admin", admin_headers), ("Organizer", org_headers), ("Vendor", vendor_headers), ("Attendee", att_headers)]:
    r1 = client.get("/api/notifications/me", headers=hdrs)
    r2 = client.put("/api/notifications/read-all", headers=hdrs)
    ok = (r1.status_code == 200 and r2.status_code == 200)
    if not ok:
        all_me_ok = False
    all_me_details.append(f"{r_name}: me={r1.status_code}, read_all={r2.status_code}")

record("All Roles", "Access /api/notifications/me and /api/notifications/read-all", "200 OK for Admin, Organizer, Vendor, Attendee", "; ".join(all_me_details), all_me_ok)

# Admin & Organizer can access /log and /metrics (200), Vendor & Attendee get 403
admin_log = client.get("/api/notifications/log", headers=admin_headers)
admin_met = client.get("/api/notifications/metrics", headers=admin_headers)
org_log = client.get("/api/notifications/log", headers=org_headers)
org_met = client.get("/api/notifications/metrics", headers=org_headers)
ven_log = client.get("/api/notifications/log", headers=vendor_headers)
ven_met = client.get("/api/notifications/metrics", headers=vendor_headers)
att_log = client.get("/api/notifications/log", headers=att_headers)
att_met = client.get("/api/notifications/metrics", headers=att_headers)

passed = (
    admin_log.status_code == 200 and admin_met.status_code == 200 and
    org_log.status_code == 200 and org_met.status_code == 200 and
    ven_log.status_code == 403 and ven_met.status_code == 403 and
    att_log.status_code == 403 and att_met.status_code == 403 and
    ven_log.json().get("detail") == "You do not have permission to do this." and
    att_log.json().get("detail") == "You do not have permission to do this."
)
record("Role Check", "Access /api/notifications/log and /metrics (Admin/Org allowed, Vendor/Attendee 403)", "Admin/Org 200, Vendor/Attendee 403", f"admin=({admin_log.status_code},{admin_met.status_code}), org=({org_log.status_code},{org_met.status_code}), ven=({ven_log.status_code},{ven_met.status_code}), att=({att_log.status_code},{att_met.status_code})", passed)

# Admin can access /automation/* (200), Organizer, Vendor, Attendee get 403
admin_run = client.post("/api/automation/run-reminders", json={}, headers=admin_headers)
admin_retry = client.post("/api/automation/retry-failed", headers=admin_headers)
org_run = client.post("/api/automation/run-reminders", json={}, headers=org_headers)
org_retry = client.post("/api/automation/retry-failed", headers=org_headers)
ven_run = client.post("/api/automation/run-reminders", json={}, headers=vendor_headers)
att_run = client.post("/api/automation/run-reminders", json={}, headers=att_headers)

passed = (
    admin_run.status_code == 200 and admin_retry.status_code == 200 and
    org_run.status_code == 403 and org_retry.status_code == 403 and
    ven_run.status_code == 403 and att_run.status_code == 403 and
    org_run.json().get("detail") == "You do not have permission to do this."
)
record("Role Check", "Access /api/automation/* (Admin allowed, Org/Vendor/Attendee 403)", "Admin 200, Org/Vendor/Attendee 403", f"admin=({admin_run.status_code},{admin_retry.status_code}), org=({org_run.status_code},{org_retry.status_code}), ven={ven_run.status_code}, att={att_run.status_code}", passed)

# Check GET /api/events/{id} permissions
tf_list = client.get("/api/events", headers=admin_headers).json()
tf_id = tf_list[0]["id"]
r_adm_ev = client.get(f"/api/events/{tf_id}", headers=admin_headers)
r_org_ev = client.get(f"/api/events/{tf_id}", headers=org_headers)
r_ven_ev = client.get(f"/api/events/{tf_id}", headers=vendor_headers)
r_att_ev = client.get(f"/api/events/{tf_id}", headers=att_headers)
r_anon_ev = client.get(f"/api/events/{tf_id}")

passed_ev = (
    r_adm_ev.status_code == 200 and
    r_org_ev.status_code == 200 and
    r_ven_ev.status_code == 200 and r_ven_ev.json().get("budget") is None and
    r_att_ev.status_code == 200 and r_att_ev.json().get("budget") is None and
    r_anon_ev.status_code == 401
)
record("Role Check", "Access GET /api/events/{id} (Admin/Org full, Vendor/Attendee masked budget, Anonymous 401)", "200 for all auth roles, 401 anon", f"adm={r_adm_ev.status_code}, org={r_org_ev.status_code}, ven={r_ven_ev.status_code}, att={r_att_ev.status_code}, anon={r_anon_ev.status_code}", passed_ev)

# Check GET /api/attendees/{id} permissions
att_list = client.get("/api/attendees", headers=admin_headers).json()
first_att_id = att_list[0]["id"]
my_atts = client.get("/api/attendees", headers=att_headers).json()
my_att_id = my_atts[0]["id"] if my_atts else first_att_id

r_adm_att = client.get(f"/api/attendees/{first_att_id}", headers=admin_headers)
r_org_att = client.get(f"/api/attendees/{first_att_id}", headers=org_headers)
r_ven_att = client.get(f"/api/attendees/{first_att_id}", headers=vendor_headers)
r_att_own = client.get(f"/api/attendees/{my_att_id}", headers=att_headers)
r_anon_att = client.get(f"/api/attendees/{first_att_id}")

passed_att = (
    r_adm_att.status_code == 200 and
    r_org_att.status_code == 200 and
    r_ven_att.status_code == 403 and
    r_att_own.status_code == 200 and
    r_anon_att.status_code == 401
)
record("Role Check", "Access GET /api/attendees/{id} (Admin/Org/Own Attendee 200, Vendor 403, Anon 401)", "Admin/Org/Own 200, Vendor 403, Anon 401", f"adm={r_adm_att.status_code}, org={r_org_att.status_code}, ven={r_ven_att.status_code}, att_own={r_att_own.status_code}, anon={r_anon_att.status_code}", passed_att)

# Milestone 4 - Health Check
r_adm_hlth = client.get("/api/health", headers=admin_headers)
r_org_hlth = client.get("/api/health", headers=org_headers)
r_ven_hlth = client.get("/api/health", headers=vendor_headers)
r_att_hlth = client.get("/api/health", headers=att_headers)
r_anon_hlth = client.get("/api/health")
passed_hlth = (
    r_adm_hlth.status_code == 200 and r_adm_hlth.json().get("status") == "healthy" and
    r_org_hlth.status_code == 200 and
    r_ven_hlth.status_code == 200 and
    r_att_hlth.status_code == 200 and
    r_anon_hlth.status_code == 200
)
record("Role Check", "Access GET /api/health (Public 200 for all roles and anonymous)", "200 for all", f"adm={r_adm_hlth.status_code}, org={r_org_hlth.status_code}, ven={r_ven_hlth.status_code}, att={r_att_hlth.status_code}, anon={r_anon_hlth.status_code}", passed_hlth)

# Milestone 4 - Analytics Endpoints (Admin & Org 200, Vendor 403, Attendee 403, Anon 401)
analytics_endpoints = [
    ("/api/analytics/dashboard", "GET /api/analytics/dashboard"),
    ("/api/analytics/events-timeline", "GET /api/analytics/events-timeline"),
    ("/api/analytics/registrations-trend", "GET /api/analytics/registrations-trend"),
    ("/api/analytics/budget-utilization", "GET /api/analytics/budget-utilization"),
    ("/api/analytics/category-distribution", "GET /api/analytics/category-distribution"),
]

for ep_path, ep_label in analytics_endpoints:
    r_adm = client.get(ep_path, headers=admin_headers)
    r_org = client.get(ep_path, headers=org_headers)
    r_ven = client.get(ep_path, headers=vendor_headers)
    r_att = client.get(ep_path, headers=att_headers)
    r_anon = client.get(ep_path)

    p_check = (
        r_adm.status_code == 200 and
        r_org.status_code == 200 and
        r_ven.status_code == 403 and
        r_att.status_code == 403 and
        r_anon.status_code == 401
    )
    record("Role Check", f"Access {ep_label} (Admin/Org 200, Vendor 403, Attendee 403, Anon 401)", "Admin/Org 200, Vendor/Attendee 403, Anon 401", f"adm={r_adm.status_code}, org={r_org.status_code}, ven={r_ven.status_code}, att={r_att.status_code}, anon={r_anon.status_code}", p_check)

# Milestone 4 - Reports Endpoints (Admin & Org 200, Vendor 403, Attendee 403, Anon 401)
reports_endpoints = [
    ("/api/reports/event_performance", "GET /api/reports/event_performance"),
    ("/api/reports/attendee_registrations", "GET /api/reports/attendee_registrations"),
    ("/api/reports/budget", "GET /api/reports/budget"),
    ("/api/reports/vendor_performance", "GET /api/reports/vendor_performance"),
    ("/api/reports/export-all", "GET /api/reports/export-all"),
    ("/api/reports/history", "GET /api/reports/history"),
]

for ep_path, ep_label in reports_endpoints:
    r_adm = client.get(ep_path, headers=admin_headers)
    r_org = client.get(ep_path, headers=org_headers)
    r_ven = client.get(ep_path, headers=vendor_headers)
    r_att = client.get(ep_path, headers=att_headers)
    r_anon = client.get(ep_path)

    p_check = (
        r_adm.status_code == 200 and
        r_org.status_code == 200 and
        r_ven.status_code == 403 and
        r_att.status_code == 403 and
        r_anon.status_code == 401
    )
    record("Role Check", f"Access {ep_label} (Admin/Org 200, Vendor 403, Attendee 403, Anon 401)", "Admin/Org 200, Vendor/Attendee 403, Anon 401", f"adm={r_adm.status_code}, org={r_org.status_code}, ven={r_ven.status_code}, att={r_att.status_code}, anon={r_anon.status_code}", p_check)

# Milestone 4 - Optimization Endpoints (Admin & Org 200, Vendor 403, Attendee 403, Anon 401)
opt_get_endpoints = [
    ("/api/optimization/summary", "GET /api/optimization/summary"),
    ("/api/optimization/alerts", "GET /api/optimization/alerts"),
    ("/api/optimization/utilization-trend", "GET /api/optimization/utilization-trend"),
    ("/api/optimization/suggestions", "GET /api/optimization/suggestions"),
]

for ep_path, ep_label in opt_get_endpoints:
    r_adm = client.get(ep_path, headers=admin_headers)
    r_org = client.get(ep_path, headers=org_headers)
    r_ven = client.get(ep_path, headers=vendor_headers)
    r_att = client.get(ep_path, headers=att_headers)
    r_anon = client.get(ep_path)

    p_check = (
        r_adm.status_code == 200 and
        r_org.status_code == 200 and
        r_ven.status_code == 403 and
        r_att.status_code == 403 and
        r_anon.status_code == 401
    )
    record("Role Check", f"Access {ep_label} (Admin/Org 200, Vendor 403, Attendee 403, Anon 401)", "Admin/Org 200, Vendor/Attendee 403, Anon 401", f"adm={r_adm.status_code}, org={r_org.status_code}, ven={r_ven.status_code}, att={r_att.status_code}, anon={r_anon.status_code}", p_check)

# POST /api/optimization/recommend
rec_payload = {
    "date": days_from_today(10),
    "start_time": "10:00",
    "end_time": "12:00",
    "expected_attendees": 50
}
r_adm_rec = client.post("/api/optimization/recommend", json=rec_payload, headers=admin_headers)
r_org_rec = client.post("/api/optimization/recommend", json=rec_payload, headers=org_headers)
r_ven_rec = client.post("/api/optimization/recommend", json=rec_payload, headers=vendor_headers)
r_att_rec = client.post("/api/optimization/recommend", json=rec_payload, headers=att_headers)
r_anon_rec = client.post("/api/optimization/recommend", json=rec_payload)
p_check_rec = (
    r_adm_rec.status_code == 200 and
    r_org_rec.status_code == 200 and
    r_ven_rec.status_code == 403 and
    r_att_rec.status_code == 403 and
    r_anon_rec.status_code == 401
)
record("Role Check", "Access POST /api/optimization/recommend (Admin/Org 200, Vendor 403, Attendee 403, Anon 401)", "Admin/Org 200, Vendor/Attendee 403, Anon 401", f"adm={r_adm_rec.status_code}, org={r_org_rec.status_code}, ven={r_ven_rec.status_code}, att={r_att_rec.status_code}, anon={r_anon_rec.status_code}", p_check_rec)

# Milestone 4 - Forecasting Endpoints (Admin & Org 200, Vendor 403, Attendee 403, Anon 401)
forecast_get_endpoints = [
    ("/api/forecast/summary", "GET /api/forecast/summary"),
    ("/api/forecast/attendance", "GET /api/forecast/attendance"),
    ("/api/forecast/events", "GET /api/forecast/events"),
    ("/api/forecast/resources", "GET /api/forecast/resources"),
    ("/api/forecast/integrations", "GET /api/forecast/integrations"),
]

for ep_path, ep_label in forecast_get_endpoints:
    r_adm = client.get(ep_path, headers=admin_headers)
    r_org = client.get(ep_path, headers=org_headers)
    r_ven = client.get(ep_path, headers=vendor_headers)
    r_att = client.get(ep_path, headers=att_headers)
    r_anon = client.get(ep_path)

    p_check = (
        r_adm.status_code == 200 and
        r_org.status_code == 200 and
        r_ven.status_code == 403 and
        r_att.status_code == 403 and
        r_anon.status_code == 401
    )
    record("Role Check", f"Access {ep_label} (Admin/Org 200, Vendor 403, Attendee 403, Anon 401)", "Admin/Org 200, Vendor/Attendee 403, Anon 401", f"adm={r_adm.status_code}, org={r_org.status_code}, ven={r_ven.status_code}, att={r_att.status_code}, anon={r_anon.status_code}", p_check)

# POST /api/forecast/run
r_adm_fc = client.post("/api/forecast/run", json={"months": 6}, headers=admin_headers)
r_org_fc = client.post("/api/forecast/run", json={"months": 6}, headers=org_headers)
r_ven_fc = client.post("/api/forecast/run", json={"months": 6}, headers=vendor_headers)
r_att_fc = client.post("/api/forecast/run", json={"months": 6}, headers=att_headers)
r_anon_fc = client.post("/api/forecast/run", json={"months": 6})
p_check_fc = (
    r_adm_fc.status_code == 200 and
    r_org_fc.status_code == 200 and
    r_ven_fc.status_code == 403 and
    r_att_fc.status_code == 403 and
    r_anon_fc.status_code == 401
)
record("Role Check", "Access POST /api/forecast/run (Admin/Org 200, Vendor 403, Attendee 403, Anon 401)", "Admin/Org 200, Vendor/Attendee 403, Anon 401", f"adm={r_adm_fc.status_code}, org={r_org_fc.status_code}, ven={r_ven_fc.status_code}, att={r_att_fc.status_code}, anon={r_anon_fc.status_code}", p_check_fc)

# Milestone 4 - System Test Results Endpoint (Admin 200, Org 403, Vendor 403, Attendee 403, Anon 401)
r_adm_sys = client.get("/api/system/test-results", headers=admin_headers)
r_org_sys = client.get("/api/system/test-results", headers=org_headers)
r_ven_sys = client.get("/api/system/test-results", headers=vendor_headers)
r_att_sys = client.get("/api/system/test-results", headers=att_headers)
r_anon_sys = client.get("/api/system/test-results")
p_check_sys = (
    r_adm_sys.status_code == 200 and
    r_org_sys.status_code == 403 and
    r_ven_sys.status_code == 403 and
    r_att_sys.status_code == 403 and
    r_anon_sys.status_code == 401
)
record("Role Check", "Access GET /api/system/test-results (Admin 200, Org 403, Vendor 403, Attendee 403, Anon 401)", "Admin 200, Org/Vendor/Attendee 403, Anon 401", f"adm={r_adm_sys.status_code}, org={r_org_sys.status_code}, ven={r_ven_sys.status_code}, att={r_att_sys.status_code}, anon={r_anon_sys.status_code}", p_check_sys)


print("=" * 60)
passed_count = sum(1 for r in results if r["result"] == "PASS")
total_count = len(results)
print(f"RBAC PERMISSION TESTS COMPLETE: {passed_count}/{total_count} PASSED")
print("=" * 60)

# Append results table to TEST_REPORT.md
report_md_path = os.path.join(os.path.dirname(__file__), "TEST_REPORT.md")
with open(report_md_path, "a", encoding="utf-8") as f:
    f.write("\n\n## Phase 1 RBAC Permission Matrix Test Results\n\n")
    f.write(f"Ran on: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    f.write("| # | Role | Action Tested | Expected | Actual | Result |\n")
    f.write("|---|---|---|---|---|---|\n")
    for r in results:
        f.write(f"| {r['num']:02d} | {r['role']} | {r['action']} | {r['expected']} | {r['actual']} | {r['result']} |\n")

print(f"Report appended to {report_md_path}")
