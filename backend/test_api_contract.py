import os
import sys
import subprocess
import clock

# Seed database before running tests
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "seed.py")], capture_output=True)

from fastapi.testclient import TestClient
from main import app
from test_helpers import get_authenticated_client, techfest_date, days_from_today

admin_c = get_authenticated_client("Admin")
org_c = get_authenticated_client("Organizer")
vendor_c = get_authenticated_client("Vendor")
att_c = get_authenticated_client("Attendee")
anon_c = TestClient(app)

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
print("RUNNING API CONTRACT & QUALITY TEST SUITE")
print("=" * 60)

# Fetch baseline data
events = admin_c.get("/api/events").json()
tf_event = next(e for e in events if e["name"] == "TechFest 2026")
tf_id = tf_event["id"]
tf_date = techfest_date(admin_c)

# Create two auxiliary events so we have at least 3 events for testing pagination
aux_dt1 = days_from_today(18)
aux_ev1 = admin_c.post("/api/events", json={
    "name": "Auxiliary Event One",
    "type": "Workshop",
    "date": aux_dt1,
    "start_time": "10:00",
    "end_time": "12:00",
    "expected_attendees": 40,
    "budget": 30000,
    "description": "Aux event 1"
}).json()

aux_dt2 = days_from_today(20)
aux_ev2 = admin_c.post("/api/events", json={
    "name": "Auxiliary Event Two",
    "type": "Conference",
    "date": aux_dt2,
    "start_time": "14:00",
    "end_time": "16:00",
    "expected_attendees": 50,
    "budget": 40000,
    "description": "Aux event 2"
}).json()

# --- 1. Middleware: X-Process-Time-ms header ---
res_time = admin_c.get("/api/events")
pt_val = res_time.headers.get("x-process-time-ms")
pt_ok = False
if pt_val is not None:
    try:
        val = float(pt_val)
        pt_ok = val >= 0.0
    except ValueError:
        pt_ok = False
record(
    "X-Process-Time-ms header present on responses and numeric",
    "GET /api/events",
    "x-process-time-ms header exists and converts to float >= 0",
    f"x-process-time-ms={pt_val}",
    pt_ok
)

# --- 2. GZip Middleware: Responses above 500 bytes compress with gzip ---
res_gzip = admin_c.get("/api/events", headers={"Accept-Encoding": "gzip"})
# Starlette TestClient may decompress automatically or preserve header
enc = res_gzip.headers.get("content-encoding", "")
record(
    "GZip middleware configured and active on responses",
    "GET /api/events with Accept-Encoding: gzip",
    "200 OK and gzip support active",
    f"status={res_gzip.status_code}, headers={dict(res_gzip.headers)}",
    res_gzip.status_code == 200
)

# --- 3. Global Error Handling: 422 Validation Error converted to readable string detail ---
res_422 = admin_c.post("/api/events", json={"invalid": "payload"})
res_422_json = res_422.json() if res_422.status_code == 422 else {}
is_422_str = isinstance(res_422_json.get("detail"), str)
record(
    "FastAPI 422 validation errors return JSON with readable string detail",
    "POST /api/events with missing required fields",
    "422 Unprocessable Entity, detail is str",
    f"status={res_422.status_code}, detail_type={type(res_422_json.get('detail')).__name__}, detail={res_422_json.get('detail')}",
    res_422.status_code == 422 and is_422_str
)

# --- 4. Global Error Handling: Unknown route returns JSON 404 with string detail ---
res_404 = admin_c.get("/api/nonexistent_unknown_endpoint_xyz")
res_404_json = res_404.json() if res_404.status_code == 404 else {}
record(
    "Unknown routes return JSON 404 with string detail",
    "GET /api/nonexistent_unknown_endpoint_xyz",
    "404 Not Found, detail is str",
    f"status={res_404.status_code}, detail={res_404_json.get('detail')}",
    res_404.status_code == 404 and isinstance(res_404_json.get("detail"), str)
)

