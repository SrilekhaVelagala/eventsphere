# EventSphere – Intelligent Event & Resource Management Platform

EventSphere is an end-to-end event planning, scheduling, ticketing, attendance, and vendor coordination system.

---

## Getting Started

### 1. Prerequisites
- **Python 3.10+**
- **Node.js 18+ & npm**

### 2. Backend Setup & Startup
```bash
# Navigate to backend directory
cd backend

# Install dependencies (if not already installed)
pip install fastapi uvicorn sqlalchemy pydantic

# Reset and seed database with initial test data
python seed.py

# Start the FastAPI server (runs on http://127.0.0.1:8000)
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend Setup & Startup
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

- **Admin**: Has full, unrestricted system access to every module, user management, and all deletion/approval operations.
- **Organizer**: Manages day-to-day event operations, schedules, resources, attendee registrations, check-ins, and vendor coordination, but cannot delete venues, resources, attendees, or vendors, and cannot approve or change vendor status.
- **Vendor**: Can view only their assigned events (without budget or attendee details), update their own service status, inspect their company profile and contract, and receive notifications.
- **Attendee**: Can browse open events (without budget details), register only themselves using their account email, and view, download, and print their own digital tickets.

### Default Login Credentials & Seeded Accounts

#### 1. Demo Logins (No Forced Password Change)
The four demo accounts retain their static passwords and do not require a password change on login:

| Role | Username | Password | Notes |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `admin123` | Full access across the entire platform. |
| **Organizer** | `organizer` | `org123` | Operational access across events, check-ins, and vendors. |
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

## 5-Minute Milestone 2 & RBAC Demo Flow

Follow this rapid walkthrough to experience all newly integrated features:

### Step 1: Attendee Registration & Portal
1. Sign in as `attendee` / `att123`.
2. Notice the attendee-tailored menu: Overview, Events, Venues, My Registrations, My Tickets.
3. On **Overview**, see "My upcoming events" with ticket download buttons and "Events open for registration".
4. Navigate to **Events** and click **Register** for an open event.
5. In **My Registrations**, note the email input is automatically locked to `attendee@email.com`. Submit registration to receive an `EVT` ticket ID.

### Step 2: Digital Ticket & QR Code
1. Navigate to **My Tickets** (or click **View Ticket**).
2. Inspect the digital pass featuring:
   - Dynamic QR code generated with `qrcode.react`.
   - Green "Confirmed" status badge.
3. Click **Download Ticket (PNG)** to save the ticket as a PNG image, or click **Print Ticket** for print mode.

### Step 3: Vendor Portal & Service Status
1. Sign in as `vendor` / `vendor123`.
2. Notice the vendor navigation: Overview, My Events, My Profile.
3. On **Overview**, inspect the Active Contract badge, assigned events, and latest notifications.
4. On **My Events**, see assigned events (without budget or attendee details) and change service status from `Assigned` to `Confirmed` or `Completed`.
5. On **My Profile**, view company details and contract terms (read-only).

### Step 4: Organizer Operations
1. Sign in as `organizer` / `org123`.
2. Overview features the **Quick Actions row**: `Create Event`, `Register Attendee`, `Start Check-in`.
3. Under Quick Actions, locate the upcoming events list and click **Start Check-in** on an event to jump directly to the Attendance terminal filtered to that event.
4. Check in attendees with their Ticket ID and download the attendance CSV report.
5. Notice that Delete buttons on Venues, Resources, Attendees, and Vendors are hidden and protected.

### Step 5: Admin Management
1. Sign in as `admin` / `admin123`.
2. Full access including the **Users** management module to create, edit, deactivate, or reset user accounts.
3. Full deletion and vendor approval capabilities.

---

## Milestone 3 – Budget Tracking, REST APIs & Workflow Automation

Milestone 3 extends EventSphere with enterprise financial controls, comprehensive REST API coverage, workflow automation, and unified organizer dashboards.

### Milestone 3 Architecture & Modules

1. **REST API Development & Contract Quality (Days 1 & 2):**
   - Standardized REST operations across Events and Attendees (`GET`, `POST`, `PUT`, `DELETE`).
   - Query pagination (`page`, `page_size`), text search (`search`), and `X-Total-Count` headers.
   - Response time instrumentation with `X-Process-Time-ms` and GZip response compression.
   - Standardized JSON error bodies with descriptive `detail` messages.

2. **Budget Tracking & Expense Management (Day 3):**
   - Precise integer arithmetic stored as `BigInteger` paise columns (`*_paise`). Zero floating-point rounding drift.
   - Six expense categories: `Venue`, `Catering`, `Staffing`, `Marketing`, `Logistics`, `Equipment`.
   - Budget constraints: Budgets cannot be set below approved expenses; expenses cannot exceed available budget without Admin override (`allow_over_budget=true`).

3. **Sponsorship Management & Approval Workflow (Day 4):**
   - Tiered sponsorships: `Title`, `Gold`, `Silver`, `Bronze`, `In-kind`.
   - Real-time revenue tracking partitioned by `Received` vs. `Pledged`.
   - Role-gated approval workflow: Vendors submit expense requests (status: `Pending`); Organizers and Admins approve or reject with mandatory decision notes.

4. **Workflow Automation, Notifications & Reminders (Day 5):**
   - Multi-channel notification delivery: Live in-app alert inbox and email delivery.
   - Automated event reminders dispatched in two defined windows: 24 hours (`event_reminder_24h`) and 1 hour (`event_reminder_1h`) prior to event start.
   - Staff reminders (`event_reminder_staff`) for Organizers/Admins with registration counts and pending approval totals.
   - Background scheduler with idempotency deduplication keys (`dedupe_key`), delivery tracking, and exponential retry queues for failed transmissions.

5. **Integrated Organizer Dashboard & Financial Reconciliation (Day 6):**
   - Unified executive summary cards: Total Events, Registered Attendees, Total Budget, Approved Expenses, Remaining Budget, Utilization %, Sponsorship Revenue, and Pending/Approved Expense counts.
   - Real-time arithmetic reconciliation endpoint (`GET /api/finance/reconcile`) verifying ledger totals against line items with 100% mathematical consistency.

---

### Milestone 3 Endpoint Reference Matrix

All endpoints require HTTP Bearer authentication token. Unauthorized requests return `401 Unauthorized`; insufficient roles return `403 Forbidden` (`You do not have permission to do this.`).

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

### Environment Variables

EventSphere supports the following configuration environment variables:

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
| `APP_DAY_OFFSET` | `0` (unset) | Integer number of days added to system clock across `clock.now()` and `clock.today()`. Enables seamless date-independent testing and simulated time travel. |

---

### Background Automation & Scheduler

The background automation engine operates as a resilient daemon thread launched at FastAPI startup:
- **Periodic Loop:** Evaluates event reminder windows every `REMINDER_INTERVAL_SECONDS` (default: 60s).
- **Reminders Engine (`services/reminders.py`):**
  - Identifies upcoming non-cancelled events.
  - Generates attendee reminders at `T-24h` and `T-1h` windows.
  - Generates staff reminders at `T-24h` with registration numbers and pending expense counts.
  - Skips cancelled attendees and cancelled or concluded events.
  - Enforces idempotency via `dedupe_key = reminder:{window}:{event_id}:{recipient}`.
  - Calculates on-time delivery metric: a reminder is marked on time if dispatched within 5 minutes of its scheduled window.
- **Retry Mechanism:** Automatically executes `retry_failed()` to reattempt failed notifications (up to 3 maximum attempts) with exponential backoff.

---

### Postman API Testing & Newman Execution

EventSphere includes an automated Postman Collection (v2.1) and Environment covering all REST modules:

- **Collection:** [`postman/EventSphere.postman_collection.json`](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/postman/EventSphere.postman_collection.json)
- **Environment:** [`postman/EventSphere.postman_environment.json`](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/postman/EventSphere.postman_environment.json)
- **Execution Report:** [`postman/newman_report.txt`](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/postman/newman_report.txt) (33 requests, 67 assertions, 0 failures)

#### Running with Newman:
```bash
# Ensure server is running on http://127.0.0.1:8000
npx newman run postman/EventSphere.postman_collection.json \
  -e postman/EventSphere.postman_environment.json \
  --reporters cli
