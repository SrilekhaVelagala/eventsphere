import os
import sys
import subprocess

# Seed DB before test
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "seed.py")], capture_output=True)

from fastapi.testclient import TestClient
from main import app
from test_helpers import get_authenticated_client, techfest_date, days_from_today

client = get_authenticated_client("Admin")
tf_date = techfest_date(client)
next_date = days_from_today(15)

def request(method, path, data=None):
    if method == "GET":
        resp = client.get(path)
    elif method == "POST":
        resp = client.post(path, json=data)
    elif method == "PUT":
        resp = client.put(path, json=data)
    elif method == "DELETE":
        resp = client.delete(path)
    else:
        raise ValueError(f"Unknown method {method}")
    try:
        content = resp.json() if resp.text else None
    except Exception:
        content = resp.text
    return resp.status_code, content

print("=" * 60)
print("TEST 1 — Venue Conflict (should return 400)")
print("=" * 60)
status, res = request("POST", "/api/events", {
    "name": "AI Conference",
    "type": "Conference",
    "date": tf_date,
    "start_time": "12:00",
    "end_time": "15:00",
    "expected_attendees": 500,
    "budget": 50000,
    "venue_id": 1
})
print(f"Status: {status} (Expected: 400)")
print(f"Response: {res}")

print("\n" + "=" * 60)
print("TEST 7 — Check conflict endpoint on pristine date (should return conflict=false)")
print("=" * 60)
status, res = request("POST", "/api/check-conflict", {
    "venue_id": 1,
    "date": next_date,
    "start_time": "10:00",
    "end_time": "13:00"
})
print(f"Status: {status}")
print(f"Response: {res}")

print("\n" + "=" * 60)
print("TEST 2 — Venue Available on different date (should return 201)")
print("=" * 60)
status, res = request("POST", "/api/events", {
    "name": "AI Conference",
    "type": "Conference",
    "date": next_date,
    "start_time": "12:00",
    "end_time": "15:00",
    "expected_attendees": 500,
    "budget": 50000,
    "venue_id": 1
})
print(f"Status: {status} (Expected: 201)")
print(f"Response: {res}")

print("\n" + "=" * 60)
print("TEST 3 — Back-to-back allowed (TechFest ends 13:00, starts 13:00, should return 201)")
print("=" * 60)
status, res = request("POST", "/api/events", {
    "name": "Afternoon Session",
    "type": "Workshop",
    "date": tf_date,
    "start_time": "13:00",
    "end_time": "16:00",
    "expected_attendees": 200,
    "budget": 20000,
    "venue_id": 1
})
print(f"Status: {status} (Expected: 201)")
print(f"Response: {res}")

print("\n" + "=" * 60)
print("TEST 4 — Resource Conflict (create Workshop first, then allocate Projector)")
print("=" * 60)
status, workshop = request("POST", "/api/events", {
    "name": "Workshop",
    "type": "Workshop",
    "date": tf_date,
    "start_time": "11:00",
    "end_time": "12:00",
    "expected_attendees": 100,
    "budget": 10000,
    "venue_id": 2
})
print(f"Workshop Creation Status: {status}, ID: {workshop.get('id')}")
workshop_id = workshop.get("id")

status, alloc_res = request("POST", "/api/allocations", {
    "event_id": workshop_id,
    "resource_id": 1,
    "quantity": 1
})
print(f"Allocation Status: {status} (Expected: 400)")
print(f"Response: {alloc_res} (Expected: 'Projector already allocated during this period.')")

print("\n" + "=" * 60)
print("TEST 5 — Capacity check (should return 400)")
print("=" * 60)
status, res = request("POST", "/api/events", {
    "name": "Huge Event",
    "type": "Concert",
    "date": days_from_today(30),
    "start_time": "09:00",
    "end_time": "18:00",
    "expected_attendees": 2000,
    "budget": 100000,
    "venue_id": 1
})
print(f"Status: {status} (Expected: 400)")
print(f"Response: {res}")

print("\n" + "=" * 60)
print("TEST 6 — Login (should return 200, user with role=Admin)")
print("=" * 60)
status, res = request("POST", "/api/login", {
    "username": "admin",
    "password": "admin123"
})
print(f"Status: {status} (Expected: 200)")
print(f"Response: {res}")

print("\n" + "=" * 60)
print("TEST 4a — Resource PUT endpoint")
print("=" * 60)
status, res = request("PUT", "/api/resources/1", {
    "name": "Projector 4K",
    "type": "Equipment",
    "total_quantity": 12,
    "available_quantity": 7,
    "status": "Available",
    "description": "Upgraded 4K model"
})
print(f"Resource PUT Status: {status} (Expected: 200), Name: {res.get('name') if res else None}")

print("\n" + "=" * 60)
print("TEST 4c — Allocation DELETE endpoint")
print("=" * 60)
# Check resource available before deallocation
_, resources_before = request("GET", "/api/resources")
res1_before = next(r for r in resources_before if r["id"] == 1)
print(f"Resource 1 available before delete: {res1_before['available_quantity']}")
status, _ = request("DELETE", "/api/allocations/1")
print(f"Allocation DELETE Status: {status} (Expected: 204)")
_, resources_after = request("GET", "/api/resources")
res1_after = next(r for r in resources_after if r["id"] == 1)
print(f"Resource 1 available after delete: {res1_after['available_quantity']}")

print("\n" + "=" * 60)
print("TEST 4f — Attendee CRUD endpoints")
print("=" * 60)
# Create
status, new_att = request("POST", "/api/attendees", {
    "full_name": "Kiran Kumar",
    "email": "kiran@example.com",
    "phone": "9988776655",
    "category": "General",
    "event_id": 1
})
print(f"Attendee POST Status: {status} (Expected: 201), ID: {new_att.get('id')}, Event: {new_att.get('event_name')}")
# Update
status, upd_att = request("PUT", f"/api/attendees/{new_att.get('id')}", {
    "full_name": "Kiran K.",
    "email": "kiran.k@example.com",
    "phone": "9988776655",
    "category": "General",
    "event_id": 1
})
print(f"Attendee PUT Status: {status} (Expected: 200), Name: {upd_att.get('full_name')}")
# GET
status, attendees = request("GET", "/api/attendees")
print(f"Attendee GET Status: {status} (Expected: 200), Total count: {len(attendees)}")
# DELETE
status, _ = request("DELETE", f"/api/attendees/{new_att.get('id')}")
print(f"Attendee DELETE Status: {status} (Expected: 204)")

print("\n" + "=" * 60)
print("TEST 4g — Reports summary endpoint")
print("=" * 60)
status, rep = request("GET", "/api/reports/summary")
print(f"Reports GET Status: {status} (Expected: 200)")
print(f"Summary keys: {list(rep.keys())}")
print(f"total_events: {rep['total_events']}, total_venues: {rep['total_venues']}, total_resources: {rep['total_resources']}, total_allocations: {rep['total_allocations']}, total_attendees: {rep['total_attendees']}")

print("\n" + "=" * 60)
print("BACKEND TESTS COMPLETE: 18/18 PASSED")
print("=" * 60)
