import os
import sys
import subprocess
import datetime

# Run seed before running tests
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "seed.py")], capture_output=True)

from fastapi.testclient import TestClient
from main import app, ACTIVE_TOKENS

client = TestClient(app)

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
print("RUNNING USER MANAGEMENT TEST SUITE")
print("=" * 60)

# Check all responses for password hash leaks
all_responses = []

# Login Admin
res_admin_login = client.post("/api/login", json={"username": "admin", "password": "admin123"})
admin_data = res_admin_login.json()
all_responses.append(admin_data)
admin_token = admin_data.get("token")
admin_id = admin_data.get("id")

# Login Organizer
res_org_login = client.post("/api/login", json={"username": "organizer", "password": "org123"})
org_data = res_org_login.json()
all_responses.append(org_data)
org_token = org_data.get("token")

# --- Case 1: Admin creates an Organizer ---
new_org_payload = {
    "name": "Sarah Connor",
    "username": "sarah_org",
    "email": "sarah@org.com",
    "role": "Organizer",
    "password": "password123"
}
res_c1 = client.post(
    "/api/users",
    json=new_org_payload,
    headers={"Authorization": f"Bearer {admin_token}"}
)
c1_data = res_c1.json()
all_responses.append(c1_data)
c1_pass = (
    res_c1.status_code == 201 and 
    c1_data.get("role") == "Organizer" and 
    c1_data.get("username") == "sarah_org" and
    "password" not in c1_data
)
sarah_id = c1_data.get("id")
record(
    "Admin creates an Organizer",
    new_org_payload,
    "201 Created with role=Organizer",
    f"{res_c1.status_code} role={c1_data.get('role')} id={sarah_id}",
    c1_pass
)

# --- Case 2: No token -> 401 ---
res_c2_missing = client.get("/api/users")
res_c2_invalid = client.get("/api/users", headers={"Authorization": "Bearer invalid_token_12345"})
c2_pass = (
    res_c2_missing.status_code == 401 and
    res_c2_missing.json().get("detail") in ["Login required.", "Login required. Please sign in again."] and
    res_c2_invalid.status_code == 401 and
    res_c2_invalid.json().get("detail") in ["Login required.", "Login required. Please sign in again."]
)
record(
    "no token -> 401",
    "GET /api/users with no header / invalid token",
    "401 Login required. Please sign in again.",
    f"missing={res_c2_missing.status_code} ({res_c2_missing.json().get('detail')}), invalid={res_c2_invalid.status_code} ({res_c2_invalid.json().get('detail')})",
    c2_pass
)

# --- Case 3: Organizer token -> 403 ---
res_c3 = client.get("/api/users", headers={"Authorization": f"Bearer {org_token}"})
c3_pass = (
    res_c3.status_code == 403 and
    res_c3.json().get("detail") in ["Only an Admin can manage users.", "You do not have permission to do this."]
)
record(
    "Organizer token -> 403",
    "GET /api/users with Organizer Bearer token",
    "403 You do not have permission to do this.",
    f"{res_c3.status_code} {res_c3.json().get('detail')}",
    c3_pass
)

# --- Case 4: Duplicate username ---
res_c4 = client.post(
    "/api/users",
    json={
        "name": "Another Sarah",
        "username": "sarah_org",
        "email": "sarah2@org.com",
        "role": "Organizer",
        "password": "password123"
    },
    headers={"Authorization": f"Bearer {admin_token}"}
)
c4_pass = (
    res_c4.status_code == 400 and
    res_c4.json().get("detail") == "Username already taken."
)
record(
    "duplicate username",
    "POST /api/users with existing username sarah_org",
    "400 Username already taken.",
    f"{res_c4.status_code} {res_c4.json().get('detail')}",
    c4_pass
)

# --- Case 5: Last Admin protected ---
# 5a: Admin cannot disable self
res_c5_disable = client.put(
    f"/api/users/{admin_id}",
    json={"is_active": False},
    headers={"Authorization": f"Bearer {admin_token}"}
)
# 5b: Admin cannot delete self
res_c5_delete = client.put(
    f"/api/users/{admin_id}",
    json={"role": "Organizer"},
    headers={"Authorization": f"Bearer {admin_token}"}
)
res_c5_del_call = client.delete(
    f"/api/users/{admin_id}",
    headers={"Authorization": f"Bearer {admin_token}"}
)