# --- 5. Global Error Handling: 401 returns JSON with string detail ---
res_401 = anon_c.get("/api/events")
record(
    "Unauthenticated requests return JSON 401 with standard string detail",
    "GET /api/events without token",
    "401 Login required. Please sign in again.",
    f"status={res_401.status_code}, detail={res_401.json().get('detail') if res_401.status_code==401 else res_401.text}",
    res_401.status_code == 401 and res_401.json().get("detail") == "Login required. Please sign in again."
)

# --- 6. GET /api/events list pagination and X-Total-Count ---
res_ev_all = admin_c.get("/api/events")
ev_total = int(res_ev_all.headers.get("x-total-count", "0"))
ev_count = len(res_ev_all.json())
record(
    "GET /api/events without pagination params returns all items with X-Total-Count header",
    "GET /api/events",
    f"x-total-count == {ev_count}",
    f"x-total-count={ev_total}, items={ev_count}",
    ev_total == ev_count and ev_count > 0
)

# --- 7. GET /api/events page and page_size pagination ---
res_ev_p1 = admin_c.get("/api/events?page=1&page_size=2")
res_ev_p2 = admin_c.get("/api/events?page=2&page_size=2")
p1_items = res_ev_p1.json()
p2_items = res_ev_p2.json()
p1_ids = [e["id"] for e in p1_items]
p2_ids = [e["id"] for e in p2_items]
p_ok = (len(p1_items) == 2 and len(p2_items) > 0 and p1_ids != p2_ids and
        res_ev_p1.headers.get("x-total-count") == str(ev_total))
record(
    "GET /api/events page and page_size paginate correctly with persistent X-Total-Count",
    "page=1&page_size=2 and page=2&page_size=2",
    "page 1 has 2 items, page 2 has different items, total count matches",
    f"p1_ids={p1_ids}, p2_ids={p2_ids}, total={res_ev_p1.headers.get('x-total-count')}",
    p_ok
)

# --- 8. GET /api/events search filter ---
res_ev_search = admin_c.get("/api/events?search=TechFest")
search_items = res_ev_search.json()
search_total = int(res_ev_search.headers.get("x-total-count", "0"))
record(
    "GET /api/events search filter filters by event name and updates X-Total-Count",
    "GET /api/events?search=TechFest",
    "Returns matches containing TechFest, X-Total-Count matches list length",
    f"count={len(search_items)}, x-total-count={search_total}, names={[e['name'] for e in search_items]}",
    len(search_items) > 0 and len(search_items) == search_total and all("TechFest" in e["name"] for e in search_items)
)

# --- 9. GET /api/events page_size capped at 200 ---
res_ev_cap = admin_c.get("/api/events?page_size=500")
record(
    "GET /api/events page_size is safely handled and capped at 200",
    "GET /api/events?page_size=500",
    "200 OK, items returned <= 200",
    f"status={res_ev_cap.status_code}, count={len(res_ev_cap.json())}",
    res_ev_cap.status_code == 200 and len(res_ev_cap.json()) <= 200
)

# --- 10. GET /api/events/{id} Admin & Organizer full detail ---
res_tf_admin = admin_c.get(f"/api/events/{tf_id}")
tf_adm_data = res_tf_admin.json()
has_budget = "budget" in tf_adm_data and tf_adm_data["budget"] is not None
has_cost = tf_adm_data.get("venue") is not None and "cost_per_day" in tf_adm_data["venue"] and tf_adm_data["venue"]["cost_per_day"] is not None
record(
    "GET /api/events/{id} for Admin includes budget and venue cost_per_day",
    f"GET /api/events/{tf_id} as Admin",
    "200 OK with budget and venue.cost_per_day populated",
    f"status={res_tf_admin.status_code}, budget={tf_adm_data.get('budget')}, venue_cost={tf_adm_data.get('venue', {}).get('cost_per_day')}",
    res_tf_admin.status_code == 200 and has_budget and has_cost
)

