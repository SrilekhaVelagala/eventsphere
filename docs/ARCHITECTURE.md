# EventSphere System Architecture

*Diagram export note: Embedded Mermaid diagrams are provided below. Static `.png`/`.svg` exports were not generated because no local Mermaid CLI renderer (`mmdc`) is installed on this machine.*

## 1. System Context Diagram

```mermaid
flowchart LR
    Admin["Admin / Organizer"] -->|HTTPS / HTTP :8080| Web["EventSphere Web UI (React + Vite)"]
    Vendor["Vendor"] -->|HTTPS / HTTP :8080| Web
    Attendee["Attendee"] -->|HTTPS / HTTP :8080| Web
    Web -->|/api/* Reverse Proxy| Nginx["Nginx Container (:80)"]
    Nginx -->|"http://backend:8000"| API["FastAPI Backend (1 Worker)"]
    API --> DB[("SQLite WAL Database (/data/eventsphere.db)")]
    API --> Reports[("Generated CSV/PDF/ZIP (/data/generated_reports)")]
    API --> Outbox[("Simulated Email Outbox (/data/outbox)")]
    API -.->|Optional SMTP| Mail["External SMTP Relay"]
```

## 2. Application Component Architecture

```mermaid
flowchart TB
    subgraph Frontend["Frontend (React 19 + Vite 8 + Tailwind CSS + Recharts)"]
        UI_Ops["Events, Scheduling, Venues, Resources, Registration, Tickets, Vendors, Finance, Users"]
        UI_M4["AnalyticsView, ReportsView, OptimizationView, ForecastingView, SystemView"]
        APIHelper["src/utils/api.js (apiFetch, errText, formatINR) + src/config.js"]
        UI_Ops --> APIHelper
        UI_M4 --> APIHelper
    end

    subgraph Backend["Backend (FastAPI + SQLAlchemy ORM, Single Worker)"]
        MW["Security & Timing Middleware (1 MB limit, Security Headers, GZip, CORS)"]
        Auth["auth.py + auth_deps.py (PBKDF2/Salted Hash, In-Memory Tokens, Rate Limiter)"]
        Routers["main.py + routers/ (analytics, reports, optimization, forecasting, finance, sponsors, notifications, automation)"]
        Services["services/ (analytics_service, report_service, optimization_service, forecast_service, notification_service, reminders, finance)"]
        Clock["clock.py (Real / APP_DAY_OFFSET Clock)"]
        MW --> Auth --> Routers --> Services --> Clock
    end

    APIHelper -->|Same-Origin /api| MW
    Services --> SQLite[("SQLite WAL + File Storage")]
```

## 3. Request Flow with Authentication & Security Middleware

```mermaid
sequenceDiagram
    actor User
    participant Browser as React SPA
    participant Nginx as Nginx (/api proxy)
    participant MW as FastAPI Middleware
    participant Auth as auth_deps + RateLimiter
    participant Handler as Route Handler
    participant DB as SQLite DB

    User->>Browser: Sign in (username + password)
    Browser->>Nginx: POST /api/login
    Nginx->>MW: Proxy POST /api/login (<= 1 MB check)
    MW->>Auth: Check rate limit (username, client IP)
    Auth->>DB: Query User & verify password hash
    DB-->>Auth: User record
    Auth-->>Browser: 200 OK { token, user, must_change_password }
    Note over MW: Inject X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Cache-Control: no-store

    User->>Browser: Open protected view (e.g. Analytics)
    Browser->>Nginx: GET /api/analytics/dashboard (Authorization: Bearer token)
    Nginx->>MW: Proxy request
    MW->>Auth: Validate bearer token in ACTIVE_TOKENS (8h TTL) & RBAC roles
    Auth->>Handler: Authorized user passed to endpoint
    Handler->>DB: SQL aggregation (GROUP BY)
    DB-->>Handler: Aggregated metrics
    Handler-->>Browser: 200 JSON response
```

## 4. Notification & Background Scheduler Flow

```mermaid
sequenceDiagram
    participant Main as FastAPI Startup
    participant Thread as Background Scheduler Thread
    participant Rem as services/reminders.py
    participant Notif as services/notification_service.py
    participant DB as SQLite DB
    participant Outbox as /data/outbox

    Main->>Thread: Spawn daemon thread (unless DISABLE_SCHEDULER=1)
    loop Every REMINDER_INTERVAL_SECONDS (default 60s)
        Thread->>Rem: run_reminders(db)
        Rem->>DB: Find upcoming events within reminder window
        Rem->>Notif: Queue & deliver reminder notifications
        Notif->>DB: Insert Notification (Pending -> Sent/Failed)
        alt NOTIFY_EMAIL_MODE=simulated
            Notif->>Outbox: Write timestamped .txt email copy
        else NOTIFY_EMAIL_MODE=smtp
            Notif->>Outbox: Send via configured SMTP server
        end
        Thread->>Notif: retry_failed(db) for failed deliveries
    end
```

## 5. Docker Deployment Topology

```mermaid
flowchart TB
    Client["Client Browser (:8080)"] --> FE
    subgraph Compose["Docker Compose Stack (eventsphere_default network)"]
        FE["frontend (nginx:1.27-alpine)\nPort 8080:80\nSPA static dist + /api proxy + CSP"]
        BE["backend (python:3.14-slim, non-root appuser)\nPort 8000 (internal)\nuvicorn main:app --workers 1"]
        Vol[("Docker Volume: eventsphere_data -> /data\n- /data/eventsphere.db\n- /data/outbox\n- /data/generated_reports")]
        FE -->|"proxy_pass http://backend:8000"| BE
        BE --> Vol
    end
```