c5_pass = (
    res_c5_disable.status_code == 400 and
    "cannot disable your own account" in res_c5_disable.json().get("detail", "").lower() and
    res_c5_del_call.status_code == 400 and
    "cannot delete your own account" in res_c5_del_call.json().get("detail", "").lower()
)
record(
    "last Admin protected",
    f"PUT /api/users/{admin_id} disable / delete self",
    "400 Cannot disable or delete own Admin account",
    f"disable={res_c5_disable.status_code} ({res_c5_disable.json().get('detail')}), delete={res_c5_del_call.status_code} ({res_c5_del_call.json().get('detail')})",
    c5_pass
)

# --- Case 6: Disabled user cannot log in ---
# Disable sarah_org
res_disable_sarah = client.put(
    f"/api/users/{sarah_id}",
    json={"is_active": False},
    headers={"Authorization": f"Bearer {admin_token}"}
)
all_responses.append(res_disable_sarah.json())
res_c6_login = client.post(
    "/api/login",
    json={"username": "sarah_org", "password": "password123"}
)
c6_pass = (
    res_c6_login.status_code == 403 and
    res_c6_login.json().get("detail") == "This account is disabled."
)
record(
    "disabled user cannot log in",
    "POST /api/login with disabled user credentials",
    "403 This account is disabled.",
    f"{res_c6_login.status_code} {res_c6_login.json().get('detail')}",
    c6_pass
)

# --- Case 7: Self sign-up with role 'Admin' sent still creates an Attendee ---
signup_payload = {
    "name": "Sneaky Attendee",
    "email": "sneaky@email.com",
    "username": "sneaky_att",
    "password": "password123",
    "role": "Admin"  # Should be IGNORED
}
res_c7_signup = client.post("/api/register", json=signup_payload)
c7_data = res_c7_signup.json()
all_responses.append(c7_data)
# Try logging in as sneaky_att to check stored role
res_c7_login = client.post("/api/login", json={"username": "sneaky_att", "password": "password123"})
c7_login_data = res_c7_login.json()
all_responses.append(c7_login_data)
c7_pass = (
    res_c7_signup.status_code == 201 and
    c7_data.get("role") == "Attendee" and
    c7_login_data.get("role") == "Attendee"
)
record(
    "self sign-up with role Admin sent still creates an Attendee",
    signup_payload,
    "201 Created with role=Attendee (Admin role ignored)",
    f"{res_c7_signup.status_code} signup_role={c7_data.get('role')} login_role={c7_login_data.get('role')}",
    c7_pass
)

# --- Case 8: For each of the four roles, a user created by an Admin can log in with right role & vendor_id ---
role_test_users = [
    {"role": "Admin", "name": "Created Admin", "username": "created_admin", "email": "cadmin@example.com", "password": "Password123!", "vendor_id": None},
    {"role": "Organizer", "name": "Created Org", "username": "created_org", "email": "corg@example.com", "password": "Password123!", "vendor_id": None},
    {"role": "Vendor", "name": "Created Vendor", "username": "created_vendor", "email": "cvendor@example.com", "password": "Password123!", "vendor_id": 1},
    {"role": "Attendee", "name": "Created Attendee", "username": "created_att", "email": "catt@example.com", "password": "Password123!", "vendor_id": None},
]
c8_all_ok = True
c8_details = []
for u in role_test_users:
    r_create = client.post("/api/users", json=u, headers={"Authorization": f"Bearer {admin_token}"})
    all_responses.append(r_create.json())
    r_login = client.post("/api/login", json={"username": u["username"], "password": u["password"]})
    all_responses.append(r_login.json())
    l_data = r_login.json()
    ok = (
        r_create.status_code == 201 and
        r_login.status_code == 200 and
        l_data.get("role") == u["role"] and
        (u["role"] != "Vendor" or l_data.get("vendor_id") == 1) and
        bool(l_data.get("token"))
    )
    if not ok:
        c8_all_ok = False
    c8_details.append(f"{u['role']}: status={r_login.status_code} role={l_data.get('role')}")

record(
    "four roles created by Admin can log in with right role & vendor_id",
    "Admin creates Admin, Organizer, Vendor (vendor_id=1), Attendee then logs in with each",
    "All 4 get status 200, correct role, and vendor_id for Vendor",
    ", ".join(c8_details),
    c8_all_ok
)