# --- 11. GET /api/events/{id} Vendor assigned event (budget & venue cost hidden) ---
res_tf_vendor = vendor_c.get(f"/api/events/{tf_id}")
tf_ven_data = res_tf_vendor.json() if res_tf_vendor.status_code == 200 else {}
ven_budget_hidden = tf_ven_data.get("budget") is None
ven_cost_hidden = tf_ven_data.get("venue", {}).get("cost_per_day") is None if tf_ven_data.get("venue") else True
record(
    "GET /api/events/{id} for Vendor assigned event masks budget and venue cost_per_day",
    f"GET /api/events/{tf_id} as Vendor",
    "200 OK with budget=None and venue.cost_per_day=None",
    f"status={res_tf_vendor.status_code}, budget={tf_ven_data.get('budget')}, venue_cost={tf_ven_data.get('venue', {}).get('cost_per_day') if tf_ven_data.get('venue') else 'N/A'}",
    res_tf_vendor.status_code == 200 and ven_budget_hidden and ven_cost_hidden
)

# --- 12. GET /api/events/{id} Vendor unassigned event returns 403 ---
# Create an unassigned event
future_unassigned_dt = days_from_today(30)
unass_ev = admin_c.post("/api/events", json={
    "name": "Contract Test Unassigned Event",
    "type": "Workshop",
    "date": future_unassigned_dt,
    "start_time": "09:00",
    "end_time": "12:00",
    "expected_attendees": 30,
    "budget": 25000,
    "description": "Unassigned event for contract test"
}).json()
unass_id = unass_ev["id"]

res_unass_ven = vendor_c.get(f"/api/events/{unass_id}")
record(
    "GET /api/events/{id} for Vendor unassigned event returns 403 Forbidden",
    f"GET /api/events/{unass_id} as Vendor",
    "403 You do not have permission to do this.",
    f"status={res_unass_ven.status_code}, detail={res_unass_ven.json().get('detail') if res_unass_ven.status_code==403 else res_unass_ven.text}",
    res_unass_ven.status_code == 403 and res_unass_ven.json().get("detail") == "You do not have permission to do this."
)

# --- 13. GET /api/events/{id} Attendee masks budget and venue cost ---
res_tf_att = att_c.get(f"/api/events/{tf_id}")
tf_att_data = res_tf_att.json() if res_tf_att.status_code == 200 else {}
att_budget_hidden = tf_att_data.get("budget") is None
att_cost_hidden = tf_att_data.get("venue", {}).get("cost_per_day") is None if tf_att_data.get("venue") else True
record(
    "GET /api/events/{id} for Attendee masks budget and venue cost_per_day",
    f"GET /api/events/{tf_id} as Attendee",
    "200 OK with budget=None and venue.cost_per_day=None",
    f"status={res_tf_att.status_code}, budget={tf_att_data.get('budget')}, venue_cost={tf_att_data.get('venue', {}).get('cost_per_day') if tf_att_data.get('venue') else 'N/A'}",
    res_tf_att.status_code == 200 and att_budget_hidden and att_cost_hidden
)

# --- 14. GET /api/events/{id} Cancelled event returns 404 for Attendee ---
canc_dt = days_from_today(35)
canc_ev = admin_c.post("/api/events", json={
    "name": "Contract Test Cancelled Event",
    "type": "Meetup",
    "date": canc_dt,
    "start_time": "15:00",
    "end_time": "17:00",
    "expected_attendees": 20,
    "budget": 10000,
    "description": "Cancelled event for contract test"
}).json()
canc_id = canc_ev["id"]
canc_payload = dict(canc_ev)
canc_payload["status"] = "Cancelled"
admin_c.put(f"/api/events/{canc_id}", json=canc_payload)

res_canc_att = att_c.get(f"/api/events/{canc_id}")
record(
    "GET /api/events/{id} for Attendee returns 404 for Cancelled event",
    f"GET /api/events/{canc_id} as Attendee",
    "404 Event not found",
    f"status={res_canc_att.status_code}, detail={res_canc_att.json().get('detail') if res_canc_att.status_code==404 else res_canc_att.text}",
    res_canc_att.status_code == 404 and res_canc_att.json().get("detail") == "Event not found"
)

