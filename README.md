# EventSphere – Intelligent Event & Resource Management Platform

EventSphere is an end-to-end event planning, scheduling, ticketing, attendance, vendor coordination, financial control, analytics, optimization, and operational forecasting platform.

---

## Key Capabilities

- **Event, Venue, Resource & Scheduling Management**: Conflict-aware venue and resource allocation, role-scoped event workflows, and operational calendars.
- **Ticketing, Registration & Attendance**: Self-registration, QR-coded digital tickets (PNG download & print), check-in terminal, and CSV exports.
- **Vendor & Sponsorship Coordination**: Vendor onboarding/approval workflows, service status tracking, and tiered sponsorships (`Title`, `Gold`, `Silver`, `Bronze`, `In-kind`) with `Received` vs. `Pledged` tracking.
- **Budget Tracking & Financial Controls**: Integer paise arithmetic (`*_paise`) with zero floating-point drift, category-level expenses (`Venue`, `Catering`, `Staffing`, `Marketing`, `Logistics`, `Equipment`), approval workflows, and arithmetic ledger reconciliation (`GET /api/finance/reconcile`).
- **Workflow Automation & Notifications**: In-app alert inbox and simulated/SMTP email delivery, scheduled `T-24h` / `T-1h` attendee and staff reminders, idempotent deduplication (`dedupe_key`), and exponential retry queues.
- **Analytics & Reporting**: Interactive dashboards (Recharts) and filterable `event_performance`, `attendee_registrations`, `budget`, and `vendor_performance` exports in JSON, UTF-8 BOM CSV, PDF, and ZIP archives.
- **Resource Optimization & Operational Forecasting**: Utilization alerts, deterministic venue/resource recommendation scoring, OLS linear regression attendance forecasts with confidence bounds (`±1 RMSE`), rolling 3-month backtest MAPE, and resource demand shortfall predictions.
- **Security & Diagnostics**: Role-based access control (RBAC), token revocation, login rate limiting, security headers, CORS controls, 1 MB payload limits, and an Admin **System** diagnostics view.

---

## Getting Started

### Option A: Quick Start with Docker Compose

Build and start both the Nginx frontend (`http://localhost:8080`) and FastAPI backend (single worker, non-root `appuser`, persistent `/data` volume, automatic first-run seeding when empty):

```bash
docker compose up --build
```

- Open **`http://localhost:8080`** in your browser (`docker compose ps` verifies `healthy` status on both services).
- Nginx serves the built React SPA and reverse-proxies `/api/*` requests to `http://backend:8000` on the same origin.
- Stop services with `docker compose down` (or `docker compose down -v` to also reset the `/data` volume).

### Option B: Local Development Setup

#### 1. Prerequisites
- **Python 3.10+**
- **Node.js 18+ & npm**