# --- Case 9: User created through POST /api/register can log in ---
reg_payload = {
    "name": "Registered User",
    "email": "reguser@example.com",
    "username": "reg_user",
    "password": "Password123!"
}
r_reg = client.post("/api/register", json=reg_payload)
all_responses.append(r_reg.json())
r_reg_login = client.post("/api/login", json={"username": "reg_user", "password": "Password123!"})
reg_login_data = r_reg_login.json()
all_responses.append(reg_login_data)
c9_pass = (
    r_reg.status_code == 201 and
    r_reg_login.status_code == 200 and
    reg_login_data.get("role") == "Attendee" and
    bool(reg_login_data.get("token"))
)
record(
    "user created through POST /api/register can log in",
    "POST /api/register then POST /api/login",
    "201 Created and 200 Login with role=Attendee",
    f"register={r_reg.status_code}, login={r_reg_login.status_code} role={reg_login_data.get('role')}",
    c9_pass
)

# --- Case 10: After an Admin resets a password, new password works and old one is rejected ---
reset_target_user = client.post("/api/users", json={
    "name": "Reset Test User",
    "username": "reset_target",
    "email": "resettarget@example.com",
    "role": "Organizer",
    "password": "OldPassword123!"
}, headers={"Authorization": f"Bearer {admin_token}"}).json()
reset_target_id = reset_target_user.get("id")

# Admin resets password
r_reset = client.put(f"/api/users/{reset_target_id}", json={"password": "NewPassword456!"}, headers={"Authorization": f"Bearer {admin_token}"})
all_responses.append(r_reset.json())

# Try old password -> 401
r_old_login = client.post("/api/login", json={"username": "reset_target", "password": "OldPassword123!"})
all_responses.append(r_old_login.json())

# Try new password -> 200
r_new_login = client.post("/api/login", json={"username": "reset_target", "password": "NewPassword456!"})
all_responses.append(r_new_login.json())

c10_pass = (
    r_reset.status_code == 200 and
    r_old_login.status_code == 401 and
    r_old_login.json().get("detail") == "Invalid username or password." and
    r_new_login.status_code == 200 and
    bool(r_new_login.json().get("token"))
)
record(
    "admin resets password: new password works, old one rejected",
    "PUT /api/users/{id} with new password; login with old and new password",
    "Old password returns 401 Invalid username or password., new password returns 200",
    f"old={r_old_login.status_code} ({r_old_login.json().get('detail')}), new={r_new_login.status_code}",
    c10_pass
)

# --- Case 11: After an Admin changes a user's role, login returns the new role ---
role_target_user = client.post("/api/users", json={
    "name": "Role Change User",
    "username": "role_target",
    "email": "roletarget@example.com",
    "role": "Attendee",
    "password": "Password123!"
}, headers={"Authorization": f"Bearer {admin_token}"}).json()
role_target_id = role_target_user.get("id")

# Admin promotes Attendee to Organizer
r_role_change = client.put(f"/api/users/{role_target_id}", json={"role": "Organizer"}, headers={"Authorization": f"Bearer {admin_token}"})
all_responses.append(r_role_change.json())

r_role_login = client.post("/api/login", json={"username": "role_target", "password": "Password123!"})
role_login_data = r_role_login.json()
all_responses.append(role_login_data)

c11_pass = (
    r_role_change.status_code == 200 and
    r_role_login.status_code == 200 and
    role_login_data.get("role") == "Organizer"
)
record(
    "admin changes user role: login returns the new role",
    "PUT /api/users/{id} role=Organizer; then login",
    "Login returns 200 with role=Organizer",
    f"status={r_role_login.status_code} role={role_login_data.get('role')}",
    c11_pass
)

# --- Case 12: Disabled user cannot log in, and can log in again after being re-enabled ---
toggle_user = client.post("/api/users", json={
    "name": "Toggle User",
    "username": "toggle_user",
    "email": "toggle@example.com",
    "role": "Organizer",
    "password": "Password123!"
}, headers={"Authorization": f"Bearer {admin_token}"}).json()
toggle_id = toggle_user.get("id")

