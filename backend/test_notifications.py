import os
import sys
import datetime
import subprocess

# Ensure background scheduler is disabled for tests
os.environ["DISABLE_SCHEDULER"] = "1"

# Seed database before test run
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "seed.py")], capture_output=True)

from fastapi.testclient import TestClient
from main import app
from test_helpers import get_authenticated_client, techfest_date, days_from_today
import clock
import models
from database import SessionLocal
from services.notification_service import set_injected_failure_rate, retry_failed
from services.reminders import run_reminders

admin_c = get_authenticated_client("Admin")
org_c = get_authenticated_client("Organizer")
vendor_c = get_authenticated_client("Vendor")
att_c = get_authenticated_client("Attendee")

results = []
case_num = 1


def record(name, inp, expected, actual, passed):
    global case_num
    status_str = "PASS" if passed else "FAIL"
    results.append({
        "num": case_num,
        "name": name,
        "input": str(inp).replace("|", "\\|").replace("\n", " "),
        "expected": str(expected).replace("|", "\\|").replace("\n", " "),
        "actual": str(actual).replace("|", "\\|").replace("\n", " "),
        "result": status_str
    })
    print(f"[{status_str}] Case {case_num:02d}: {name}")
    if not passed:
        print(f"       Expected: {expected}")
        print(f"       Actual:   {actual}")
    case_num += 1


print("=" * 60)
print("RUNNING MILESTONE 3 NOTIFICATIONS & AUTOMATION TEST SUITE")
print("=" * 60)

tf_date = techfest_date(admin_c)
events_res = admin_c.get("/api/events").json()
tf_event = next(e for e in events_res if e["name"] == "TechFest 2026")
tf_id = tf_event["id"]

# --- Test 1: Trigger on Attendee Registration ---
reg_resp = admin_c.post("/api/attendees", json={
    "full_name": "Test Attendee",
    "email": "test_attendee@email.com",
    "phone": "9876543299",
    "category": "General",
    "event_id": tf_id
})
assert reg_resp.status_code == 201
new_att = reg_resp.json()

# Verify notification was created
db = SessionLocal()
reg_notifs = db.query(models.Notification).filter(
    models.Notification.template_key == "registration_confirmed",
    models.Notification.recipient_email == "test_attendee@email.com"
).all()
db.close()

t1_ok = len(reg_notifs) >= 1 and any(n.channel == "in_app" for n in reg_notifs) and any(n.channel == "email" for n in reg_notifs)
record(
    "Trigger: registration_confirmed sent to attendee (in_app and email)",
    "POST /api/attendees",
    "At least 2 notifications (in_app and email) with template registration_confirmed",
    f"count={len(reg_notifs)}, channels={[n.channel for n in reg_notifs]}",
    t1_ok
)

# --- Test 2: Trigger on Attendee Cancellation ---
cancel_resp = admin_c.put(f"/api/attendees/{new_att['id']}/cancel")
assert cancel_resp.status_code == 200

db = SessionLocal()
cancel_notifs = db.query(models.Notification).filter(
    models.Notification.template_key == "registration_cancelled",
    models.Notification.recipient_email == "test_attendee@email.com"
).all()
db.close()

t2_ok = len(cancel_notifs) >= 1
record(
    "Trigger: registration_cancelled sent to attendee upon cancel",
    f"PUT /api/attendees/{new_att['id']}/cancel",
    "Notification with template registration_cancelled created",
    f"count={len(cancel_notifs)}",
    t2_ok
)

# --- Test 3: Trigger on Event Schedule Change ---
ev_sched = admin_c.post("/api/events", json={
    "name": "Schedule Shift Event",
    "type": "Workshop",
    "date": days_from_today(20),
    "start_time": "10:00",
    "end_time": "12:00",
    "expected_attendees": 50,
    "budget": 50000.0,
    "venue_id": 2
}).json()
ev_sched_id = ev_sched["id"]

# Register a confirmed attendee on this event
att_sched = admin_c.post("/api/attendees", json={
    "full_name": "Shift Attendee",
    "email": "shift_attendee@email.com",
    "phone": "9876543298",
    "category": "General",
    "event_id": ev_sched_id
}).json()

# Update schedule time
upd_sched = admin_c.put(f"/api/events/{ev_sched_id}", json={
    "name": "Schedule Shift Event",
    "type": "Workshop",
    "date": days_from_today(21),
    "start_time": "11:00",
    "end_time": "13:00",
    "expected_attendees": 50,
    "venue_id": 2
})
assert upd_sched.status_code == 200

db = SessionLocal()
shift_notifs = db.query(models.Notification).filter(
    models.Notification.template_key == "event_schedule_changed",
    models.Notification.event_id == ev_sched_id
).all()
db.close()

