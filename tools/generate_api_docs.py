"""Generate docs/openapi.json and docs/API_REFERENCE.md from the live FastAPI app."""
import datetime
import inspect
import json
import os
import re
import runpy
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT, "backend")
DOCS_DIR = os.path.join(ROOT, "docs")

TEMP_DB = os.path.join(tempfile.gettempdir(), f"api_docs_gen_{os.getpid()}.db")
os.environ["EVENTSPHERE_DB"] = TEMP_DB
os.environ["DISABLE_SCHEDULER"] = "1"
sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient  # noqa: E402
from database import engine, Base, SessionLocal  # noqa: E402
import clock  # noqa: E402
import models  # noqa: E402

Base.metadata.create_all(bind=engine)
runpy.run_path(os.path.join(BACKEND_DIR, "seed.py"), run_name="__main__")
import seed_history  # noqa: E402
_hist_db = SessionLocal()
try:
    seed_history.seed_history(_hist_db)
finally:
    _hist_db.close()

from main import app  # noqa: E402


def _extract_roles(route) -> str:
    if route is None:
        return "Authenticated / Scoped"
    fn = route.endpoint
    try:
        src = inspect.getsource(fn)
    except Exception:
        src = ""
    m_sig = re.search(r'require_roles\(([^)]+)\)', src)
    if m_sig:
        raw = m_sig.group(1)
        roles = [r.strip().strip("'\"[]") for r in raw.split(",") if r.strip().strip("'\"[]")]
        return ", ".join(roles)
    dependant = getattr(route, "dependant", None)
    if dependant:
        for dep in getattr(dependant, "dependencies", []):
            call = getattr(dep, "call", None)
            if call and getattr(call, "__qualname__", "").startswith("require_roles"):
                if call.__closure__:
                    for cell in call.__closure__:
                        val = cell.cell_contents
                        if isinstance(val, (tuple, list, set)):
                            return ", ".join(str(v) for v in val)
    if "get_current_user" in src or (
        dependant and any(
            getattr(getattr(d, "call", None), "__name__", "") == "get_current_user"
            for d in getattr(dependant, "dependencies", [])
        )
    ):
        return "Authenticated (All roles; action scoped)"
    return "Public"


def _shorten(val):
    if isinstance(val, list):
        if len(val) > 2:
            return [_shorten(val[0]), _shorten(val[1]), f"... ({len(val) - 2} more items)"]
        return [_shorten(x) for x in val]
    if isinstance(val, dict):
        out = {}
        for idx, (k, v) in enumerate(val.items()):
            if idx >= 12:
                out["..."] = f"{len(val) - 12} more keys"
                break
            out[k] = _shorten(v)
        return out
    return val


