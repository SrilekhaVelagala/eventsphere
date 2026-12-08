import os
import sys
import time
import json
import math
import sqlite3
import subprocess
import httpx

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

PERF_DB = os.path.abspath(os.path.join(BACKEND_DIR, "perf.db"))
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")
PYTHON_EXE = sys.executable


def calc_percentile(sorted_data, p):
    if not sorted_data:
        return 0.0
    k = (len(sorted_data) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_data[int(k)]
    return sorted_data[int(f)] * (c - k) + sorted_data[int(c)] * (k - f)


def wait_for_health(url: str, timeout_s: float = 20.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            r = httpx.get(f"{url}/api/health", timeout=2.0)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(0.25)
    return False


def get_unchecked_tickets(limit: int = 30) -> list[str]:
    conn = sqlite3.connect(PERF_DB)
    try:
        rows = conn.execute(
            """
            SELECT ticket_id
            FROM attendees
            WHERE status = 'Confirmed'
              AND id NOT IN (SELECT attendee_id FROM attendance_records)
            ORDER BY id ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()


def measure_endpoint(client: httpx.Client, headers: dict, method: str, url: str,
                     payloads=None, n_iter: int = 30, warmup: int = 3):
    # Warmup passes (unless caller passes warmup=0 for cold test)
    for i in range(warmup):
        body = payloads[i] if isinstance(payloads, list) else payloads
        if method == "GET":
            client.get(url, headers=headers)
        elif method == "POST":
            client.post(url, json=body, headers=headers)

    times_ms = []
    status_codes = []

    start_total = time.perf_counter()
    for i in range(n_iter):
        body = payloads[warmup + i] if isinstance(payloads, list) else payloads
        t0 = time.perf_counter()
        if method == "GET":
            res = client.get(url, headers=headers)
        elif method == "POST":
            res = client.post(url, json=body, headers=headers)
        t1 = time.perf_counter()
        times_ms.append((t1 - t0) * 1000.0)
        status_codes.append(res.status_code)
    total_elapsed = time.perf_counter() - start_total

    times_ms.sort()
    return {
        "iterations": n_iter,
        "status_code": status_codes[-1] if status_codes else 0,
        "all_statuses": sorted(list(set(status_codes))),
        "min_ms": round(min(times_ms), 2),
        "p50_ms": round(calc_percentile(times_ms, 50), 2),
        "p95_ms": round(calc_percentile(times_ms, 95), 2),
        "p99_ms": round(calc_percentile(times_ms, 99), 2),
        "peak_ms": round(max(times_ms), 2),
        "throughput_rps": round(n_iter / total_elapsed, 2) if total_elapsed > 0 else 0.0,
    }


def run_benchmark():
    print(f"=== EventSphere Real HTTP 10,000 Attendees Sequential Benchmark ===")
    print(f"Database: {PERF_DB}")
    print(f"Target Server: {BASE_URL}")

    server_proc = None
    already_up = wait_for_health(BASE_URL, timeout_s=1.0)
    if not already_up:
        env = os.environ.copy()
        env["EVENTSPHERE_DB"] = PERF_DB
        env["DISABLE_SCHEDULER"] = "1"
        print("[Setup] Starting real uvicorn server (1 worker, DISABLE_SCHEDULER=1) on perf.db...")
        server_proc = subprocess.Popen(
            [PYTHON_EXE, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000", "--workers", "1"],
            cwd=BACKEND_DIR,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if not wait_for_health(BASE_URL, timeout_s=20.0):
            raise RuntimeError("Failed to start uvicorn server for benchmark.")

    try:
        tickets = get_unchecked_tickets(limit=30)
        if len(tickets) < 23:
            raise RuntimeError(f"Not enough unchecked confirmed tickets in perf.db ({len(tickets)} found)")
        checkin_payloads = [{"ticket_id": tid} for tid in tickets]

        with httpx.Client(base_url=BASE_URL, timeout=60.0) as client:
            login_resp = client.post("/api/login", json={"username": "admin", "password": "admin123"})
            if login_resp.status_code != 200:
                raise RuntimeError(f"Admin login failed: {login_resp.status_code} {login_resp.text}")
            token = login_resp.json()["token"]
            headers = {"Authorization": f"Bearer {token}"}

            # Measure COLD startup Analytics call before any warmup
            t0 = time.perf_counter()
            cold_first_resp = client.get("/api/analytics/dashboard", headers=headers)
            cold_first_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            print(f"[Cold Startup] GET /api/analytics/dashboard first call -> status={cold_first_resp.status_code}, {cold_first_ms} ms")

            benchmarks = [
                {
                    "name": "Attendee List (50 rows pagination)",
                    "category": "JSON",
                    "sla_ms": 300,
                    "method": "GET",
                    "url": "/api/attendees?page=1&page_size=50",
                    "payloads": None,
                    "n_iter": 40,
                    "warmup": 3,
                },
                {
                    "name": "Attendee Search by Name ('Sharma')",
                    "category": "JSON",
                    "sla_ms": 300,
                    "method": "GET",
                    "url": "/api/attendees?search=Sharma",
                    "payloads": None,
                    "n_iter": 40,
                    "warmup": 3,
                },
                {
                    "name": "Attendee Search by Email ('user_1')",
                    "category": "JSON",
                    "sla_ms": 300,
                    "method": "GET",
                    "url": "/api/attendees?search=user_1",
                    "payloads": None,
                    "n_iter": 40,
                    "warmup": 3,
                },
                {
                    "name": "Ticket Verification (EVT100001)",
                    "category": "JSON",
                    "sla_ms": 300,
                    "method": "GET",
                    "url": "/api/tickets/verify/EVT100001",
                    "payloads": None,
                    "n_iter": 40,
                    "warmup": 3,
                },
                {
                    "name": "Live Attendance Check-In (unique ticket/iter)",
                    "category": "JSON",
                    "sla_ms": 300,
                    "method": "POST",
                    "url": "/api/attendance/check-in",
                    "payloads": checkin_payloads,
                    "n_iter": 20,
                    "warmup": 3,
                },
                {
                    "name": "Attendance Stats (Aggregate 10k)",
                    "category": "JSON",
                    "sla_ms": 300,
                    "method": "GET",
                    "url": "/api/attendance/stats",
                    "payloads": None,
                    "n_iter": 30,
                    "warmup": 3,
                },
                {
                    "name": "Analytics Dashboard Summary (COLD no_cache=true)",
                    "category": "Analytics",
                    "sla_ms": 500,
                    "method": "GET",
                    "url": "/api/analytics/dashboard?no_cache=true",
                    "payloads": None,
                    "n_iter": 15,
                    "warmup": 0,
                },
                {
                    "name": "Analytics Dashboard Summary (CACHED)",
                    "category": "Analytics",
                    "sla_ms": 500,
                    "method": "GET",
                    "url": "/api/analytics/dashboard",
                    "payloads": None,
                    "n_iter": 30,
                    "warmup": 3,
                },
                {
                    "name": "Forecast Summary",
                    "category": "Forecast",
                    "sla_ms": 500,
                    "method": "GET",
                    "url": "/api/forecast/summary",
                    "payloads": None,
                    "n_iter": 30,
                    "warmup": 3,
                },
                {
                    "name": "Resource & Scheduling Optimization",
                    "category": "Optimization",
                    "sla_ms": 500,
                    "method": "GET",
                    "url": "/api/optimization/summary",
                    "payloads": None,
                    "n_iter": 30,
                    "warmup": 3,
                },
                {
                    "name": "Finance Summary",
                    "category": "JSON",
                    "sla_ms": 300,
                    "method": "GET",
                    "url": "/api/finance/summary",
                    "payloads": None,
                    "n_iter": 30,
                    "warmup": 3,
                },
                {
                    "name": "Notifications List",
                    "category": "JSON",
                    "sla_ms": 300,
                    "method": "GET",
                    "url": "/api/notifications/me",
                    "payloads": None,
                    "n_iter": 40,
                    "warmup": 3,
                },
                {
                    "name": "CSV Export (10,000 attendees)",
                    "category": "Export CSV",
                    "sla_ms": 5000,
                    "method": "GET",
                    "url": "/api/reports/attendee_registrations?format=csv",
                    "payloads": None,
                    "n_iter": 5,
                    "warmup": 1,
                },
                {
                    "name": "PDF Report (Event Performance)",
                    "category": "Export PDF",
                    "sla_ms": 15000,
                    "method": "GET",
                    "url": "/api/reports/event_performance?format=pdf",
                    "payloads": None,
                    "n_iter": 5,
                    "warmup": 1,
                },
                {
                    "name": "PDF Report (Attendee Registrations, 2,000 rows max)",
                    "category": "Export PDF",
                    "sla_ms": 15000,
                    "method": "GET",
                    "url": "/api/reports/attendee_registrations?format=pdf",
                    "payloads": None,
                    "n_iter": 5,
                    "warmup": 1,
                },
            ]

            results = []
            for b in benchmarks:
                print(f"Benchmarking: {b['name']} ({b['n_iter']} iterations)...", flush=True)
                res = measure_endpoint(
                    client, headers, b["method"], b["url"],
                    payloads=b["payloads"], n_iter=b["n_iter"], warmup=b["warmup"]
                )
                expected_ok = [200, 201] if b["method"] == "POST" else [200]
                all_ok = all(s in expected_ok for s in res["all_statuses"])
                res.update({
                    "name": b["name"],
                    "category": b["category"],
                    "sla_ms": b["sla_ms"],
                    "method": b["method"],
                    "url": b["url"],
                    "n_iter": b["n_iter"],
                    "sla_met": (res["p95_ms"] <= b["sla_ms"]) and all_ok,
                    "all_ok": all_ok,
                })
                results.append(res)
                print(
                    f"  -> statuses={res['all_statuses']} | p50={res['p50_ms']}ms | p95={res['p95_ms']}ms | "
                    f"p99={res['p99_ms']}ms | peak={res['peak_ms']}ms | rps={res['throughput_rps']} | "
                    f"SLA ({b['sla_ms']}ms): {'PASS' if res['sla_met'] else 'FAIL'}",
                    flush=True,
                )

            docs_dir = os.path.join(BACKEND_DIR, "..", "docs")
            os.makedirs(docs_dir, exist_ok=True)

            json_path = os.path.join(docs_dir, "perf_benchmark_raw.json")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(results, f, indent=2)

            meta_path = os.path.join(docs_dir, "perf_sequential_meta.json")
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump({
                    "testbed": "Real HTTP (uvicorn 1 worker, DISABLE_SCHEDULER=1)",
                    "db_path": PERF_DB,
                    "cold_first_analytics_status": cold_first_resp.status_code,
                    "cold_first_analytics_ms": cold_first_ms,
                    "results": results,
                }, f, indent=2)

            print(f"\nSaved sequential benchmark results to {json_path} and {meta_path}")
            return results
    finally:
        if server_proc is not None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=5)
            except Exception:
                server_proc.kill()


if __name__ == "__main__":
    run_benchmark()