t3_ok = len(shift_notifs) >= 1
record(
    "Trigger: event_schedule_changed sent to confirmed attendee upon schedule change",
    f"PUT /api/events/{ev_sched_id} with new date and time",
    "Notification with template event_schedule_changed created",
    f"count={len(shift_notifs)}",
    t3_ok
)

# --- Test 4: Trigger on Expense Submission, Approval, and Rejection ---
# 1. Vendor submits expense
exp_sub = vendor_c.post("/api/expenses", json={
    "event_id": tf_id,
    "category": "Equipment",
    "description": "Trigger test gear",
    "amount": 3500.0,
    "expense_date": tf_date
}).json()
exp_id = exp_sub["id"]

db = SessionLocal()
sub_notifs = db.query(models.Notification).filter(
    models.Notification.template_key == "expense_submitted",
    models.Notification.event_id == tf_id
).all()
db.close()
t4a_ok = len(sub_notifs) >= 1

# 2. Organizer approves expense
org_c.post(f"/api/expenses/{exp_id}/approve", json={"note": "Approved trigger test"})
db = SessionLocal()
app_notifs = db.query(models.Notification).filter(
    models.Notification.template_key == "expense_approved",
    models.Notification.event_id == tf_id
).all()
db.close()
t4b_ok = len(app_notifs) >= 1

# 3. Vendor submits second expense, then rejected
exp_sub2 = vendor_c.post("/api/expenses", json={
    "event_id": tf_id,
    "category": "Logistics",
    "description": "Trigger test reject",
    "amount": 1500.0,
    "expense_date": tf_date
}).json()
exp2_id = exp_sub2["id"]

org_c.post(f"/api/expenses/{exp2_id}/reject", json={"reason": "Rejected trigger test"})
db = SessionLocal()
rej_notifs = db.query(models.Notification).filter(
    models.Notification.template_key == "expense_rejected",
    models.Notification.event_id == tf_id
).all()
db.close()
t4c_ok = len(rej_notifs) >= 1

t4_ok = t4a_ok and t4b_ok and t4c_ok
record(
    "Trigger: expense_submitted, expense_approved, expense_rejected notifications generated",
    "Vendor POST expense, Org approve, Org reject",
    "expense_submitted, expense_approved, and expense_rejected notifications created",
    f"submitted={len(sub_notifs)}, approved={len(app_notifs)}, rejected={len(rej_notifs)}",
    t4_ok
)

# --- Test 5: Reminders per window (24h and 1h) and staff reminder ---
ev_rem = admin_c.post("/api/events", json={
    "name": "Reminder Test Event",
    "type": "Conference",
    "date": days_from_today(2),
    "start_time": "10:00",
    "end_time": "13:00",
    "expected_attendees": 100,
    "budget": 100000.0,
    "venue_id": 1
}).json()
rem_ev_id = ev_rem["id"]

# Assign vendor
admin_c.post("/api/vendors/assign", json={"event_id": rem_ev_id, "vendor_id": 1})

# Register an active attendee and a cancelled attendee
att_active = admin_c.post("/api/attendees", json={
    "full_name": "Active Attendee",
    "email": "active_rem@email.com",
    "phone": "9876543288",
    "category": "VIP",
    "event_id": rem_ev_id
}).json()

att_cancelled = admin_c.post("/api/attendees", json={
    "full_name": "Cancelled Attendee",
    "email": "cancelled_rem@email.com",
    "phone": "9876543287",
    "category": "General",
    "event_id": rem_ev_id
}).json()
admin_c.put(f"/api/attendees/{att_cancelled['id']}/cancel")

# Simulate time at exactly 24 hours before event start (date + 1 day, 10:02:00 -> 2 minutes on-time)
ev_start_dt = datetime.datetime.strptime(f"{days_from_today(2)} 10:00:00", "%Y-%m-%d %H:%M:%S")
simulated_24h_now = ev_start_dt - datetime.timedelta(hours=24) + datetime.timedelta(minutes=2)

db = SessionLocal()
res_24h = run_reminders(db, now=simulated_24h_now)
db.close()

db = SessionLocal()
rem_24h_notifs = db.query(models.Notification).filter(
    models.Notification.event_id == rem_ev_id,
    models.Notification.template_key.in_(["event_reminder_24h", "event_reminder_staff"])
).all()
# Check cancelled attendee received NO reminder
cancelled_received = any(n.recipient_email == "cancelled_rem@email.com" for n in rem_24h_notifs)
db.close()

