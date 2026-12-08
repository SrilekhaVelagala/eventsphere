import time
import random
import uuid
import os
import sys
import statistics
import threading
import concurrent.futures

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import httpx
import clock

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")
DURATION_SECONDS = int(os.getenv("LOAD_TEST_DURATION", "60"))
CONCURRENT_USERS = int(os.getenv("LOAD_TEST_VUS", "20"))

LOGIN_METRICS = {}
REQUEST_RECORDS = []  # list of (endpoint_label, latency_ms, success_bool, status_code)
RECORDS_LOCK = threading.Lock()


def record_metric(ep, lat, ok, code, text=""):
    if not ok:
        print(f"[FAIL {ep}]: code={code} err={text[:80]}")
    with RECORDS_LOCK:
        REQUEST_RECORDS.append((ep, lat, ok, code))


def login_role(client: httpx.Client, username: str, password: str, role_name: str) -> str:
    start = time.perf_counter()
    resp = client.post(f"{BASE_URL}/api/login", json={"username": username, "password": password})
    elapsed = (time.perf_counter() - start) * 1000.0
    if resp.status_code == 200:
        token = resp.json()["token"]
        LOGIN_METRICS[role_name] = {"latency_ms": elapsed, "status": resp.status_code, "success": True}
        return token
    else:
        LOGIN_METRICS[role_name] = {"latency_ms": elapsed, "status": resp.status_code, "success": False}
        raise RuntimeError(f"Login failed for {role_name}: {resp.status_code} {resp.text}")