```

---

### Running the Complete Test Suites & Evaluations

EventSphere includes 9 comprehensive test suites with **220/220 passing tests**:

```bash
# Run all 9 test suites using the master runner (seeds DB and executes all suites)
python backend/run_all_tests.py

# Test date independence with future simulated clock (+120 days)
python backend/run_all_tests.py 120

# Test date independence with past simulated clock (-20 days)
python backend/run_all_tests.py -20
```

#### Individual Test Suites:
1. `python backend/test_brief.py` (21/21 PASS) – Milestone 1 core features
2. `python backend/test_milestone2.py` (35/35 PASS) – Milestone 2 ticketing, check-in, vendors
3. `python backend/test_users.py` (23/23 PASS) – Authentication & user management
4. `python backend/test_permissions.py` (53/53 PASS) – Full RBAC permission matrix
5. `python backend/test_backend.py` (18/18 PASS) – Backend operations & scheduling
6. `python backend/test_finance.py` (21/21 PASS) – Deck financial examples & 300-op consistency run
7. `python backend/test_notifications.py` (11/11 PASS) – Automated reminders, retry queue & 500-attendee scale test
8. `python backend/test_api_contract.py` (28/28 PASS) – REST contract quality, pagination & headers
9. `python backend/test_integration_m3.py` (10/10 PASS) – End-to-end integration workflow

#### Full Evaluation Pipeline (Newman + 60s Load Test):
```bash
python tools/run_eval_pipeline.py
```

#### Headless Browser Pass (Puppeteer Across All 4 Roles):
```bash
python tools/run_full_browser_eval.py
```

---

### 7-Minute Milestone 3 Demonstration Flow

Follow this comprehensive script to demonstrate all Milestone 3 features:

#### 1. Overview Finance Cards & Health Check (1 Minute)
- Sign in as `organizer` / `org123`.
- On the **Overview** dashboard, locate the financial KPI cards:
  - Total Event Budget (₹5,00,000 for TechFest 2026).
  - Actual Expenses (Approved: ₹2,95,000).
  - Remaining Budget (₹2,05,000).
  - Budget Utilization bar (59.0%, displayed in healthy amber/green).
  - Sponsorship Revenue (₹3,50,000 total, ₹2,00,000 received).
  - Pending Approvals count (2 pending).
- Verify the green **"Financial data consistent"** badge loaded live from `/api/finance/reconcile`.

#### 2. Vendor Expense Submission (1 Minute)
- Sign in as `vendor` / `vendor123` (TechNova Solutions).
- Navigate to the **Expense Requests** tab.
- Click **Submit Expense Request**:
  - Event: TechFest 2026.
  - Category: `Equipment`.
  - Amount: `₹20,000`.
  - Description: `Specialized high-gain directional antennas`.
  - Date: Select event date.
- Submit the request. Notice the status badge displays **Pending** and the request appears immediately in the vendor's expense ledger.

#### 3. Expense Approval Workflow & Budget Re-check (1 Minute)
- Switch back to `organizer` / `org123`.
- Navigate to **Budget & Expenses** tab and select TechFest 2026.
- In the **Pending Approvals** panel, inspect TechNova's ₹20,000 equipment request.
- Click **Approve**.
- Observe the immediate budget recalculation:
  - Approved Expenses increases from ₹2,95,000 to ₹3,15,000.
  - Remaining Budget decreases from ₹2,05,000 to ₹1,85,000.
  - Budget utilization progress bar dynamically advances to 63.0%.

#### 4. Real-time Notification Verification (1 Minute)
- Click the **Notification Bell** in the top navigation header.
- Observe the unread badge counter incremented.
- Open the dropdown: see the `expense_approved` notification confirming the approval.
- Navigate to the **Notifications** view to inspect the full chronological delivery history.

#### 5. Sponsorship Registration & Revenue Tracking (1 Minute)
- In the Organizer portal, navigate to the **Sponsors** tab.
- Inspect the four revenue metrics: Total Sponsorship, Received Revenue, Pledged Revenue, and Sponsors Count.
- Click **Add Sponsor**:
  - Name: `Apex Cloud Systems`.
  - Category: `Gold`.
  - Amount: `₹1,00,000`.
  - Contact Person: `Ananya Sen` (`ananya@apexcloud.com`, `9876504444`).
  - Payment Status: `Received`.
- Save the sponsor. Confirm that Total Sponsorship immediately increases to ₹4,50,000 and Received jumps to ₹3,00,000.

#### 6. Automated Reminders & Delivery Metrics (1 Minute)
- Sign in as `admin` / `admin123`.
- Navigate to **Notifications** -> **Delivery Log & Automation**.
- Under "Run reminders now", submit a simulated clock execution for TechFest's 24-hour reminder window.
- Inspect the live **Delivery Metrics**:
  - Delivery Rate: ≥ 95% (typically 100%).
  - On-Time Percentage: ≥ 95% (typically 100%).
  - Delivery Log table displays queued, sent, and templated messages across both email and in-app channels.

#### 7. Financial Reconciliation Audit (1 Minute)
- On the Overview or Budget view, inspect the live reconciliation state.
- Or query `GET /api/finance/reconcile` directly:
  - Recomputes every ledger total from raw line items.
  - Verifies event totals, summary rollups, `events.budget` database mirror, remaining budget formula, and utilization percentages.
  - Returns `consistent: true` and `consistency_percent: 100.0%`.

---

## Milestone 4 – Analytics, Reporting, Optimization, Forecasting & Deployment

### Overview
Milestone 4 completes EventSphere with:
- **Advanced Analytics Dashboard** (`GET /api/analytics/dashboard` + timeline, registrations, budget, and category charts via Recharts).
- **Reporting & Exports** (`event_performance`, `attendee_registrations`, `budget`, `vendor_performance` in JSON, CSV with UTF-8 BOM + formula escaping, ReportLab PDF, ZIP archive export, and saved report history).
- **Resource Utilization Optimization** (`GET /api/optimization/summary`, `alerts`, `suggestions`, `utilization-trend`, and `POST /api/optimization/recommend`).
- **Operational Forecasting** (explainable OLS linear regression in Python stdlib, confidence bounds, rolling 3-month backtest MAPE, resource shortfall predictions, budget estimates, and module integration health checks).
- **Security Hardening & Quality Verification** (token revocation, rate limiting, security headers, CORS restrictions, 1 MB payload limit, strict mobile & accessibility audits, headless E2E flows, 10,000-attendee benchmarks, Postman/Newman, and Admin **System** diagnostics).
- **Containerized Deployment & Documentation** (Dockerfiles, `docker-compose.yml`, GitHub Actions CI/CD, and generated documentation under `docs/`).

---

### Quick Start with Docker Compose

Build and start both the Nginx frontend (`http://localhost:8080`) and FastAPI backend (one worker, non-root `appuser`, persistent `/data` volume, automatic first-run seeding when empty):