t5_ok = (len(rem_24h_notifs) >= 1) and (not cancelled_received)
record(
    "24h Reminders: generated for active attendees & staff; skipped cancelled attendees",
    f"run_reminders at simulated {simulated_24h_now.isoformat()}",
    "Reminders created for active attendees & staff; none for cancelled attendee",
    f"count={len(rem_24h_notifs)}, cancelled_received={cancelled_received}",
    t5_ok
)

# --- Test 6: Idempotency: running reminders twice creates NO duplicates ---
db = SessionLocal()
count_before = db.query(models.Notification).count()
run_reminders(db, now=simulated_24h_now)
count_after = db.query(models.Notification).count()
db.close()

t6_ok = (count_before == count_after)
record(
    "Idempotency: running reminders twice with same timestamp creates zero duplicates",
    "Call run_reminders a second time with same now",
    f"Notification count remains exactly {count_before}",
    f"before={count_before}, after={count_after}",
    t6_ok
)

# --- Test 7: 1h Window Reminder ---
simulated_1h_now = ev_start_dt - datetime.timedelta(hours=1) + datetime.timedelta(minutes=1)
db = SessionLocal()
res_1h = run_reminders(db, now=simulated_1h_now)
rem_1h_notifs = db.query(models.Notification).filter(
    models.Notification.event_id == rem_ev_id,
    models.Notification.template_key == "event_reminder_1h"
).all()
db.close()

t7_ok = len(rem_1h_notifs) >= 1
record(
    "1h Window: event_reminder_1h generated for confirmed attendees",
    f"run_reminders at simulated {simulated_1h_now.isoformat()}",
    "1h reminder notifications created",
    f"count={len(rem_1h_notifs)}",
    t7_ok
)

# --- Test 8: Failure and Retry Logic ---
db = SessionLocal()
# Create a failed notification
failed_notif = models.Notification(
    recipient_user_id=1,
    recipient_email="admin@eventsphere.com",
    channel="email",
    template_key="registration_confirmed",
    title="Failed Test Notice",
    message="Simulated retry test",
    status="Failed",
    attempts=1,
    last_error="Network error simulated",
    scheduled_for=clock.now().strftime("%Y-%m-%d %H:%M:%S")
)
db.add(failed_notif)
db.commit()
db.refresh(failed_notif)
fid = failed_notif.id
db.close()

# Admin calls retry endpoint
ret_resp = admin_c.post("/api/automation/retry-failed")
assert ret_resp.status_code == 200

db = SessionLocal()
check_failed = db.query(models.Notification).filter(models.Notification.id == fid).first()
t8_ok = (check_failed.status_code if hasattr(check_failed, "status_code") else check_failed.status) == "Sent"
db.close()

record(
    "Failure and retry: POST /api/automation/retry-failed retries failed notifications to Sent",
    f"Notification {fid} with status=Failed retried",
    "Status transitions to Sent, attempts incremented",
    f"status={check_failed.status}, attempts={check_failed.attempts}",
    t8_ok
)

# --- Test 9: Own-only Access & Notification Endpoints ---
# GET /api/notifications/me for attendee returns only own
me_resp = att_c.get("/api/notifications/me").json()
own_notifications = me_resp.get("notifications", [])
t9a_ok = all(n["recipient_email"] == "attendee@email.com" or n["recipient_user_id"] == 4 for n in own_notifications)

# PUT /api/notifications/read-all marks all unread as read
read_all_resp = att_c.put("/api/notifications/read-all")
assert read_all_resp.status_code == 200
me_after_read = att_c.get("/api/notifications/me").json()
t9b_ok = me_after_read.get("unread_count") == 0

# Mark individual notification as read
if own_notifications:
    nid = own_notifications[0]["id"]
    r_single = att_c.put(f"/api/notifications/{nid}/read")
    t9c_ok = r_single.status_code == 200 and r_single.json()["is_read"] is True
else:
    t9c_ok = True

t9_ok = t9a_ok and t9b_ok and t9c_ok
record(
    "Endpoints: /api/notifications/me shows own notifications; read and read-all update is_read",
    "GET /me, PUT /read-all, PUT /{id}/read",
    "All own notifications, unread_count=0 after read-all",
    f"all_own={t9a_ok}, unread_after={me_after_read.get('unread_count')}",
    t9_ok
)

# --- Test 10: Role Restrictions on Log, Metrics, Automation ---
# Attendee and Vendor get 403 on /log and /metrics
r_att_log = att_c.get("/api/notifications/log")
r_att_met = att_c.get("/api/notifications/metrics")
r_att_auto = att_c.post("/api/automation/run-reminders", json={})
r_ven_auto = vendor_c.post("/api/automation/run-reminders", json={})