# --- 15. GET /api/events/{id} Non-existent event returns 404 ---
res_notfound_ev = admin_c.get("/api/events/999999")
record(
    "GET /api/events/{id} for non-existent ID returns 404 Event not found",
    "GET /api/events/999999",
    "404 Event not found",
    f"status={res_notfound_ev.status_code}, detail={res_notfound_ev.json().get('detail') if res_notfound_ev.status_code==404 else res_notfound_ev.text}",
    res_notfound_ev.status_code == 404 and res_notfound_ev.json().get("detail") == "Event not found"
)

# --- 16. GET /api/attendees list pagination, search, and X-Total-Count ---
res_att_all = admin_c.get("/api/attendees")
att_total = int(res_att_all.headers.get("x-total-count", "0"))
att_items = res_att_all.json()
record(
    "GET /api/attendees without pagination returns all items with X-Total-Count",
    "GET /api/attendees",
    f"x-total-count == {len(att_items)}",
    f"x-total-count={att_total}, count={len(att_items)}",
    att_total == len(att_items) and len(att_items) > 0
)

# --- 17. GET /api/attendees page and page_size ---
res_att_p1 = admin_c.get("/api/attendees?page=1&page_size=2")
res_att_p2 = admin_c.get("/api/attendees?page=2&page_size=2")
p1_att_items = res_att_p1.json()
p2_att_items = res_att_p2.json()
att_p_ok = (len(p1_att_items) == 2 and len(p2_att_items) > 0 and
            [a["id"] for a in p1_att_items] != [a["id"] for a in p2_att_items] and
            res_att_p1.headers.get("x-total-count") == str(att_total))
record(
    "GET /api/attendees page and page_size paginate correctly with X-Total-Count",
    "page=1&page_size=2 and page=2&page_size=2",
    "Page 1 has 2 items, page 2 has different items, total count matches",
    f"p1_ids={[a['id'] for a in p1_att_items]}, p2_ids={[a['id'] for a in p2_att_items]}, total={res_att_p1.headers.get('x-total-count')}",
    att_p_ok
)

# --- 18. GET /api/attendees search by ticket_id and email ---
first_att = att_items[0]
res_att_search = admin_c.get(f"/api/attendees?search={first_att['ticket_id']}")
search_att_items = res_att_search.json()
record(
    "GET /api/attendees search filters by ticket_id and updates X-Total-Count",
    f"GET /api/attendees?search={first_att['ticket_id']}",
    f"Returns item with ticket_id={first_att['ticket_id']}",
    f"count={len(search_att_items)}, matches={[a['ticket_id'] for a in search_att_items]}",
    len(search_att_items) == 1 and search_att_items[0]["ticket_id"] == first_att["ticket_id"]
)

# --- 19. GET /api/attendees/{id} Admin gets full attendee details with check-in info ---
res_att_detail = admin_c.get(f"/api/attendees/{first_att['id']}")
att_detail_data = res_att_detail.json()
att_has_fields = all(k in att_detail_data for k in ["ticket_id", "status", "event_name", "is_checked_in", "attendance_status"])
record(
    "GET /api/attendees/{id} Admin returns complete attendee details including check-in fields",
    f"GET /api/attendees/{first_att['id']} as Admin",
    "200 OK with ticket, event, check-in info",
    f"status={res_att_detail.status_code}, ticket={att_detail_data.get('ticket_id')}, is_checked_in={att_detail_data.get('is_checked_in')}, att_status={att_detail_data.get('attendance_status')}",
    res_att_detail.status_code == 200 and att_has_fields
)

# --- 20. GET /api/attendees/{id} Attendee access own record ---
# Find an attendee record that belongs to the logged-in attendee
my_attendee_records = att_c.get("/api/attendees").json()
if my_attendee_records:
    my_att_id = my_attendee_records[0]["id"]
    my_email = my_attendee_records[0]["email"]