```bash
docker compose up --build
```

- Open **`http://localhost:8080`** in your browser (`docker compose ps` verifies `healthy` status on both services).
- Nginx serves the built React SPA and reverse-proxies `/api/*` requests to `http://backend:8000` on the same origin.
- Stop services with `docker compose down` (or `docker compose down -v` to also reset the `/data` volume).

---

### Four Demo Logins

| Role | Username | Password | Scope |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `admin123` | Full platform access + User Management + **System** diagnostics |
| **Organizer** | `organizer` | `org123` | Events, Scheduling, Venues, Resources, Check-in, Vendors, Budget, Analytics, Reports, Optimization, Forecasting |
| **Vendor** | `vendor` | `vendor123` | Assigned events, company contract, expense request submission |
| **Attendee** | `attendee` | `att123` | Event browsing, self-registration, QR ticket view & download |

---

### Complete 15-Suite Test Run (330/330 Tests)

```bash
# Unset (real clock)
python backend/run_all_tests.py

# Simulated future (+120 days) and past (-20 days) clocks
python backend/run_all_tests.py 120
python backend/run_all_tests.py -20
```

Look up detailed documentation in `docs/`:
- [docs/ARCHITECTURE.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/ARCHITECTURE.md)
- [docs/DATABASE_SCHEMA.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/DATABASE_SCHEMA.md)
- [docs/API_REFERENCE.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/API_REFERENCE.md) & [docs/openapi.json](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/openapi.json)
- [docs/DEPLOYMENT.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/DEPLOYMENT.md) & [docs/PRODUCTION_CHECKLIST.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/PRODUCTION_CHECKLIST.md)
- [docs/ORGANIZER_GUIDE.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/ORGANIZER_GUIDE.md)
- [docs/TEST_RESULTS.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/TEST_RESULTS.md) & [docs/FINAL_VERIFICATION.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/FINAL_VERIFICATION.md)