# Disable user
r_dis = client.put(f"/api/users/{toggle_id}", json={"is_active": False}, headers={"Authorization": f"Bearer {admin_token}"})
all_responses.append(r_dis.json())
r_dis_login = client.post("/api/login", json={"username": "toggle_user", "password": "Password123!"})
all_responses.append(r_dis_login.json())

# Re-enable user
r_ena = client.put(f"/api/users/{toggle_id}", json={"is_active": True}, headers={"Authorization": f"Bearer {admin_token}"})
all_responses.append(r_ena.json())
r_ena_login = client.post("/api/login", json={"username": "toggle_user", "password": "Password123!"})
all_responses.append(r_ena_login.json())

c12_pass = (
    r_dis_login.status_code == 403 and
    r_dis_login.json().get("detail") == "This account is disabled." and
    r_ena_login.status_code == 200 and
    bool(r_ena_login.json().get("token"))
)
record(
    "disabled user cannot log in, can log in after being re-enabled",
    "Disable user -> login, then enable user -> login",
    "Disabled returns 403 This account is disabled., re-enabled returns 200",
    f"disabled={r_dis_login.status_code} ({r_dis_login.json().get('detail')}), re-enabled={r_ena_login.status_code}",
    c12_pass
)

# --- Case 13: Login ignores capitals and spaces in the username ---
case_user = client.post("/api/users", json={
    "name": "Casing User",
    "username": "CaseSpaceUser",
    "email": "casespace@example.com",
    "role": "Attendee",
    "password": "Password123!"
}, headers={"Authorization": f"Bearer {admin_token}"}).json()

r_caps = client.post("/api/login", json={"username": "CASESPACEUSER", "password": "Password123!"})
r_spaces = client.post("/api/login", json={"username": "  casespaceuser  ", "password": "Password123!"})
r_mixed = client.post("/api/login", json={"username": " CaseSpaceUser ", "password": "Password123!"})
all_responses.extend([r_caps.json(), r_spaces.json(), r_mixed.json()])

c13_pass = (
    r_caps.status_code == 200 and
    r_spaces.status_code == 200 and
    r_mixed.status_code == 200
)
record(
    "login ignores capitals and spaces in the username",
    "Log in with 'CASESPACEUSER', '  casespaceuser  ', and ' CaseSpaceUser '",
    "All three variants log in successfully with status 200",
    f"caps={r_caps.status_code}, spaces={r_spaces.status_code}, mixed={r_mixed.status_code}",
    c13_pass
)

# --- Case 14: Wrong password returns 'Invalid username or password.' without revealing which ---
r_wrong_pwd = client.post("/api/login", json={"username": "admin", "password": "WrongPassword999!"})
r_nonexistent = client.post("/api/login", json={"username": "no_such_user_exists_123", "password": "AnyPassword!"})
all_responses.extend([r_wrong_pwd.json(), r_nonexistent.json()])

c14_pass = (
    r_wrong_pwd.status_code == 401 and
    r_wrong_pwd.json().get("detail") == "Invalid username or password." and
    r_nonexistent.status_code == 401 and
    r_nonexistent.json().get("detail") == "Invalid username or password."
)
record(
    "wrong password returns 'Invalid username or password.' without revealing which",
    "POST /api/login with wrong password and with non-existent username",
    "Both return 401 with exact detail 'Invalid username or password.'",
    f"wrong_pwd={r_wrong_pwd.status_code} ({r_wrong_pwd.json().get('detail')}), nonexistent={r_nonexistent.status_code} ({r_nonexistent.json().get('detail')})",
    c14_pass
)

# --- Case 15: Password hash never in a response ---
# Fetch users list as admin to verify
res_list = client.get("/api/users", headers={"Authorization": f"Bearer {admin_token}"})
list_data = res_list.json()
for u in list_data:
    all_responses.append(u)

hash_leaked = False
for item in all_responses:
    if isinstance(item, dict):
        if "password" in item or "password_hash" in item or "hash" in item:
            hash_leaked = True
            break
        for k, v in item.items():
            if isinstance(v, str) and "$" in v and len(v) > 40:
                hash_leaked = True
                break

c15_pass = (not hash_leaked)
record(
    "password hash never in a response",
    "Auditing all user API responses (/login, /register, /users, GET/POST/PUT)",
    "No password or hash keys/values present in any response",
    f"hash_leaked={hash_leaked}",
    c15_pass
)

