import os
import sys
import time
import subprocess
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT, "backend")
POSTMAN_DIR = os.path.join(ROOT, "postman")
NEWMAN_DB = os.path.join(BACKEND_DIR, "newman.db")
PYTHON = os.path.join(BACKEND_DIR, "venv", "Scripts", "python.exe")
NPX_CMD = "C:\\Program Files\\nodejs\\npx.cmd"

def run_suite():
    # 1. Clean and seed newman.db
    for ext in ["", "-wal", "-shm"]:
        p = NEWMAN_DB + ext
        if os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass

    env = os.environ.copy()
    env["EVENTSPHERE_DB"] = NEWMAN_DB

    print("[Setup] Seeding newman.db with seed.py and seed_history.py...")
    subprocess.run([PYTHON, "backend/seed.py"], cwd=ROOT, env=env, check=True)
    subprocess.run([PYTHON, "backend/seed_history.py"], cwd=ROOT, env=env, check=True)

    # 2. Launch backend server
    print("[Setup] Launching backend server on port 8000...")
    proc = subprocess.Popen(
        [PYTHON, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=BACKEND_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    try:
        # Wait for server ready
        ready = False
        for _ in range(30):
            try:
                with urllib.request.urlopen("http://127.0.0.1:8000/api/health", timeout=1) as resp:
                    if resp.status == 200:
                        ready = True
                        break
            except Exception:
                time.sleep(0.5)

        if not ready:
            raise RuntimeError("Backend failed to start for Newman run")

        print("[Newman] Running Newman collection...")
        col_path = os.path.join(POSTMAN_DIR, "EventSphere.postman_collection.json")
        env_path = os.path.join(POSTMAN_DIR, "EventSphere.postman_environment.json")
        rep_path = os.path.join(POSTMAN_DIR, "newman_report.txt")

        # Run newman
        cmd = [NPX_CMD, "newman", "run", col_path, "-e", env_path, "--color", "off"]
        res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")

        with open(rep_path, "w", encoding="utf-8") as f:
            f.write(res.stdout)
            if res.stderr:
                f.write("\nSTDERR:\n" + res.stderr)

        print(f"[Newman] Finished with returncode {res.returncode}. Report saved to {rep_path}.")
        print("Summary excerpt:")
        lines = res.stdout.strip().splitlines()
        for line in lines[-20:]:
            print("  " + line)

    finally:
        # Terminate server
        try:
            subprocess.run(["taskkill", "/pid", str(proc.pid), "/f", "/t"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            proc.kill()

        # Clean up newman.db
        for ext in ["", "-wal", "-shm"]:
            p = NEWMAN_DB + ext
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass

        # Reseed normal database cleanly
        print("[Cleanup] Resetting default database with seed.py...")
        subprocess.run([PYTHON, "backend/seed.py"], cwd=ROOT, check=True)
        print("[Done] Clean seed reset verified.")

if __name__ == "__main__":
    run_suite()