---

### 7-Minute Milestone 4 Demonstration Flow

*(If running locally outside Docker, run `python backend/seed_history.py` first so Analytics & Forecasting charts contain multi-year history. In Docker Compose, `DEMO_HISTORY_ON_EMPTY=true` seeds this automatically.)*

#### 1. Advanced Analytics Dashboard (1.5 Minutes)
- Sign in as `organizer` / `org123` (or `admin` / `admin123`) and click **Analytics**.
- Switch the date range preset (`6M`, `12M`, `All`) and filter by a specific event.
- Point out the KPI summary cards with period-over-period percentages, monthly **Event Statistics** bars, **Attendee Registration & Check-in** trend lines, **Budget Utilization** donut, **Event Categories** distribution, and upcoming events list.

#### 2. Report Filtering & Export Download (1 Minute)
- Click **Reports**, review tabs (**Event Performance**, **Attendee Reports**, **Budget Reports**, **Vendor Performance**, **Operations**), and click **Apply Filters**.
- Select `Event Performance` + `PDF` (or `CSV`) and click **Download Report**, verifying the downloaded file opens with charts/totals (or UTF-8 BOM in CSV) and appears in **Recent Reports** for re-download.

#### 3. Resource Optimization & Recommendation (1.5 Minutes)
- Click **Optimization** to inspect utilization bars for **Venues**, **Equipment**, **Staff**, and **Transport**, along with severity alerts (overbooked venues, low-stock equipment, idle resources) and venue right-sizing suggestions.
- In **Find resources for an event**, enter a future date, time window, `150` expected attendees, and `2 Projectors`; submit to view deterministically ranked venues with plain-language scoring reasons and available resources, then click **Assign**.

#### 4. Operational Forecasting & Integration Health (1 Minute)
- Click **Forecasting** to show historical vs. OLS-predicted monthly attendance (`±1 RMSE` shaded bounds), **Forecast accuracy** (3-month backtest MAPE), upcoming event turnout predictions, resource demand shortfalls, and **Integrations Status** (`Connected`).
- Click **Run Forecast Analysis** to recompute and store a persisted forecast snapshot.

#### 5. Test Results & Admin System Diagnostics (2 Minutes)
- Sign in as `admin` / `admin123` (if signed in as Organizer, log out first) and open **System** at the bottom of the sidebar.
- Show live `/api/health` (`healthy`, `database: connected`), uptime, live database inventory counts, and the 15-suite verification record (`330/330` tests loaded live from `/api/system/test-results`).
- Conclude by walking through [PERFORMANCE_REPORT.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/PERFORMANCE_REPORT.md) (10k-attendee benchmark: 15/15 sequential PASS; 20-VU concurrent `0%` errors with `988.91 ms` p95 documented under known SQLite/single-worker limits) and [docs/FINAL_VERIFICATION.md](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/FINAL_VERIFICATION.md).