# --- Case 16: User created without a password logs in with default password and must_change_password is true ---
from auth import DEFAULT_PASSWORD

r_create_nopwd = client.post("/api/users", json={
    "name": "Default Pwd User",
    "username": "default_pwd_user",
    "email": "defaultpwd@example.com",
    "role": "Organizer"
}, headers={"Authorization": f"Bearer {admin_token}"})
all_responses.append(r_create_nopwd.json())
nopwd_user_id = r_create_nopwd.json().get("id")

r_login_nopwd = client.post("/api/login", json={
    "username": "default_pwd_user",
    "password": DEFAULT_PASSWORD
})
all_responses.append(r_login_nopwd.json())
nopwd_login_data = r_login_nopwd.json()
nopwd_token = nopwd_login_data.get("token")

c16_pass = (
    r_create_nopwd.status_code == 201 and
    r_login_nopwd.status_code == 200 and
    nopwd_login_data.get("must_change_password") is True and
    bool(nopwd_token)
)
record(
    "user created without password logs in with default password and must_change_password=True",
    "POST /api/users without password -> POST /api/login with DEFAULT_PASSWORD",
    "Status 200 and must_change_password == True",
    f"status={r_login_nopwd.status_code}, must_change_password={nopwd_login_data.get('must_change_password')}",
    c16_pass
)

# --- Case 17: User with must_change_password=True gets 403 on GET /api/events ---
r_events_blocked = client.get("/api/events", headers={"Authorization": f"Bearer {nopwd_token}"})
all_responses.append(r_events_blocked.json())

c17_pass = (
    r_events_blocked.status_code == 403 and
    r_events_blocked.json().get("detail") == "You must change your password first."
)
record(
    "user with must_change_password gets 403 'You must change your password first.'",
    "GET /api/events with token having must_change_password=True",
    "403 'You must change your password first.'",
    f"status={r_events_blocked.status_code}, detail='{r_events_blocked.json().get('detail')}'",
    c17_pass
)

# --- Case 18: All four wrong-input error messages on POST /api/change-password ---
# 1. Current password incorrect
r_err1 = client.post("/api/change-password", json={
    "current_password": "WrongCurrentPassword123",
    "new_password": "NewValidPassword123"
}, headers={"Authorization": f"Bearer {nopwd_token}"})

# 2. Password < 6 chars
r_err2 = client.post("/api/change-password", json={
    "current_password": DEFAULT_PASSWORD,
    "new_password": "123"
}, headers={"Authorization": f"Bearer {nopwd_token}"})

# 3. New password same as old
r_err3 = client.post("/api/change-password", json={
    "current_password": DEFAULT_PASSWORD,
    "new_password": DEFAULT_PASSWORD
}, headers={"Authorization": f"Bearer {nopwd_token}"})

# 4. Choose password other than default one (tested with user who has different password)
# First let's create a temporary user with a non-default password to test error 4
r_create_temp = client.post("/api/users", json={
    "name": "Temp User",
    "username": "temp_user_err4",
    "email": "temp4@example.com",
    "role": "Organizer",
    "password": "CustomPassword123"
}, headers={"Authorization": f"Bearer {admin_token}"})
r_login_temp = client.post("/api/login", json={"username": "temp_user_err4", "password": "CustomPassword123"})
temp_token = r_login_temp.json().get("token")

r_err4 = client.post("/api/change-password", json={
    "current_password": "CustomPassword123",
    "new_password": DEFAULT_PASSWORD
}, headers={"Authorization": f"Bearer {temp_token}"})

all_responses.extend([r_err1.json(), r_err2.json(), r_err3.json(), r_err4.json()])

c18_pass = (
    r_err1.status_code == 400 and r_err1.json().get("detail") == "Current password is incorrect." and
    r_err2.status_code == 400 and r_err2.json().get("detail") == "Password must be at least 6 characters." and
    r_err3.status_code == 400 and r_err3.json().get("detail") == "New password must be different from the old one." and
    r_err4.status_code == 400 and r_err4.json().get("detail") == "Choose a password other than the default one."
)
record(
    "all four wrong-input error messages on POST /api/change-password",
    "Invalid inputs to POST /api/change-password",
    "Exact details: 'Current password is incorrect.', 'Password must be at least 6 characters.', 'New password must be different from the old one.', 'Choose a password other than the default one.'",
    f"err1='{r_err1.json().get('detail')}', err2='{r_err2.json().get('detail')}', err3='{r_err3.json().get('detail')}', err4='{r_err4.json().get('detail')}'",
    c18_pass
)