def main():
    os.makedirs(DOCS_DIR, exist_ok=True)
    openapi = app.openapi()
    openapi_path = os.path.join(DOCS_DIR, "openapi.json")
    with open(openapi_path, "w", encoding="utf-8") as f:
        json.dump(openapi, f, indent=2)

    route_lookup = {}
    for route in app.routes:
        if hasattr(route, "methods"):
            for m in (route.methods - {"HEAD", "OPTIONS"}):
                route_lookup[(m.upper(), route.path)] = route

    client = TestClient(app)

    def _login(username: str, password: str) -> str:
        r = client.post("/api/login", json={"username": username, "password": password})
        return r.json()["token"]

    admin_tok = _login("admin", "admin123")
    att_tok = _login("attendee", "att123")
    admin_hdr = {"Authorization": f"Bearer {admin_tok}"}
    att_hdr = {"Authorization": f"Bearer {att_tok}"}

    db = SessionLocal()
    try:
        sample_event = db.query(models.Event).filter(models.Event.status == "Planned").order_by(models.Event.id.asc()).first()
        sample_event_id = sample_event.id if sample_event else 1
        sample_venue = db.query(models.Venue).first()
        sample_venue_id = sample_venue.id if sample_venue else 1
        sample_res = db.query(models.Resource).first()
        sample_res_id = sample_res.id if sample_res else 1
        sample_vendor = db.query(models.Vendor).first()
        sample_vendor_id = sample_vendor.id if sample_vendor else 1
        sample_att = db.query(models.Attendee).first()
        sample_att_id = sample_att.id if sample_att else 1
        sample_ticket = sample_att.ticket_id if sample_att else "EVT1001"
        sample_notif = db.query(models.Notification).first()
        sample_notif_id = sample_notif.id if sample_notif else 1
        sample_expense = db.query(models.Expense).first()
        sample_expense_id = sample_expense.id if sample_expense else 1
        sample_sponsor = db.query(models.Sponsor).first()
        sample_sponsor_id = sample_sponsor.id if sample_sponsor else 1
    finally:
        db.close()

    future_d1 = (clock.today() + datetime.timedelta(days=45)).isoformat()
    future_d2 = (clock.today() + datetime.timedelta(days=60)).isoformat()
    future_d3 = (clock.today() + datetime.timedelta(days=75)).isoformat()
    future_d4 = (clock.today() + datetime.timedelta(days=90)).isoformat()

    def _run_capture(method, path, headers, body=None, is_binary=False):
        r = client.request(method, path, headers=headers, json=body)
        ct = r.headers.get("content-type", "")
        if is_binary or "csv" in ct or "pdf" in ct or "zip" in ct:
            preview = f"<binary/stream {ct}, {len(r.content)} bytes>"
            if "csv" in ct:
                preview_lines = r.text.splitlines()[:4]
                preview = "\n".join(preview_lines) + f"\n... ({len(r.content)} bytes total)"
        else:
            try:
                preview = _shorten(r.json())
            except Exception:
                preview = r.text[:300]
        return r.status_code, preview, r

    captured = {}

    # Seed temporary lifecycle resources for realistic live request/response captures
    req = {"name": "Doc Hall", "location": "Chennai", "capacity": 300, "cost_per_day": 25000.0, "availability": "Available"}
    st, prev, r_ven_place = _run_capture("POST", "/api/venues", admin_hdr, req)
    created_venue_id = r_ven_place.json().get("id", sample_venue_id)
    captured[("POST", "/api/venues")] = (st, prev, req, "/api/venues")

    req = {"name": "Doc Mic", "type": "Equipment", "total_quantity": 10, "available_quantity": 10, "status": "Available"}
    st, prev, r_res = _run_capture("POST", "/api/resources", admin_hdr, req)
    created_res_id = r_res.json().get("id", sample_res_id)
    captured[("POST", "/api/resources")] = (st, prev, req, "/api/resources")

    req = {"name": "API Doc Event", "type": "Conference", "date": future_d2, "start_time": "10:00", "end_time": "13:00", "expected_attendees": 150, "budget": 50000.0, "venue_id": created_venue_id, "allocations": []}
    st, prev, r_ev = _run_capture("POST", "/api/events", admin_hdr, req)
    created_event_id = r_ev.json().get("id", sample_event_id)
    captured[("POST", "/api/events")] = (st, prev, req, "/api/events")

    req = {"event_id": created_event_id, "resource_id": created_res_id, "quantity_allocated": 1}
    st, prev, r_alloc = _run_capture("POST", "/api/allocations", admin_hdr, req)
    created_alloc_id = r_alloc.json().get("id", 1)
    captured[("POST", "/api/allocations")] = (st, prev, req, "/api/allocations")

    req = {"full_name": "Doc Attendee", "email": "doc.att@example.com", "phone": "9999900000", "ticket_type": "VIP", "event_id": created_event_id}
    st, prev, r_att = _run_capture("POST", "/api/attendees", admin_hdr, req)
    created_att_id = r_att.json().get("id", sample_att_id)
    created_att_ticket = r_att.json().get("ticket_id", sample_ticket)
    captured[("POST", "/api/attendees")] = (st, prev, req, "/api/attendees")

    req = {"ticket_id": created_att_ticket}
    st, prev, _ = _run_capture("POST", "/api/attendance/check-in", admin_hdr, req)
    captured[("POST", "/api/attendance/check-in")] = (st, prev, req, "/api/attendance/check-in")

    req = {"company_name": "Doc Catering", "contact_person": "Asha", "email": "asha@doccat.example", "phone": "9888877777", "service_category": "Catering"}
    st, prev, r_ven = _run_capture("POST", "/api/vendors", admin_hdr, req)
    created_vendor_id = r_ven.json().get("id", sample_vendor_id)
    captured[("POST", "/api/vendors")] = (st, prev, req, "/api/vendors")

    req = {"event_id": created_event_id, "vendor_id": created_vendor_id, "service_notes": "Audio check"}
    st, prev, r_asg = _run_capture("POST", "/api/vendors/assign", admin_hdr, req)
    created_assign_id = r_asg.json().get("id", 1)
    captured[("POST", "/api/vendors/assign")] = (st, prev, req, "/api/vendors/assign")

    req = {"username": "doc_staff", "name": "Doc Staff", "email": "doc_staff@example.com", "role": "Organizer"}
    st, prev, r_usr = _run_capture("POST", "/api/users", admin_hdr, req)
    created_user_id = r_usr.json().get("id", 1)
    captured[("POST", "/api/users")] = (st, prev, req, "/api/users")

    req = {"event_id": created_event_id, "category": "Equipment", "description": "Doc mic rental", "amount": 5000.0}
    st, prev, r_exp1 = _run_capture("POST", "/api/expenses", admin_hdr, req)
    created_exp_id = r_exp1.json().get("id", sample_expense_id)
    captured[("POST", "/api/expenses")] = (st, prev, req, "/api/expenses")
    _, _, r_exp2 = _run_capture("POST", "/api/expenses", admin_hdr, {"event_id": created_event_id, "category": "Venue", "description": "Doc extra fee", "amount": 2500.0})
    created_exp2_id = r_exp2.json().get("id", sample_expense_id)

    req = {"event_id": created_event_id, "name": "Doc Sponsor", "contact_person": "Ravi", "email": "ravi@docspon.example", "phone": "9777766666", "amount": 50000.0, "category": "Silver", "payment_status": "Pledged"}
    st, prev, r_spon = _run_capture("POST", "/api/sponsors", admin_hdr, req)
    created_spon_id = r_spon.json().get("id", sample_sponsor_id)
    captured[("POST", "/api/sponsors")] = (st, prev, req, "/api/sponsors")

    client.get("/api/reports/event_performance?format=csv", headers=admin_hdr)
    hist_res = client.get("/api/reports/history", headers=admin_hdr).json()
    created_rep_id = hist_res[0]["id"] if isinstance(hist_res, list) and hist_res else 1

    req = {"username": "apidoc_user", "password": "UserPass@123", "name": "API Doc User", "email": "apidoc_user@example.com"}
    st, prev, _ = _run_capture("POST", "/api/register", {}, req)
    captured[("POST", "/api/register")] = (st, prev, req, "/api/register")
    tmp_tok = _login("apidoc_user", "UserPass@123")
    req_cp = {"current_password": "UserPass@123", "new_password": "UserPass@456"}
    st_cp, prev_cp, _ = _run_capture("POST", "/api/change-password", {"Authorization": f"Bearer {tmp_tok}"}, req_cp)
    captured[("POST", "/api/change-password")] = (st_cp, prev_cp, req_cp, "/api/change-password")

    custom_examples = {
        ("GET", "/"): ({}, "/", None, False),
        ("GET", "/api/health"): ({}, "/api/health", None, False),
        ("POST", "/api/login"): ({}, "/api/login", {"username": "organizer", "password": "org123"}, False),
        ("POST", "/api/logout"): (att_hdr, "/api/logout", None, False),
        ("GET", "/api/system/test-results"): (admin_hdr, "/api/system/test-results", None, False),
        ("POST", "/api/test/reset-rate-limit"): (admin_hdr, "/api/test/reset-rate-limit", None, False),
        ("GET", "/api/venues/availability"): (admin_hdr, f"/api/venues/availability?date={future_d1}", None, False),
        ("PUT", "/api/venues/{venue_id}"): (admin_hdr, f"/api/venues/{created_venue_id}", {"availability": "Available"}, False),
        ("DELETE", "/api/venues/{venue_id}"): (admin_hdr, f"/api/venues/{created_venue_id}", None, False),
        ("PUT", "/api/resources/{resource_id}"): (admin_hdr, f"/api/resources/{created_res_id}", {"status": "Available"}, False),
        ("DELETE", "/api/resources/{resource_id}"): (admin_hdr, f"/api/resources/{created_res_id}", None, False),
        ("DELETE", "/api/allocations/{allocation_id}"): (admin_hdr, f"/api/allocations/{created_alloc_id}", None, False),
        ("POST", "/api/check-conflict"): (admin_hdr, "/api/check-conflict", {"venue_id": sample_venue_id, "date": future_d4, "start_time": "10:00", "end_time": "12:00"}, False),
        ("POST", "/api/check-resource"): (admin_hdr, "/api/check-resource", {"resource_id": sample_res_id, "date": future_d4, "start_time": "10:00", "end_time": "12:00", "quantity": 1}, False),
        ("GET", "/api/events/{event_id}"): (admin_hdr, f"/api/events/{sample_event_id}", None, False),
        ("GET", "/api/events/{id}/summary"): (admin_hdr, f"/api/events/{sample_event_id}/summary", None, False),
        ("PUT", "/api/events/{event_id}"): (admin_hdr, f"/api/events/{created_event_id}", {"expected_attendees": 160}, False),
        ("DELETE", "/api/events/{event_id}"): (admin_hdr, f"/api/events/{created_event_id}", None, False),
        ("GET", "/api/attendees/{attendee_id}"): (admin_hdr, f"/api/attendees/{created_att_id}", None, False),
        ("PUT", "/api/attendees/{attendee_id}"): (admin_hdr, f"/api/attendees/{created_att_id}", {"ticket_type": "VIP"}, False),
        ("PUT", "/api/attendees/{id}/cancel"): (admin_hdr, f"/api/attendees/{created_att_id}/cancel", None, False),
        ("DELETE", "/api/attendees/{attendee_id}"): (admin_hdr, f"/api/attendees/{created_att_id}", None, False),
        ("GET", "/api/tickets/verify/{ticket_id}"): (admin_hdr, f"/api/tickets/verify/{sample_ticket}", None, False),
        ("GET", "/api/vendors/{id}"): (admin_hdr, f"/api/vendors/{created_vendor_id}", None, False),
        ("PUT", "/api/vendors/{id}"): (admin_hdr, f"/api/vendors/{created_vendor_id}", {"payment_terms": "Net 30"}, False),
        ("POST", "/api/vendors/{id}/payment-reminder"): (admin_hdr, f"/api/vendors/{created_vendor_id}/payment-reminder", None, False),
        ("DELETE", "/api/vendors/{id}"): (admin_hdr, f"/api/vendors/{created_vendor_id}", None, False),
        ("PUT", "/api/vendors/assignments/{id}/status"): (admin_hdr, f"/api/vendors/assignments/{created_assign_id}/status", {"status": "Confirmed"}, False),
        ("DELETE", "/api/vendors/assignments/{id}"): (admin_hdr, f"/api/vendors/assignments/{created_assign_id}", None, False),
        ("PUT", "/api/users/{id}"): (admin_hdr, f"/api/users/{created_user_id}", {"role": "Organizer"}, False),
        ("DELETE", "/api/users/{id}"): (admin_hdr, f"/api/users/{created_user_id}", None, False),
        ("GET", "/api/events/{event_id}/budget"): (admin_hdr, f"/api/events/{created_event_id}/budget", None, False),
        ("PUT", "/api/events/{event_id}/budget"): (admin_hdr, f"/api/events/{created_event_id}/budget", {"total_budget": 100000.0}, False),
        ("GET", "/api/expenses/{expense_id}"): (admin_hdr, f"/api/expenses/{created_exp_id}", None, False),
        ("PUT", "/api/expenses/{expense_id}"): (admin_hdr, f"/api/expenses/{created_exp_id}", {"description": "Updated mic rental"}, False),
        ("POST", "/api/expenses/{expense_id}/approve"): (admin_hdr, f"/api/expenses/{created_exp_id}/approve", {"decision_note": "Approved"}, False),
        ("POST", "/api/expenses/{expense_id}/reject"): (admin_hdr, f"/api/expenses/{created_exp2_id}/reject", {"decision_note": "Rejected"}, False),
        ("DELETE", "/api/expenses/{expense_id}"): (admin_hdr, f"/api/expenses/{created_exp2_id}", None, False),
        ("GET", "/api/events/{event_id}/sponsorship"): (admin_hdr, f"/api/events/{created_event_id}/sponsorship", None, False),
        ("GET", "/api/sponsors/{sponsor_id}"): (admin_hdr, f"/api/sponsors/{created_spon_id}", None, False),
        ("PUT", "/api/sponsors/{sponsor_id}"): (admin_hdr, f"/api/sponsors/{created_spon_id}", {"category": "Gold"}, False),
        ("PUT", "/api/sponsors/{sponsor_id}/received"): (admin_hdr, f"/api/sponsors/{created_spon_id}/received", None, False),
        ("DELETE", "/api/sponsors/{sponsor_id}"): (admin_hdr, f"/api/sponsors/{created_spon_id}", None, False),
        ("PUT", "/api/notifications/{id}/read"): (admin_hdr, f"/api/notifications/{sample_notif_id}/read", None, False),
        ("PUT", "/api/notifications/{notification_id}/read"): (admin_hdr, f"/api/notifications/{sample_notif_id}/read", None, False),
        ("GET", "/api/reports/export-all"): (admin_hdr, "/api/reports/export-all", None, True),
        ("GET", "/api/reports/{report_type}"): (admin_hdr, "/api/reports/event_performance?format=json", None, False),
        ("GET", "/api/reports/history/{report_id}/download"): (admin_hdr, f"/api/reports/history/{created_rep_id}/download", None, True),
        ("GET", "/api/reports/download/{report_id}"): (admin_hdr, f"/api/reports/download/{created_rep_id}", None, True),
        ("POST", "/api/optimization/recommend"): (admin_hdr, "/api/optimization/recommend", {"date": future_d4, "start_time": "10:00", "end_time": "13:00", "expected_attendees": 150, "resources": [{"name": "Projector", "quantity": 2}]}, False),
        ("POST", "/api/forecast/run"): (admin_hdr, "/api/forecast/run?months=6", None, False),
    }

    # Collect all operations from openapi["paths"] grouped by tag; run DELETEs after GET/PUT
    by_tag = {}
    all_ops = []
    for path, path_item in sorted(openapi.get("paths", {}).items()):
        for method, op_spec in sorted(path_item.items()):
            m_up = method.upper()
            if m_up in ("HEAD", "OPTIONS", "PARAMETERS"):
                continue
            tags = op_spec.get("tags") or ["General"]
            tag = tags[0]
            rec = (tag, m_up, path, op_spec)
            by_tag.setdefault(tag, []).append(rec)
            all_ops.append(rec)

    # Execute non-DELETE operations first, then DELETE operations so GET/PUT find valid targets
    for phase in ("non-delete", "delete"):
        for _, m_up, path, _ in all_ops:
            if (phase == "delete") != (m_up == "DELETE"):
                continue
            if (m_up, path) in captured:
                continue
            hdr, call_path, req_body, is_bin = custom_examples.get((m_up, path), (admin_hdr, path, None, False))
            st_code, prev, _ = _run_capture(m_up, call_path, hdr, req_body, is_bin)
            captured[(m_up, path)] = (st_code, prev, req_body, call_path)

    lines = [
        "# EventSphere REST API Reference",
        "",
        "Auto-generated from the live FastAPI OpenAPI specification and real `TestClient` execution against an isolated seeded database via `tools/generate_api_docs.py`.",
        "",
        "- **OpenAPI Schema:** [docs/openapi.json](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/openapi.json)",
        "- **Interactive Swagger UI (local):** `http://127.0.0.1:8000/docs`",
        "",
    ]

    summary_rows = []
    endpoint_blocks = []

    for tag in sorted(by_tag.keys()):
        endpoint_blocks.append(f"## {tag}\n")
        for _, m_up, path, op_spec in by_tag[tag]:
            route = route_lookup.get((m_up, path))
            roles = _extract_roles(route)
            summary = op_spec.get("summary") or (route.endpoint.__name__.replace("_", " ").title() if route else path)
            params = op_spec.get("parameters", [])
            summary_rows.append(f"| `{m_up}` | `{path}` | {tag} | {roles} | {summary} |")

            st_code, prev, req_body, call_path = captured[(m_up, path)]
            param_lines = [
                f"`{p.get('name')}` ({p.get('in')}, {'required' if p.get('required') else 'optional'})"
                for p in params
            ]
            if op_spec.get("requestBody"):
                param_lines.append("JSON Request Body")

            endpoint_blocks.append(f"### `{m_up} {path}`")
            endpoint_blocks.append(f"- **Summary:** {summary}")
            endpoint_blocks.append(f"- **Allowed Roles:** {roles}")
            endpoint_blocks.append(f"- **Parameters:** {', '.join(param_lines) if param_lines else 'None'}")
            endpoint_blocks.append("")
            endpoint_blocks.append("**Example Request:**")
            endpoint_blocks.append("```http")
            endpoint_blocks.append(f"{m_up} {call_path}")
            if req_body is not None:
                endpoint_blocks.append(json.dumps(req_body, indent=2))
            endpoint_blocks.append("```")
            endpoint_blocks.append("")
            endpoint_blocks.append(f"**Example Response (`HTTP {st_code}`):**")
            if isinstance(prev, str):
                endpoint_blocks.append("```text")
                endpoint_blocks.append(prev)
                endpoint_blocks.append("```")
            else:
                endpoint_blocks.append("```json")
                endpoint_blocks.append(json.dumps(prev, indent=2))
                endpoint_blocks.append("```")
            endpoint_blocks.append("")

    lines.append(f"**Total Endpoints:** {len(summary_rows)}\n")
    lines.append("## Endpoint Index\n")
    lines.append("| Method | Path | Tag | Allowed Roles | Summary |")
    lines.append("| :--- | :--- | :--- | :--- | :--- |")
    lines.extend(summary_rows)
    lines.append("")
    lines.extend(endpoint_blocks)

    api_doc_path = os.path.join(DOCS_DIR, "API_REFERENCE.md")
    with open(api_doc_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")
    print(f"Generated {openapi_path} and {api_doc_path} ({len(summary_rows)} endpoints).")


if __name__ == "__main__":
    try:
        main()
    finally:
        engine.dispose()
        for suf in ("", "-wal", "-shm"):
            p = TEMP_DB + suf
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass
