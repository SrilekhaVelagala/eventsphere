import io
import logging
import os
import sqlite3
import subprocess
import sys
import tempfile

# Ensure backend directory is on path
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(BACKEND_DIR, ".."))
TOOLS_DIR = os.path.join(ROOT_DIR, "tools")
for _p in (BACKEND_DIR, TOOLS_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fastapi.testclient import TestClient

import config
import database
import main
import models
import seed
import seed_history
from backup_db import create_backup
from rate_limiter import reset_all_rate_limits


class MemoryLogHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records: list[str] = []

    def emit(self, record):
        self.records.append(self.format(record))


def run_tests() -> bool:
    passed = 0
    total = 0

    def assert_test(cond: bool, name: str):
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
            print(f"[PASS] {name}")
        else:
            print(f"[FAIL] {name}")

    print("\n========================================================")
    print("         PRODUCTION SAFETY & HARDENING SUITE            ")
    print("========================================================")

    orig_db_path = database.get_current_db_path()
    orig_db_env = os.environ.get("EVENTSPHERE_DB")
    orig_env = config.ENVIRONMENT
    orig_demo_pw = config.DEMO_PASSWORD
    orig_cors = list(config.CORS_ORIGINS)
    orig_allow_local = config.ALLOW_LOCALHOST_CORS
    orig_trust_proxy = config.TRUST_PROXY
    orig_backups_dir = config.BACKUPS_DIR
    orig_seed_on_empty = config.SEED_ON_EMPTY
    orig_demo_hist = config.DEMO_HISTORY_ON_EMPTY
    orig_disable_sched = config.DISABLE_SCHEDULER

    tmp_dir_obj = tempfile.TemporaryDirectory(prefix="eventsphere_prod_test_", ignore_cleanup_errors=True)
    tmp_dir = tmp_dir_obj.name
    temp_db = os.path.join(tmp_dir, "prod_test.db")
    temp_backups = os.path.join(tmp_dir, "backups")

    try:
        # ---------------------------------------------------------
        # 1. PRODUCTION CORS STARTUP VALIDATION
        # ---------------------------------------------------------
        cors_empty_err = False
        try:
            config.validate_cors_origins([], environment="production", allow_localhost=False)
        except RuntimeError:
            cors_empty_err = True
        assert_test(cors_empty_err, "1.1 Production rejects empty CORS_ORIGINS")

        cors_star_err = False
        try:
            config.validate_cors_origins(["*"], environment="production", allow_localhost=False)
        except RuntimeError:
            cors_star_err = True
        assert_test(cors_star_err, "1.2 Production rejects wildcard '*' CORS_ORIGINS")

        cors_local_err = False
        try:
            config.validate_cors_origins(["http://localhost:8080"], environment="production", allow_localhost=False)
        except RuntimeError:
            cors_local_err = True
        assert_test(cors_local_err, "1.3 Production rejects localhost CORS without ALLOW_LOCALHOST_CORS=true")

        cors_local_allowed = True
        try:
            config.validate_cors_origins(["http://localhost:8080"], environment="production", allow_localhost=True)
            config.validate_cors_origins(["https://eventsphere.example.com"], environment="production", allow_localhost=False)
        except RuntimeError:
            cors_local_allowed = False
        assert_test(cors_local_allowed, "1.4 Production accepts public domain origins and localhost when allowed")

        # ---------------------------------------------------------
        # 2. DEMO_PASSWORD REQUIRED FOR PRODUCTION SEEDING
        # ---------------------------------------------------------
        missing_pw_db = os.path.join(tmp_dir, "missing_pw.db")
        res_missing = subprocess.run(
            [sys.executable, os.path.join(BACKEND_DIR, "seed.py")],
            env={
                **os.environ,
                "ENVIRONMENT": "production",
                "EVENTSPHERE_DB": missing_pw_db,
                "DEMO_PASSWORD": "",
            },
            capture_output=True,
            text=True,
            cwd=BACKEND_DIR,
        )
        assert_test(
            res_missing.returncode != 0
            and not os.path.exists(missing_pw_db)
            and "DEMO_PASSWORD" in (res_missing.stdout + res_missing.stderr),
            "2.1 Production seed.py refuses empty DEMO_PASSWORD without creating DB",
        )

        short_pw_db = os.path.join(tmp_dir, "short_pw.db")
        res_short = subprocess.run(
            [sys.executable, os.path.join(BACKEND_DIR, "seed.py")],
            env={
                **os.environ,
                "ENVIRONMENT": "production",
                "EVENTSPHERE_DB": short_pw_db,
                "DEMO_PASSWORD": "short12345",
            },
            capture_output=True,
            text=True,
            cwd=BACKEND_DIR,
        )
        assert_test(
            res_short.returncode != 0 and not os.path.exists(short_pw_db),
            "2.2 Production seed.py refuses short (<12 chars) DEMO_PASSWORD",
        )

        # Startup SEED_ON_EMPTY refusal logs clear error and keeps DB empty
        refusal_db = os.path.join(tmp_dir, "refusal_startup.db")
        os.environ["EVENTSPHERE_DB"] = refusal_db
        database.rebind_engine(refusal_db)
        models.Base.metadata.create_all(bind=database.engine)
        config.ENVIRONMENT = "production"
        config.DEMO_PASSWORD = "short"
        config.CORS_ORIGINS = ["https://eventsphere.example.com"]
        config.ALLOW_LOCALHOST_CORS = False
        config.SEED_ON_EMPTY = True
        config.DISABLE_SCHEDULER = True
        config.BACKUPS_DIR = temp_backups

        err_handler = MemoryLogHandler()
        err_handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
        ev_logger = logging.getLogger("eventsphere")
        ev_logger.addHandler(err_handler)
        try:
            main.start_scheduler()
        finally:
            ev_logger.removeHandler(err_handler)

        db_check = database.SessionLocal()
        try:
            ev_cnt = db_check.query(models.Event).count()
            usr_cnt = db_check.query(models.User).count()
        finally:
            db_check.close()

        assert_test(
            ev_cnt == 0 and usr_cnt == 0 and any("Refusing to seed" in r for r in err_handler.records),
            "2.3 Startup SEED_ON_EMPTY in production refuses short DEMO_PASSWORD and logs error",
        )

        # Seed with valid >= 12-char DEMO_PASSWORD in production
        prod_demo_pw = "ProdSecureDemo#2026"
        os.environ["EVENTSPHERE_DB"] = temp_db
        database.rebind_engine(temp_db)
        models.Base.metadata.create_all(bind=database.engine)
        config.ENVIRONMENT = "production"
        config.DEMO_PASSWORD = prod_demo_pw
        config.SEED_ON_EMPTY = True
        config.DEMO_HISTORY_ON_EMPTY = False
        seed.seed_database()

        # Verify seed_history extra users also receive DEMO_PASSWORD in production
        hist_db = database.SessionLocal()
        try:
            seed_history.seed_additional_demo_data(hist_db)
            all_users = hist_db.query(models.User).all()
        finally:
            hist_db.close()

        main_users = {u.username: u for u in all_users if u.username in ("admin", "organizer", "vendor", "attendee")}
        extra_users = [u for u in all_users if u.username not in ("admin", "organizer", "vendor", "attendee")]
        assert_test(
            len(main_users) == 4
            and all(not u.must_change_password for u in main_users.values())
            and len(extra_users) >= 8
            and all(u.must_change_password for u in extra_users),
            "2.4 Production seed keeps must_change_password=False for 4 demo logins and True for others",
        )

        client = TestClient(main.app)
        reset_all_rate_limits()

        # Old publicly known defaults must fail in production
        old_failed = True
        for uname, old_pw in [
            ("admin", "admin123"),
            ("organizer", "org123"),
            ("vendor", "vendor123"),
            ("attendee", "att123"),
            ("sarah@technova.com", "EventSphere@123"),
            ("priya@email.com", "EventSphere@123"),
        ]:
            r_old = client.post("/api/login", json={"username": uname, "password": old_pw})
            if r_old.status_code != 401:
                old_failed = False
                break
        assert_test(old_failed, "2.5 Old dev passwords fail with 401 in production-seeded DB")

        reset_all_rate_limits()
        new_pw_ok = True
        admin_tok = None
        org_tok = None
        for uname in ("admin", "organizer", "vendor", "attendee", "sarah@technova.com", "priya@email.com"):
            r_ok = client.post("/api/login", json={"username": uname, "password": prod_demo_pw})
            if r_ok.status_code != 200 or not r_ok.json().get("token"):
                new_pw_ok = False
                break
            if uname == "admin":
                admin_tok = r_ok.json()["token"]
            elif uname == "organizer":
                org_tok = r_ok.json()["token"]
        assert_test(new_pw_ok and admin_tok is not None, "2.6 DEMO_PASSWORD logs in all production-seeded users")

        # ---------------------------------------------------------
        # 3. PROXY & LOGIN RATE LIMIT (TRUST_PROXY)
        # ---------------------------------------------------------
        reset_all_rate_limits()
        config.TRUST_PROXY = False
        for i in range(5):
            r_f = client.post(
                "/api/login",
                json={"username": "admin", "password": "wrong-password-1"},
                headers={"X-Forwarded-For": f"10.0.0.{i + 1}"},
            )
            assert r_f.status_code == 401
        r_blocked_no_proxy = client.post(
            "/api/login",
            json={"username": "admin", "password": "wrong-password-1"},
            headers={"X-Forwarded-For": "10.0.0.99"},
        )
        assert_test(
            r_blocked_no_proxy.status_code == 429,
            "3.1 TRUST_PROXY=false ignores X-Forwarded-For and rate-limits client IP",
        )

        reset_all_rate_limits()
        config.TRUST_PROXY = True
        for _ in range(5):
            r_f2 = client.post(
                "/api/login",
                json={"username": "admin", "password": "wrong-password-2"},
                headers={"X-Forwarded-For": "203.0.113.10"},
            )
            assert r_f2.status_code == 401
        r_blocked_ip1 = client.post(
            "/api/login",
            json={"username": "admin", "password": "wrong-password-2"},
            headers={"X-Forwarded-For": "203.0.113.10"},
        )
        r_diff_ip_ok = client.post(
            "/api/login",
            json={"username": "admin", "password": prod_demo_pw},
            headers={"X-Forwarded-For": "203.0.113.11"},
        )
        r_diff_user_same_ip_ok = client.post(
            "/api/login",
            json={"username": "organizer", "password": prod_demo_pw},
            headers={"X-Forwarded-For": "203.0.113.10"},
        )
        assert_test(
            r_blocked_ip1.status_code == 429
            and r_diff_ip_ok.status_code == 200
            and r_diff_user_same_ip_ok.status_code == 200,
            "3.2 TRUST_PROXY=true keys rate limit by (username, X-Forwarded-For IP)",
        )

        # ---------------------------------------------------------
        # 4. HTTPS READINESS (HSTS)
        # ---------------------------------------------------------
        config.ENVIRONMENT = "production"
        r_http = client.get("/api/health")
        r_xfp_http = client.get("/api/health", headers={"X-Forwarded-Proto": "http"})
        r_xfp_https = client.get("/api/health", headers={"X-Forwarded-Proto": "https"})
        config.ENVIRONMENT = "development"
        r_dev_https = client.get("/api/health", headers={"X-Forwarded-Proto": "https"})
        assert_test(
            "Strict-Transport-Security" not in r_http.headers
            and "Strict-Transport-Security" not in r_xfp_http.headers
            and r_xfp_https.headers.get("Strict-Transport-Security") == "max-age=31536000"
            and "Strict-Transport-Security" not in r_dev_https.headers,
            "4.1 HSTS max-age=31536000 emitted ONLY in production with X-Forwarded-Proto=https",
        )

        # ---------------------------------------------------------
        # 5. ONLINE SQLITE BACKUP & ADMIN ENDPOINT
        # ---------------------------------------------------------
        for _ in range(9):
            create_backup(db_path=temp_db, backups_dir=temp_backups, keep=7)
        retained = [f for f in os.listdir(temp_backups) if f.endswith(".db")]
        assert_test(
            len(retained) == 7,
            "5.1 backup_db.py retains only the newest 7 backups",
        )

        r_bkp_anon = client.get("/api/system/backup")
        r_bkp_org = client.get("/api/system/backup", headers={"Authorization": f"Bearer {org_tok}"})
        r_bkp_adm = client.get("/api/system/backup", headers={"Authorization": f"Bearer {admin_tok}"})
        bkp_json = r_bkp_adm.json() if r_bkp_adm.status_code == 200 else {}
        bkp_file = bkp_json.get("filename", "")
        bkp_path = os.path.join(temp_backups, bkp_file)
        bkp_readable = False
        if bkp_file and os.path.exists(bkp_path):
            c = sqlite3.connect(bkp_path)
            try:
                cnt = c.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                bkp_readable = cnt >= 1
            finally:
                c.close()

        assert_test(
            r_bkp_anon.status_code == 401
            and r_bkp_org.status_code == 403
            and r_bkp_adm.status_code == 200
            and bkp_file.startswith("eventsphere_backup_")
            and bkp_file.endswith(".db")
            and bkp_json.get("backups_kept") == 7
            and bkp_readable,
            "5.2 GET /api/system/backup is Admin-only, returns filename JSON, and produces valid DB backup",
        )

        # ---------------------------------------------------------
        # 6. /api/health, /api/health/ready & SAFE REQUEST LOGGING
        # ---------------------------------------------------------
        r_health = client.get("/api/health")
        r_ready_ok = client.get("/api/health/ready")

        # Point engine to a non-existent DB path to verify /api/health/ready returns 503
        broken_db = os.path.join(tmp_dir, "does_not_exist.db")
        os.environ["EVENTSPHERE_DB"] = broken_db
        database.rebind_engine(broken_db)
        r_ready_fail = client.get("/api/health/ready")
        os.environ["EVENTSPHERE_DB"] = temp_db
        database.rebind_engine(temp_db)

        assert_test(
            r_health.status_code == 200
            and r_health.json().get("status") == "healthy"
            and r_ready_ok.status_code == 200
            and r_ready_ok.json().get("database") == "connected"
            and r_ready_fail.status_code == 503,
            "6.1 /api/health stays minimal 200 and /api/health/ready checks DB (200 ready / 503 missing)",
        )

        # Verify request logs have 1 line per request (method, path, status, ms) and zero secrets
        mem_logs = MemoryLogHandler()
        mem_logs.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
        root_logger = logging.getLogger()
        ev_logger = logging.getLogger("eventsphere")
        prev_ev_level = ev_logger.level
        ev_logger.setLevel(logging.INFO)
        root_logger.addHandler(mem_logs)
        try:
            reset_all_rate_limits()
            secret_pw = prod_demo_pw
            r_log_login = client.post("/api/login", json={"username": "admin", "password": secret_pw})
            tok_secret = r_log_login.json()["token"]
            client.get("/api/events", headers={"Authorization": f"Bearer {tok_secret}"})
        finally:
            root_logger.removeHandler(mem_logs)
            ev_logger.setLevel(prev_ev_level)

        log_blob = "\n".join(mem_logs.records)
        ev_lines = [line for line in mem_logs.records if "eventsphere" in line]
        has_req_lines = (
            any("POST /api/login 200" in l and "ms" in l for l in ev_lines)
            and any("GET /api/events 200" in l and "ms" in l for l in ev_lines)
        )
        no_secret_leak = (secret_pw not in log_blob) and (tok_secret not in log_blob)
        assert_test(
            has_req_lines and no_secret_leak,
            "6.2 Request logs include method/path/status/ms with zero passwords or bearer tokens",
        )

        print("\n========================================================")
        print(f"COMPLETE: {passed}/{total} PASSED")
        print("========================================================")
        return passed == total
    finally:
        config.ENVIRONMENT = orig_env
        config.DEMO_PASSWORD = orig_demo_pw
        config.CORS_ORIGINS = orig_cors
        config.ALLOW_LOCALHOST_CORS = orig_allow_local
        config.TRUST_PROXY = orig_trust_proxy
        config.BACKUPS_DIR = orig_backups_dir
        config.SEED_ON_EMPTY = orig_seed_on_empty
        config.DEMO_HISTORY_ON_EMPTY = orig_demo_hist
        config.DISABLE_SCHEDULER = orig_disable_sched
        if orig_db_env is None:
            os.environ.pop("EVENTSPHERE_DB", None)
        else:
            os.environ["EVENTSPHERE_DB"] = orig_db_env
        database.rebind_engine(orig_db_path)
        reset_all_rate_limits()
        try:
            database.engine.dispose()
        except Exception:
            pass
        tmp_dir_obj.cleanup()


if __name__ == "__main__":
    ok = run_tests()
    sys.exit(0 if ok else 1)
