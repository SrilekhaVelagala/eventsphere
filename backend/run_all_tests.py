import os
import sys
import re
import argparse
import subprocess

TEST_FILES = [
    "test_brief.py",
    "test_milestone2.py",
    "test_users.py",
    "test_permissions.py",
    "test_backend.py",
    "test_finance.py",
    "test_notifications.py",
    "test_api_contract.py",
    "test_integration_m3.py",
    "test_analytics.py",
    "test_reports.py",
    "test_optimization.py",
    "test_forecast.py",
    "test_integration_m4.py",
    "test_security.py",
    "test_production.py"
]


def run_suite(file_path: str, env: dict) -> tuple[int, int, bool, str]:
    """
    Runs a test suite file, captures output, and parses the passed/total count.
    Returns (passed_count, total_count, success_bool, full_output).
    """
    result = subprocess.run(
        [sys.executable, file_path],
        capture_output=True,
        text=True,
        env=env,
        cwd=os.path.dirname(file_path)
    )

    combined_output = (result.stdout or "") + "\n" + (result.stderr or "")

    # Look for summary lines like:
    # "COMPLETE: 35/35 PASSED" or "21/21 PASSED" or "COMPLETE: 21/21"
    match = re.search(r'(\d+)\s*/\s*(\d+)\s*PASSED', combined_output, re.IGNORECASE)
    if not match:
        match = re.search(r'COMPLETE[:\s]+(\d+)\s*/\s*(\d+)', combined_output, re.IGNORECASE)

    if match:
        passed = int(match.group(1))
        total = int(match.group(2))
    else:
        # Fallback: count lines starting with [PASS] or PASS
        pass_lines = re.findall(r'^(?:\[PASS\]|PASS\s+)', combined_output, re.MULTILINE)
        passed = len(pass_lines)
        fail_lines = re.findall(r'^(?:\[FAIL\]|FAIL\s+)', combined_output, re.MULTILINE)
        total = passed + len(fail_lines)

    success = (result.returncode == 0) and (total > 0) and (passed == total)
    return passed, total, success, combined_output


def main():
    parser = argparse.ArgumentParser(description="Run all EventSphere test suites with optional APP_DAY_OFFSET")
    parser.add_argument("offset", nargs="?", default=None, help="Optional integer APP_DAY_OFFSET (e.g. 120, -20)")
    parser.add_argument("--offset", dest="opt_offset", default=None, help="Optional integer APP_DAY_OFFSET")
    args = parser.parse_args()

    offset_val = args.opt_offset or args.offset

    env = os.environ.copy()
    if offset_val is not None:
        env["APP_DAY_OFFSET"] = str(offset_val)
        print(f"\n[Environment] APP_DAY_OFFSET set to: {offset_val}")
    else:
        if "APP_DAY_OFFSET" in env:
            print(f"\n[Environment] APP_DAY_OFFSET inherited: {env['APP_DAY_OFFSET']}")
        else:
            print("\n[Environment] APP_DAY_OFFSET is unset (using real clock)")

    backend_dir = os.path.dirname(os.path.abspath(__file__))

    # 1. Run seed.py first
    print("\nRunning database seed (seed.py)...")
    seed_res = subprocess.run(
        [sys.executable, os.path.join(backend_dir, "seed.py")],
        capture_output=True,
        text=True,
        env=env,
        cwd=backend_dir
    )
    if seed_res.returncode != 0:
        print("[ERROR] Database seeding failed:")
        print(seed_res.stdout)
        print(seed_res.stderr)
        sys.exit(1)
    print("Database seeded successfully.\n")

    print("=" * 65)
    print(f"RUNNING ALL TEST SUITES ({len(TEST_FILES)} files)")
    print("=" * 65)

    all_passed = True
    total_passed_sum = 0
    total_tests_sum = 0
    results_summary = []

    for tf in TEST_FILES:
        tf_path = os.path.join(backend_dir, tf)
        if not os.path.exists(tf_path):
            print(f"[MISSING] {tf}: File not found")
            all_passed = False
            continue

        passed, total, success, output = run_suite(tf_path, env)
        total_passed_sum += passed
        total_tests_sum += total

        status_str = "PASS" if success else "FAIL"
        print(f"[{status_str}] {tf:<22} : {passed}/{total} passed")

        results_summary.append((tf, passed, total, success))
        if not success:
            all_passed = False
            print(f"\n--- Output of failed {tf} ---")
            print(output[-1500:])
            print("-" * 50)

    print("=" * 65)
    print(f"TEST RUN SUMMARY: {total_passed_sum}/{total_tests_sum} PASSED OVERALL")
    print("=" * 65)

    for tf, passed, total, success in results_summary:
        mark = "✓" if success else "✗"
        print(f" {mark} {tf:<22} : {passed}/{total}")

    print("=" * 65)
    # Save test results to docs/test_results.json
    try:
        docs_dir = os.path.abspath(os.path.join(backend_dir, "..", "docs"))
        os.makedirs(docs_dir, exist_ok=True)
        results_file = os.path.join(docs_dir, "test_results.json")
        import json
        with open(results_file, "w", encoding="utf-8") as f:
            json.dump({
                "status": "All tests passed" if all_passed else "Some tests failed",
                "total_suites": len(TEST_FILES),
                "total_tests": total_tests_sum,
                "passed": total_passed_sum,
                "failed": total_tests_sum - total_passed_sum,
                "results": [
                    {
                        "suite": tf,
                        "tests": tot,
                        "passed": pas,
                        "failed": tot - pas,
                        "status": "PASS" if suc else "FAIL"
                    }
                    for tf, pas, tot, suc in results_summary
                ]
            }, f, indent=2)
    except Exception as e:
        print(f"[Warning] Failed to write test_results.json: {e}")

    # Run seed.py to leave database clean after all tests
    subprocess.run(
        [sys.executable, os.path.join(backend_dir, "seed.py")],
        capture_output=True,
        text=True,
        env=env,
        cwd=backend_dir
    )
    if all_passed:
        print("ALL TEST SUITES PASSED CLEANLY!\n")
        sys.exit(0)
    else:
        print("SOME TESTS FAILED!\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
