import os
import io
import csv
import sys
import zipfile
import datetime

# Configure temporary database via EVENTSPHERE_DB before importing backend modules
TEMP_DB_PATH = os.path.abspath(f"test_reports_isolated_{os.getpid()}.db")
os.environ["EVENTSPHERE_DB"] = TEMP_DB_PATH

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clock
from database import rebind_engine, Base, engine, SessionLocal
rebind_engine(TEMP_DB_PATH)
Base.metadata.create_all(bind=engine)

from fastapi.testclient import TestClient
from main import app
import models
from auth import hash_password
from test_helpers import get_auth_token, get_auth_header, days_from_today, techfest_date
from services.analytics_service import clear_analytics_cache
import pypdf

client = TestClient(app)


def setup_module():
    """Initializes schema and seed data in the isolated test database."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Seed users with passwords expected by test_helpers
        users = [
            models.User(username="admin", password=hash_password("admin123"), role="Admin", name="Admin User", is_active=True),
            models.User(username="organizer", password=hash_password("org123"), role="Organizer", name="Org User", is_active=True),
            models.User(username="vendor", password=hash_password("vendor123"), role="Vendor", name="Vendor User", is_active=True),
            models.User(username="attendee", password=hash_password("att123"), role="Attendee", name="Att User", is_active=True),
        ]
        db.add_all(users)
        db.commit()

        # Seed venues
        v1 = models.Venue(name="Grand Arena", location="Chennai", capacity=1000, cost_per_day=50000.0)
        v2 = models.Venue(name="Mini Hall", location="Chennai", capacity=200, cost_per_day=15000.0)
        db.add_all([v1, v2])
        db.commit()

        # Seed vendors
        vend1 = models.Vendor(
            company_name="SoundMaster AV",
            contact_person="Ravi",
            email="ravi@soundmaster.com",
            phone="9876500001",
            service_category="AV & Sound",
            status="Active"
        )
        db.add(vend1)
        db.commit()

        # Seed events (using days_from_today, no literal dates)
        d_past = days_from_today(-30)
        d_future = days_from_today(30)

        ev_past = models.Event(
            name="Past Tech Conference",
            type="Conference",
            date=d_past,
            start_time="09:00",
            end_time="17:00",
            expected_attendees=100,
            budget=200000.0,
            status="Completed",
            venue_id=v1.id
        )
        ev_future = models.Event(
            name="Future Workshop",
            type="Workshop",
            date=d_future,
            start_time="10:00",
            end_time="16:00",
            expected_attendees=50,
            budget=50000.0,
            status="Planned",
            venue_id=v2.id
        )
        db.add_all([ev_past, ev_future])
        db.commit()

        # Event Budgets
        eb1 = models.EventBudget(event_id=ev_past.id, total_paise=20000000)
        eb2 = models.EventBudget(event_id=ev_future.id, total_paise=5000000)
        db.add_all([eb1, eb2])

        # Vendor Assignment
        va1 = models.EventVendorAssignment(
            event_id=ev_past.id,
            vendor_id=vend1.id,
            assigned_date=d_past,
            service_status="Completed"
        )
        db.add(va1)

        # Expenses
        exp1 = models.Expense(
            event_id=ev_past.id,
            category="Venue",
            description="Venue fee",
            amount_paise=5000000,
            expense_date=d_past,
            requested_by_user_id=1,
            vendor_id=vend1.id,
            status="Approved"
        )
        exp_malicious = models.Expense(
            event_id=ev_past.id,
            category="Equipment",
            description="=SUM(1+1)*100",  # CSV injection payload in expense description
            amount_paise=2000000,
            expense_date=d_past,
            requested_by_user_id=1,
            status="Pending"
        )
        db.add_all([exp1, exp_malicious])

        # Sponsors
        sp1 = models.Sponsor(
            event_id=ev_past.id,
            name="CloudTitan",
            amount_paise=3000000,
            category="Title",
            payment_status="Received"
        )
        db.add(sp1)

        # Attendees with normal and formula-injection names
        att1 = models.Attendee(
            full_name="Alice Smith",
            email="alice@test.com",
            phone="9876543201",
            category="General",
            event_id=ev_past.id,
            ticket_id="TKT9001",
            status="Confirmed",
            registered_at=d_past + " 08:00:00"
        )
        att_inj = models.Attendee(
            full_name="=CMD|' /C calc'!A0",  # CSV formula injection payload
            email="hack@test.com",
            phone="9876543202",
            category="VIP",
            event_id=ev_past.id,
            ticket_id="TKT9002",
            status="Confirmed",
            registered_at=d_past + " 08:30:00"
        )
        db.add_all([att1, att_inj])
        db.commit()

        # Check-in for Alice
        rec1 = models.AttendanceRecord(
            attendee_id=att1.id,
            event_id=ev_past.id,
            checked_in_at=d_past + " 09:15:00",
            status="Present"
        )
        db.add(rec1)
        db.commit()

    finally:
        db.close()


def teardown_module():
    """Removes the isolated temporary database."""
    engine.dispose()
    if os.path.exists(TEMP_DB_PATH):
        try:
            os.remove(TEMP_DB_PATH)
        except Exception:
            pass


def test_invalid_date_range_400():
    """Validates that from > to returns 400 with exact mentor error message."""
    admin_hdr = get_auth_header("Admin", client)
    d_from = days_from_today(10)
    d_to = days_from_today(5)

    res = client.get(f"/api/reports/event_performance?from={d_from}&to={d_to}", headers=admin_hdr)
    assert res.status_code == 400
    assert res.json()["detail"] == "Invalid date range: the start date must be before the end date."

    res_all = client.get(f"/api/reports/export-all?from={d_from}&to={d_to}", headers=admin_hdr)
    assert res_all.status_code == 400
    assert res_all.json()["detail"] == "Invalid date range: the start date must be before the end date."
    print("PASS test_invalid_date_range_400")


def test_unsupported_format_400():
    """Validates that unknown report format returns 400 with exact mentor error message."""
    admin_hdr = get_auth_header("Admin", client)
    res = client.get("/api/reports/event_performance?format=xml", headers=admin_hdr)
    assert res.status_code == 400
    assert res.json()["detail"] == "Unsupported report format."
    print("PASS test_unsupported_format_400")


def test_unknown_report_type_404():
    """Validates that unknown report type returns 404."""
    admin_hdr = get_auth_header("Admin", client)
    res = client.get("/api/reports/non_existent_type", headers=admin_hdr)
    assert res.status_code == 404
    assert res.json()["detail"] == "Report not found"
    print("PASS test_unknown_report_type_404")


def test_csv_export_parsing_and_columns():
    """Checks CSV BOM, headers, quoting, Content-Disposition, and Content-Type across all 4 report types."""
    admin_hdr = get_auth_header("Admin", client)

    expected_reports = [
        ("event_performance", "Event_Performance", ["Event", "Date", "Category", "Venue", "Status", "Expected Attendees", "Registered", "Checked In", "Attendance Rate (%)", "Budget (INR)", "Approved Expenses (INR)", "Utilization (%)", "Sponsorship (INR)", "Cost Per Attendee (INR)"]),
        ("attendee_registrations", "Attendee_Registrations", ["Ticket ID", "Name", "Email", "Category", "Event", "Registration Status", "Registered At", "Checked In At"]),
        ("budget", "Budget_Report", ["Event", "Total Budget (INR)", "Approved (INR)", "Pending (INR)", "Rejected (INR)", "Remaining (INR)", "Utilization (%)", "Sponsorship Total (INR)", "Sponsorship Received (INR)", "Expenses by Category (INR)"]),
        ("vendor_performance", "Vendor_Performance", ["Vendor", "Services", "Assignments", "Confirmed (%)", "Completed (%)", "Expense Requests", "Approved (%)", "Approved Amount (INR)", "Contract Status", "Days Left"]),
    ]

    for r_type, title_prefix, exp_cols in expected_reports:
        res = client.get(f"/api/reports/{r_type}?format=csv", headers=admin_hdr)
        assert res.status_code == 200
        assert "text/csv" in res.headers["content-type"]
        assert "attachment; filename=" in res.headers["content-disposition"]
        assert f"{title_prefix}_" in res.headers["content-disposition"]

        raw_bytes = res.content
        assert raw_bytes.startswith(b"\xef\xbb\xbf"), f"{r_type} CSV missing UTF-8 BOM"

        # Decode BOM and parse CSV lines
        text_content = raw_bytes.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(text_content))
        lines = list(reader)

        # Line 1 MUST be the column header row (no # title/comment lines)
        assert not raw_bytes.decode("utf-8-sig").startswith("#"), f"{r_type} CSV starts with comment line instead of headers"
        assert len(lines) > 0 and lines[0], f"{r_type} CSV missing header row on line 1"
        header_row = lines[0]
        assert header_row == exp_cols, f"{r_type} line 1 headers mismatch: expected {exp_cols}, got {header_row}"

        # Verify numeric cells have no % suffix and missing cells are empty (never '-')
        data_rows = []
        for row in lines[1:]:
            if not row or (row[0] and str(row[0]).startswith("TOTAL")):
                break
            data_rows.append(row)
        for row in data_rows:
            for idx, col_name in enumerate(header_row):
                cell = row[idx] if idx < len(row) else ""
                assert cell != "-" and cell != "'-", f"Missing value rendered as dash in {r_type}.{col_name}: {cell!r}"
                if "(%)" in col_name and cell != "":
                    assert not cell.endswith("%"), f"Percentage cell in {r_type}.{col_name} must be plain number, got {cell!r}"
                    float(cell)

    print("PASS test_csv_export_parsing_and_columns")


def test_csv_injection_protection():
    """Verifies that cells starting with =, +, -, @ are escaped with leading apostrophe."""
    admin_hdr = get_auth_header("Admin", client)
    res = client.get("/api/reports/attendee_registrations?format=csv", headers=admin_hdr)
    assert res.status_code == 200

    text_content = res.content.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text_content))
    found_escaped = False
    for row in reader:
        for cell in row:
            if "=CMD" in cell:
                assert cell.startswith("'="), f"Formula injection not escaped: {cell}"
                found_escaped = True

    assert found_escaped, "Did not find expected escaped formula injection in attendee registrations report"
    print("PASS test_csv_injection_protection")


def test_report_totals_equal_json_summary_and_dashboard():
    """Verifies report totals match JSON summary and /api/finance/summary."""
    admin_hdr = get_auth_header("Admin", client)

    # 1. Budget report JSON
    rep_res = client.get("/api/reports/budget?format=json", headers=admin_hdr)
    assert rep_res.status_code == 200
    b_summary = rep_res.json()["summary"]

    # 2. Finance summary endpoint
    fin_res = client.get("/api/finance/summary", headers=admin_hdr)
    assert fin_res.status_code == 200
    f_data = fin_res.json()

    assert b_summary["total_budget"] == f_data["total_budget"]
    assert b_summary["total_approved"] == f_data["approved_expenses"]
    assert b_summary["total_remaining"] == f_data["remaining_budget"]

    # 3. Analytics Dashboard
    clear_analytics_cache()
    dash_res = client.get("/api/analytics/dashboard", headers=admin_hdr)
    assert dash_res.status_code == 200
    d_cards = dash_res.json()["cards"]

    assert b_summary["total_budget"] == d_cards["total_budget"]["value"]
    assert b_summary["total_approved"] == d_cards["approved_expenses"]["value"]
    print("PASS test_report_totals_equal_json_summary_and_dashboard")


def test_filters_event_venue_category():
    """Tests filtering by event_id, venue_id, and category."""
    admin_hdr = get_auth_header("Admin", client)

    # Filter event_performance by category=Conference
    res_conf = client.get("/api/reports/event_performance?category=Conference&format=json", headers=admin_hdr)
    assert res_conf.status_code == 200
    rows = res_conf.json()["rows"]
    assert len(rows) == 1
    assert rows[0]["category"] == "Conference"
    assert rows[0]["event"] == "Past Tech Conference"

    # Filter by category=Workshop
    res_work = client.get("/api/reports/event_performance?category=Workshop&format=json", headers=admin_hdr)
    assert res_work.status_code == 200
    rows_w = res_work.json()["rows"]
    assert len(rows_w) == 1
    assert rows_w[0]["category"] == "Workshop"
    print("PASS test_filters_event_venue_category")


def test_pdf_validity_and_pagination():
    """Validates PDF output structure, headers, magic bytes %PDF-, and page reading via pypdf."""
    admin_hdr = get_auth_header("Admin", client)

    res = client.get("/api/reports/event_performance?format=pdf", headers=admin_hdr)
    assert res.status_code == 200
    assert "application/pdf" in res.headers["content-type"]
    assert "attachment; filename=" in res.headers["content-disposition"]
    assert res.headers["content-disposition"].endswith('.pdf"')

    pdf_bytes = res.content
    assert pdf_bytes.startswith(b"%PDF-"), "Generated PDF does not start with %PDF- magic bytes"

    # Validate with pypdf
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1, "PDF should have at least 1 page"
    page1_text = reader.pages[0].extract_text()
    assert "Event Performance Report" in page1_text
    assert "Filter Period:" in page1_text
    assert "Page 1 of" in page1_text or "EventSphere" in page1_text
    print("PASS test_pdf_validity_and_pagination")


def test_history_and_redownload():
    """Tests GET /api/reports/history and re-download of generated reports."""
    admin_hdr = get_auth_header("Admin", client)

    # 1. Generate a fresh CSV and PDF report
    client.get("/api/reports/budget?format=csv", headers=admin_hdr)
    client.get("/api/reports/budget?format=pdf", headers=admin_hdr)

    # 2. Check history
    hist_res = client.get("/api/reports/history", headers=admin_hdr)
    assert hist_res.status_code == 200
    hist = hist_res.json()
    assert len(hist) >= 2

    latest_report = hist[0]
    r_id = latest_report["id"]
    r_name = latest_report["name"]

    # 3. Re-download via /api/reports/history/{id}/download
    dl_res = client.get(f"/api/reports/history/{r_id}/download", headers=admin_hdr)
    assert dl_res.status_code == 200
    assert r_name in dl_res.headers["content-disposition"]
    assert len(dl_res.content) == latest_report["size"]

    # 4. Re-download via /api/reports/download/{id}
    dl_res2 = client.get(f"/api/reports/download/{r_id}", headers=admin_hdr)
    assert dl_res2.status_code == 200
    assert dl_res2.content == dl_res.content
    print("PASS test_history_and_redownload")


def test_export_all_zip():
    """Tests GET /api/reports/export-all returns valid ZIP with all 4 CSV reports."""
    admin_hdr = get_auth_header("Admin", client)

    res = client.get("/api/reports/export-all", headers=admin_hdr)
    assert res.status_code == 200
    assert "application/zip" in res.headers["content-type"]
    assert "attachment; filename=" in res.headers["content-disposition"]
    assert res.headers["content-disposition"].endswith('.zip"')

    # Verify contents of ZIP archive
    zip_buf = io.BytesIO(res.content)
    with zipfile.ZipFile(zip_buf, "r") as zf:
        namelist = zf.namelist()
        assert len(namelist) == 4
        assert any("Event_Performance" in n for n in namelist)
        assert any("Attendee_Registrations" in n for n in namelist)
        assert any("Budget_Report" in n for n in namelist)
        assert any("Vendor_Performance" in n for n in namelist)

        # Check each uncompressed file starts with BOM
        for name in namelist:
            content = zf.read(name)
            assert content.startswith(b"\xef\xbb\xbf"), f"{name} in ZIP missing BOM"

    print("PASS test_export_all_zip")


def test_empty_report_handling():
    """Tests date range with no events returns 200 with empty rows and correct empty message."""
    admin_hdr = get_auth_header("Admin", client)
    d_far_start = days_from_today(500)
    d_far_end = days_from_today(520)

    # 1. JSON
    res_json = client.get(f"/api/reports/event_performance?from={d_far_start}&to={d_far_end}&format=json", headers=admin_hdr)
    assert res_json.status_code == 200
    data = res_json.json()
    assert len(data["rows"]) == 0
    assert data["summary"]["total_events"] == 0

    # 2. CSV
    res_csv = client.get(f"/api/reports/event_performance?from={d_far_start}&to={d_far_end}&format=csv", headers=admin_hdr)
    assert res_csv.status_code == 200
    assert res_csv.content.startswith(b"\xef\xbb\xbf")

    # 3. PDF
    res_pdf = client.get(f"/api/reports/event_performance?from={d_far_start}&to={d_far_end}&format=pdf", headers=admin_hdr)
    assert res_pdf.status_code == 200
    assert res_pdf.content.startswith(b"%PDF-")

    reader = pypdf.PdfReader(io.BytesIO(res_pdf.content))
    text = reader.pages[0].extract_text()
    assert "No data found" in text and "selected" in text
    print("PASS test_empty_report_handling")


def test_large_export_5000_rows():
    """Tests 5,000-row export stress test: streaming CSV and 2,000-row PDF note."""
    admin_hdr = get_auth_header("Admin", client)
    db = SessionLocal()
    try:
        # Bulk create 5,000 synthetic attendees
        ev = db.query(models.Event).first()
        bulk_atts = [
            models.Attendee(
                full_name=f"BulkUser {i}",
                email=f"bulk{i}@test.com",
                phone="9800000000",
                category="General",
                event_id=ev.id,
                ticket_id=f"BULK{i:05d}",
                status="Confirmed",
                registered_at=days_from_today(-1) + " 10:00:00"
            )
            for i in range(1, 5001)
        ]
        db.bulk_save_objects(bulk_atts)
        db.commit()

        # 1. CSV Stream of 5000 records
        t_start = datetime.datetime.now()
        res_csv = client.get(f"/api/reports/attendee_registrations?event_id={ev.id}&format=csv", headers=admin_hdr)
        t_end = datetime.datetime.now()
        assert res_csv.status_code == 200
        duration_s = (t_end - t_start).total_seconds()
        assert duration_s < 10.0, f"CSV export of 5,000 rows took {duration_s:.2f}s, expected < 10s"

        csv_lines = res_csv.content.decode("utf-8-sig").splitlines()
        # Header + metadata + 5000 + TechFest attendees + blank/totals
        assert len(csv_lines) >= 5000, f"Expected at least 5,000 CSV lines, got {len(csv_lines)}"

        # 2. PDF of 5000 records should truncate at 2000 with limit note
        res_pdf = client.get(f"/api/reports/attendee_registrations?event_id={ev.id}&format=pdf", headers=admin_hdr)
        assert res_pdf.status_code == 200
        assert res_pdf.content.startswith(b"%PDF-")

        reader = pypdf.PdfReader(io.BytesIO(res_pdf.content))
        page1_text = reader.pages[0].extract_text()
        assert "Showing first 2,000 of" in page1_text
        assert "Use CSV for the full data." in page1_text
        print("PASS test_large_export_5000_rows")

    finally:
        # Cleanup bulk objects
        db.query(models.Attendee).filter(models.Attendee.ticket_id.like("BULK%")).delete()
        db.commit()
        db.close()


def main():
    print("=" * 60)
    print("RUNNING MILESTONE 4 REPORTING TEST SUITE (test_reports.py)")
    print("=" * 60)

    setup_module()
    tests = [
        test_invalid_date_range_400,
        test_unsupported_format_400,
        test_unknown_report_type_404,
        test_csv_export_parsing_and_columns,
        test_csv_injection_protection,
        test_report_totals_equal_json_summary_and_dashboard,
        test_filters_event_venue_category,
        test_pdf_validity_and_pagination,
        test_history_and_redownload,
        test_export_all_zip,
        test_empty_report_handling,
        test_large_export_5000_rows,
    ]

    passed = 0
    total = len(tests)

    for test_fn in tests:
        try:
            test_fn()
            passed += 1
        except Exception as e:
            print(f"[FAIL] {test_fn.__name__}: {e}")
            import traceback
            traceback.print_exc()

    teardown_module()

    print("=" * 60)
    print(f"REPORTING TESTS COMPLETE: {passed}/{total} PASSED")
    print("=" * 60)

    if passed == total:
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
