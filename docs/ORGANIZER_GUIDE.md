# EventSphere Organizer User Guide

This task-based guide walks Event Organizers (and Admins) through daily event planning, operations, analytics, reporting, resource optimization, and forecasting using the EventSphere web interface. All screenshots were captured automatically against a seeded database containing historical demo events (`seed.py` + `seed_history.py`).

---

## 1. Signing In

1. Open EventSphere (`http://localhost:8080` via Docker Compose, or `http://localhost:5173` in Vite dev mode).
2. Enter your credentials (demo Organizer: `organizer` / `org123`; Admin: `admin` / `admin123`).
3. If your account was created or reset by an Admin (`must_change_password = true`), you will be prompted to set a new password before continuing.

![Login Screen](screenshots/01_login.png)

---

## 2. Reviewing the Overview Dashboard

After signing in, **Overview** shows upcoming events, venue/resource readiness, finance utilization, and your notification bell in the top header. Click the bell to review event reminders and unread alerts.

![Organizer Overview Dashboard](screenshots/02_dashboard.png)

---

## 3. Creating & Managing Events

1. Open **Events** from the left sidebar (or hamburger menu on mobile/tablet).
2. Click **Create Event**, choose a venue, date, start/end time, expected attendees, category, and budget.
3. EventSphere validates venue capacity and overlapping booking conflicts automatically (`409 Conflict` if double-booked).

![Events Management](screenshots/03_events.png)

---

## 4. Scheduling Venues & Resources

1. Open **Scheduling** to inspect timeline slots, venue availability, and equipment/staff/transport allocations.
2. Allocate equipment (`Projector`, `Microphone`), `Security Staff`, or `Bus` transport; EventSphere prevents double-allocating overlapping units.

![Scheduling & Allocations](screenshots/04_scheduling.png)

---

## 5. Managing Registrations, QR Tickets & Live Check-In

1. Open **Registrations** to register attendees (or filter/search across paginated pages of 50 records) and issue unique ticket IDs (`EVT...`).
2. Open **Attendance / Check-In** at the venue door to scan QR codes via webcam or type a ticket ID for instant validation (duplicate check-ins are blocked with HTTP `409`).

![Attendee Registrations](screenshots/05_registration.png)

![Live Attendance & Check-In](screenshots/06_attendance.png)

---

## 6. Coordinating Vendors & Tracking Budgets

1. Open **Vendors** to assign active contracted vendors (e.g., AV, Catering, Decor) to events and monitor contract status badges.
2. Open **Budget** to set an event's total budget, approve or reject vendor expense requests, record sponsor pledges/receipts, and verify 100% reconciliation.

![Vendors & Assignments](screenshots/07_vendors.png)

![Budget, Expenses & Sponsors](screenshots/08_budget.png)

---

## 7. Exploring the Analytics Dashboard (Milestone 4)

1. Open **Analytics** to monitor KPIs across date presets (`7D`, `30D`, `90D`, `6M`, `12M`, `All`, or custom range) and per-event filters.
2. Review period-over-period percentage changes, **Event Statistics** (Created / Completed / Upcoming), **Registration & Check-In Trends**, **Budget Utilization**, **Category Distribution**, and **Upcoming Events**.

![Advanced Analytics Dashboard](screenshots/09_analytics.png)

---

## 8. Generating CSV, PDF & ZIP Reports (Milestone 4)

1. Open **Reports** and select a tab: **Event Performance**, **Attendee Reports**, **Budget Reports**, **Vendor Performance**, or **Operations**.
2. Apply date, event, venue, or category filters and click **Apply Filters**.
3. Use **Download Report** (`CSV` with UTF-8 BOM + formula escaping, or `PDF` with ReportLab charts & pagination) or **Export All Data (ZIP)**. Previously generated files remain downloadable from **Recent Reports**.

![Reports & Exports](screenshots/10_reports.png)

---

## 9. Optimizing Venues & Resources (Milestone 4)

1. Open **Optimization** to review utilization percentages across **Venues**, **Equipment**, **Staff**, and **Transport**, along with severity-coded alerts (overbooked venues, low-stock equipment, idle resources) and venue right-sizing suggestions.
2. Use **Find resources for an event** (date, time window, headcount, required resources) to receive deterministically ranked venue and resource recommendations with plain-language explanations, then click **Assign**.

![Resource Optimization](screenshots/11_optimization.png)

---

## 10. Reviewing Operational Forecasts (Milestone 4)

1. Open **Forecasting** to view explainable OLS linear attendance trends (`Historical` vs `Forecast` with `±1 RMSE` bounds), per-event expected turnout, venue/resource demand shortfalls, estimated budget needs, and **Forecast accuracy** (3-month rolling backtest MAPE).
2. Click **Run Forecast Analysis** to record a fresh forecast snapshot and inspect **Integrations Status** across Event, Registration, Budget, and Analytics modules.

![Operational Forecasting](screenshots/12_forecasting.png)

---

## 11. System Diagnostics & Verification (Admin Only)

Admins have an additional **System** view displaying live `/api/health`, database inventory counts, and automated verification suite metrics from `docs/test_results.json`.

![Admin System Administration](screenshots/system_page.png)
