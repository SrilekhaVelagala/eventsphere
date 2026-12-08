import os
import sys
import datetime
import subprocess
import clock

# Ensure seed runs first
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "seed.py")], capture_output=True)

from fastapi.testclient import TestClient
from main import app
from test_helpers import get_authenticated_client
from database import SessionLocal
import models

client = get_authenticated_client("Admin")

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
print("RUNNING MILESTONE 2 TEST SUITE")
print("=" * 60)

today = clock.today()
future_date = (today + datetime.timedelta(days=10)).isoformat()
past_date = (today - datetime.timedelta(days=10)).isoformat()

# Setup helper event in DB for tests
db = SessionLocal()
future_event = models.Event(
    name="Future Tech Conference",
    type="Conference",
    date=future_date,
    start_time="10:00",
    end_time="13:00",
    expected_attendees=2,
    budget=20000.0,
    status="Planned",
    venue_id=2  # Seminar Hall A (capacity 200)
)
db.add(future_event)

# Insert past event directly into DB as instructed
past_event = models.Event(
    name="Past Tech Meetup",
    type="Workshop",
    date=past_date,
    start_time="10:00",
    end_time="13:00",
    expected_attendees=100,
    budget=5000.0,
    status="Completed",
    venue_id=2
)
db.add(past_event)

# Small capacity venue & event to test event full
tiny_venue = models.Venue(
    name="Tiny Pod Room",
    location="Chennai",
    capacity=2,
    cost_per_day=1000.0,
    availability="Available"
)
db.add(tiny_venue)
db.commit()
db.refresh(future_event)
db.refresh(past_event)
db.refresh(tiny_venue)

full_event = models.Event(
    name="Exclusive VIP Roundtable",
    type="Seminar",
    date=future_date,
    start_time="14:00",
    end_time="16:00",
    expected_attendees=2,
    budget=10000.0,
    status="Planned",
    venue_id=tiny_venue.id
)
db.add(full_event)
db.commit()
db.refresh(full_event)

future_event_id = int(future_event.id)
future_event_name = str(future_event.name)
future_event_type = str(future_event.type)
future_event_venue_id = int(future_event.venue_id)
future_event_att = int(future_event.expected_attendees)
future_event_budget = float(future_event.budget)
future_event_status = str(future_event.status)

past_event_id = int(past_event.id)
full_event_id = int(full_event.id)
db.close()


# --- CASE 1: valid registration gets EVT ticket ---
payload_valid = {
    "full_name": "Rohan Gupta",
    "email": "rohan.gupta@example.com",
    "phone": "9876543210",
    "category": "General",
    "event_id": future_event_id
}
res = client.post("/api/attendees", json=payload_valid)
data = res.json()
passed = res.status_code == 201 and "ticket_id" in data and data["ticket_id"].startswith("EVT")
record("valid registration gets EVT ticket", payload_valid, "201 Created with ticket_id starting with EVT", f"{res.status_code} {data.get('ticket_id')}", passed)
valid_ticket = data.get("ticket_id")
rohan_id = data.get("id")


