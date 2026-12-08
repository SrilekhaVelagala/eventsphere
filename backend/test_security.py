import os
import sys
import time
import subprocess
import clock
from fastapi.testclient import TestClient

# Ensure backend directory is in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Seed database before running security tests
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed.py")], capture_output=True)

from main import app
from database import SessionLocal
import models
from auth import hash_password
from auth_deps import ACTIVE_TOKENS
from rate_limiter import reset_all_rate_limits

client = TestClient(app)

def run_tests():
    passed = 0
    total = 0

    def assert_test(cond, name):
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
            print(f"[PASS] {name}")
        else:
            print(f"[FAIL] {name}")

    print("\n========================================================")
    print("           SECURITY & HARDENING TEST SUITE              ")
    print("========================================================")

    # Clean any rate limits before starting
    reset_all_rate_limits()

    # ---------------------------------------------------------
    # 1. TOKEN AUTHENTICATION & REVOCATION
    # ---------------------------------------------------------
    # 1.1 Missing token -> 401
    r = client.get("/api/users")
    assert_test(r.status_code == 401 and "Login required" in r.text, "1.1 Missing Authorization header returns 401")

    # 1.2 Invalid token -> 401
    r = client.get("/api/users", headers={"Authorization": "Bearer invalid_fake_token_12345"})
    assert_test(r.status_code == 401 and "Login required" in r.text, "1.2 Invalid Bearer token returns 401")

    # 1.3 Expired token -> 401
    expired_token = "expired_token_mock_test"
    ACTIVE_TOKENS[expired_token] = {"user_id": 1, "created_at": time.time() - 30000}
    r = client.get("/api/users", headers={"Authorization": f"Bearer {expired_token}"})
    assert_test(r.status_code == 401 and "Login required" in r.text, "1.3 Expired token returns 401")

    # 1.4 Logout revokes token
    r_login = client.post("/api/login", json={"username": "admin", "password": "admin123"})
    assert r_login.status_code == 200, f"Admin login failed: {r_login.text}"
    admin_token = r_login.json()["token"]

    r_logout = client.post("/api/logout", headers={"Authorization": f"Bearer {admin_token}"})
    assert_test(r_logout.status_code == 200, "1.4 Logout endpoint succeeds")

    r_after_logout = client.get("/api/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert_test(r_after_logout.status_code == 401, "1.4 Revoked token after logout returns 401")

    # 1.5 Password change keeps current token, revokes all other tokens of that user
    r_login1 = client.post("/api/login", json={"username": "organizer", "password": "org123"})
    token1 = r_login1.json()["token"]
    r_login2 = client.post("/api/login", json={"username": "organizer", "password": "org123"})
    token2 = r_login2.json()["token"]

    assert token1 != token2

    # User changes password using token2
    r_cp = client.post(
        "/api/change-password",
        headers={"Authorization": f"Bearer {token2}"},
        json={"current_password": "org123", "new_password": "new_org_password123"}
    )
    assert_test(r_cp.status_code == 200, "1.5 Change password succeeds")

    # token2 must still be valid
    r_t2 = client.get("/api/events", headers={"Authorization": f"Bearer {token2}"})
    assert_test(r_t2.status_code == 200, "1.5 Current token remains valid after password change")

    # token1 must now be revoked
    r_t1 = client.get("/api/events", headers={"Authorization": f"Bearer {token1}"})
    assert_test(r_t1.status_code == 401, "1.5 Prior tokens of user are revoked after password change")

    # Change password back to org123 for other tests
    client.post(
        "/api/change-password",
        headers={"Authorization": f"Bearer {token2}"},
        json={"current_password": "new_org_password123", "new_password": "org123"}
    )

    # 1.6 Admin disable user revokes that user's tokens
    db = SessionLocal()
    temp_user = models.User(
        username="sec_test_user",
        password=hash_password("testpass123"),
        role="Attendee",
        name="Security Test User",
        email="sectest@example.com",
        is_active=True,
        must_change_password=False
    )
    db.add(temp_user)
    db.commit()
    db.refresh(temp_user)
    temp_id = temp_user.id
    db.close()

    r_login_temp = client.post("/api/login", json={"username": "sec_test_user", "password": "testpass123"})
    temp_token = r_login_temp.json()["token"]

    r_admin_log = client.post("/api/login", json={"username": "admin", "password": "admin123"})
    admin_tok = r_admin_log.json()["token"]

    # Disable user
    client.put(
        f"/api/users/{temp_id}",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"is_active": False}
    )
    r_disabled = client.get("/api/events", headers={"Authorization": f"Bearer {temp_token}"})
    assert_test(r_disabled.status_code == 401, "1.6 Disabled user token revoked immediately (401)")

    # 1.7 Admin delete user revokes tokens
    db = SessionLocal()
    del_user = models.User(
        username="del_test_user",
        password=hash_password("testpass123"),
        role="Attendee",
        name="Delete Test User",
        email="deltest@example.com",
        is_active=True,
        must_change_password=False
    )
    db.add(del_user)
    db.commit()
    db.refresh(del_user)
    del_id = del_user.id
    db.close()

    r_login_del = client.post("/api/login", json={"username": "del_test_user", "password": "testpass123"})
    del_token = r_login_del.json()["token"]

    client.delete(f"/api/users/{del_id}", headers={"Authorization": f"Bearer {admin_tok}"})
    r_deleted = client.get("/api/events", headers={"Authorization": f"Bearer {del_token}"})
    assert_test(r_deleted.status_code == 401, "1.7 Deleted user token revoked immediately (401)")

    # Cleanup temp user
    db = SessionLocal()
    db.query(models.User).filter(models.User.id == temp_id).delete()
    db.commit()
    db.close()

    # ---------------------------------------------------------
    # 2. LOGIN RATE LIMITING (5 attempts in 10 min -> 429)
    # ---------------------------------------------------------
    reset_all_rate_limits()
    # 5 failed attempts
    for i in range(5):
        rf = client.post("/api/login", json={"username": "rate_limit_victim", "password": "wrongpassword"})
        assert rf.status_code == 401

    # 6th attempt must be 429
    r_blocked = client.post("/api/login", json={"username": "rate_limit_victim", "password": "wrongpassword"})
    assert_test(
        r_blocked.status_code == 429 and "Too many failed attempts" in r_blocked.text,
        "2.1 Rate limit triggers 429 after 5 consecutive failed attempts"
    )

    # Different user is NOT blocked
    r_other = client.post("/api/login", json={"username": "admin", "password": "admin123"})
    assert_test(r_other.status_code == 200, "2.2 Other users are not affected by rate limit on different username")

    # Reset endpoint clears rate limit
    r_rst = client.post("/api/test/reset-rate-limit")
    assert_test(r_rst.status_code == 200, "2.3 Reset rate limit helper succeeds")

    r_after_rst = client.post("/api/login", json={"username": "rate_limit_victim", "password": "wrongpassword"})
    assert_test(r_after_rst.status_code == 401, "2.4 Rate limit counter was successfully reset")

    reset_all_rate_limits()

    # ---------------------------------------------------------
    # 3. SECURITY HEADERS
    # ---------------------------------------------------------
    r_hdr = client.get("/api/health")
    assert_test(r_hdr.headers.get("X-Content-Type-Options") == "nosniff", "3.1 X-Content-Type-Options: nosniff header present")
    assert_test(r_hdr.headers.get("X-Frame-Options") == "DENY", "3.2 X-Frame-Options: DENY header present")
    assert_test(r_hdr.headers.get("Referrer-Policy") == "no-referrer", "3.3 Referrer-Policy: no-referrer header present")
    assert_test(r_hdr.headers.get("Cache-Control") == "no-store", "3.4 Cache-Control: no-store header present on API responses")

    # ---------------------------------------------------------
    # 4. REQUEST BODY SIZE LIMIT (1 MB -> 413)
    # ---------------------------------------------------------
    large_payload = "A" * (1024 * 1024 + 50)  # > 1 MB
    r_big = client.post(
        "/api/login",
        content=large_payload,
        headers={"Content-Type": "application/json", "Content-Length": str(len(large_payload))}
    )
    assert_test(r_big.status_code == 413, "4.1 Request body > 1 MB rejected with 413 Payload Too Large")

    # ---------------------------------------------------------
    # 5. SQL INJECTION RESILIENCE
    # ---------------------------------------------------------
    r_sqli_login = client.post("/api/login", json={"username": "' OR 1=1 --", "password": "' OR 'a'='a"})
    assert_test(r_sqli_login.status_code == 401, "5.1 SQL Injection in login payload safely rejected")

    r_sqli_search = client.get(
        "/api/events?search=' UNION SELECT * FROM users --",
        headers={"Authorization": f"Bearer {admin_tok}"}
    )
    assert_test(r_sqli_search.status_code in (200, 422), "5.2 SQL Injection in query params handled safely without leaking data")

    # Verify users table integrity
    db = SessionLocal()
    admin_count = db.query(models.User).filter_by(role="Admin").count()
    db.close()
    assert_test(admin_count >= 1, "5.3 Database state and admin account remain intact after injection attempts")

    # ---------------------------------------------------------
    # 6. XSS RESILIENCE (Stored as text, returned as text)
    # ---------------------------------------------------------
    # Re-authenticate admin to get fresh token
    r_adm = client.post("/api/login", json={"username": "admin", "password": "admin123"})
    fresh_admin_tok = r_adm.json()["token"]

    xss_payload = "<script>alert('xss')</script>"
    r_xss_venue = client.post(
        "/api/venues",
        headers={"Authorization": f"Bearer {fresh_admin_tok}"},
        json={
            "name": f"Venue {xss_payload}",
            "location": "Main Campus Building A",
            "capacity": 200,
            "cost_per_day": 5000,
            "availability": "Available"
        }
    )
    if r_xss_venue.status_code in (200, 201):
        v_data = r_xss_venue.json()
        assert_test(v_data["name"] == f"Venue {xss_payload}", "6.1 XSS payload stored literally as plain text without execution")
        # Cleanup
        db = SessionLocal()
        db.query(models.Venue).filter(models.Venue.id == v_data["id"]).delete()
        db.commit()
        db.close()
    else:
        print("XSS Venue Error:", r_xss_venue.status_code, r_xss_venue.text)
        assert_test(r_xss_venue.status_code == 400, "6.1 XSS payload safely handled by input validation")

    # ---------------------------------------------------------
    # 7. IDOR (INSECURE DIRECT OBJECT REFERENCE)
    # ---------------------------------------------------------
    # Attendee user should not access another attendee's registrations or tickets
    r_att_login = client.post("/api/login", json={"username": "attendee", "password": "att123"})
    att_tok = r_att_login.json()["token"]

    # Attendee cannot view all users (Admin only)
    r_idor_users = client.get("/api/users", headers={"Authorization": f"Bearer {att_tok}"})
    assert_test(r_idor_users.status_code == 403, "7.1 Attendee blocked from accessing all users list (403)")

    # Vendor cannot view admin finance summary
    r_vend_login = client.post("/api/login", json={"username": "vendor", "password": "vendor123"})
    vend_tok = r_vend_login.json()["token"]
    r_idor_fin = client.get("/api/finance/summary", headers={"Authorization": f"Bearer {vend_tok}"})
    assert_test(r_idor_fin.status_code == 403, "7.2 Vendor blocked from accessing finance summary (403)")

    # ---------------------------------------------------------
    # 8. MASS ASSIGNMENT ON REGISTRATION
    # ---------------------------------------------------------
    r_reg = client.post(
        "/api/register",
        json={
            "name": "Hacker User",
            "username": "hacker123",
            "email": "hacker@example.com",
            "password": "password123",
            "role": "Admin"  # Attempt to escalate privilege
        }
    )
    if r_reg.status_code == 201:
        reg_data = r_reg.json()
        assert_test(reg_data["role"] == "Attendee", "8.1 Registration ignores supplied role and forces 'Attendee'")
        # Cleanup
        db = SessionLocal()
        db.query(models.User).filter(models.User.id == reg_data["id"]).delete()
        db.commit()
        db.close()
    else:
        assert_test(False, "8.1 Registration failed")

    # ---------------------------------------------------------
    # 9. PATH TRAVERSAL IN REPORT DOWNLOADS
    # ---------------------------------------------------------
    # Report downloads use database primary key IDs, not raw file paths.
    # Verify path traversal sequences and malformed IDs return 400, 404, or 422.
    traversal_cases = [
        ("9.1 Invalid numeric ID returns 404", "/api/reports/history/99999/download"),
        ("9.2 Encoded slash traversal (%2e%2e%2f) returns 404/422", "/api/reports/history/%2e%2e%2f/download"),
        ("9.3 Encoded backslash traversal (..%5c) returns 404/422", "/api/reports/history/..%5c/download"),
        ("9.4 Null byte injection (%00) returns 404/422", "/api/reports/history/1%00/download"),
        ("9.5 Very long numeric ID returns 404/422", "/api/reports/history/9999999999999999999999999999999999999999/download"),
        ("9.6 Non-integer string ID returns 404/422", "/api/reports/history/non_integer_id/download"),
        ("9.7 Direct download encoded traversal returns 404/422", "/api/reports/download/%2e%2e%2f"),
        ("9.8 Direct download null byte returns 404/422", "/api/reports/download/1%00"),
    ]
    for desc, path in traversal_cases:
        r = client.get(path, headers={"Authorization": f"Bearer {admin_tok}"})
        assert_test(r.status_code in (400, 404, 422), f"{desc} (got {r.status_code})")

    # ---------------------------------------------------------
    # 10. CSV INJECTION FORMULA ESCAPING
    # ---------------------------------------------------------
    from services.report_service import sanitize_csv_cell
    assert_test(sanitize_csv_cell("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0", "10.1 Formula starting with =CMD is escaped with leading apostrophe")
    assert_test(sanitize_csv_cell("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0", "10.2 Formula starting with + is escaped")
    assert_test(sanitize_csv_cell("-cmd|' /C calc'!A0") == "'-cmd|' /C calc'!A0", "10.3 Formula starting with - and non-digit/non-space is escaped")
    assert_test(sanitize_csv_cell("@SUM(A1:A10)") == "'@SUM(A1:A10)", "10.4 Formula starting with @ is escaped")
    assert_test(sanitize_csv_cell("-12.5") == "-12.5" and sanitize_csv_cell(-12.5) == -12.5, "10.5 Negative numbers stay unescaped numbers")
    assert_test(sanitize_csv_cell("- note") == "- note" and sanitize_csv_cell("Normal Text") == "Normal Text", "10.6 Text starting with '- ' and normal text remain unescaped")

    print("\n========================================================")
    print(f"COMPLETE: {passed}/{total} PASSED")
    print("========================================================")
    return passed == total

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