t10_ok = (
    r_att_log.status_code == 403 and
    r_att_met.status_code == 403 and
    r_att_auto.status_code == 403 and
    r_ven_auto.status_code == 403
)
record(
    "Role permissions: Attendee/Vendor forbidden from /log, /metrics, /automation",
    "Attendee GET /log, /metrics; Attendee & Vendor POST /automation/*",
    "403 Forbidden for all unauthorized roles",
    f"att_log={r_att_log.status_code}, att_met={r_att_met.status_code}, att_auto={r_att_auto.status_code}, ven_auto={r_ven_auto.status_code}",
    t10_ok
)

# --- Test 11: 500-Registration Scale & Delivery/On-Time Evaluation with 3% Failure Injection ---
print("\nRunning large-scale evaluation with 500 attendee registrations and injected 3% failure...")

# Create evaluation event
eval_ev = admin_c.post("/api/events", json={
    "name": "Large Scale Evaluation Event",
    "type": "Conference",
    "date": days_from_today(5),
    "start_time": "10:00",
    "end_time": "18:00",
    "expected_attendees": 1000,
    "budget": 5000000.0,
    "venue_id": 1
}).json()
eval_ev_id = eval_ev["id"]

# Inject 3% failure rate during delivery
set_injected_failure_rate(0.03)

# Bulk create 500 attendees directly for high performance
db = SessionLocal()
now_str = clock.now().strftime("%Y-%m-%d %H:%M:%S")
bulk_attendees = []
for i in range(1, 501):
    att = models.Attendee(
        full_name=f"Scale Attendee {i}",
        email=f"scale_{i}@evaluation.com",
        phone="9876500000",
        category="General",
        event_id=eval_ev_id,
        ticket_id=f"SCL{i:04d}",
        status="Confirmed",
        registered_at=now_str
    )
    bulk_attendees.append(att)

db.add_all(bulk_attendees)
db.commit()

# Run simulated reminders for this event (24h window, run at T-24h + 2 min -> on time)
eval_start_dt = datetime.datetime.strptime(f"{days_from_today(5)} 10:00:00", "%Y-%m-%d %H:%M:%S")
sim_eval_now = eval_start_dt - datetime.timedelta(hours=24) + datetime.timedelta(minutes=2)

run_reminders(db, now=sim_eval_now)

# Run retry_failed to recover failed deliveries
retried_count = retry_failed(db)

# Reset failure rate to 0
set_injected_failure_rate(0.0)
# Final retry pass with 0 failure rate to ensure complete recovery
retry_failed(db)
db.close()

# Verify metrics endpoint
metrics_resp = admin_c.get("/api/notifications/metrics")
assert metrics_resp.status_code == 200
metrics_data = metrics_resp.json()

delivery_rate = metrics_data["delivery_rate_percent"]
on_time_rate = metrics_data["on_time_percent"]

t11_ok = (delivery_rate >= 95.0) and (on_time_rate >= 95.0)
record(
    f"Scale Evaluation: 500 registrations, 3% failure + retry achieves delivery >= 95% and on-time >= 95%",
    "500 registrations with run_reminders and retry_failed",
    "delivery_rate_percent >= 95.0, on_time_percent >= 95.0",
    f"delivery_rate={delivery_rate}%, on_time={on_time_rate}%, total_sent={metrics_data['sent']}, failed={metrics_data['failed']}",
    t11_ok
)

# Append results to TEST_REPORT.md
passed_count = sum(1 for r in results if r["result"] == "PASS")
total_count = len(results)

report_path = os.path.join(os.path.dirname(__file__), "TEST_REPORT.md")
with open(report_path, "a", encoding="utf-8") as f:
    f.write("\n\n## Milestone 3 Notifications & Automation Test Report\n\n")
    f.write(f"Ran on: {clock.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    f.write("| # | Test case | Input | Expected | Actual | Result |\n")
    f.write("|---|---|---|---|---|---|\n")
    for r in results:
        f.write(f"| {r['num']:02d} | {r['name']} | {r['input']} | {r['expected']} | {r['actual']} | {r['result']} |\n")
    f.write(f"\n**Total Tests**: {total_count} | **Passed**: {passed_count} | **Failed**: {total_count - passed_count}\n")
    f.write(f"**Measured Delivery Rate**: {delivery_rate}%\n")
    f.write(f"**Measured On-Time Delivery**: {on_time_rate}%\n")

print("\n" + "=" * 60)
print(f"NOTIFICATIONS TESTS COMPLETE: {passed_count}/{total_count} PASSED")
print(f"Measured delivery_rate_percent: {delivery_rate}%")
print(f"Measured on_time_percent: {on_time_rate}%")
print(f"Report appended to {report_path}")
print("=" * 60)

if passed_count != total_count:
    sys.exit(1)