# --- CASE 2: empty name ---
payload = {
    "full_name": " ",
    "email": "test@example.com",
    "phone": "9876543210",
    "category": "General",
    "event_id": future_event_id
}
res = client.post("/api/attendees", json=payload)
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "Full name is required."
record("empty name", payload, "400 Full name is required.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 3: bad email ---
payload = {
    "full_name": "John Doe",
    "email": "notanemail",
    "phone": "9876543210",
    "category": "General",
    "event_id": future_event_id
}
res = client.post("/api/attendees", json=payload)
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "Enter a valid email address."
record("bad email", payload, "400 Enter a valid email address.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 4: bad phone ---
payload = {
    "full_name": "John Doe",
    "email": "john@example.com",
    "phone": "12345",
    "category": "General",
    "event_id": future_event_id
}
res = client.post("/api/attendees", json=payload)
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "Enter a valid 10-digit phone number."
record("bad phone", payload, "400 Enter a valid 10-digit phone number.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 5: invalid category ---
payload = {
    "full_name": "John Doe",
    "email": "john@example.com",
    "phone": "9876543210",
    "category": "RandomCategory",
    "event_id": future_event_id
}
res = client.post("/api/attendees", json=payload)
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "Select a valid attendee category."
record("invalid category", payload, "400 Select a valid attendee category.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 6: duplicate registration ---
payload = {
    "full_name": "Rohan Gupta Duplicate",
    "email": "rohan.gupta@example.com",
    "phone": "9876543210",
    "category": "VIP",
    "event_id": future_event_id
}
res = client.post("/api/attendees", json=payload)
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "This email is already registered for this event."
record("duplicate registration", payload, "400 This email is already registered for this event.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 7: event full ---
# full_event has capacity 2. Register 2 attendees, then 3rd should fail.
r1 = client.post("/api/attendees", json={"full_name": "User One", "email": "user1@full.com", "phone": "9876543210", "category": "General", "event_id": full_event_id})
r2 = client.post("/api/attendees", json={"full_name": "User Two", "email": "user2@full.com", "phone": "9876543210", "category": "General", "event_id": full_event_id})
payload_over = {"full_name": "User Three", "email": "user3@full.com", "phone": "9876543210", "category": "General", "event_id": full_event_id}
res = client.post("/api/attendees", json=payload_over)
data = res.json()
u1_id = r1.json().get("id")
r_cancel = client.put(f"/api/attendees/{u1_id}/cancel")
r_sum = client.get(f"/api/events/{full_event_id}/summary")
seats_left = r_sum.json().get("seats_left")
r3 = client.post("/api/attendees", json=payload_over)

passed = (
    res.status_code == 400
    and data.get("detail") == "Event is full. No more attendees can register."
    and r_cancel.status_code == 200
    and seats_left == 1
    and r3.status_code == 201
)
record("event full and seats left updates on cancel", payload_over, "400 Event is full -> cancel one -> seats_left=1 -> 3rd registers 201", f"{res.status_code} {data.get('detail')} cancel={r_cancel.status_code} seats_left={seats_left} r3={r3.status_code}", passed)


# --- CASE 8: past event closed ---
payload_past = {
    "full_name": "Late Comers",
    "email": "late@example.com",
    "phone": "9876543210",
    "category": "General",
    "event_id": past_event_id
}
res = client.post("/api/attendees", json=payload_past)
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "Registration closed: this event has already taken place."
record("past event closed", payload_past, "400 Registration closed: this event has already taken place.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 9: verify valid ticket ---
res = client.get(f"/api/tickets/verify/{valid_ticket}")
data = res.json()
passed = res.status_code == 200 and data.get("valid") is True and "Ticket Valid" in data.get("message", "")
record("verify valid ticket", f"GET /api/tickets/verify/{valid_ticket}", "200 valid=True with ticket details", f"{res.status_code} valid={data.get('valid')}", passed)


# --- CASE 10: verify unknown ticket ---
res = client.get("/api/tickets/verify/EVT99999")
data = res.json()
passed = res.status_code == 404 and data.get("detail") == "Invalid ticket. No registration found for this ID."
record("verify unknown ticket", "GET /api/tickets/verify/EVT99999", "404 Invalid ticket. No registration found for this ID.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 11: verify cancelled ticket ---
# Cancel a registration and verify ticket
cancel_att = client.post("/api/attendees", json={"full_name": "Cancel Me", "email": "cancelme@example.com", "phone": "9876543210", "category": "General", "event_id": future_event_id}).json()
client.put(f"/api/attendees/{cancel_att['id']}/cancel")
res = client.get(f"/api/tickets/verify/{cancel_att['ticket_id']}")
data = res.json()
passed = res.status_code == 200 and data.get("valid") is False and "Ticket cancelled" in data.get("message", "")
record("verify cancelled ticket", f"GET /api/tickets/verify/{cancel_att['ticket_id']}", "200 valid=False Ticket cancelled.", f"{res.status_code} valid={data.get('valid')}, {data.get('message')}", passed)


# --- CASE 12: check-in success ---
res = client.post("/api/attendance/check-in", json={"ticket_id": valid_ticket})
data = res.json()
passed = res.status_code == 201 and data.get("status") == "Present" and data.get("ticket_id") == valid_ticket
record("check-in success", f"POST /api/attendance/check-in ticket_id={valid_ticket}", "201 Created status=Present", f"{res.status_code} {data.get('status')}", passed)


# --- CASE 13: duplicate check-in (409 with previous time) ---
res = client.post("/api/attendance/check-in", json={"ticket_id": valid_ticket})
data = res.json()
passed = res.status_code == 409 and (data.get("detail") == "Already Checked In" or "Already Checked In" in str(data)) and "previous_check_in" in data
record("duplicate check-in (409 with previous time)", f"POST /api/attendance/check-in ticket_id={valid_ticket}", "409 detail=Already Checked In with previous_check_in", f"{res.status_code} detail={data.get('detail')}, prev={data.get('previous_check_in')}", passed)


# --- CASE 14: check-in with cancelled ticket ---
res = client.post("/api/attendance/check-in", json={"ticket_id": cancel_att["ticket_id"]})
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "Registration cancelled. This ticket is no longer valid."
record("check-in with cancelled ticket", f"ticket_id={cancel_att['ticket_id']}", "400 Registration cancelled. This ticket is no longer valid.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 15: check-in with invalid ticket ---
res = client.post("/api/attendance/check-in", json={"ticket_id": "EVT99999"})
data = res.json()
passed = res.status_code == 404 and data.get("detail") == "Invalid ticket. No registration found for this ID."
record("check-in with invalid ticket", "ticket_id=EVT99999", "404 Invalid ticket. No registration found for this ID.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 16: cancel after check-in blocked ---
res = client.put(f"/api/attendees/{rohan_id}/cancel")
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "Cannot cancel: attendee has already checked in."
record("cancel after check-in blocked", f"PUT /api/attendees/{rohan_id}/cancel", "400 Cannot cancel: attendee has already checked in.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 17: stats numbers correct ---
res = client.get(f"/api/attendance/stats?event_id={future_event_id}")
data = res.json()
# future_event has Rohan (checked in), cancel_att (cancelled)
passed = (
    res.status_code == 200
    and data.get("total_registered") == 2
    and data.get("cancelled") == 1
    and data.get("active_registrations") == 1
    and data.get("checked_in") == 1
    and data.get("absent") == 0
    and data.get("attendance_rate") == 100.0
)
record("stats numbers correct", f"GET /api/attendance/stats?event_id={future_event_id}", "200 with total=2, canc=1, active=1, checked_in=1, absent=0, rate=100.0", f"{res.status_code} tot={data.get('total_registered')}, canc={data.get('cancelled')}, act={data.get('active_registrations')}, in={data.get('checked_in')}, abs={data.get('absent')}, rate={data.get('attendance_rate')}", passed)


# --- CASE 18: vendor created ---
new_vendor_payload = {
    "company_name": "Apex Sound Labs",
    "contact_person": "Vikram Seth",
    "email": "vikram@apexsound.com",
    "phone": "9876543210",
    "service_category": "Sound & Lighting",
    "status": "Active",
    "contract_status": "Active",
    "contract_start": today.isoformat(),
    "contract_end": (today + datetime.timedelta(days=180)).isoformat()
}
res = client.post("/api/vendors", json=new_vendor_payload)
data = res.json()
passed = res.status_code == 201 and data.get("company_name") == "Apex Sound Labs" and "id" in data
apex_id = data.get("id")
record("vendor created", new_vendor_payload, "201 Created vendor with id", f"{res.status_code} id={apex_id}", passed)


# --- CASE 19: vendor invalid email ---
bad_v_email = {
    "company_name": "Bad Vendor",
    "contact_person": "Bob",
    "email": "notanemail",
    "phone": "9876543210",
    "service_category": "Catering"
}
res = client.post("/api/vendors", json=bad_v_email)
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "Enter a valid email address."
record("vendor invalid email", bad_v_email, "400 Enter a valid email address.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 20: duplicate vendor email ---
dup_v_email = {
    "company_name": "Apex Duplicate",
    "contact_person": "Vikram S",
    "email": "vikram@apexsound.com",
    "phone": "9876543210",
    "service_category": "Sound & Lighting"
}
res = client.post("/api/vendors", json=dup_v_email)
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "A vendor with this email already exists."
record("duplicate vendor email", dup_v_email, "400 A vendor with this email already exists.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 21: assign vendor ---
assign_payload = {
    "event_id": future_event_id,
    "vendor_id": apex_id,
    "notes": "Sound system for main stage"
}
res = client.post("/api/vendors/assign", json=assign_payload)
data = res.json()
passed = res.status_code == 201 and data.get("vendor_id") == apex_id and data.get("event_id") == future_event_id
record("assign vendor", assign_payload, "201 Created assignment", f"{res.status_code} assign_id={data.get('id')}", passed)


# --- CASE 22: duplicate assignment ---
res = client.post("/api/vendors/assign", json=assign_payload)
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "This vendor is already assigned to this event."
record("duplicate assignment", assign_payload, "400 This vendor is already assigned to this event.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 23: Pending vendor blocked ---
# SecureFirst Security was seeded with status="Pending"
db = SessionLocal()
pending_v = db.query(models.Vendor).filter(models.Vendor.status == "Pending").first()
pending_v_id = pending_v.id
pending_v_status = pending_v.status
db.close()
res = client.post("/api/vendors/assign", json={"event_id": future_event_id, "vendor_id": pending_v_id})
data = res.json()
passed = res.status_code == 400 and f"Vendor is not approved yet (status: {pending_v_status})." == data.get("detail")
record("Pending vendor blocked", f"vendor_id={pending_v_id}", f"400 Vendor is not approved yet (status: {pending_v_status}).", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 24: expired contract blocked ---
# Create vendor with expired contract
db = SessionLocal()
expired_v = models.Vendor(
    company_name="Old Time Catering",
    contact_person="Walter",
    email="walter@oldtime.com",
    phone="9876543210",
    service_category="Catering",
    status="Active",
    contract_status="Expired",
    contract_end=(today - datetime.timedelta(days=5)).isoformat()
)
db.add(expired_v)
db.commit()
db.refresh(expired_v)
expired_v_id = expired_v.id
db.close()
res = client.post("/api/vendors/assign", json={"event_id": future_event_id, "vendor_id": expired_v_id})
data = res.json()
passed = res.status_code == 400 and data.get("detail") == "Vendor contract has expired. Renew it before assigning."
record("expired contract blocked", f"vendor_id={expired_v_id}", "400 Vendor contract has expired. Renew it before assigning.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 25: vendor time clash ---
# Create another event on future_date overlapping future_event (10:00 - 13:00)
db = SessionLocal()
clash_event = models.Event(
    name="Concurrent Workshop",
    type="Workshop",
    date=future_date,
    start_time="11:00",
    end_time="14:00",
    expected_attendees=50,
    budget=5000.0,
    status="Planned",
    venue_id=1  # Main Auditorium
)
db.add(clash_event)
db.commit()
db.refresh(clash_event)
clash_event_id = clash_event.id
db.close()
# Try assigning apex_id to clash_event
res = client.post("/api/vendors/assign", json={"event_id": clash_event_id, "vendor_id": apex_id})
data = res.json()
passed = res.status_code == 400 and f"Apex Sound Labs is already assigned to another event during this time." == data.get("detail")
record("vendor time clash", f"assign apex to overlapping event on {future_date} 11:00-14:00", "400 Apex Sound Labs is already assigned to another event during this time.", f"{res.status_code} {data.get('detail')}", passed)


# --- CASE 26: assignment notification created ---
# Check notifications for apex_id
res = client.get(f"/api/notifications?vendor_id={apex_id}")
data = res.json()
passed = res.status_code == 200 and len(data) > 0 and data[0]["type"] == "Assignment"
record("assignment notification created", f"GET /api/notifications?vendor_id={apex_id}", "200 with notification type Assignment", f"{res.status_code} count={len(data)} type={data[0]['type'] if data else None}", passed)


# --- CASE 27: schedule-change notification created ---
# Edit future_event time to 09:00 - 12:00
res = client.put(f"/api/events/{future_event_id}", json={
    "name": future_event_name,
    "type": future_event_type,
    "date": future_date,
    "start_time": "09:00",
    "end_time": "12:00",
    "expected_attendees": future_event_att,
    "budget": future_event_budget,
    "status": future_event_status,
    "venue_id": future_event_venue_id
})
# Check notification for apex_id
notifs = client.get(f"/api/notifications?vendor_id={apex_id}").json()
has_sched_notif = any(n["type"] == "Schedule Change" for n in notifs)
passed = res.status_code == 200 and has_sched_notif
record("schedule-change notification created", f"PUT /api/events/{future_event_id} with new time", "Notification with type Schedule Change created", f"has_sched_notif={has_sched_notif}", passed)


# --- CASE 28: event delete cascades ---
# Deleting future_event should delete its registrations, attendance records, vendor assignments
res = client.delete(f"/api/events/{future_event_id}")
db = SessionLocal()
remaining_att = db.query(models.Attendee).filter(models.Attendee.event_id == future_event_id).count()
remaining_assign = db.query(models.EventVendorAssignment).filter(models.EventVendorAssignment.event_id == future_event_id).count()
db.close()
passed = res.status_code == 204 and remaining_att == 0 and remaining_assign == 0
record("event delete cascades", f"DELETE /api/events/{future_event_id}", "204 and event registrations and assignments deleted", f"{res.status_code} att_left={remaining_att}, assign_left={remaining_assign}", passed)


# --- CASE 29: guide example attendance rate calculation (100 reg, 10 canc, 72 in) ---
db = SessionLocal()
guide_venue = db.query(models.Venue).filter(models.Venue.capacity >= 150).first()
guide_venue_id = guide_venue.id if guide_venue else None
guide_event = models.Event(
    name="Mega Tech Summit",
    type="Conference",
    date=(today + datetime.timedelta(days=20)).isoformat(),
    start_time="09:00",
    end_time="17:00",
    expected_attendees=150,
    budget=50000.0,
    status="Planned",
    venue_id=guide_venue_id
)
db.add(guide_event)
db.commit()
db.refresh(guide_event)
guide_event_id = guide_event.id
db.close()

# Register 100 attendees with unique emails
attendees_created = []
for i in range(1, 101):
    payload = {
        "full_name": f"Attendee {i}",
        "email": f"attendee{i}_{guide_event_id}@example.com",
        "phone": f"98765{i:05d}",
        "category": "General",
        "event_id": guide_event_id
    }
    r = client.post("/api/attendees", json=payload)
    attendees_created.append(r.json())

# Cancel 10 registrations (indices 0 to 9)
for att in attendees_created[:10]:
    client.put(f"/api/attendees/{att['id']}/cancel")

# Check in 72 of the active ones (indices 10 to 81, which is 72 attendees)
for att in attendees_created[10:82]:
    client.post("/api/attendance/check-in", json={"ticket_id": att["ticket_id"]})

res = client.get(f"/api/attendance/stats?event_id={guide_event_id}")
data = res.json()
passed = (
    res.status_code == 200
    and data.get("total_registered") == 100
    and data.get("cancelled") == 10
    and data.get("active_registrations") == 90
    and data.get("checked_in") == 72
    and data.get("absent") == 18
    and data.get("attendance_rate") == 80.0
)
record(
    "guide example attendance rate calculation (100 reg, 10 canc, 72 in)",
    f"GET /api/attendance/stats?event_id={guide_event_id}",
    "200 with total=100, active=90, checked_in=72, absent=18, rate=80.0",
    f"{res.status_code} tot={data.get('total_registered')}, canc={data.get('cancelled')}, act={data.get('active_registrations')}, in={data.get('checked_in')}, abs={data.get('absent')}, rate={data.get('attendance_rate')}",
    passed
)


# --- CASE 30: 0 active registrations returns rate 0 and no error ---
db = SessionLocal()
zero_event = models.Event(
    name="Zero Attendee Symposium",
    type="Seminar",
    date=(today + datetime.timedelta(days=22)).isoformat(),
    start_time="10:00",
    end_time="12:00",
    expected_attendees=50,
    budget=10000.0,
    status="Planned",
    venue_id=guide_venue_id
)
db.add(zero_event)
db.commit()
db.refresh(zero_event)
zero_event_id = zero_event.id
db.close()

# Register 1 attendee and cancel it, so total=1, cancelled=1, active=0
zero_att = client.post("/api/attendees", json={
    "full_name": "Zero Test",
    "email": f"zero_test_{zero_event_id}@example.com",
    "phone": "9876543210",
    "category": "General",
    "event_id": zero_event_id
}).json()
client.put(f"/api/attendees/{zero_att['id']}/cancel")

res = client.get(f"/api/attendance/stats?event_id={zero_event_id}")
data = res.json()
passed = (
    res.status_code == 200
    and data.get("active_registrations") == 0
    and data.get("attendance_rate") == 0.0
)
record(
    "0 active registrations returns rate 0 and no error",
    f"GET /api/attendance/stats?event_id={zero_event_id}",
    "200 with active_registrations=0 and attendance_rate=0.0",
    f"{res.status_code} act={data.get('active_registrations')}, rate={data.get('attendance_rate')}",
    passed
)


# --- CASE 31: contract ending in 10 days is expiring_soon ---
db = SessionLocal()
v10 = models.Vendor(
    company_name="Ten Days Vendor",
    contact_person="Ten",
    email="ten@example.com",
    phone="9876543210",
    service_category="Catering",
    status="Active",
    contract_id="CNT-10D",
    contract_status="Active",
    contract_start=today.isoformat(),
    contract_end=(today + datetime.timedelta(days=10)).isoformat()
)
db.add(v10)
db.commit()
db.refresh(v10)
v10_id = v10.id
db.close()

r_v10 = client.get(f"/api/vendors/{v10_id}")
d_v10 = r_v10.json()
passed = (
    r_v10.status_code == 200
    and d_v10.get("days_left") == 10
    and d_v10.get("expiring_soon") is True
)
record(
    "contract ending in 10 days is expiring_soon",
    f"GET /api/vendors/{v10_id}",
    "days_left=10 and expiring_soon=True",
    f"status={r_v10.status_code} days_left={d_v10.get('days_left')} expiring_soon={d_v10.get('expiring_soon')}",
    passed
)


# --- CASE 32: contract ending in 31 days is not expiring_soon ---
db = SessionLocal()
v31 = models.Vendor(
    company_name="ThirtyOne Days Vendor",
    contact_person="ThirtyOne",
    email="thirtyone@example.com",
    phone="9876543210",
    service_category="Catering",
    status="Active",
    contract_id="CNT-31D",
    contract_status="Active",
    contract_start=today.isoformat(),
    contract_end=(today + datetime.timedelta(days=31)).isoformat()
)
db.add(v31)
db.commit()
db.refresh(v31)
v31_id = v31.id
db.close()

r_v31 = client.get(f"/api/vendors/{v31_id}")
d_v31 = r_v31.json()
passed = (
    r_v31.status_code == 200
    and d_v31.get("days_left") == 31
    and d_v31.get("expiring_soon") is False
)
record(
    "contract ending in 31 days is not expiring_soon",
    f"GET /api/vendors/{v31_id}",
    "days_left=31 and expiring_soon=False",
    f"status={r_v31.status_code} days_left={d_v31.get('days_left')} expiring_soon={d_v31.get('expiring_soon')}",
    passed
)


# --- CASE 33: contract ended yesterday is Expired ---
db = SessionLocal()
v_yest = models.Vendor(
    company_name="Yesterday Vendor",
    contact_person="Yesterday",
    email="yesterday@example.com",
    phone="9876543210",
    service_category="Catering",
    status="Active",
    contract_id="CNT-YEST",
    contract_status="Active",
    contract_start=(today - datetime.timedelta(days=30)).isoformat(),
    contract_end=(today - datetime.timedelta(days=1)).isoformat()
)
db.add(v_yest)
db.commit()
db.refresh(v_yest)
v_yest_id = v_yest.id
db.close()

r_yest = client.get(f"/api/vendors/{v_yest_id}")
d_yest = r_yest.json()
passed = (
    r_yest.status_code == 200
    and d_yest.get("days_left") == -1
    and d_yest.get("contract_status") == "Expired"
)
record(
    "contract ended yesterday is Expired",
    f"GET /api/vendors/{v_yest_id}",
    "days_left=-1 and contract_status='Expired'",
    f"status={r_yest.status_code} days_left={d_yest.get('days_left')} contract_status={d_yest.get('contract_status')}",
    passed
)


# --- CASE 34: contract ending today shows 0 days left ---
db = SessionLocal()
v_today = models.Vendor(
    company_name="Today Vendor",
    contact_person="Today",
    email="today@example.com",
    phone="9876543210",
    service_category="Catering",
    status="Active",
    contract_id="CNT-TODAY",
    contract_status="Active",
    contract_start=(today - datetime.timedelta(days=30)).isoformat(),
    contract_end=today.isoformat()
)
db.add(v_today)
db.commit()
db.refresh(v_today)
v_today_id = v_today.id
db.close()

r_today = client.get(f"/api/vendors/{v_today_id}")
d_today = r_today.json()
passed = (
    r_today.status_code == 200
    and d_today.get("days_left") == 0
    and d_today.get("expiring_soon") is True
)
record(
    "contract ending today shows 0 days left",
    f"GET /api/vendors/{v_today_id}",
    "days_left=0 and expiring_soon=True",
    f"status={r_today.status_code} days_left={d_today.get('days_left')} expiring_soon={d_today.get('expiring_soon')}",
    passed
)


# --- CASE 35: reminder created once and not again within 7 days ---
# Calling GET /api/vendors should trigger check_and_create_contract_reminders
client.get("/api/vendors")
db = SessionLocal()
notifs_1 = db.query(models.Notification).filter(
    models.Notification.vendor_id == v10_id,
    models.Notification.type == "Contract Reminder"
).all()
count_1 = len(notifs_1)
msg_1 = notifs_1[0].message if count_1 > 0 else ""
expected_msg = f"Your contract CNT-10D ends on {(today + datetime.timedelta(days=10)).isoformat()} (10 days left)."

# Second call to stats or vendors within 7 days
client.get("/api/vendors/stats")
notifs_2 = db.query(models.Notification).filter(
    models.Notification.vendor_id == v10_id,
    models.Notification.type == "Contract Reminder"
).all()
count_2 = len(notifs_2)
db.close()

passed = (
    count_1 == 1
    and msg_1 == expected_msg
    and count_2 == 1
)
record(
    "reminder created once and not again within 7 days",
    f"Vendor {v10_id} GET /api/vendors then GET /api/vendors/stats",
    f"count_1=1 with message '{expected_msg}', count_2=1",
    f"count_1={count_1} msg='{msg_1}' count_2={count_2}",
    passed
)


# --- WRITE TEST_REPORT.md ---
md_path = os.path.join(os.path.dirname(__file__), "TEST_REPORT.md")
with open(md_path, "w", encoding="utf-8") as f:
    f.write("# Milestone 2 Backend Test Report\n\n")
    f.write(f"Generated at: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    f.write("| # | Test case | Input | Expected | Actual | Result |\n")
    f.write("|---|---|---|---|---|---|\n")
    for r in results:
        f.write(f"| {r['num']} | {r['name']} | {r['input']} | {r['expected']} | {r['actual']} | {r['result']} |\n")
    total = len(results)
    passed_count = sum(1 for r in results if r["result"] == "PASS")
    f.write(f"\n**Total Tests**: {total} | **Passed**: {passed_count} | **Failed**: {total - passed_count}\n")

print("\n" + "=" * 60)
print(f"MILESTONE 2 TESTS COMPLETE: {passed_count}/{total} PASSED")
print(f"Report written to {md_path}")
print("=" * 60)

if passed_count != total:
    sys.exit(1)
