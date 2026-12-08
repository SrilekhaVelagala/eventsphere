# EventSphere Deployment & Operations Guide

## 1. Prerequisites
- **Local Development:** Python `3.14` (`backend/venv`) and Node.js `22` (`npm`)
- **Containerized Deployment:** Docker Engine with Docker Compose v2 (`docker compose`)

---

## 2. Quick Start with Docker Compose (Recommended)

1. Copy [.env.example](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/.env.example) to `.env` (never commit `.env`) and set a strong `DEMO_PASSWORD` (minimum 12 characters). For local testing at `http://localhost:8080`, set `ALLOW_LOCALHOST_CORS=true` and `CORS_ORIGINS=http://localhost:8080,http://127.0.0.1:8080`. See [docs/PRODUCTION_CHECKLIST.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/PRODUCTION_CHECKLIST.md) for full production setup.
2. Build and start both containers from the repository root:

```bash
docker compose up -d --build
```

3. Verify container health, readiness, and API proxy:

```bash
docker compose ps
curl http://localhost:8080/api/health
curl http://localhost:8080/api/health/ready
```

- **Frontend URL:** `http://localhost:8080` (configurable via `PORT` inside the frontend container, defaulting to `80`)
- **API via Same-Origin Reverse Proxy:** `http://localhost:8080/api/...`
- On first startup against an empty `/data/eventsphere.db`, `SEED_ON_EMPTY=true` and `DEMO_HISTORY_ON_EMPTY=true` require a valid `DEMO_PASSWORD` (>= 12 characters) in `ENVIRONMENT=production` before initializing core seed data and historical demo analytics/forecasting data.

### Running Backend Tests Inside the Linux Container
```bash
docker run --rm -e DISABLE_SCHEDULER=1 -e EVENTSPHERE_DB=/tmp/docker_tests.db eventsphere-backend python run_all_tests.py
```

---

## 3. Local Development Run (Without Docker)

### Backend (`http://127.0.0.1:8000`)
```powershell
cd backend
.\venv\Scripts\python.exe seed.py
# Optional historical analytics data:
# .\venv\Scripts\python.exe seed_history.py
.\venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend (`http://localhost:5173`)
```powershell
cd frontend
npm install
npm run dev
```
Vite proxies `/api/*` automatically to `http://127.0.0.1:8000` (see [frontend/vite.config.js](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/frontend/vite.config.js)).

---

## 4. Environment Variables Reference

| Variable | Default | Description |
| :--- | :--- | :--- |
| `ENVIRONMENT` | `development` (`production` in Docker) | Application environment mode |
| `DEMO_PASSWORD` | `""` (empty) | **Secret.** Required (min 12 chars) when `SEED_ON_EMPTY=true` in `production`; assigned to all seeded accounts |
| `ALLOW_LOCALHOST_CORS` | `false` (`true` in Compose default) | Permit `localhost` / `127.0.0.1` entries inside `CORS_ORIGINS` when `ENVIRONMENT=production` |
| `TRUST_PROXY` | `false` (`true` in Compose default) | Trust `X-Forwarded-For` from Nginx (`$remote_addr`) for `(username, ip)` login rate limiting |
| `EVENTSPHERE_DB` | `backend/eventsphere.db` (`/data/eventsphere.db` in Docker) | SQLite database file path |
| `BACKUPS_DIR` | `/data/backups` (when `/data` exists) | Backup destination for `tools/backup_db.py` (retains newest 7) |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` (`http://localhost:8080,http://127.0.0.1:8080` in Compose) | Comma-separated allowed CORS origins (must not be empty or `*` in `production`) |
| `SEED_ON_EMPTY` | `false` (`true` in Docker) | Seed default data automatically if `events` table is empty at startup |
| `DEMO_HISTORY_ON_EMPTY` | `false` (`true` in Docker) | Also run `seed_history.py` when initial startup seeding occurs |
| `LOG_LEVEL` | `INFO` | Python logging threshold |
| `REPORTS_DIR` | `backend/generated_reports` (`/data/generated_reports` in Docker) | Directory storing generated CSV/PDF/ZIP reports |
| `OUTBOX_DIR` | `backend/outbox` (`/data/outbox` in Docker) | Directory storing simulated outbound email `.txt` files |
| `DISABLE_SCHEDULER` | `0` | Set to `1` to disable the background reminder thread (used in tests/CI) |
| `REMINDER_INTERVAL_SECONDS` | `60` | Poll interval for background event reminder notifications |
| `NOTIFY_EMAIL_MODE` | `simulated` | `simulated` (files under `OUTBOX_DIR`) or `smtp` |
| `PORT` | `80` | Frontend Nginx listen port (platform-configurable without rebuilding) |
| `VITE_API_BASE_URL` | `""` (empty string) | Build-time API base URL; keep empty for same-origin proxy |