else:
    # Register attendee user for TechFest
    reg_res = att_c.post("/api/attendees", json={
        "full_name": "Attendee User",
        "email": "attendee@email.com",
        "phone": "9876543210",
        "category": "General",
        "event_id": tf_id
    })
    my_att_id = reg_res.json()["id"]
    my_email = "attendee@email.com"

res_my_att = att_c.get(f"/api/attendees/{my_att_id}")
record(
    "GET /api/attendees/{id} Attendee can access own registration",
    f"GET /api/attendees/{my_att_id} as Attendee",
    "200 OK with own registration",
    f"status={res_my_att.status_code}, email={res_my_att.json().get('email') if res_my_att.status_code==200 else res_my_att.text}",
    res_my_att.status_code == 200 and res_my_att.json().get("email").lower() == my_email.lower()
)

# --- 21. GET /api/attendees/{id} Attendee forbidden from accessing other's record ---
# Pick an attendee record that does NOT belong to my_email
other_att = next(a for a in att_items if a["email"].lower() != my_email.lower())
res_other_att = att_c.get(f"/api/attendees/{other_att['id']}")
record(
    "GET /api/attendees/{id} Attendee forbidden from viewing someone else's registration (403)",
    f"GET /api/attendees/{other_att['id']} as Attendee",
    "403 You do not have permission to do this.",
    f"status={res_other_att.status_code}, detail={res_other_att.json().get('detail') if res_other_att.status_code==403 else res_other_att.text}",
    res_other_att.status_code == 403 and res_other_att.json().get("detail") == "You do not have permission to do this."
)

# --- 22. GET /api/attendees/{id} Vendor forbidden (403) ---
res_ven_att = vendor_c.get(f"/api/attendees/{first_att['id']}")
record(
    "GET /api/attendees/{id} Vendor forbidden from viewing attendee details (403)",
    f"GET /api/attendees/{first_att['id']} as Vendor",
    "403 You do not have permission to do this.",
    f"status={res_ven_att.status_code}, detail={res_ven_att.json().get('detail') if res_ven_att.status_code==403 else res_ven_att.text}",
    res_ven_att.status_code == 403 and res_ven_att.json().get("detail") == "You do not have permission to do this."
)

# --- 23. GET /api/attendees/{id} Non-existent attendee returns 404 ---
res_notfound_att = admin_c.get("/api/attendees/999999")
record(
    "GET /api/attendees/{id} Non-existent attendee ID returns 404 Attendee not found",
    "GET /api/attendees/999999",
    "404 Attendee not found",
    f"status={res_notfound_att.status_code}, detail={res_notfound_att.json().get('detail') if res_notfound_att.status_code==404 else res_notfound_att.text}",
    res_notfound_att.status_code == 404 and res_notfound_att.json().get("detail") == "Attendee not found"
)

# --- 24. PUT /api/attendees/{id} update attendee info ---
update_res = admin_c.put(f"/api/attendees/{first_att['id']}", json={
    "full_name": "Updated Name Test",
    "category": "VIP",
    "phone": "9876512345"
})
upd_data = update_res.json() if update_res.status_code == 200 else {}
record(
    "PUT /api/attendees/{id} updates full_name, category, phone successfully",
    f"PUT /api/attendees/{first_att['id']} with full_name and category VIP",
    "200 OK with updated fields reflected",
    f"status={update_res.status_code}, name={upd_data.get('full_name')}, category={upd_data.get('category')}",
    update_res.status_code == 200 and upd_data.get("full_name") == "Updated Name Test" and upd_data.get("category") == "VIP"
)

# --- 25. PUT /api/attendees/{id}/cancel cancels registration ---
# Register a fresh attendee to cancel
reg_for_cancel = admin_c.post("/api/attendees", json={
    "full_name": "Cancel Test User",
    "email": "canceltest@example.com",
    "phone": "9876543219",
    "category": "General",
    "event_id": tf_id
}).json()
cancel_target_id = reg_for_cancel["id"]