#### 2. Backend Setup & Startup
```bash
# Navigate to backend directory
cd backend

# Install dependencies
pip install -r requirements.txt

# Reset and seed database with initial data
python seed.py

# Optional: seed multi-year historical data for Analytics & Forecasting charts
python seed_history.py

# Start the FastAPI server (runs on http://127.0.0.1:8000)
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

#### 3. Frontend Setup & Startup
```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Start Vite development server (runs on http://localhost:5173)
npm run dev

# Or build for production
npm run build
```

---

## User Roles & Role Descriptions

- **Admin**: Full, unrestricted system access to every module, user management, **System** diagnostics, and all deletion/approval operations.
- **Organizer**: Manages day-to-day event operations, schedules, resources, attendee registrations, check-ins, vendor coordination, budgets, analytics, reports, optimization, and forecasting; cannot delete venues, resources, attendees, or vendors, and cannot approve or change vendor status.
- **Vendor**: Views assigned events (without budget or attendee details), updates own service status, submits expense reimbursement requests, inspects company profile/contract, and receives notifications.
- **Attendee**: Browses open events (without budget details), registers self using account email, and views, downloads, and prints own digital QR tickets.

### Default Login Credentials & Seeded Accounts

#### 1. Demo Logins (No Forced Password Change)
The four demo accounts retain their static passwords and do not require a password change on login:

| Role | Username | Password | Notes |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `admin123` | Full access across the entire platform + User Management & **System** diagnostics. |
| **Organizer** | `organizer` | `org123` | Operational access across events, scheduling, resources, check-ins, vendors, budget, analytics, reports, optimization, and forecasting. |
| **Vendor** | `vendor` | `vendor123` | Linked to Vendor #1 (TechNova Solutions). |
| **Attendee** | `attendee` | `att123` | Linked to `attendee@email.com`. |

#### 2. Default Password Rule & Forced Password Change
- **System Default Password**: `EventSphere@123` (configured centrally in `backend/auth.py`).
- **Admin Creation & Reset**: When an Admin adds a user without typing a password, `EventSphere@123` is automatically used. In all admin creations and resets, `must_change_password` is flagged as `True`.
- **First Login Enforcement**: While `must_change_password` is `True`, all API endpoints except `POST /api/change-password` and `POST /api/logout` are blocked with `403 "You must change your password first."`. Upon login, the frontend intercepts this and displays the "Set a new password" screen.
- **Change Password**: Any logged-in user can change their password at any time via the **Change password** link in the top navigation header.
- **Self Registration**: Self sign-ups via `/api/register` allow users to select their own initial password and do not enforce a first-login password change.

#### 3. Seeded Vendor & Attendee Logins (`username = email`, initial password = `EventSphere@123`)

All seeded vendors and attendees receive pre-created logins. The username is their email address (lowercase), initial password is `EventSphere@123`, and they are prompted to change their password on first sign-in:

**Seeded Vendors:**
| Email / Username | Company | Service Category | Initial Password |
| :--- | :--- | :--- | :--- |
| `sarah@technova.com` | TechNova Solutions | AV Equipment, IT Support | `EventSphere@123` |
| `daniel@bloomevents.com` | Bloom Events Co. | Decor, Floral | `EventSphere@123` |
| `maria@quickbite.com` | QuickBite Catering | Catering, Beverages | `EventSphere@123` |
| `james@securefirst.com` | SecureFirst Security | Security, Crowd Control | `EventSphere@123` |
| `emily@greenprint.com` | GreenPrint Media | Printing, Branding | `EventSphere@123` |

**Seeded Attendees:**
| Email / Username | Full Name | Ticket ID | Initial Password |
| :--- | :--- | :--- | :--- |
| `priya@email.com` | Priya Sharma | EVT1001 | `EventSphere@123` |
| `arjun@email.com` | Arjun Patel | EVT1002 | `EventSphere@123` |
| `deepa@email.com` | Deepa Nair | EVT1003 | `EventSphere@123` |

---

## RBAC Permission Matrix

| Feature / Action | Admin | Organizer | Vendor | Attendee |
| :--- | :---: | :---: | :---: | :---: |
| **Events: View All Non-Cancelled** | Yes | Yes | Assigned Only | Yes |
| **Events: View Budget / Financials** | Yes | Yes | No | No |
| **Events: Create / Edit / Delete** | Yes | Yes | No | No |
| **Venues: View & Date Availability** | Yes | Yes | Yes (No Costs) | Yes (No Costs) |
| **Venues: Add / Edit** | Yes | Yes | No | No |
| **Venues: Delete** | Yes | No | No | No |
| **Resources: View & Availability** | Yes | Yes | No | No |
| **Resources: Add / Edit / Allocate** | Yes | Yes | No | No |
| **Resources: Delete** | Yes | No | No | No |
| **Attendees: List All Registrations** | Yes | Yes | No | Own Only |
| **Attendees: Register Anyone** | Yes | Yes | No | No |
| **Attendees: Register Self (Matching Email)** | Yes | Yes | No | Yes |
| **Attendees: Cancel Registrations** | Yes | Yes | No | Own Only (Pre-checkin) |
| **Attendees: Hard Delete Record** | Yes | No | No | No |
| **Tickets: View & Verify Any Ticket** | Yes | Yes | No | Own Only |
| **Tickets: Download PNG & Print** | Yes | Yes | No | Yes (Own) |
| **Attendance: Check-in Terminal & Stats** | Yes | Yes | No | No |
| **Attendance: CSV Export** | Yes | Yes | No | No |
| **Vendors: Directory & Assign to Event** | Yes | Yes | No | No |
| **Vendors: Add Vendor** | Yes | Yes (Forces Pending) | No | No |
| **Vendors: Approve / Change Status** | Yes | No | No | No |
| **Vendors: Update Service Status** | Yes | Yes | Own Assignment Only | No |
| **Vendors: Delete Vendor** | Yes | No | No | No |
| **Reports: View Analytics & Summary** | Yes | Yes | No | No |
| **Users: User Management (CRUD / Passwords)** | Yes | No | No | No |

---

## Core Architecture & API Reference

### REST API Standards
- Standardized REST operations across core resources (`GET`, `POST`, `PUT`, `DELETE`).
- Query pagination (`page`, `page_size`), text search (`search`), and `X-Total-Count` headers.
- Response time instrumentation with `X-Process-Time-ms` and GZip response compression.
- Standardized JSON error bodies with descriptive `detail` messages.

### Financial, Sponsorship, Notification & Automation Endpoints

All endpoints require an HTTP Bearer authentication token. Unauthorized requests return `401 Unauthorized`; insufficient roles return `403 Forbidden` (`You do not have permission to do this.`). For the complete API schema including Analytics, Reports, Optimization, and Forecasting, see [docs/API_REFERENCE.md](docs/API_REFERENCE.md) and [docs/openapi.json](docs/openapi.json).

| Method | Endpoint Path | Allowed Roles | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/budgets` | Admin, Organizer | List budget metrics for all events |
| `GET` | `/api/events/{id}/budget` | Admin, Organizer | Retrieve budget metrics, breakdown & utilization for an event |
| `PUT` | `/api/events/{id}/budget` | Admin, Organizer | Update total event budget (mirrored to `events.budget`) |
| `GET` | `/api/expenses` | Admin, Organizer, Vendor (Own Only) | List expenses (filterable by `event_id`, `status`, `category`, paginated) |
| `GET` | `/api/expenses/{id}` | Admin, Organizer, Vendor (Own Only) | Get specific expense details and decision history |
| `POST` | `/api/expenses` | Admin, Organizer (Auto-approved), Vendor (Pending, Assigned Events Only) | Create expense entry or submit vendor reimbursement request |
| `PUT` | `/api/expenses/{id}` | Admin, Organizer, Vendor (Own Pending Only) | Edit expense amount, category, or description |
| `DELETE` | `/api/expenses/{id}` | Admin, Organizer, Vendor (Own Pending Only) | Delete or withdraw expense entry |
| `POST` | `/api/expenses/{id}/approve` | Admin, Organizer | Approve pending expense request (validates remaining budget) |
| `POST` | `/api/expenses/{id}/reject` | Admin, Organizer | Reject pending expense request with mandatory decision note |
| `GET` | `/api/sponsors` | Admin, Organizer | List all sponsors across events (filters: `event_id`, `category`, `payment_status`) |
| `POST` | `/api/sponsors` | Admin, Organizer | Register a new event sponsor |
| `GET` | `/api/sponsors/{id}` | Admin, Organizer | Retrieve specific sponsor record |
| `PUT` | `/api/sponsors/{id}` | Admin, Organizer | Update sponsor details, contact, or pledged amount |
| `DELETE` | `/api/sponsors/{id}` | Admin, Organizer | Remove sponsor record |
| `PUT` | `/api/sponsors/{id}/received` | Admin, Organizer | Mark sponsor contribution as received with timestamp |
| `GET` | `/api/events/{id}/sponsorship` | Admin, Organizer | Get sponsorship metrics (total, received, pledged, sponsor count) |
| `GET` | `/api/finance/summary` | Admin, Organizer | Global or event-specific executive financial summary |
| `GET` | `/api/finance/reconcile` | Admin, Organizer | Deep arithmetic audit verifying 100% consistency across ledgers |
| `GET` | `/api/notifications/me` | Admin, Organizer, Vendor, Attendee | Retrieve own in-app notifications and unread badge count |
| `PUT` | `/api/notifications/{id}/read` | Admin, Organizer, Vendor, Attendee | Mark specific notification as read (own only) |
| `PUT` | `/api/notifications/read-all` | Admin, Organizer, Vendor, Attendee | Mark all notifications as read for current user |
| `GET` | `/api/notifications/log` | Admin, Organizer | Delivery log table with filters (`status`, `template`, `channel`, `event_id`) |
| `GET` | `/api/notifications/metrics` | Admin, Organizer | Delivery rates, on-time percentage, queued counts, and template breakdown |
| `POST` | `/api/automation/run-reminders` | Admin | Manually trigger reminder automation (supports simulated clock `{"now": "..."}`) |
| `POST` | `/api/automation/retry-failed` | Admin | Retry failed notifications in queue |
| `GET` | `/api/attendees/{id}` | Admin, Organizer, Attendee (Own Only) | Get attendee details, ticket ID, event info & check-in state |
| `PUT` | `/api/attendees/{id}` | Admin, Organizer | Update attendee name, email, phone, or category |
| `PUT` | `/api/attendees/{id}/cancel` | Admin, Organizer, Attendee (Own Only) | Cancel registration prior to event check-in |
| `DELETE` | `/api/attendees/{id}` | Admin | Hard delete attendee record |

---

## Environment Variables

EventSphere supports the following configuration environment variables (see `.env.example` for a full template):

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `NOTIFY_EMAIL_MODE` | `simulated` | `simulated`: Generates templated email bodies and writes them to `backend/outbox/*.txt` (marked Sent, labelled "simulated"). `smtp`: Dispatches live emails via configured SMTP host. |
| `SMTP_HOST` | `localhost` | Hostname of SMTP mail server (active when `NOTIFY_EMAIL_MODE=smtp`). |
| `SMTP_PORT` | `587` | Port for SMTP mail server (e.g. 587 for STARTTLS, 465 for SSL). |
| `SMTP_USER` | `""` | Username / credential for SMTP authentication. |
| `SMTP_PASSWORD` | `""` | Password / app password for SMTP authentication. |
| `SMTP_FROM` | `no-reply@eventsphere.com` | Envelope sender email address. |
| `REMINDER_INTERVAL_SECONDS` | `60` | Execution frequency in seconds for the background reminder scheduler thread. |
| `DISABLE_SCHEDULER` | `""` | Set to `1` to disable the background scheduler thread during automated test runs. |
| `APP_DAY_OFFSET` | `0` (unset) | Integer number of days added to system clock across `clock.now()` and `clock.today()`. Enables date-independent testing. |

---

## Background Automation & Scheduler

The background automation engine operates as a daemon thread launched at FastAPI startup:
- **Periodic Loop:** Evaluates event reminder windows every `REMINDER_INTERVAL_SECONDS` (default: 60s).
- **Reminders Engine (`backend/services/reminders.py`):**
  - Identifies upcoming non-cancelled events.
  - Generates attendee reminders at `T-24h` and `T-1h` windows.
  - Generates staff reminders at `T-24h` with registration numbers and pending expense counts.
  - Skips cancelled attendees and cancelled or concluded events.
  - Enforces idempotency via `dedupe_key = reminder:{window}:{event_id}:{recipient}`.
  - Calculates on-time delivery metric: a reminder is marked on time if dispatched within 5 minutes of its scheduled window.
- **Retry Mechanism:** Automatically executes `retry_failed()` to reattempt failed notifications (up to 3 maximum attempts) with exponential backoff.

---

## Testing & API Verification

### Backend Test Suites
```bash
# Run all test suites using the master runner (seeds DB and executes all suites)
python backend/run_all_tests.py

# Test date independence with simulated future (+120 days) and past (-20 days) clocks
python backend/run_all_tests.py 120
python backend/run_all_tests.py -20
```

### Postman API Testing & Newman Execution
EventSphere includes a Postman Collection (v2.1) and Environment covering the REST API:
- **Collection:** [`postman/EventSphere.postman_collection.json`](postman/EventSphere.postman_collection.json)
- **Environment:** [`postman/EventSphere.postman_environment.json`](postman/EventSphere.postman_environment.json)

```bash
# Ensure server is running on http://127.0.0.1:8000
npx newman run postman/EventSphere.postman_collection.json \
  -e postman/EventSphere.postman_environment.json \
  --reporters cli
```

---

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md)
- [docs/API_REFERENCE.md](docs/API_REFERENCE.md) & [docs/openapi.json](docs/openapi.json)
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- [docs/ORGANIZER_GUIDE.md](docs/ORGANIZER_GUIDE.md)

---

## Author & Guidance

- **Author:** Velagala Sri Lekha
- **Guide:** Pavithra Venugopal

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.