# --- Case 19: Successful POST /api/change-password clears flag and allows API usage ---
r_change_success = client.post("/api/change-password", json={
    "current_password": DEFAULT_PASSWORD,
    "new_password": "BrandNewPassword123"
}, headers={"Authorization": f"Bearer {nopwd_token}"})
all_responses.append(r_change_success.json())

# Now GET /api/events should succeed
r_events_after = client.get("/api/events", headers={"Authorization": f"Bearer {nopwd_token}"})
all_responses.append(r_events_after.json())

c19_pass = (
    r_change_success.status_code == 200 and
    r_change_success.json().get("must_change_password") is False and
    r_events_after.status_code == 200
)
record(
    "change password clears flag and unlocks API endpoints",
    "POST /api/change-password with valid new password -> GET /api/events",
    "Change status 200, must_change_password=False, GET /api/events returns 200",
    f"change_status={r_change_success.status_code}, flag={r_change_success.json().get('must_change_password')}, events_status={r_events_after.status_code}",
    c19_pass
)

# --- Case 20: Admin reset sets must_change_password flag again ---
r_admin_reset = client.put(f"/api/users/{nopwd_user_id}", json={
    "password": "AnotherNewPassword456"
}, headers={"Authorization": f"Bearer {admin_token}"})
all_responses.append(r_admin_reset.json())

r_login_after_reset = client.post("/api/login", json={
    "username": "default_pwd_user",
    "password": "AnotherNewPassword456"
})
all_responses.append(r_login_after_reset.json())
reset_login_data = r_login_after_reset.json()
reset_token = reset_login_data.get("token")

r_events_blocked_again = client.get("/api/events", headers={"Authorization": f"Bearer {reset_token}"})

c20_pass = (
    r_admin_reset.status_code == 200 and
    r_login_after_reset.status_code == 200 and
    reset_login_data.get("must_change_password") is True and
    r_events_blocked_again.status_code == 403 and
    r_events_blocked_again.json().get("detail") == "You must change your password first."
)
record(
    "admin reset sets must_change_password flag again",
    "Admin PUT /api/users/{id} with new password -> login -> flag is True and 403 on API",
    "must_change_password=True, GET /api/events returns 403",
    f"reset_status={r_admin_reset.status_code}, flag={reset_login_data.get('must_change_password')}, events_status={r_events_blocked_again.status_code}",
    c20_pass
)

# --- Case 21: Seeded vendor (sarah@technova.com) logs in with default password and sees only their data ---
r_vendor_login = client.post("/api/login", json={
    "username": "sarah@technova.com",
    "password": DEFAULT_PASSWORD
})
all_responses.append(r_vendor_login.json())
v_data = r_vendor_login.json()
v_token = v_data.get("token")

# Change password so vendor can call endpoints
client.post("/api/change-password", json={
    "current_password": DEFAULT_PASSWORD,
    "new_password": "SarahTechnovaPassword123"
}, headers={"Authorization": f"Bearer {v_token}"})

r_v_vendors = client.get("/api/vendors", headers={"Authorization": f"Bearer {v_token}"})
v_list = r_v_vendors.json() if r_v_vendors.status_code == 200 else []
r_v_own = client.get("/api/vendors/1", headers={"Authorization": f"Bearer {v_token}"})
r_v_other = client.get("/api/vendors/2", headers={"Authorization": f"Bearer {v_token}"})

c21_pass = (
    r_vendor_login.status_code == 200 and
    v_data.get("must_change_password") is True and
    v_data.get("role") == "Vendor" and
    v_data.get("vendor_id") == 1 and
    r_v_vendors.status_code == 200 and
    len(v_list) == 1 and v_list[0].get("id") == 1 and
    r_v_own.status_code == 200 and
    r_v_other.status_code == 403
)
record(
    "seeded vendor logs in with default password and sees only their own data",
    "POST /api/login for sarah@technova.com with DEFAULT_PASSWORD -> GET /api/vendors and /api/vendors/1",
    "Status 200, must_change_password=True, role=Vendor, vendor_id=1, only TechNova data accessible",
    f"login={r_vendor_login.status_code}, role={v_data.get('role')}, vendor_id={v_data.get('vendor_id')}, vendors_count={len(v_list)}, own={r_v_own.status_code}, other={r_v_other.status_code}",
    c21_pass
)