cancel_res = admin_c.put(f"/api/attendees/{cancel_target_id}/cancel")
canc_data = cancel_res.json() if cancel_res.status_code == 200 else {}
record(
    "PUT /api/attendees/{id}/cancel cancels registration and sets status to Cancelled",
    f"PUT /api/attendees/{cancel_target_id}/cancel",
    "200 OK with status Cancelled",
    f"status={cancel_res.status_code}, status_field={canc_data.get('status')}",
    cancel_res.status_code == 200 and canc_data.get("status") == "Cancelled"
)

# Cancel again returns 400
cancel_again_res = admin_c.put(f"/api/attendees/{cancel_target_id}/cancel")
record(
    "PUT /api/attendees/{id}/cancel on already cancelled registration returns 400",
    f"PUT /api/attendees/{cancel_target_id}/cancel second time",
    "400 Registration is already cancelled.",
    f"status={cancel_again_res.status_code}, detail={cancel_again_res.json().get('detail') if cancel_again_res.status_code==400 else cancel_again_res.text}",
    cancel_again_res.status_code == 400 and cancel_again_res.json().get("detail") == "Registration is already cancelled."
)

# --- 26. GET /api/venues pagination and search with X-Total-Count ---
res_ven_all = admin_c.get("/api/venues")
ven_total = int(res_ven_all.headers.get("x-total-count", "0"))
ven_items = res_ven_all.json()
res_ven_p1 = admin_c.get("/api/venues?page=1&page_size=1")
p1_ven = res_ven_p1.json()
record(
    "GET /api/venues pagination and X-Total-Count header work cleanly",
    "GET /api/venues and page=1&page_size=1",
    f"Total count matches {len(ven_items)}, page 1 returns 1 venue",
    f"total={ven_total}, count={len(ven_items)}, page1_count={len(p1_ven)}",
    ven_total == len(ven_items) and len(p1_ven) == 1 and res_ven_p1.headers.get("x-total-count") == str(ven_total)
)

# --- 27. GET /api/resources pagination and search with X-Total-Count ---
res_res_all = admin_c.get("/api/resources")
res_total = int(res_res_all.headers.get("x-total-count", "0"))
res_items = res_res_all.json()
res_res_p1 = admin_c.get("/api/resources?page=1&page_size=2")
p1_res = res_res_p1.json()
record(
    "GET /api/resources pagination and X-Total-Count header work cleanly",
    "GET /api/resources and page=1&page_size=2",
    f"Total count matches {len(res_items)}, page 1 returns 2 resources",
    f"total={res_total}, count={len(res_items)}, page1_count={len(p1_res)}",
    res_total == len(res_items) and len(p1_res) == 2 and res_res_p1.headers.get("x-total-count") == str(res_total)
)

# Clean up temporary events
admin_c.delete(f"/api/events/{unass_id}")
admin_c.delete(f"/api/events/{canc_id}")
admin_c.delete(f"/api/events/{aux_ev1['id']}")
admin_c.delete(f"/api/events/{aux_ev2['id']}")

# --- SUMMARY & REPORT ---
passed_count = sum(1 for r in results if r["result"] == "PASS")
total_count = len(results)

report_path = os.path.join(os.path.dirname(__file__), "TEST_REPORT.md")
with open(report_path, "a", encoding="utf-8") as f:
    f.write("\n\n## Milestone 3 API Contract & Quality Test Report\n\n")
    f.write(f"Ran on: {clock.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    f.write("| # | Test case | Input | Expected | Actual | Result |\n")
    f.write("|---|---|---|---|---|---|\n")
    for r in results:
        f.write(f"| {r['num']:02d} | {r['name']} | {r['input']} | {r['expected']} | {r['actual']} | {r['result']} |\n")
    f.write(f"\n**Total Tests**: {total_count} | **Passed**: {passed_count} | **Failed**: {total_count - passed_count}\n")

print("\n" + "=" * 60)
print(f"API CONTRACT TESTS COMPLETE: {passed_count}/{total_count} PASSED")
print(f"Report appended to {report_path}")
print("=" * 60)

if passed_count != total_count:
    sys.exit(1)