---

## 5. CI/CD Workflows (GitHub Actions)

- **CI ([.github/workflows/ci.yml](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/.github/workflows/ci.yml)):** Runs on every `push` and `pull_request` without requiring any repository secrets:
  1. Sets up Python `3.14`, installs `backend/requirements-dev.txt`, seeds DB, and runs `python backend/run_all_tests.py` with `DISABLE_SCHEDULER=1`.
  2. Sets up Node `22`, runs `npm ci` and `npm run build` in `frontend/`.
  3. Runs non-blocking `pip-audit` and `npm audit --audit-level=high` reports and uploads artifacts.
  4. Runs a Docker Compose smoke test (`docker compose up -d --build`, waits for `/api/health`, tests `POST /api/login` via the Nginx proxy, then tears down with `docker compose down -v`).
- **CD ([.github/workflows/cd.yml](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/.github/workflows/cd.yml)):** Triggers after CI succeeds on `main` (or manually via `workflow_dispatch`). Builds images cleanly and only pushes to GitHub Container Registry (`ghcr.io`) and invokes the platform-neutral webhook if `DEPLOY_HOOK_URL` secret is configured.
- **Browser E2E & Postman/Newman:** Not run in GitHub CI; execute locally via `node tests/e2e/e2e_flows.mjs`, `node tests/e2e/ui_flows.mjs`, `node tests/e2e/mobile_audit.mjs`, `node tests/e2e/accessibility_audit.mjs`, and `.\backend\venv\Scripts\python.exe tools/run_newman_suite.py`.

---

## 6. Backup and Restore of the SQLite Volume (`/data`)

Because EventSphere runs SQLite in WAL mode, use `tools/backup_db.py` (`sqlite3.Connection.backup()`) or stop writers first:

### Online SQLite Backup (Recommended, keeps last 7 under `/data/backups`)
```bash
# Run via CLI inside the backend container:
docker compose exec backend python /app/tools/backup_db.py

# Or trigger via Admin API (returns JSON with filename only):
curl -sf -H "Authorization: Bearer <ADMIN_TOKEN>" http://localhost:8080/api/system/backup
```

### Full `/data` Archive Backup
```bash
docker compose stop backend
docker run --rm -v eventsphere_eventsphere_data:/data -v "${PWD}:/backup" alpine \
  tar czf /backup/eventsphere-data-backup.tar.gz -C /data .
docker compose start backend
```

### Restore from `/data/backups/<BACKUP_FILENAME>.db`
```bash
docker compose stop backend
docker compose run --rm --no-deps --entrypoint sh backend -c \
  "cp /data/backups/<BACKUP_FILENAME>.db /data/eventsphere.db && rm -f /data/eventsphere.db-wal /data/eventsphere.db-shm"
docker compose start backend
curl -sf http://localhost:8080/api/health/ready
```

### Restore Full `/data` Archive
```bash
docker compose down
docker volume create eventsphere_eventsphere_data
docker run --rm -v eventsphere_eventsphere_data:/data -v "${PWD}:/backup" alpine \
  sh -c "rm -rf /data/* && tar xzf /backup/eventsphere-data-backup.tar.gz -C /data"
docker compose up -d
```

---

## 7. Known Architectural Limits
1. **Single Uvicorn Worker Required:** Bearer tokens (`ACTIVE_TOKENS`), login brute-force counters, the 30-second analytics cache, and the notification reminder scheduler thread are held in process memory. Always run with `--workers 1`; multi-worker horizontal scaling would require migrating session/rate-limit state to Redis.
2. **SQLite Concurrency:** SQLite WAL mode supports fast reads and all sequential targets (15/15 endpoints pass), but a single database file with 1 Python process creates write/GIL contention under high concurrency (20-VU load test overall p95 = `988.91 ms` vs `<= 300 ms` target). Production multi-user concurrency should migrate `DATABASE_URL` to PostgreSQL.
3. **Simulated Email Delivery:** Outbound emails default to `NOTIFY_EMAIL_MODE=simulated` (files saved to `OUTBOX_DIR`) until real SMTP credentials are provided.
4. **Simulated Historical Forecast Baseline:** Out-of-the-box demand forecasts and MAPE backtest metrics rely on synthetic deterministic demo events seeded by `seed_history.py` rather than multi-year organic production history.
5. **Hosting Provider Selection Pending:** Final cloud deployment steps (TLS certificates, DNS, and `DEPLOY_HOOK_URL`) depend on the chosen hosting provider.