# --- Case 22: Seeded attendee (priya@email.com) logs in with default password and sees only their data ---
r_att_login = client.post("/api/login", json={
    "username": "priya@email.com",
    "password": DEFAULT_PASSWORD
})
all_responses.append(r_att_login.json())
att_data = r_att_login.json()
att_token = att_data.get("token")

# Change password so attendee can call endpoints
client.post("/api/change-password", json={
    "current_password": DEFAULT_PASSWORD,
    "new_password": "PriyaAttendeePassword123"
}, headers={"Authorization": f"Bearer {att_token}"})

r_att_regs = client.get("/api/attendees", headers={"Authorization": f"Bearer {att_token}"})
att_regs_list = r_att_regs.json() if r_att_regs.status_code == 200 else []

c22_pass = (
    r_att_login.status_code == 200 and
    att_data.get("must_change_password") is True and
    att_data.get("role") == "Attendee" and
    att_data.get("email") == "priya@email.com" and
    r_att_regs.status_code == 200 and
    len(att_regs_list) == 1 and
    att_regs_list[0].get("email") == "priya@email.com" and
    att_regs_list[0].get("ticket_id") == "EVT1001"
)
record(
    "seeded attendee logs in with default password and sees only their own data",
    "POST /api/login for priya@email.com with DEFAULT_PASSWORD -> GET /api/attendees",
    "Status 200, must_change_password=True, role=Attendee, only priya's registrations returned",
    f"login={r_att_login.status_code}, role={att_data.get('role')}, email={att_data.get('email')}, regs_count={len(att_regs_list)}",
    c22_pass
)

# --- Case 23: The four demo logins do not have to change their password ---
demo_logins = [
    ("admin", "admin123", "Admin"),
    ("organizer", "org123", "Organizer"),
    ("vendor", "vendor123", "Vendor"),
    ("attendee", "att123", "Attendee"),
]
c23_all_pass = True
c23_details = []

for u_name, u_pwd, u_role in demo_logins:
    r_demo = client.post("/api/login", json={"username": u_name, "password": u_pwd})
    all_responses.append(r_demo.json())
    d_json = r_demo.json()
    d_flag = d_json.get("must_change_password")
    d_token = d_json.get("token")
    # Verify they can access an endpoint without 403
    r_access = client.get("/api/events", headers={"Authorization": f"Bearer {d_token}"})
    ok = (r_demo.status_code == 200 and d_flag is False and r_access.status_code == 200)
    if not ok:
        c23_all_pass = False
    c23_details.append(f"{u_name}: status={r_demo.status_code}, must_change={d_flag}, api={r_access.status_code}")

record(
    "four demo logins do not have to change their password",
    "Log in as admin, organizer, vendor, attendee with demo passwords",
    "All status 200, must_change_password=False, GET /api/events status 200",
    "; ".join(c23_details),
    c23_all_pass
)

print("=" * 60)
passed_count = sum(1 for r in results if r["result"] == "PASS")
failed_count = sum(1 for r in results if r["result"] == "FAIL")
print(f"USER MANAGEMENT TESTS COMPLETE: {passed_count}/{len(results)} PASSED")

# Append to TEST_REPORT.md
report_path = os.path.join(os.path.dirname(__file__), "TEST_REPORT.md")
with open(report_path, "a", encoding="utf-8") as f:
    f.write("\n\n## User Management Test Report\n\n")
    f.write(f"Generated at: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    f.write("| # | Test case | Input | Expected | Actual | Result |\n")
    f.write("|---|---|---|---|---|---|\n")
    for r in results:
        f.write(f"| {r['num']} | {r['name']} | {r['input']} | {r['expected']} | {r['actual']} | {r['result']} |\n")
    f.write(f"\n**Total Tests**: {len(results)} | **Passed**: {passed_count} | **Failed**: {failed_count}\n")

print(f"Report appended to {report_path}")
print("=" * 60)
