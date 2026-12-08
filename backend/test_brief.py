import subprocess, sys, os
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "seed.py")], capture_output=True)
from fastapi.testclient import TestClient
from main import app
from test_helpers import get_authenticated_client, techfest_date, days_from_today

c = get_authenticated_client("Admin")
brief_passed = 0
brief_total = 0
ok = lambda b: "PASS" if b else "FAIL"
def show(name, cond, extra=""):
    global brief_passed, brief_total
    brief_total += 1
    if cond:
        brief_passed += 1
    print(f"{ok(cond)}  {name}  {extra}")

tf_date = techfest_date(c)
next_date = days_from_today(15)

venues = {v["name"]: v for v in c.get("/api/venues").json()}
res = {r["name"]: r for r in c.get("/api/resources").json()}
MA = venues["Main Auditorium"]["id"]; SH = venues["Seminar Hall A"]["id"]; CH = venues["Convention Hall"]["id"]

# seed checks
show("seed: Projector available 5 after TechFest", res["Projector"]["available_quantity"] == 5)
show("seed: Microphone 5, Security 10, Bus 3",
     (res["Microphone"]["available_quantity"], res["Security Staff"]["available_quantity"], res["Bus"]["available_quantity"]) == (5,10,3))

def ev(name, venue, date, s, e, att=100):
    return c.post("/api/events", json=dict(name=name, type="Conference", date=date, start_time=s, end_time=e,
                                           expected_attendees=att, budget=1000, venue_id=venue))
# capacity
r = ev("Big", SH, days_from_today(30), "10:00", "13:00", att=500)
show("capacity error exact text", r.status_code == 400 and r.json()["detail"] == "Selected venue does not have sufficient capacity.", r.text)
# venue conflict (brief example)
r = ev("AI Conference", MA, tf_date, "12:00", "15:00")
show("venue conflict 12-3 vs 10-1", r.status_code == 400 and "Venue Conflict: Main Auditorium is already booked during this time" in r.json()["detail"], r.text)
# availability endpoint
av_15 = {v["name"]: v for v in c.get(f"/api/venues/availability?date={tf_date}").json()}
show(f"availability: MA Booked on {tf_date} with TechFest", av_15["Main Auditorium"]["status"] == "Booked" and any(b["event_name"] == "TechFest 2026" for b in av_15["Main Auditorium"]["bookings"]))
av_16 = {v["name"]: v for v in c.get(f"/api/venues/availability?date={next_date}").json()}
show(f"availability: MA Free on {next_date}", av_16["Main Auditorium"]["status"] == "Free" and len(av_16["Main Auditorium"]["bookings"]) == 0)

r = ev("AI Conference", MA, next_date, "10:00", "13:00")
show("other date allowed", r.status_code == 201, r.text[:80]); ai_id = r.json().get("id")
r = ev("Back2Back", MA, tf_date, "13:00", "15:00")
show("back-to-back allowed", r.status_code == 201, r.text[:80])
# check-conflict endpoint messages
r = c.post("/api/check-conflict", json=dict(venue_id=MA, date=tf_date, start_time="12:00", end_time="14:00")).json()
show("check-conflict conflict msg", r["conflict"] and r["message"].startswith("Venue Conflict: Main Auditorium is already booked during this time."), r["message"])
r = c.post("/api/check-conflict", json=dict(venue_id=MA, date=days_from_today(20), start_time="10:00", end_time="13:00")).json()
show("check-conflict free msg exact", (not r["conflict"]) and r["message"] == "Venue Available — Booking Confirmed.", r["message"])
# bad times
r = ev("Backwards", SH, days_from_today(35), "15:00", "10:00")
show("end before start rejected", r.status_code == 400, r.text[:100])
# maintenance venue rejected
mv = c.post("/api/venues", json=dict(name="Maintenance Hall", location="Chennai", capacity=100, cost_per_day=5000, availability="Maintenance")).json()["id"]
r = ev("InMaintenanceHall", mv, days_from_today(36), "10:00", "13:00")
show("venue marked Maintenance rejected", r.status_code == 400 and r.json()["detail"] == "Selected venue is under maintenance.", r.text[:100])

# convention hall accepts event on free date
r = ev("InBookedHall", CH, days_from_today(36), "10:00", "13:00")
show("Convention Hall accepts an event on a free date", r.status_code == 201, r.text[:100])


# past date rejected
r = ev("PastEvent", MA, "2020-01-01", "10:00", "13:00")
show("past date rejected", r.status_code == 400 and r.json()["detail"] == "Event date cannot be in the past.", r.text[:100])
# resource conflict
events = {e["name"]: e for e in c.get("/api/events").json()}
tf = events["TechFest 2026"]["id"]
w = ev("Workshop", SH, tf_date, "11:00", "12:00").json()["id"]
r = c.post("/api/allocations", json=dict(event_id=w, resource_id=res["Projector"]["id"], quantity=1))
show("resource conflict Projector", r.status_code == 400 and r.json()["detail"] == "Projector already allocated during this period.", r.text)
r = c.post("/api/allocations", json=dict(event_id=ai_id, resource_id=res["Projector"]["id"], quantity=5))
show("allocate other-day ok (5 -> 0)", r.status_code == 201, r.text[:100])
r = c.post("/api/allocations", json=dict(event_id=ai_id, resource_id=res["Projector"]["id"], quantity=1))
show("over-allocation blocked", r.status_code == 400, r.text[:100])
# dealloc + event delete restore
allocs = c.get("/api/allocations").json()
a = [x for x in allocs if x["event_id"] == ai_id][0]
c.delete(f"/api/allocations/{a['id']}")
p = [x for x in c.get("/api/resources").json() if x["name"]=="Projector"][0]
show("deallocate restores stock (back to 5)", p["available_quantity"] == 5, str(p["available_quantity"]))
# update event moving into conflict with resources
r = c.put(f"/api/events/{w}", json=dict(name="Workshop", type="Workshop", date=tf_date, start_time="11:00", end_time="12:00", expected_attendees=50, budget=1000, status="Planned", venue_id=SH))
show("update ok", r.status_code == 200)
# venue delete with events
r = c.delete(f"/api/venues/{MA}")
show("venue with events cannot be deleted", r.status_code == 400, str(r.status_code))
# resource update validation
pr = res["Projector"]
r = c.put(f"/api/resources/{pr['id']}", json=dict(name="Projector", type="Equipment", total_quantity=10, available_quantity=99, status="Available"))
show("available > total rejected", r.status_code == 400, str(r.status_code))

print("=" * 60)
print(f"TEST_BRIEF COMPLETE: {brief_passed}/{brief_total} PASSED")
print("=" * 60)
if brief_passed != brief_total:
    sys.exit(1)
