import time
import datetime
from fastapi.testclient import TestClient
from main import app
import clock

ROLE_CREDENTIALS = {
    "Admin": ("admin", "admin123"),
    "Organizer": ("organizer", "org123"),
    "Vendor": ("vendor", "vendor123"),
    "Attendee": ("attendee", "att123"),
}


def get_auth_token(role: str = "Admin", client: TestClient = None) -> str:
    """Logs in as the given role and returns the bearer token."""
    c = client or TestClient(app)
    username, password = ROLE_CREDENTIALS.get(role, ("admin", "admin123"))
    res = c.post("/api/login", json={"username": username, "password": password})
    if res.status_code != 200:
        raise RuntimeError(f"Failed to login as {role}: {res.status_code} {res.text}")
    return res.json()["token"]


def get_auth_header(role: str = "Admin", client: TestClient = None) -> dict:
    """Logs in as the given role and returns {'Authorization': 'Bearer <token>'}."""
    token = get_auth_token(role, client)
    return {"Authorization": f"Bearer {token}"}


def get_authenticated_client(role: str = "Admin") -> TestClient:
    """Returns a TestClient with Authorization header pre-configured for the role."""
    header = get_auth_header(role)
    return TestClient(app, headers=header)


def days_from_today(n: int) -> str:
    """Returns ISO YYYY-MM-DD date for clock.today() + n days."""
    return (clock.today() + datetime.timedelta(days=n)).isoformat()


def techfest_date(client: TestClient = None) -> str:
    """Reads TechFest 2026 date from the API."""
    c = client or get_authenticated_client("Admin")
    resp = c.get("/api/events")
    if resp.status_code == 401:
        token = get_auth_token("Admin", c)
        resp = c.get("/api/events", headers={"Authorization": f"Bearer {token}"})
    if resp.status_code == 200:
        for ev in resp.json():
            if ev.get("name") == "TechFest 2026":
                return ev["date"]
    return days_from_today(14)