def virtual_user_thread(
    worker_id: int,
    stop_event: threading.Event,
    tokens: dict,
    event_ids: list,
    attendee_ids: list,
    ticket_ids: list
):
    # Stagger startup slightly
    time.sleep(worker_id * 0.05)

    admin_hdr = {"Authorization": f"Bearer {tokens['Admin']}"}
    org_hdr = {"Authorization": f"Bearer {tokens['Organizer']}"}
    ven_hdr = {"Authorization": f"Bearer {tokens['Vendor']}"}
    att_hdr = {"Authorization": f"Bearer {tokens['Attendee']}"}

    with httpx.Client(timeout=20.0) as client:
        while not stop_event.is_set():
            scenario = random.choices(
                [
                    "list_attendees_50",
                    "search_attendees_name",
                    "verify_ticket",
                    "attendance_stats",
                    "analytics_dashboard",
                    "forecast_summary",
                    "optimization_summary",
                    "finance_summary",
                    "notifications_me",
                    "list_events",
                    "register_and_cancel_attendee",
                ],
                weights=[15, 10, 15, 10, 10, 8, 8, 10, 10, 10, 4],
                k=1
            )[0]

            ev_id = random.choice(event_ids) if event_ids else 1

            if scenario == "list_events":
                hdr = random.choice([admin_hdr, org_hdr, ven_hdr, att_hdr])
                start = time.perf_counter()
                try:
                    resp = client.get(f"{BASE_URL}/api/events", headers=hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    record_metric("GET /api/events", dur, resp.status_code == 200, resp.status_code, resp.text)
                except Exception as e:
                    record_metric("GET /api/events", 0, False, 500, str(e))

            elif scenario == "list_attendees_50":
                page = random.randint(1, 20)
                start = time.perf_counter()
                try:
                    resp = client.get(f"{BASE_URL}/api/attendees?page={page}&page_size=50", headers=admin_hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    record_metric("GET /api/attendees?page=N&page_size=50", dur, resp.status_code == 200, resp.status_code, resp.text)
                except Exception as e:
                    record_metric("GET /api/attendees?page=N&page_size=50", 0, False, 500, str(e))

            elif scenario == "search_attendees_name":
                start = time.perf_counter()
                try:
                    resp = client.get(f"{BASE_URL}/api/attendees?search=Sharma", headers=admin_hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    record_metric("GET /api/attendees?search=Sharma", dur, resp.status_code == 200, resp.status_code, resp.text)
                except Exception as e:
                    record_metric("GET /api/attendees?search=Sharma", 0, False, 500, str(e))

            elif scenario == "verify_ticket":
                t_id = random.choice(ticket_ids) if ticket_ids else "EVT100001"
                start = time.perf_counter()
                try:
                    resp = client.get(f"{BASE_URL}/api/tickets/verify/{t_id}", headers=admin_hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    record_metric("GET /api/tickets/verify/{ticket_id}", dur, resp.status_code == 200, resp.status_code, resp.text)
                except Exception as e:
                    record_metric("GET /api/tickets/verify/{ticket_id}", 0, False, 500, str(e))

            elif scenario == "attendance_stats":
                start = time.perf_counter()
                try:
                    resp = client.get(f"{BASE_URL}/api/attendance/stats", headers=admin_hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    record_metric("GET /api/attendance/stats", dur, resp.status_code == 200, resp.status_code, resp.text)
                except Exception as e:
                    record_metric("GET /api/attendance/stats", 0, False, 500, str(e))

            elif scenario == "analytics_dashboard":
                start = time.perf_counter()
                try:
                    resp = client.get(f"{BASE_URL}/api/analytics/dashboard", headers=org_hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    record_metric("GET /api/analytics/dashboard", dur, resp.status_code == 200, resp.status_code, resp.text)
                except Exception as e:
                    record_metric("GET /api/analytics/dashboard", 0, False, 500, str(e))

            elif scenario == "forecast_summary":
                start = time.perf_counter()
                try:
                    resp = client.get(f"{BASE_URL}/api/forecast/summary", headers=org_hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    record_metric("GET /api/forecast/summary", dur, resp.status_code == 200, resp.status_code, resp.text)
                except Exception as e:
                    record_metric("GET /api/forecast/summary", 0, False, 500, str(e))

            elif scenario == "optimization_summary":
                start = time.perf_counter()
                try:
                    resp = client.get(f"{BASE_URL}/api/optimization/summary", headers=org_hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    record_metric("GET /api/optimization/summary", dur, resp.status_code == 200, resp.status_code, resp.text)
                except Exception as e:
                    record_metric("GET /api/optimization/summary", 0, False, 500, str(e))

            elif scenario == "finance_summary":
                start = time.perf_counter()
                try:
                    resp = client.get(f"{BASE_URL}/api/finance/summary", headers=org_hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    record_metric("GET /api/finance/summary", dur, resp.status_code == 200, resp.status_code, resp.text)
                except Exception as e:
                    record_metric("GET /api/finance/summary", 0, False, 500, str(e))

            elif scenario == "notifications_me":
                hdr = random.choice([admin_hdr, org_hdr, ven_hdr, att_hdr])
                start = time.perf_counter()
                try:
                    resp = client.get(f"{BASE_URL}/api/notifications/me", headers=hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    record_metric("GET /api/notifications/me", dur, resp.status_code == 200, resp.status_code, resp.text)
                except Exception as e:
                    record_metric("GET /api/notifications/me", 0, False, 500, str(e))

            elif scenario == "register_and_cancel_attendee":
                uid = uuid.uuid4().hex[:6]
                reg_payload = {
                    "full_name": f"LoadTest User {uid}",
                    "email": f"loadtest_{uid}@example.com",
                    "phone": f"987{random.randint(1000000, 9999999)}",
                    "category": "General",
                    "event_id": ev_id
                }
                start = time.perf_counter()
                try:
                    resp = client.post(f"{BASE_URL}/api/attendees", json=reg_payload, headers=admin_hdr)
                    dur = (time.perf_counter() - start) * 1000.0
                    ok = (resp.status_code == 201)
                    record_metric("POST /api/attendees (register)", dur, ok, resp.status_code)
                    if ok:
                        created_att_id = resp.json()["id"]
                        start_canc = time.perf_counter()
                        canc_resp = client.put(f"{BASE_URL}/api/attendees/{created_att_id}/cancel", headers=admin_hdr)
                        dur_canc = (time.perf_counter() - start_canc) * 1000.0
                        record_metric("PUT /api/attendees/{id}/cancel", dur_canc, canc_resp.status_code == 200, canc_resp.status_code)
                except Exception:
                    record_metric("POST /api/attendees (register)", 0, False, 500)

            # Realistic user think-time between 100ms and 250ms
            time.sleep(random.uniform(0.10, 0.25))


def calc_percentiles(latencies: list) -> tuple[float, float, float, float]:
    if not latencies:
        return 0.0, 0.0, 0.0, 0.0
    sorted_l = sorted(latencies)
    n = len(sorted_l)
    p50 = statistics.median(sorted_l)
    p95_idx = int(0.95 * n)
    p99_idx = int(0.99 * n)
    p95 = sorted_l[min(p95_idx, n - 1)]
    p99 = sorted_l[min(p99_idx, n - 1)]
    mx = sorted_l[-1]
    return round(p50, 2), round(p95, 2), round(p99, 2), round(mx, 2)


def run_load_test():
    import json
    print("=" * 65)
    print(f"EVENTSPHERE REST API CONCURRENT LOAD TEST (perf.db)")
    print(f"Base URL: {BASE_URL}")
    print(f"Concurrent Virtual Users (VUs): {CONCURRENT_USERS}")
    print(f"Test Duration: {DURATION_SECONDS} seconds")
    print("=" * 65)

    # 1. Login phase (measured separately)
    print("\n[Phase 1] Authenticating users across all 4 roles...")
    tokens = {}
    with httpx.Client(timeout=15.0) as client:
        tokens["Admin"] = login_role(client, "admin", "admin123", "Admin")
        tokens["Organizer"] = login_role(client, "organizer", "org123", "Organizer")
        tokens["Vendor"] = login_role(client, "vendor", "vendor123", "Vendor")
        tokens["Attendee"] = login_role(client, "attendee", "att123", "Attendee")

    print("Login latencies (intentionally slow due to PBKDF2 password hashing):")
    for role, m in LOGIN_METRICS.items():
        print(f"  - {role:<10}: {m['latency_ms']:.2f} ms (Status: {m['status']})")

    # 2. Warm up and discover IDs
    admin_hdr = {"Authorization": f"Bearer {tokens['Admin']}"}
    with httpx.Client(timeout=20.0) as client:
        client.get(f"{BASE_URL}/api/events", headers=admin_hdr)
        client.get(f"{BASE_URL}/api/attendees?page=1&page_size=50", headers=admin_hdr)
        client.get(f"{BASE_URL}/api/finance/summary", headers=admin_hdr)
        client.get(f"{BASE_URL}/api/analytics/dashboard", headers=admin_hdr)

        ev_resp = client.get(f"{BASE_URL}/api/events", headers=admin_hdr)
        events_list = ev_resp.json() if ev_resp.status_code == 200 else []
        # Prefer upcoming scheduled events for register_and_cancel_attendee so event date/capacity checks pass
        upcoming_ids = [e["id"] for e in events_list if e.get("status") == "Scheduled"]
        event_ids = upcoming_ids if upcoming_ids else ([e["id"] for e in events_list] or [1])

        att_resp = client.get(f"{BASE_URL}/api/attendees?page=1&page_size=200", headers=admin_hdr)
        att_list = att_resp.json() if att_resp.status_code == 200 else []
        attendee_ids = [a["id"] for a in att_list] or [1]
        ticket_ids = [a["ticket_id"] for a in att_list if a.get("ticket_id")] or ["EVT100001"]

    print(f"\n[Phase 2] Discovered {len(events_list)} events ({len(upcoming_ids)} upcoming), {len(attendee_ids)} sampled attendees.")
    print(f"Launching {CONCURRENT_USERS} concurrent virtual user threads for {DURATION_SECONDS}s...")

    stop_event = threading.Event()
    with concurrent.futures.ThreadPoolExecutor(max_workers=CONCURRENT_USERS) as executor:
        futures = [
            executor.submit(virtual_user_thread, i, stop_event, tokens, event_ids, attendee_ids, ticket_ids)
            for i in range(CONCURRENT_USERS)
        ]

        start_time = time.time()
        time.sleep(DURATION_SECONDS)
        stop_event.set()
        concurrent.futures.wait(futures)
        total_duration = time.time() - start_time

        for i, f in enumerate(futures):
            exc = f.exception()
            if exc:
                print(f"[Worker {i} exception]: {type(exc)} {exc}")

    # 3. Aggregation
    print(f"\n[Phase 3] Test finished in {total_duration:.2f}s. Aggregating {len(REQUEST_RECORDS)} requests...\n")

    endpoints = sorted(list(set(r[0] for r in REQUEST_RECORDS)))
    stats_by_ep = {}

    all_latencies = []
    total_errors = 0

    for ep in endpoints:
        records = [r for r in REQUEST_RECORDS if r[0] == ep]
        latencies = [r[1] for r in records if r[2]]
        errors = sum(1 for r in records if not r[2])
        all_latencies.extend(latencies)
        total_errors += errors
        p50, p95, p99, mx = calc_percentiles(latencies)
        err_rate = (errors / len(records) * 100.0) if records else 0.0
        stats_by_ep[ep] = {
            "count": len(records),
            "errors": errors,
            "err_rate": round(err_rate, 2),
            "p50": p50,
            "p95": p95,
            "p99": p99,
            "max": mx,
        }

    overall_p50, overall_p95, overall_p99, overall_max = calc_percentiles(all_latencies)
    overall_err_rate = (total_errors / len(REQUEST_RECORDS) * 100.0) if REQUEST_RECORDS else 0.0

    heavy_eps = {
        "GET /api/optimization/summary",
        "GET /api/forecast/summary",
        "POST /api/forecast/run",
        "POST /api/optimization/recommend",
    }
    def _is_heavy(ep_name: str) -> bool:
        return ep_name in heavy_eps or "reports/" in ep_name

    interactive_recs = [r for r in REQUEST_RECORDS if not _is_heavy(r[0])]
    heavy_recs = [r for r in REQUEST_RECORDS if _is_heavy(r[0])]

    def _group_stats(recs):
        lats = [r[1] for r in recs if r[2]]
        errs = sum(1 for r in recs if not r[2])
        gp50, gp95, gp99, gmax = calc_percentiles(lats)
        gerr = (errs / len(recs) * 100.0) if recs else 0.0
        return {
            "count": len(recs),
            "share_pct": round((len(recs) / len(REQUEST_RECORDS) * 100.0), 2) if REQUEST_RECORDS else 0.0,
            "errors": errs,
            "err_rate": round(gerr, 2),
            "p50": gp50,
            "p95": gp95,
            "p99": gp99,
            "max": gmax,
        }

    interactive_stats = _group_stats(interactive_recs)
    heavy_stats = _group_stats(heavy_recs)
    groups_summary = {
        "interactive": interactive_stats,
        "heavy": heavy_stats,
    }

    # Print summary table sorted by p95 descending
    sorted_eps = sorted(stats_by_ep.items(), key=lambda kv: kv[1]["p95"], reverse=True)
    print(f"{'Endpoint':<40} | {'Count':<6} | {'Share%':<6} | {'Err%':<6} | {'p50':<8} | {'p95':<8} | {'p99':<8} | {'Max':<8}")
    print("-" * 108)
    for ep, st in sorted_eps:
        share = (st["count"] / len(REQUEST_RECORDS) * 100.0) if REQUEST_RECORDS else 0.0
        st["share_pct"] = round(share, 2)
        st["group"] = "HEAVY" if _is_heavy(ep) else "INTERACTIVE"
        print(f"{ep:<40} | {st['count']:<6} | {share:<6.2f} | {st['err_rate']:<6.2f} | {st['p50']:<8.2f} | {st['p95']:<8.2f} | {st['p99']:<8.2f} | {st['max']:<8.2f}")
    print("-" * 108)
    print(f"{'INTERACTIVE GROUP':<40} | {interactive_stats['count']:<6} | {interactive_stats['share_pct']:<6.2f} | {interactive_stats['err_rate']:<6.2f} | {interactive_stats['p50']:<8.2f} | {interactive_stats['p95']:<8.2f} | {interactive_stats['p99']:<8.2f} | {interactive_stats['max']:<8.2f}")
    print(f"{'HEAVY GROUP':<40} | {heavy_stats['count']:<6} | {heavy_stats['share_pct']:<6.2f} | {heavy_stats['err_rate']:<6.2f} | {heavy_stats['p50']:<8.2f} | {heavy_stats['p95']:<8.2f} | {heavy_stats['p99']:<8.2f} | {heavy_stats['max']:<8.2f}")
    print(f"{'OVERALL (excluding login)':<40} | {len(REQUEST_RECORDS):<6} | {'100.00':<6} | {overall_err_rate:<6.2f} | {overall_p50:<8.2f} | {overall_p95:<8.2f} | {overall_p99:<8.2f} | {overall_max:<8.2f}")
    print("=" * 108)

    docs_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
    os.makedirs(docs_dir, exist_ok=True)
    raw_load_path = os.path.join(docs_dir, "load_test_raw.json")
    with open(raw_load_path, "w", encoding="utf-8") as f:
        json.dump({
            "vus": CONCURRENT_USERS,
            "duration_s": round(total_duration, 2),
            "total_requests": len(REQUEST_RECORDS),
            "total_errors": total_errors,
            "overall_err_rate": round(overall_err_rate, 2),
            "throughput_rps": round(len(REQUEST_RECORDS) / total_duration, 2),
            "overall": {
                "p50": overall_p50,
                "p95": overall_p95,
                "p99": overall_p99,
                "max": overall_max,
            },
            "groups": groups_summary,
            "endpoints": dict(sorted_eps),
            "login": LOGIN_METRICS,
        }, f, indent=2)
    print(f"Saved concurrent load test JSON to {raw_load_path}")

    passed = (overall_p95 <= 300.0) and (overall_err_rate < 1.0)
    print(f"\nTarget Criteria: overall p95 <= 300 ms, error rate < 1%. Measured overall p95: {overall_p95:.2f} ms (Interactive p95: {interactive_stats['p95']:.2f} ms), err: {overall_err_rate:.2f}%. Result: {'PASS' if passed else 'FAIL'}")

    # Generate LOAD_TEST_REPORT.md
    report_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "LOAD_TEST_REPORT.md")
    with open(report_file, "w", encoding="utf-8") as f:
        f.write("# EventSphere REST API Load Test Report (perf.db)\n\n")
        f.write(f"**Date:** {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"- **Base URL:** `{BASE_URL}` (Real HTTP, uvicorn, 1 worker)\n")
        f.write(f"- **Database:** `backend/perf.db` (200 events, 10,000 attendees)\n")
        f.write(f"- **Concurrent Virtual Users (VUs):** {CONCURRENT_USERS}\n")
        f.write(f"- **Test Duration:** {DURATION_SECONDS} seconds\n")
        f.write(f"- **Total Operational Requests:** {len(REQUEST_RECORDS)}\n")
        f.write(f"- **Overall Throughput:** {len(REQUEST_RECORDS) / total_duration:.2f} req/s\n")
        f.write(f"- **Overall Error Rate:** {overall_err_rate:.2f}%\n")
        f.write(f"- **Overall p50 Latency:** {overall_p50:.2f} ms\n")
        f.write(f"- **Overall p95 Latency:** {overall_p95:.2f} ms\n")
        f.write(f"- **Overall p99 Latency:** {overall_p99:.2f} ms\n")
        f.write(f"- **Overall Max Latency:** {overall_max:.2f} ms\n")
        f.write(f"- **Evaluation Result:** **{'PASS' if passed else 'FAIL'}**\n\n")

        f.write("## 1. Authentication Latencies (Reported Separately)\n\n")
        f.write("Password hashing uses PBKDF2 with salted iterations by design for brute-force resistance:\n\n")
        f.write("| Role | Username | Latency (ms) | Status |\n")
        f.write("|---|---|---|---|\n")
        for role, m in LOGIN_METRICS.items():
            f.write(f"| {role} | {role.lower()} | {m['latency_ms']:.2f} ms | {m['status']} OK |\n")

        f.write("\n## 2. Operational Endpoints & Group Performance\n\n")
        f.write("| Endpoint | Group | Requests | Share % | Errors | Error Rate | p50 (ms) | p95 (ms) | p99 (ms) | Max (ms) |\n")
        f.write("|---|---|---|---|---|---|---|---|---|---|\n")
        for ep, st in sorted_eps:
            f.write(f"| `{ep}` | {st['group']} | {st['count']} | {st['share_pct']:.2f}% | {st['errors']} | {st['err_rate']:.2f}% | {st['p50']:.2f} ms | {st['p95']:.2f} ms | {st['p99']:.2f} ms | {st['max']:.2f} ms |\n")
        f.write(f"| **INTERACTIVE Group** | **INTERACTIVE** | **{interactive_stats['count']}** | **{interactive_stats['share_pct']:.2f}%** | **{interactive_stats['errors']}** | **{interactive_stats['err_rate']:.2f}%** | **{interactive_stats['p50']:.2f} ms** | **{interactive_stats['p95']:.2f} ms** | **{interactive_stats['p99']:.2f} ms** | **{interactive_stats['max']:.2f} ms** |\n")
        f.write(f"| **HEAVY Group** | **HEAVY** | **{heavy_stats['count']}** | **{heavy_stats['share_pct']:.2f}%** | **{heavy_stats['errors']}** | **{heavy_stats['err_rate']:.2f}%** | **{heavy_stats['p50']:.2f} ms** | **{heavy_stats['p95']:.2f} ms** | **{heavy_stats['p99']:.2f} ms** | **{heavy_stats['max']:.2f} ms** |\n")
        f.write(f"| **Overall** | **ALL** | **{len(REQUEST_RECORDS)}** | **100.00%** | **{total_errors}** | **{overall_err_rate:.2f}%** | **{overall_p50:.2f} ms** | **{overall_p95:.2f} ms** | **{overall_p99:.2f} ms** | **{overall_max:.2f} ms** |\n\n")

        f.write("## 3. Methodology & Architecture Optimizations\n\n")
        f.write("1. **Database WAL Mode & Pragmas**: SQLite connection listeners configure `journal_mode=WAL`, `synchronous=NORMAL`, and `busy_timeout=30000` ms to enable concurrent reads alongside writes.\n")
        f.write("2. **Eager Loading**: `joinedload` used for relations (`Event.venue`, `Attendee.event`, `Attendee.check_in`) eliminating N+1 database queries.\n")
        f.write("3. **Composite Database Indexes**: Optimized query paths for events, attendees, expenses, notifications, and vendor assignments.\n")
        f.write("4. **HTTP Header Instrumentation**: Real-time `X-Process-Time-ms` header and `GZipMiddleware` active on responses.\n")

    print(f"\nReport generated at {report_file}")
    if not passed:
        sys.exit(1)


if __name__ == "__main__":
    run_load_test()
