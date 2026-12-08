# EventSphere REST API Reference

Auto-generated from the live FastAPI OpenAPI specification and real `TestClient` execution against an isolated seeded database via `tools/generate_api_docs.py`.

- **OpenAPI Schema:** [docs/openapi.json](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/docs/openapi.json)
- **Interactive Swagger UI (local):** `http://127.0.0.1:8000/docs`

**Total Endpoints:** 103

## Endpoint Index

| Method | Path | Tag | Allowed Roles | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/analytics/budget-utilization` | Analytics | Authenticated / Scoped | Get Budget |
| `GET` | `/api/analytics/category-distribution` | Analytics | Authenticated / Scoped | Get Category Dist |
| `GET` | `/api/analytics/dashboard` | Analytics | Authenticated / Scoped | Get Dashboard |
| `GET` | `/api/analytics/events-timeline` | Analytics | Authenticated / Scoped | Get Timeline |
| `GET` | `/api/analytics/registrations-trend` | Analytics | Authenticated / Scoped | Get Trend |
| `GET` | `/api/attendees` | Attendees | Authenticated (All roles; action scoped) | List attendees with optional filters, search, and pagination |
| `POST` | `/api/attendees` | Attendees | Authenticated (All roles; action scoped) | Register an attendee for an event |
| `DELETE` | `/api/attendees/{attendee_id}` | Attendees | Admin | Hard delete attendee (Admin only) |
| `GET` | `/api/attendees/{attendee_id}` | Attendees | Authenticated (All roles; action scoped) | Get attendee details by ID |
| `PUT` | `/api/attendees/{attendee_id}` | Attendees | Authenticated (All roles; action scoped) | Update attendee details |
| `PUT` | `/api/attendees/{id}/cancel` | Attendees | Authenticated (All roles; action scoped) | Cancel an attendee registration |
| `POST` | `/api/automation/retry-failed` | Automation | Authenticated / Scoped | Retry Failed Endpoint |
| `POST` | `/api/automation/run-reminders` | Automation | Authenticated / Scoped | Run Reminders Endpoint |
| `GET` | `/api/events` | Events | Authenticated (All roles; action scoped) | List events with optional search, filters, and pagination |
| `GET` | `/api/events/{event_id}` | Events | Authenticated (All roles; action scoped) | Get event details by ID |
| `GET` | `/api/budgets` | Finance | Authenticated / Scoped | List Budgets |
| `GET` | `/api/events/{event_id}/budget` | Finance | Authenticated / Scoped | Get Event Budget Endpoint |
| `PUT` | `/api/events/{event_id}/budget` | Finance | Authenticated / Scoped | Update Event Budget Endpoint |
| `GET` | `/api/expenses` | Finance | Authenticated / Scoped | List Expenses |
| `POST` | `/api/expenses` | Finance | Authenticated / Scoped | Create Expense |
| `DELETE` | `/api/expenses/{expense_id}` | Finance | Authenticated / Scoped | Delete Expense |
| `GET` | `/api/expenses/{expense_id}` | Finance | Authenticated / Scoped | Get Expense |
| `PUT` | `/api/expenses/{expense_id}` | Finance | Authenticated / Scoped | Update Expense |
| `POST` | `/api/expenses/{expense_id}/approve` | Finance | Authenticated / Scoped | Approve Expense |
| `POST` | `/api/expenses/{expense_id}/reject` | Finance | Authenticated / Scoped | Reject Expense |
| `GET` | `/api/finance/reconcile` | Finance | Authenticated / Scoped | Get Reconcile |
| `GET` | `/api/finance/summary` | Finance | Authenticated / Scoped | Get Summary |
| `GET` | `/` | General | Authenticated (All roles; action scoped) | Read Root |
| `GET` | `/api/allocations` | General | Admin, Organizer | Get Allocations |
| `POST` | `/api/allocations` | General | Admin, Organizer | Allocate Resource |
| `DELETE` | `/api/allocations/{allocation_id}` | General | Admin, Organizer | Delete Allocation |
| `POST` | `/api/attendance/check-in` | General | Admin, Organizer | Check In Attendee |
| `GET` | `/api/attendance/records` | General | Admin, Organizer | Get Attendance Records |
| `GET` | `/api/attendance/stats` | General | Admin, Organizer | Get Attendance Stats |
| `POST` | `/api/change-password` | General | Authenticated (All roles; action scoped) | Change Password |
| `POST` | `/api/check-conflict` | General | Admin, Organizer | Check Venue Conflict |
| `POST` | `/api/check-resource` | General | Admin, Organizer | Check Resource |
| `POST` | `/api/events` | General | Admin, Organizer | Create Event |
| `DELETE` | `/api/events/{event_id}` | General | Admin, Organizer | Delete Event |
| `PUT` | `/api/events/{event_id}` | General | Admin, Organizer | Update Event |
| `GET` | `/api/events/{id}/summary` | General | Authenticated (All roles; action scoped) | Get Event Summary |
| `POST` | `/api/login` | General | Public | Login |
| `POST` | `/api/logout` | General | Authenticated (All roles; action scoped) | Logout |
| `GET` | `/api/notifications` | General | Authenticated (All roles; action scoped) | Get Notifications |
| `PUT` | `/api/notifications/{id}/read` | General | Authenticated (All roles; action scoped) | Mark Notification Read |
| `POST` | `/api/register` | General | Public | Register User |
| `GET` | `/api/reports/summary` | General | Admin, Organizer | Get Report Summary |
| `POST` | `/api/resources` | General | Admin, Organizer | Create Resource |
| `DELETE` | `/api/resources/{resource_id}` | General | Admin | Delete Resource |
| `PUT` | `/api/resources/{resource_id}` | General | Admin, Organizer | Update Resource |
| `GET` | `/api/tickets/verify/{ticket_id}` | General | Authenticated (All roles; action scoped) | Verify Ticket |
| `GET` | `/api/users` | General | Admin | Get Users |
| `POST` | `/api/users` | General | Admin | Create User |
| `DELETE` | `/api/users/{id}` | General | Admin | Delete User |
| `PUT` | `/api/users/{id}` | General | Admin | Update User |
| `GET` | `/api/vendors` | General | Authenticated (All roles; action scoped) | Get Vendors |
| `POST` | `/api/vendors` | General | Admin, Organizer | Create Vendor |
| `POST` | `/api/vendors/assign` | General | Admin, Organizer | Assign Vendor |
| `GET` | `/api/vendors/assignments` | General | Authenticated (All roles; action scoped) | Get Vendor Assignments |
| `DELETE` | `/api/vendors/assignments/{id}` | General | Admin, Organizer | Delete Vendor Assignment |
| `PUT` | `/api/vendors/assignments/{id}/status` | General | Authenticated (All roles; action scoped) | Update Assignment Status |
| `GET` | `/api/vendors/stats` | General | Admin, Organizer | Get Vendor Stats |
| `DELETE` | `/api/vendors/{id}` | General | Admin | Delete Vendor |
| `GET` | `/api/vendors/{id}` | General | Authenticated (All roles; action scoped) | Get Vendor |
| `PUT` | `/api/vendors/{id}` | General | Admin, Organizer | Update Vendor |
| `POST` | `/api/vendors/{id}/payment-reminder` | General | Admin, Organizer | Send Payment Reminder |
| `POST` | `/api/venues` | General | Admin, Organizer | Create Venue |
| `GET` | `/api/venues/availability` | General | Authenticated (All roles; action scoped) | Get Venues Availability |
| `DELETE` | `/api/venues/{venue_id}` | General | Admin | Delete Venue |
| `PUT` | `/api/venues/{venue_id}` | General | Admin, Organizer | Update Venue |
| `GET` | `/api/notifications/log` | Notifications | Authenticated / Scoped | Get Notification Log |
| `GET` | `/api/notifications/me` | Notifications | Authenticated / Scoped | Get My Notifications |
| `GET` | `/api/notifications/metrics` | Notifications | Authenticated / Scoped | Get Notification Metrics |
| `PUT` | `/api/notifications/read-all` | Notifications | Authenticated / Scoped | Mark All Notifications Read |
| `PUT` | `/api/notifications/{notification_id}/read` | Notifications | Authenticated / Scoped | Mark Notification Read |
| `GET` | `/api/forecast/attendance` | Operational Forecasting | Authenticated / Scoped | Get historical and forecast monthly attendance series |
| `GET` | `/api/forecast/events` | Operational Forecasting | Authenticated / Scoped | Get upcoming forecasted events with estimated attendees based on historical category ratios |
| `GET` | `/api/forecast/integrations` | Operational Forecasting | Authenticated / Scoped | Check integration connectivity and latency across all operational subsystems |
| `GET` | `/api/forecast/resources` | Operational Forecasting | Authenticated / Scoped | Get monthly resource and equipment demand forecast with shortfall detection |
| `POST` | `/api/forecast/run` | Operational Forecasting | Authenticated / Scoped | Trigger operational forecasting analysis and persist run log |
| `GET` | `/api/forecast/summary` | Operational Forecasting | Authenticated / Scoped | Get forecast summary cards and insights |
| `GET` | `/api/reports/download/{report_id}` | Reports | Authenticated / Scoped | Download Historical Report |
| `GET` | `/api/reports/export-all` | Reports | Authenticated / Scoped | Export All Reports |
| `GET` | `/api/reports/history` | Reports | Authenticated / Scoped | Get Report History |
| `GET` | `/api/reports/history/{report_id}/download` | Reports | Authenticated / Scoped | Download Historical Report |
| `GET` | `/api/reports/{report_type}` | Reports | Authenticated / Scoped | Get Report |
| `GET` | `/api/optimization/alerts` | Resource Optimization | Authenticated / Scoped | Get optimization alerts (overbooked venues, low stock equipment, unused resources) |
| `POST` | `/api/optimization/recommend` | Resource Optimization | Authenticated / Scoped | Recommend ranked venues and verify resource availability with reasons |
| `GET` | `/api/optimization/suggestions` | Resource Optimization | Authenticated / Scoped | Get right-sizing venue suggestions for upcoming events with low or near-capacity fill |
| `GET` | `/api/optimization/summary` | Resource Optimization | Authenticated / Scoped | Get resource utilization summary cards and high-level optimization metrics |
| `GET` | `/api/optimization/utilization-trend` | Resource Optimization | Authenticated / Scoped | Get monthly resource utilization trend per category |
| `GET` | `/api/resources` | Resources | Admin, Organizer | List resources with optional search and pagination |
| `GET` | `/api/events/{event_id}/sponsorship` | Sponsors | Authenticated / Scoped | Get Event Sponsorship |
| `GET` | `/api/sponsors` | Sponsors | Authenticated / Scoped | List Sponsors |
| `POST` | `/api/sponsors` | Sponsors | Authenticated / Scoped | Create Sponsor |
| `DELETE` | `/api/sponsors/{sponsor_id}` | Sponsors | Authenticated / Scoped | Delete Sponsor |
| `GET` | `/api/sponsors/{sponsor_id}` | Sponsors | Authenticated / Scoped | Get Sponsor |
| `PUT` | `/api/sponsors/{sponsor_id}` | Sponsors | Authenticated / Scoped | Update Sponsor |
| `PUT` | `/api/sponsors/{sponsor_id}/received` | Sponsors | Authenticated / Scoped | Mark Sponsor Received |
| `GET` | `/api/health` | System | Public | Health Check |
| `GET` | `/api/system/test-results` | System | Admin | Get System Test Results |
| `POST` | `/api/test/reset-rate-limit` | Testing | Public | Reset Rate Limit Endpoint |
| `GET` | `/api/venues` | Venues | Authenticated (All roles; action scoped) | List venues with optional search and pagination |

## Analytics

### `GET /api/analytics/budget-utilization`
- **Summary:** Get Budget
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `from` (query, optional), `to` (query, optional), `event_id` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/analytics/budget-utilization
```

**Example Response (`HTTP 200`):**
```json
{
  "total_budget": 10700000.0,
  "used": 5310055.4,
  "pending": 667200.0,
  "remaining": 5389944.6,
  "percent": 49.6,
  "by_category": [
    {
      "category": "Catering",
      "used": 814295.41,
      "pending": 0.0
    },
    {
      "category": "Equipment",
      "used": 847708.78,
      "pending": 25000.0
    },
    "... (4 more items)"
  ],
  "by_event": [
    {
      "event_id": 37,
      "event_name": "Hist: Spring Classical Symphony",
      "total_budget": 1500000.0,
      "used": 375000.0,
      "remaining": 1125000.0,
      "percent": 25.0
    },
    {
      "event_id": 40,
      "event_name": "Hist: Open Source Festival",
      "total_budget": 1050000.0,
      "used": 262500.0,
      "remaining": 787500.0,
      "percent": 25.0
    },
    "... (8 more items)"
  ]
}
```

### `GET /api/analytics/category-distribution`
- **Summary:** Get Category Dist
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `from` (query, optional), `to` (query, optional), `event_id` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/analytics/category-distribution
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "category": "Conference",
    "events": 6,
    "attendees": 321,
    "percent": 31.6
  },
  {
    "category": "Exhibition",
    "events": 4,
    "attendees": 281,
    "percent": 21.1
  },
  "... (3 more items)"
]
```

### `GET /api/analytics/dashboard`
- **Summary:** Get Dashboard
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `from` (query, optional), `to` (query, optional), `event_id` (query, optional), `no_cache` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/analytics/dashboard
```

**Example Response (`HTTP 200`):**
```json
{
  "period": {
    "from": "2026-06-04",
    "to": "2027-05-30",
    "prev_from": "2025-06-08",
    "prev_to": "2026-06-03"
  },
  "cards": {
    "total_events": {
      "value": 19,
      "change_percent": 26.7
    },
    "upcoming_events": {
      "value": 11,
      "change_percent": null
    },
    "completed_events": {
      "value": 8,
      "change_percent": -42.9
    },
    "cancelled_events": {
      "value": 0,
      "change_percent": -100.0
    },
    "registered_attendees": {
      "value": 1598,
      "change_percent": -14.5
    },
    "checked_in": {
      "value": 1046,
      "change_percent": -34.8
    },
    "attendance_rate": {
      "value": 65.5,
      "change_percent": -23.7
    },
    "total_budget": {
      "value": 10700000.0,
      "change_percent": 46.4
    },
    "approved_expenses": {
      "value": 5310055.4,
      "change_percent": 10.7
    },
    "pending_expenses": {
      "value": 667200.0,
      "change_percent": 233.9
    },
    "remaining_budget": {
      "value": 5389944.6,
      "change_percent": 114.6
    },
    "utilization_percent": {
      "value": 49.6,
      "change_percent": -24.4
    },
    "...": "1 more keys"
  },
  "events_timeline": [
    {
      "month": "2026-06",
      "created": 1,
      "completed": 1,
      "upcoming": 0,
      "cancelled": 0
    },
    {
      "month": "2026-07",
      "created": 2,
      "completed": 2,
      "upcoming": 0,
      "cancelled": 0
    },
    "... (9 more items)"
  ],
  "registrations_trend": [
    {
      "period": "2026-05",
      "registrations": 132,
      "cancellations": 7,
      "check_ins": 0
    },
    {
      "period": "2026-06",
      "registrations": 160,
      "cancellations": 10,
      "check_ins": 164
    },
    "... (6 more items)"
  ],
  "budget_utilization": {
    "total_budget": 10700000.0,
    "used": 5310055.4,
    "pending": 667200.0,
    "remaining": 5389944.6,
    "percent": 49.6,
    "by_category": [
      {
        "category": "Catering",
        "used": 814295.41,
        "pending": 0.0
      },
      {
        "category": "Equipment",
        "used": 847708.78,
        "pending": 25000.0
      },
      "... (4 more items)"
    ],
    "by_event": [
      {
        "event_id": 37,
        "event_name": "Hist: Spring Classical Symphony",
        "total_budget": 1500000.0,
        "used": 375000.0,
        "remaining": 1125000.0,
        "percent": 25.0
      },
      {
        "event_id": 40,
        "event_name": "Hist: Open Source Festival",
        "total_budget": 1050000.0,
        "used": 262500.0,
        "remaining": 787500.0,
        "percent": 25.0
      },
      "... (8 more items)"
    ]
  },
  "category_distribution": [
    {
      "category": "Conference",
      "events": 6,
      "attendees": 321,
      "percent": 31.6
    },
    {
      "category": "Exhibition",
      "events": 4,
      "attendees": 281,
      "percent": 21.1
    },
    "... (3 more items)"
  ],
  "upcoming_events": [
    {
      "id": 1,
      "name": "TechFest 2026",
      "date": "2026-12-15",
      "venue": "Main Auditorium",
      "category": "Conference",
      "registered": 4,
      "expected": 1000
    },
    {
      "id": 35,
      "name": "Hist: NextGen AI Developer Day",
      "date": "2026-12-18",
      "venue": "Open Air Amphitheatre",
      "category": "Conference",
      "registered": 67,
      "expected": 800
    },
    "... (3 more items)"
  ]
}
```

### `GET /api/analytics/events-timeline`
- **Summary:** Get Timeline
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `from` (query, optional), `to` (query, optional), `event_id` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/analytics/events-timeline
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "month": "2026-06",
    "created": 1,
    "completed": 1,
    "upcoming": 0,
    "cancelled": 0
  },
  {
    "month": "2026-07",
    "created": 2,
    "completed": 2,
    "upcoming": 0,
    "cancelled": 0
  },
  "... (9 more items)"
]
```

### `GET /api/analytics/registrations-trend`
- **Summary:** Get Trend
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `from` (query, optional), `to` (query, optional), `event_id` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/analytics/registrations-trend
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "period": "2026-05",
    "registrations": 132,
    "cancellations": 7,
    "check_ins": 0
  },
  {
    "period": "2026-06",
    "registrations": 160,
    "cancellations": 10,
    "check_ins": 164
  },
  "... (6 more items)"
]
```

## Attendees

### `GET /api/attendees`
- **Summary:** List attendees with optional filters, search, and pagination
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `event_id` (query, optional), `email` (query, optional), `category` (query, optional), `status` (query, optional), `search` (query, optional), `page` (query, optional), `page_size` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/attendees
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "id": 1,
    "full_name": "Priya Sharma",
    "email": "priya@email.com",
    "phone": "9876543210",
    "category": "General",
    "event_id": 1,
    "ticket_id": "EVT1001",
    "status": "Confirmed",
    "registered_at": "2026-12-01 18:24:30",
    "cancelled_at": null,
    "event_name": "TechFest 2026",
    "event_date": "2026-12-15",
    "...": "6 more keys"
  },
  {
    "id": 2,
    "full_name": "Arjun Patel",
    "email": "arjun@email.com",
    "phone": "9876543211",
    "category": "VIP",
    "event_id": 1,
    "ticket_id": "EVT1002",
    "status": "Confirmed",
    "registered_at": "2026-12-01 18:24:30",
    "cancelled_at": null,
    "event_name": "TechFest 2026",
    "event_date": "2026-12-15",
    "...": "6 more keys"
  },
  "... (4359 more items)"
]
```

### `POST /api/attendees`
- **Summary:** Register an attendee for an event
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/attendees
{
  "full_name": "Doc Attendee",
  "email": "doc.att@example.com",
  "phone": "9999900000",
  "ticket_type": "VIP",
  "event_id": 41
}
```

**Example Response (`HTTP 201`):**
```json
{
  "id": 4361,
  "full_name": "Doc Attendee",
  "email": "doc.att@example.com",
  "phone": "9999900000",
  "category": "General",
  "event_id": 41,
  "ticket_id": "EVT1009",
  "status": "Confirmed",
  "registered_at": "2026-12-01 18:24:41",
  "cancelled_at": null,
  "event_name": "API Doc Event",
  "event_date": "2027-01-30",
  "...": "6 more keys"
}
```

### `DELETE /api/attendees/{attendee_id}`
- **Summary:** Hard delete attendee (Admin only)
- **Allowed Roles:** Admin
- **Parameters:** `attendee_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
DELETE /api/attendees/4361
```

**Example Response (`HTTP 204`):**
```text

```

### `GET /api/attendees/{attendee_id}`
- **Summary:** Get attendee details by ID
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `attendee_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/attendees/4361
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 4361,
  "full_name": "Doc Attendee",
  "email": "doc.att@example.com",
  "phone": "9999900000",
  "category": "General",
  "event_id": 41,
  "ticket_id": "EVT1009",
  "status": "Confirmed",
  "registered_at": "2026-12-01 18:24:41",
  "cancelled_at": null,
  "event_name": "API Doc Event",
  "event_date": "2027-01-30",
  "...": "6 more keys"
}
```

### `PUT /api/attendees/{attendee_id}`
- **Summary:** Update attendee details
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `attendee_id` (path, required), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
PUT /api/attendees/4361
{
  "ticket_type": "VIP"
}
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 4361,
  "full_name": "Doc Attendee",
  "email": "doc.att@example.com",
  "phone": "9999900000",
  "category": "General",
  "event_id": 41,
  "ticket_id": "EVT1009",
  "status": "Confirmed",
  "registered_at": "2026-12-01 18:24:41",
  "cancelled_at": null,
  "event_name": "API Doc Event",
  "event_date": "2027-01-30",
  "...": "6 more keys"
}
```

### `PUT /api/attendees/{id}/cancel`
- **Summary:** Cancel an attendee registration
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
PUT /api/attendees/4361/cancel
```

**Example Response (`HTTP 400`):**
```json
{
  "detail": "Cannot cancel: attendee has already checked in."
}
```

## Automation

### `POST /api/automation/retry-failed`
- **Summary:** Retry Failed Endpoint
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
POST /api/automation/retry-failed
```

**Example Response (`HTTP 200`):**
```json
{
  "status": "success",
  "retried_success_count": 0
}
```

### `POST /api/automation/run-reminders`
- **Summary:** Run Reminders Endpoint
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/automation/run-reminders
```

**Example Response (`HTTP 200`):**
```json
{
  "status": "success",
  "reminders_created": 0,
  "simulated_now": "2026-12-01 18:24:48"
}
```

## Events

### `GET /api/events`
- **Summary:** List events with optional search, filters, and pagination
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `page` (query, optional), `page_size` (query, optional), `search` (query, optional), `date` (query, optional), `status` (query, optional), `venue_id` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/events
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "name": "Hist: AI & Data Summit",
    "type": "Conference",
    "date": "2024-12-10",
    "start_time": "09:30",
    "end_time": "17:30",
    "expected_attendees": 1200,
    "budget": 1200000.0,
    "status": "Completed",
    "description": "Historical Conference event: AI & Data Summit",
    "venue_id": 1,
    "id": 5,
    "venue": {
      "name": "Main Auditorium",
      "location": "Chennai",
      "capacity": 1500,
      "cost_per_day": 75000.0,
      "availability": "Available",
      "description": null,
      "id": 1
    }
  },
  {
    "name": "Hist: Web Architecture Masterclass",
    "type": "Workshop",
    "date": "2025-01-10",
    "start_time": "09:30",
    "end_time": "17:30",
    "expected_attendees": 150,
    "budget": 150000.0,
    "status": "Completed",
    "description": "Historical Workshop event: Web Architecture Masterclass",
    "venue_id": 2,
    "id": 6,
    "venue": {
      "name": "Seminar Hall A",
      "location": "Chennai",
      "capacity": 200,
      "cost_per_day": 20000.0,
      "availability": "Available",
      "description": null,
      "id": 2
    }
  },
  "... (39 more items)"
]
```

### `GET /api/events/{event_id}`
- **Summary:** Get event details by ID
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `event_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/events/1
```

**Example Response (`HTTP 200`):**
```json
{
  "name": "TechFest 2026",
  "type": "Conference",
  "date": "2026-12-15",
  "start_time": "10:00",
  "end_time": "13:00",
  "expected_attendees": 1000,
  "budget": 500000.0,
  "status": "Planned",
  "description": null,
  "venue_id": 1,
  "id": 1,
  "venue": {
    "name": "Main Auditorium",
    "location": "Chennai",
    "capacity": 1500,
    "cost_per_day": 75000.0,
    "availability": "Available",
    "description": null,
    "id": 1
  }
}
```

## Finance

### `GET /api/budgets`
- **Summary:** List Budgets
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/budgets
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "event_id": 1,
    "event_name": "TechFest 2026",
    "total_budget": 500000.0,
    "approved_expenses": 295000.0,
    "pending_expenses": 55000.0,
    "pending_count": 2,
    "approved_count": 4,
    "rejected_count": 1,
    "remaining_budget": 205000.0,
    "utilization_percent": 59.0,
    "sponsorship_total": 350000.0,
    "sponsorship_received": 200000.0,
    "...": "2 more keys"
  },
  {
    "event_id": 2,
    "event_name": "Global AI & Cloud Summit 2026",
    "total_budget": 800000.0,
    "approved_expenses": 490000.0,
    "pending_expenses": 45000.0,
    "pending_count": 1,
    "approved_count": 4,
    "rejected_count": 0,
    "remaining_budget": 310000.0,
    "utilization_percent": 61.3,
    "sponsorship_total": 500000.0,
    "sponsorship_received": 300000.0,
    "...": "2 more keys"
  },
  "... (39 more items)"
]
```

### `GET /api/events/{event_id}/budget`
- **Summary:** Get Event Budget Endpoint
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `event_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/events/41/budget
```

**Example Response (`HTTP 200`):**
```json
{
  "event_id": 41,
  "event_name": "API Doc Event",
  "total_budget": 50000.0,
  "approved_expenses": 7500.0,
  "pending_expenses": 0.0,
  "pending_count": 0,
  "approved_count": 2,
  "rejected_count": 0,
  "remaining_budget": 42500.0,
  "utilization_percent": 15.0,
  "sponsorship_total": 50000.0,
  "sponsorship_received": 0.0,
  "...": "2 more keys"
}
```

### `PUT /api/events/{event_id}/budget`
- **Summary:** Update Event Budget Endpoint
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `event_id` (path, required), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
PUT /api/events/41/budget
{
  "total_budget": 100000.0
}
```

**Example Response (`HTTP 200`):**
```json
{
  "event_id": 41,
  "event_name": "API Doc Event",
  "total_budget": 100000.0,
  "approved_expenses": 7500.0,
  "pending_expenses": 0.0,
  "pending_count": 0,
  "approved_count": 2,
  "rejected_count": 0,
  "remaining_budget": 92500.0,
  "utilization_percent": 7.5,
  "sponsorship_total": 50000.0,
  "sponsorship_received": 0.0,
  "...": "2 more keys"
}
```

### `GET /api/expenses`
- **Summary:** List Expenses
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `event_id` (query, optional), `status` (query, optional), `category` (query, optional), `page` (query, optional), `page_size` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/expenses
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "id": 207,
    "event_id": 41,
    "event_name": "API Doc Event",
    "category": "Venue",
    "description": "Doc extra fee",
    "amount": 2500.0,
    "amount_paise": 250000,
    "expense_date": "2026-12-01",
    "vendor_id": null,
    "vendor_name": null,
    "requested_by_user_id": 1,
    "requested_by_name": "System Administrator",
    "...": "7 more keys"
  },
  {
    "id": 206,
    "event_id": 41,
    "event_name": "API Doc Event",
    "category": "Equipment",
    "description": "Doc mic rental",
    "amount": 5000.0,
    "amount_paise": 500000,
    "expense_date": "2026-12-01",
    "vendor_id": null,
    "vendor_name": null,
    "requested_by_user_id": 1,
    "requested_by_name": "System Administrator",
    "...": "7 more keys"
  },
  "... (205 more items)"
]
```

### `POST /api/expenses`
- **Summary:** Create Expense
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `allow_over_budget` (query, optional), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/expenses
{
  "event_id": 41,
  "category": "Equipment",
  "description": "Doc mic rental",
  "amount": 5000.0
}
```

**Example Response (`HTTP 201`):**
```json
{
  "id": 206,
  "event_id": 41,
  "event_name": "API Doc Event",
  "category": "Equipment",
  "description": "Doc mic rental",
  "amount": 5000.0,
  "amount_paise": 500000,
  "expense_date": "2026-12-01",
  "vendor_id": null,
  "vendor_name": null,
  "requested_by_user_id": 1,
  "requested_by_name": "System Administrator",
  "...": "7 more keys"
}
```

### `DELETE /api/expenses/{expense_id}`
- **Summary:** Delete Expense
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `expense_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
DELETE /api/expenses/207
```

**Example Response (`HTTP 404`):**
```json
{
  "detail": "Expense not found"
}
```

### `GET /api/expenses/{expense_id}`
- **Summary:** Get Expense
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `expense_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/expenses/206
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 206,
  "event_id": 41,
  "event_name": "API Doc Event",
  "category": "Equipment",
  "description": "Doc mic rental",
  "amount": 5000.0,
  "amount_paise": 500000,
  "expense_date": "2026-12-01",
  "vendor_id": null,
  "vendor_name": null,
  "requested_by_user_id": 1,
  "requested_by_name": "System Administrator",
  "...": "7 more keys"
}
```

### `PUT /api/expenses/{expense_id}`
- **Summary:** Update Expense
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `expense_id` (path, required), `allow_over_budget` (query, optional), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
PUT /api/expenses/206
{
  "description": "Updated mic rental"
}
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 206,
  "event_id": 41,
  "event_name": "API Doc Event",
  "category": "Equipment",
  "description": "Updated mic rental",
  "amount": 5000.0,
  "amount_paise": 500000,
  "expense_date": "2026-12-01",
  "vendor_id": null,
  "vendor_name": null,
  "requested_by_user_id": 1,
  "requested_by_name": "System Administrator",
  "...": "7 more keys"
}
```

### `POST /api/expenses/{expense_id}/approve`
- **Summary:** Approve Expense
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `expense_id` (path, required), `allow_over_budget` (query, optional), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/expenses/206/approve
{
  "decision_note": "Approved"
}
```

**Example Response (`HTTP 400`):**
```json
{
  "detail": "Only pending expenses can be approved."
}
```

### `POST /api/expenses/{expense_id}/reject`
- **Summary:** Reject Expense
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `expense_id` (path, required), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/expenses/207/reject
{
  "decision_note": "Rejected"
}
```

**Example Response (`HTTP 400`):**
```json
{
  "detail": "Only pending expenses can be rejected."
}
```

### `GET /api/finance/reconcile`
- **Summary:** Get Reconcile
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/finance/reconcile
```

**Example Response (`HTTP 200`):**
```json
{
  "consistent": true,
  "consistency_percent": 100.0,
  "checks": [
    {
      "name": "Event 1 (TechFest 2026) events.budget == event_budgets.total",
      "expected": 500000.0,
      "actual": 500000.0,
      "ok": true
    },
    {
      "name": "Event 1 API approved expenses == sum of approved line items",
      "expected": 295000.0,
      "actual": 295000.0,
      "ok": true
    },
    "... (209 more items)"
  ]
}
```

### `GET /api/finance/summary`
- **Summary:** Get Summary
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `event_id` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/finance/summary
```

**Example Response (`HTTP 200`):**
```json
{
  "total_events": 41,
  "registered_attendees": 4123,
  "total_budget": 23630000.0,
  "approved_expenses": 14049153.33,
  "pending_expenses": 1026600.0,
  "remaining_budget": 9580846.67,
  "utilization_percent": 59.5,
  "sponsorship_total": 5172906.98,
  "sponsorship_received": 3805906.98,
  "sponsorship_pledged": 1367000.0,
  "approved_count": 141,
  "pending_count": 37,
  "...": "2 more keys"
}
```

## General

### `GET /`
- **Summary:** Read Root
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /
```

**Example Response (`HTTP 401`):**
```json
{
  "detail": "Login required. Please sign in again."
}
```

### `GET /api/allocations`
- **Summary:** Get Allocations
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/allocations
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "id": 1,
    "event_id": 1,
    "resource_id": 1,
    "quantity_allocated": 5,
    "event_name": "TechFest 2026",
    "resource_name": "Projector"
  },
  {
    "id": 2,
    "event_id": 1,
    "resource_id": 2,
    "quantity_allocated": 10,
    "event_name": "TechFest 2026",
    "resource_name": "Microphone"
  },
  "... (164 more items)"
]
```

### `POST /api/allocations`
- **Summary:** Allocate Resource
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/allocations
{
  "event_id": 41,
  "resource_id": 9,
  "quantity_allocated": 1
}
```

**Example Response (`HTTP 422`):**
```json
{
  "detail": "Quantity: Field required"
}
```

### `DELETE /api/allocations/{allocation_id}`
- **Summary:** Delete Allocation
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `allocation_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
DELETE /api/allocations/1
```

**Example Response (`HTTP 204`):**
```text

```

### `POST /api/attendance/check-in`
- **Summary:** Check In Attendee
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/attendance/check-in
{
  "ticket_id": "EVT1009"
}
```

**Example Response (`HTTP 201`):**
```json
{
  "message": "Check-in successful",
  "ticket_id": "EVT1009",
  "attendee_name": "Doc Attendee",
  "email": "doc.att@example.com",
  "event_id": 41,
  "event_name": "API Doc Event",
  "category": "General",
  "checked_in_at": "2026-12-01 18:24:42",
  "status": "Present"
}
```

### `GET /api/attendance/records`
- **Summary:** Get Attendance Records
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `event_id` (query, optional), `search` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/attendance/records
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "ticket_id": "EVT1001",
    "name": "Priya Sharma",
    "full_name": "Priya Sharma",
    "email": "priya@email.com",
    "event_id": 1,
    "event_name": "TechFest 2026",
    "check_in_time": "2026-12-01 18:24:30",
    "checked_in_at": "2026-12-01 18:24:30",
    "status": "Present"
  },
  {
    "ticket_id": "HIST10001",
    "name": "Rahul Chopra",
    "full_name": "Rahul Chopra",
    "email": "rahul.chopra3667@histdemo.com",
    "event_id": 5,
    "event_name": "Hist: AI & Data Summit",
    "check_in_time": "2024-12-10 10:37:00",
    "checked_in_at": "2024-12-10 10:37:00",
    "status": "Present"
  },
  "... (3210 more items)"
]
```

### `GET /api/attendance/stats`
- **Summary:** Get Attendance Stats
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `event_id` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/attendance/stats
```

**Example Response (`HTTP 200`):**
```json
{
  "total_registered": 4361,
  "active_registrations": 4123,
  "checked_in": 3212,
  "cancelled": 238,
  "absent": 911,
  "attendance_rate": 77.9,
  "per_event": [
    {
      "event_id": 1,
      "event_name": "TechFest 2026",
      "registrations": 4,
      "cancelled": 0,
      "active_registrations": 4,
      "checked_in": 1,
      "attendance_rate": 25.0
    },
    {
      "event_id": 2,
      "event_name": "Global AI & Cloud Summit 2026",
      "registrations": 2,
      "cancelled": 0,
      "active_registrations": 2,
      "checked_in": 0,
      "attendance_rate": 0.0
    },
    "... (39 more items)"
  ]
}
```

### `POST /api/change-password`
- **Summary:** Change Password
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/change-password
{
  "current_password": "UserPass@123",
  "new_password": "UserPass@456"
}
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 20,
  "username": "apidoc_user",
  "name": "API Doc User",
  "role": "Attendee",
  "email": "apidoc_user@example.com",
  "vendor_id": null,
  "vendor_name": null,
  "is_active": true,
  "must_change_password": false,
  "created_at": "2026-12-01 18:24:43",
  "token": "d8c16682de3f72a690ec7440c9da60e8f311b4ae4f7b9a1d119a3a31a55d5fd4",
  "message": "Password changed successfully."
}
```

### `POST /api/check-conflict`
- **Summary:** Check Venue Conflict
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/check-conflict
{
  "venue_id": 1,
  "date": "2027-03-01",
  "start_time": "10:00",
  "end_time": "12:00"
}
```

**Example Response (`HTTP 200`):**
```json
{
  "conflict": false,
  "message": "Venue Available \u2014 Booking Confirmed."
}
```

### `POST /api/check-resource`
- **Summary:** Check Resource
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/check-resource
{
  "resource_id": 1,
  "date": "2027-03-01",
  "start_time": "10:00",
  "end_time": "12:00",
  "quantity": 1
}
```

**Example Response (`HTTP 422`):**
```json
{
  "detail": "Event id: Field required"
}
```

### `POST /api/events`
- **Summary:** Create Event
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/events
{
  "name": "API Doc Event",
  "type": "Conference",
  "date": "2027-01-30",
  "start_time": "10:00",
  "end_time": "13:00",
  "expected_attendees": 150,
  "budget": 50000.0,
  "venue_id": 6,
  "allocations": []
}
```

**Example Response (`HTTP 201`):**
```json
{
  "name": "API Doc Event",
  "type": "Conference",
  "date": "2027-01-30",
  "start_time": "10:00",
  "end_time": "13:00",
  "expected_attendees": 150,
  "budget": 50000.0,
  "status": "Planned",
  "description": null,
  "venue_id": 6,
  "id": 41,
  "venue": {
    "name": "Doc Hall",
    "location": "Chennai",
    "capacity": 300,
    "cost_per_day": 25000.0,
    "availability": "Available",
    "description": null,
    "id": 6
  }
}
```

### `DELETE /api/events/{event_id}`
- **Summary:** Delete Event
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `event_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
DELETE /api/events/41
```

**Example Response (`HTTP 204`):**
```text

```

### `PUT /api/events/{event_id}`
- **Summary:** Update Event
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `event_id` (path, required), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
PUT /api/events/41
{
  "expected_attendees": 160
}
```

**Example Response (`HTTP 422`):**
```json
{
  "detail": "Name: Field required; Type: Field required; Date: Field required"
}
```

### `GET /api/events/{id}/summary`
- **Summary:** Get Event Summary
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/events/1/summary
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 1,
  "name": "TechFest 2026",
  "registrations": 4,
  "registrations_count": 4,
  "seats_left": 1496,
  "active_registrations": 4,
  "cancelled_count": 0,
  "checked_in": 1,
  "absent": 3,
  "attendance_rate": 25.0,
  "capacity": 1500,
  "vendors_assigned": [
    {
      "name": "TechNova Solutions",
      "company_name": "TechNova Solutions",
      "service": "AV Equipment, IT Support",
      "service_status": "Confirmed",
      "contract_status": "Active"
    },
    {
      "name": "QuickBite Catering",
      "company_name": "QuickBite Catering",
      "service": "Catering, Beverages",
      "service_status": "Confirmed",
      "contract_status": "Active"
    }
  ],
  "...": "1 more keys"
}
```

### `POST /api/login`
- **Summary:** Login
- **Allowed Roles:** Public
- **Parameters:** JSON Request Body

**Example Request:**
```http
POST /api/login
{
  "username": "organizer",
  "password": "org123"
}
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 2,
  "username": "organizer",
  "name": "Event Organizer",
  "role": "Organizer",
  "email": "organizer@eventsphere.com",
  "vendor_id": null,
  "vendor_name": null,
  "is_active": true,
  "must_change_password": false,
  "created_at": "2026-12-01 18:24:30",
  "token": "d0108e26b70ed89c25d26ce6b957a683ae9e20e55392e83604844e9d7e86ab81"
}
```

### `POST /api/logout`
- **Summary:** Logout
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
POST /api/logout
```

**Example Response (`HTTP 200`):**
```json
{
  "message": "Logged out successfully."
}
```

### `GET /api/notifications`
- **Summary:** Get Notifications
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `vendor_id` (query, optional), `limit` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/notifications
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "id": 30,
    "vendor_id": null,
    "event_id": 41,
    "type": "expense_approved",
    "message": "The expense request for \u20b92,500 (Venue: Doc extra fee) on event API Doc Event has been approved.\nNote: ",
    "created_at": "2026-12-01 18:24:42",
    "is_read": false
  },
  {
    "id": 29,
    "vendor_id": null,
    "event_id": 41,
    "type": "expense_approved",
    "message": "The expense request for \u20b92,500 (Venue: Doc extra fee) on event API Doc Event has been approved.\nNote: ",
    "created_at": "2026-12-01 18:24:42",
    "is_read": false
  },
  "... (28 more items)"
]
```

### `PUT /api/notifications/{id}/read`
- **Summary:** Mark Notification Read
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
PUT /api/notifications/1/read
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 1,
  "recipient_user_id": 10,
  "recipient_email": "priya@email.com",
  "vendor_id": null,
  "event_id": 1,
  "event_name": "TechFest 2026",
  "type": "registration_confirmed",
  "title": "Registration Confirmed: TechFest 2026",
  "message": "Hello Priya Sharma,\nYour registration for TechFest 2026 on 2026-12-15 is confirmed! Ticket ID: EVT1001.",
  "channel": "in_app",
  "template_key": "registration_confirmed",
  "status": "Sent",
  "...": "6 more keys"
}
```

### `POST /api/register`
- **Summary:** Register User
- **Allowed Roles:** Public
- **Parameters:** JSON Request Body

**Example Request:**
```http
POST /api/register
{
  "username": "apidoc_user",
  "password": "UserPass@123",
  "name": "API Doc User",
  "email": "apidoc_user@example.com"
}
```

**Example Response (`HTTP 201`):**
```json
{
  "id": 20,
  "username": "apidoc_user",
  "name": "API Doc User",
  "role": "Attendee",
  "email": "apidoc_user@example.com",
  "vendor_id": null,
  "vendor_name": null,
  "is_active": true,
  "must_change_password": false,
  "created_at": "2026-12-01 18:24:43",
  "token": null
}
```

### `GET /api/reports/summary`
- **Summary:** Get Report Summary
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/reports/summary
```

**Example Response (`HTTP 200`):**
```json
{
  "total_events": 41,
  "upcoming_events": 11,
  "total_venues": 6,
  "available_venues": 6,
  "total_resources": 9,
  "total_resource_items": 109,
  "available_resource_items": 67,
  "total_allocations": 166,
  "total_attendees": 4361,
  "registrations": {
    "total": 4361,
    "confirmed": 4123,
    "cancelled": 238,
    "active": 4123
  },
  "attendance": {
    "checked_in": 3212,
    "absent": 911,
    "rate_percent": 77.9
  },
  "total_vendors": 73
}
```

### `POST /api/resources`
- **Summary:** Create Resource
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/resources
{
  "name": "Doc Mic",
  "type": "Equipment",
  "total_quantity": 10,
  "available_quantity": 10,
  "status": "Available"
}
```

**Example Response (`HTTP 201`):**
```json
{
  "name": "Doc Mic",
  "type": "Equipment",
  "total_quantity": 10,
  "available_quantity": 10,
  "status": "Available",
  "description": null,
  "id": 9
}
```

### `DELETE /api/resources/{resource_id}`
- **Summary:** Delete Resource
- **Allowed Roles:** Admin
- **Parameters:** `resource_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
DELETE /api/resources/9
```

**Example Response (`HTTP 204`):**
```text

```

### `PUT /api/resources/{resource_id}`
- **Summary:** Update Resource
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `resource_id` (path, required), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
PUT /api/resources/9
{
  "status": "Available"
}
```

**Example Response (`HTTP 422`):**
```json
{
  "detail": "Name: Field required; Type: Field required; Total quantity: Field required; Available quantity: Field required"
}
```

### `GET /api/tickets/verify/{ticket_id}`
- **Summary:** Verify Ticket
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `ticket_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/tickets/verify/EVT1001
```

**Example Response (`HTTP 200`):**
```json
{
  "valid": true,
  "message": "Ticket Valid. This ticket is genuine and can be used for event entry.",
  "ticket_id": "EVT1001",
  "attendee_name": "Priya Sharma",
  "email": "priya@email.com",
  "event_name": "TechFest 2026",
  "date": "2026-12-15",
  "time": "10:00 - 13:00",
  "venue": "Main Auditorium",
  "category": "General",
  "status": "Confirmed",
  "checked_in": true,
  "...": "1 more keys"
}
```

### `GET /api/users`
- **Summary:** Get Users
- **Allowed Roles:** Admin
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/users
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "id": 1,
    "username": "admin",
    "name": "System Administrator",
    "role": "Admin",
    "email": "admin@eventsphere.com",
    "vendor_id": null,
    "vendor_name": null,
    "is_active": true,
    "must_change_password": false,
    "created_at": "2026-12-01 18:24:30",
    "token": null
  },
  {
    "id": 2,
    "username": "organizer",
    "name": "Event Organizer",
    "role": "Organizer",
    "email": "organizer@eventsphere.com",
    "vendor_id": null,
    "vendor_name": null,
    "is_active": true,
    "must_change_password": false,
    "created_at": "2026-12-01 18:24:30",
    "token": null
  },
  "... (18 more items)"
]
```

### `POST /api/users`
- **Summary:** Create User
- **Allowed Roles:** Admin
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/users
{
  "username": "doc_staff",
  "name": "Doc Staff",
  "email": "doc_staff@example.com",
  "role": "Organizer"
}
```

**Example Response (`HTTP 201`):**
```json
{
  "id": 19,
  "username": "doc_staff",
  "name": "Doc Staff",
  "role": "Organizer",
  "email": "doc_staff@example.com",
  "vendor_id": null,
  "vendor_name": null,
  "is_active": true,
  "must_change_password": true,
  "created_at": "2026-12-01 18:24:42",
  "token": null
}
```

### `DELETE /api/users/{id}`
- **Summary:** Delete User
- **Allowed Roles:** Admin
- **Parameters:** `id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
DELETE /api/users/19
```

**Example Response (`HTTP 200`):**
```json
{
  "message": "User deleted successfully."
}
```

### `PUT /api/users/{id}`
- **Summary:** Update User
- **Allowed Roles:** Admin
- **Parameters:** `id` (path, required), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
PUT /api/users/19
{
  "role": "Organizer"
}
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 19,
  "username": "doc_staff",
  "name": "Doc Staff",
  "role": "Organizer",
  "email": "doc_staff@example.com",
  "vendor_id": null,
  "vendor_name": null,
  "is_active": true,
  "must_change_password": true,
  "created_at": "2026-12-01 18:24:42",
  "token": null
}
```

### `GET /api/vendors`
- **Summary:** Get Vendors
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `search` (query, optional), `category` (query, optional), `status` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/vendors
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "id": 1,
    "company_name": "TechNova Solutions",
    "contact_person": "Sarah Mitchell",
    "email": "sarah@technova.com",
    "phone": "9876543210",
    "address": "101 Innovation Blvd, Chennai",
    "service_category": "AV Equipment, IT Support",
    "status": "Active",
    "contract_id": "CNT-2026-001",
    "contract_status": "Active",
    "contract_start": "2026-11-01",
    "contract_end": "2027-11-01",
    "...": "6 more keys"
  },
  {
    "id": 2,
    "company_name": "Bloom Events Co.",
    "contact_person": "Daniel Kim",
    "email": "daniel@bloomevents.com",
    "phone": "9876543211",
    "address": "45 Flora St, Chennai",
    "service_category": "Decor, Floral",
    "status": "Active",
    "contract_id": "CNT-2026-014",
    "contract_status": "Active",
    "contract_start": "2026-11-16",
    "contract_end": "2027-11-16",
    "...": "6 more keys"
  },
  "... (6 more items)"
]
```

### `POST /api/vendors`
- **Summary:** Create Vendor
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/vendors
{
  "company_name": "Doc Catering",
  "contact_person": "Asha",
  "email": "asha@doccat.example",
  "phone": "9888877777",
  "service_category": "Catering"
}
```

**Example Response (`HTTP 201`):**
```json
{
  "id": 8,
  "company_name": "Doc Catering",
  "contact_person": "Asha",
  "email": "asha@doccat.example",
  "phone": "9888877777",
  "address": null,
  "service_category": "Catering",
  "status": "Pending",
  "contract_id": null,
  "contract_status": "None",
  "contract_start": null,
  "contract_end": null,
  "...": "6 more keys"
}
```

### `POST /api/vendors/assign`
- **Summary:** Assign Vendor
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/vendors/assign
{
  "event_id": 41,
  "vendor_id": 8,
  "service_notes": "Audio check"
}
```

**Example Response (`HTTP 400`):**
```json
{
  "detail": "Vendor is not approved yet (status: Pending)."
}
```

### `GET /api/vendors/assignments`
- **Summary:** Get Vendor Assignments
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `event_id` (query, optional), `vendor_id` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/vendors/assignments
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "id": 1,
    "event_id": 1,
    "vendor_id": 1,
    "assigned_date": "2026-12-01",
    "service_status": "Confirmed",
    "notes": "Main auditorium AV & streaming setup",
    "event_name": "TechFest 2026",
    "company_name": "TechNova Solutions",
    "vendor_name": "TechNova Solutions",
    "date": "2026-12-15",
    "start_time": "10:00",
    "end_time": "13:00",
    "...": "1 more keys"
  },
  {
    "id": 2,
    "event_id": 1,
    "vendor_id": 3,
    "assigned_date": "2026-12-01",
    "service_status": "Confirmed",
    "notes": "High-tea and snack counters",
    "event_name": "TechFest 2026",
    "company_name": "QuickBite Catering",
    "vendor_name": "QuickBite Catering",
    "date": "2026-12-15",
    "start_time": "10:00",
    "end_time": "13:00",
    "...": "1 more keys"
  },
  "... (71 more items)"
]
```

### `DELETE /api/vendors/assignments/{id}`
- **Summary:** Delete Vendor Assignment
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
DELETE /api/vendors/assignments/1
```

**Example Response (`HTTP 204`):**
```text

```

### `PUT /api/vendors/assignments/{id}/status`
- **Summary:** Update Assignment Status
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `id` (path, required), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
PUT /api/vendors/assignments/1/status
{
  "status": "Confirmed"
}
```

**Example Response (`HTTP 422`):**
```json
{
  "detail": "Service status: Field required"
}
```

### `GET /api/vendors/stats`
- **Summary:** Get Vendor Stats
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/vendors/stats
```

**Example Response (`HTTP 200`):**
```json
{
  "total": 8,
  "active": 6,
  "assigned_to_events": 7,
  "contracts_expiring_soon": 1
}
```

### `DELETE /api/vendors/{id}`
- **Summary:** Delete Vendor
- **Allowed Roles:** Admin
- **Parameters:** `id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
DELETE /api/vendors/8
```

**Example Response (`HTTP 204`):**
```text

```

### `GET /api/vendors/{id}`
- **Summary:** Get Vendor
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/vendors/8
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 8,
  "company_name": "Doc Catering",
  "contact_person": "Asha",
  "email": "asha@doccat.example",
  "phone": "9888877777",
  "address": null,
  "service_category": "Catering",
  "status": "Pending",
  "contract_id": null,
  "contract_status": "None",
  "contract_start": null,
  "contract_end": null,
  "...": "6 more keys"
}
```

### `PUT /api/vendors/{id}`
- **Summary:** Update Vendor
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `id` (path, required), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
PUT /api/vendors/8
{
  "payment_terms": "Net 30"
}
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 8,
  "company_name": "Doc Catering",
  "contact_person": "Asha",
  "email": "asha@doccat.example",
  "phone": "9888877777",
  "address": null,
  "service_category": "Catering",
  "status": "Pending",
  "contract_id": null,
  "contract_status": "None",
  "contract_start": null,
  "contract_end": null,
  "...": "5 more keys"
}
```

### `POST /api/vendors/{id}/payment-reminder`
- **Summary:** Send Payment Reminder
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
POST /api/vendors/8/payment-reminder
```

**Example Response (`HTTP 200`):**
```json
{
  "message": "Payment reminder sent successfully"
}
```

### `POST /api/venues`
- **Summary:** Create Venue
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/venues
{
  "name": "Doc Hall",
  "location": "Chennai",
  "capacity": 300,
  "cost_per_day": 25000.0,
  "availability": "Available"
}
```

**Example Response (`HTTP 201`):**
```json
{
  "name": "Doc Hall",
  "location": "Chennai",
  "capacity": 300,
  "cost_per_day": 25000.0,
  "availability": "Available",
  "description": null,
  "id": 6
}
```

### `GET /api/venues/availability`
- **Summary:** Get Venues Availability
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `date` (query, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/venues/availability?date=2027-01-15
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "venue_id": 1,
    "name": "Main Auditorium",
    "status": "Free",
    "bookings": []
  },
  {
    "venue_id": 2,
    "name": "Seminar Hall A",
    "status": "Free",
    "bookings": []
  },
  "... (4 more items)"
]
```

### `DELETE /api/venues/{venue_id}`
- **Summary:** Delete Venue
- **Allowed Roles:** Admin
- **Parameters:** `venue_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
DELETE /api/venues/6
```

**Example Response (`HTTP 204`):**
```text

```

### `PUT /api/venues/{venue_id}`
- **Summary:** Update Venue
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `venue_id` (path, required), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
PUT /api/venues/6
{
  "availability": "Available"
}
```

**Example Response (`HTTP 422`):**
```json
{
  "detail": "Name: Field required; Location: Field required; Capacity: Field required"
}
```

## Notifications

### `GET /api/notifications/log`
- **Summary:** Get Notification Log
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `status` (query, optional), `template` (query, optional), `channel` (query, optional), `event_id` (query, optional), `page` (query, optional), `page_size` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/notifications/log
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "id": 30,
    "recipient_user_id": 19,
    "recipient_email": "doc_staff@example.com",
    "vendor_id": null,
    "event_id": 41,
    "event_name": "API Doc Event",
    "type": "expense_approved",
    "title": "Expense Approved: API Doc Event",
    "message": "The expense request for \u20b92,500 (Venue: Doc extra fee) on event API Doc Event has been approved.\nNote: ",
    "channel": "email",
    "template_key": "expense_approved",
    "status": "Sent",
    "...": "6 more keys"
  },
  {
    "id": 29,
    "recipient_user_id": 19,
    "recipient_email": "doc_staff@example.com",
    "vendor_id": null,
    "event_id": 41,
    "event_name": "API Doc Event",
    "type": "expense_approved",
    "title": "Expense Approved: API Doc Event",
    "message": "The expense request for \u20b92,500 (Venue: Doc extra fee) on event API Doc Event has been approved.\nNote: ",
    "channel": "in_app",
    "template_key": "expense_approved",
    "status": "Sent",
    "...": "6 more keys"
  },
  "... (28 more items)"
]
```

### `GET /api/notifications/me`
- **Summary:** Get My Notifications
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `unread_only` (query, optional), `limit` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/notifications/me
```

**Example Response (`HTTP 200`):**
```json
{
  "notifications": [
    {
      "id": 26,
      "recipient_user_id": 1,
      "recipient_email": "admin@eventsphere.com",
      "vendor_id": null,
      "event_id": 41,
      "event_name": "API Doc Event",
      "type": "expense_approved",
      "title": "Expense Approved: API Doc Event",
      "message": "The expense request for \u20b92,500 (Venue: Doc extra fee) on event API Doc Event has been approved.\nNote: ",
      "channel": "email",
      "template_key": "expense_approved",
      "status": "Sent",
      "...": "6 more keys"
    },
    {
      "id": 25,
      "recipient_user_id": 1,
      "recipient_email": "admin@eventsphere.com",
      "vendor_id": null,
      "event_id": 41,
      "event_name": "API Doc Event",
      "type": "expense_approved",
      "title": "Expense Approved: API Doc Event",
      "message": "The expense request for \u20b92,500 (Venue: Doc extra fee) on event API Doc Event has been approved.\nNote: ",
      "channel": "in_app",
      "template_key": "expense_approved",
      "status": "Sent",
      "...": "6 more keys"
    },
    "... (2 more items)"
  ],
  "unread_count": 4,
  "total": 4
}
```

### `GET /api/notifications/metrics`
- **Summary:** Get Notification Metrics
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/notifications/metrics
```

**Example Response (`HTTP 200`):**
```json
{
  "total": 30,
  "sent": 30,
  "failed": 0,
  "queued": 0,
  "delivery_rate_percent": 100.0,
  "reminders_total": 0,
  "reminders_on_time": 0,
  "on_time_percent": 100.0,
  "by_template": {
    "expense_approved": 12,
    "registration_confirmed": 18
  }
}
```

### `PUT /api/notifications/read-all`
- **Summary:** Mark All Notifications Read
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
PUT /api/notifications/read-all
```

**Example Response (`HTTP 200`):**
```json
{
  "status": "success",
  "marked_read": 4
}
```

### `PUT /api/notifications/{notification_id}/read`
- **Summary:** Mark Notification Read
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `notification_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
PUT /api/notifications/1/read
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 1,
  "recipient_user_id": 10,
  "recipient_email": "priya@email.com",
  "vendor_id": null,
  "event_id": 1,
  "event_name": "TechFest 2026",
  "type": "registration_confirmed",
  "title": "Registration Confirmed: TechFest 2026",
  "message": "Hello Priya Sharma,\nYour registration for TechFest 2026 on 2026-12-15 is confirmed! Ticket ID: EVT1001.",
  "channel": "in_app",
  "template_key": "registration_confirmed",
  "status": "Sent",
  "...": "6 more keys"
}
```

## Operational Forecasting

### `GET /api/forecast/attendance`
- **Summary:** Get historical and forecast monthly attendance series
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `months` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/forecast/attendance
```

**Example Response (`HTTP 200`):**
```json
{
  "method": "OLS Linear Regression",
  "confidence": "High",
  "history_months_used": 24,
  "backtest_mape": 1.8,
  "r_squared": 0.985,
  "rmse": 3.8,
  "historical_series": [
    {
      "month": "2024-12",
      "attendees": 79,
      "is_forecast": false
    },
    {
      "month": "2025-01",
      "attendees": 88,
      "is_forecast": false
    },
    "... (22 more items)"
  ],
  "forecast_series": [
    {
      "month": "2027-01",
      "attendees": 190,
      "lower_bound": 186,
      "upper_bound": 194,
      "is_forecast": true
    },
    {
      "month": "2027-02",
      "attendees": 194,
      "lower_bound": 190,
      "upper_bound": 198,
      "is_forecast": true
    },
    "... (4 more items)"
  ],
  "total_forecast_attendees": 1205
}
```

### `GET /api/forecast/events`
- **Summary:** Get upcoming forecasted events with estimated attendees based on historical category ratios
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/forecast/events
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "event_id": 1,
    "name": "TechFest 2026",
    "date": "2026-12-15",
    "category": "Conference",
    "venue_name": "Main Auditorium",
    "venue_capacity": 1500,
    "initial_expected": 1000,
    "confirmed_registrations": 4,
    "ratio_used": 0.17,
    "ratio_type": "Category",
    "forecast_expected_attendees": 174
  },
  {
    "event_id": 35,
    "name": "Hist: NextGen AI Developer Day",
    "date": "2026-12-18",
    "category": "Conference",
    "venue_name": "Open Air Amphitheatre",
    "venue_capacity": 2500,
    "initial_expected": 800,
    "confirmed_registrations": 67,
    "ratio_used": 0.17,
    "ratio_type": "Category",
    "forecast_expected_attendees": 139
  },
  "... (9 more items)"
]
```

### `GET /api/forecast/integrations`
- **Summary:** Check integration connectivity and latency across all operational subsystems
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/forecast/integrations
```

**Example Response (`HTTP 200`):**
```json
{
  "status": "All Systems Operational",
  "timestamp": "2026-12-01 18:24:51",
  "integrations": [
    {
      "service": "Event Management API",
      "endpoint": "/api/events",
      "status": "Connected",
      "latency_ms": 8.91,
      "details": "41 events available"
    },
    {
      "service": "Registration API",
      "endpoint": "/api/attendees",
      "status": "Connected",
      "latency_ms": 1.56,
      "details": "4361 registered attendees"
    },
    "... (2 more items)"
  ]
}
```

### `GET /api/forecast/resources`
- **Summary:** Get monthly resource and equipment demand forecast with shortfall detection
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `months` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/forecast/resources
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "resource_id": 1,
    "name": "Projector",
    "type": "Equipment",
    "total_quantity": 10,
    "available_quantity": 5,
    "monthly_forecast_demand": 3.8,
    "status": "ok",
    "shortfall_units": 0
  },
  {
    "resource_id": 2,
    "name": "Microphone",
    "type": "Equipment",
    "total_quantity": 20,
    "available_quantity": 5,
    "monthly_forecast_demand": 8.1,
    "status": "ok",
    "shortfall_units": 0
  },
  "... (7 more items)"
]
```

### `POST /api/forecast/run`
- **Summary:** Trigger operational forecasting analysis and persist run log
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/forecast/run?months=6
```

**Example Response (`HTTP 200`):**
```json
{
  "run_id": 1,
  "method": "OLS Linear Regression",
  "confidence": "High",
  "created_at": "2026-12-01 18:24:52",
  "created_by": "System Administrator",
  "summary": {
    "cards": {
      "forecasted_attendees": {
        "value": 1205,
        "change_percent": 15.4,
        "horizon_months": 6
      },
      "required_venues": {
        "value": 1,
        "unit": "venues/day"
      },
      "required_equipment": {
        "value": 23,
        "unit": "units/month"
      },
      "estimated_budget": {
        "value_paise": 527060975,
        "value_rupees": 5270609.75,
        "spend_per_attendee_rupees": 4373.95
      }
    },
    "insights": {
      "growth_percent": 15.4,
      "growth_summary": "+15.4% expected attendance growth versus last 6 months",
      "peak_season": {
        "month": "2027-06",
        "expected_attendees": 212
      },
      "resource_readiness": {
        "status": "Ready",
        "note": "All resources sufficient for projected demand",
        "shortfalls_count": 0
      }
    },
    "method": "OLS Linear Regression",
    "confidence": "High",
    "forecast_accuracy_percent": 98.2,
    "backtest_mape": 1.8,
    "history_months_used": 24
  }
}
```

### `GET /api/forecast/summary`
- **Summary:** Get forecast summary cards and insights
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `months` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/forecast/summary
```

**Example Response (`HTTP 200`):**
```json
{
  "cards": {
    "forecasted_attendees": {
      "value": 1205,
      "change_percent": 15.4,
      "horizon_months": 6
    },
    "required_venues": {
      "value": 1,
      "unit": "venues/day"
    },
    "required_equipment": {
      "value": 23,
      "unit": "units/month"
    },
    "estimated_budget": {
      "value_paise": 527060975,
      "value_rupees": 5270609.75,
      "spend_per_attendee_rupees": 4373.95
    }
  },
  "insights": {
    "growth_percent": 15.4,
    "growth_summary": "+15.4% expected attendance growth versus last 6 months",
    "peak_season": {
      "month": "2027-06",
      "expected_attendees": 212
    },
    "resource_readiness": {
      "status": "Ready",
      "note": "All resources sufficient for projected demand",
      "shortfalls_count": 0
    }
  },
  "method": "OLS Linear Regression",
  "confidence": "High",
  "forecast_accuracy_percent": 98.2,
  "backtest_mape": 1.8,
  "history_months_used": 24
}
```

## Reports

### `GET /api/reports/download/{report_id}`
- **Summary:** Download Historical Report
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `report_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/reports/download/1
```

**Example Response (`HTTP 200`):**
```text
﻿# Event Performance Report
# Generated at: 2026-12-01 18:24:43
# Filters: None

... (5812 bytes total)
```

### `GET /api/reports/export-all`
- **Summary:** Export All Reports
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `from` (query, optional), `to` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/reports/export-all
```

**Example Response (`HTTP 200`):**
```text
<binary/stream application/zip, 81833 bytes>
```

### `GET /api/reports/history`
- **Summary:** Get Report History
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/reports/history
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "id": 2,
    "name": "EventSphere_All_Reports_2026-12-01.zip",
    "type": "all_reports",
    "format": "zip",
    "generated_by": "admin",
    "generated_at": "2026-12-01 18:24:53",
    "size": 81833
  },
  {
    "id": 1,
    "name": "Event_Performance_2026-12-01.csv",
    "type": "event_performance",
    "format": "csv",
    "generated_by": "admin",
    "generated_at": "2026-12-01 18:24:43",
    "size": 5812
  }
]
```

### `GET /api/reports/history/{report_id}/download`
- **Summary:** Download Historical Report
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `report_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/reports/history/1/download
```

**Example Response (`HTTP 200`):**
```text
﻿# Event Performance Report
# Generated at: 2026-12-01 18:24:43
# Filters: None

... (5812 bytes total)
```

### `GET /api/reports/{report_type}`
- **Summary:** Get Report
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `report_type` (path, required), `from` (query, optional), `to` (query, optional), `event_id` (query, optional), `venue_id` (query, optional), `category` (query, optional), `format` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/reports/event_performance?format=json
```

**Example Response (`HTTP 200`):**
```json
{
  "report_type": "event_performance",
  "title": "Event Performance Report",
  "filters": {
    "from": null,
    "to": null,
    "event_id": null,
    "venue_id": null,
    "category": null
  },
  "columns": [
    "Event",
    "Date",
    "... (12 more items)"
  ],
  "rows": [
    {
      "event": "Hist: Open Source Festival",
      "date": "2027-04-23",
      "category": "Conference",
      "venue": "Convention Hall",
      "status": "Upcoming",
      "expected_attendees": 950,
      "registered": 48,
      "checked_in": 0,
      "attendance_rate_pct": 0.0,
      "budget": 1050000.0,
      "approved_expenses": 262500.0,
      "utilization_pct": 25.0,
      "...": "2 more keys"
    },
    {
      "event": "Hist: AI Ethics & Policy Forum",
      "date": "2027-03-28",
      "category": "Seminar",
      "venue": "Seminar Hall A",
      "status": "Upcoming",
      "expected_attendees": 170,
      "registered": 66,
      "checked_in": 0,
      "attendance_rate_pct": 0.0,
      "budget": 220000.0,
      "approved_expenses": 55000.0,
      "utilization_pct": 25.0,
      "...": "2 more keys"
    },
    "... (39 more items)"
  ],
  "summary": {
    "total_events": 41,
    "total_expected_attendees": 21715,
    "total_registered": 4123,
    "total_checked_in": 3212,
    "attendance_rate_pct": 77.9,
    "total_budget": 23630000.0,
    "total_approved_expenses": 14049153.33,
    "utilization_pct": 59.5,
    "total_sponsorship": 3805906.98,
    "cost_per_attendee": 4373.96
  }
}
```

## Resource Optimization

### `GET /api/optimization/alerts`
- **Summary:** Get optimization alerts (overbooked venues, low stock equipment, unused resources)
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `from` (query, optional), `to` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/optimization/alerts
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "severity": "critical",
    "type": "venue_overbooked",
    "title": "Executive Boardroom & Lounge Overbooked",
    "message": "Executive Boardroom & Lounge Overbooked: Requested 180, Capacity 60 for Startup Pitch & Demo Day",
    "event_id": 3,
    "venue_id": 5
  },
  {
    "severity": "critical",
    "type": "venue_overbooked",
    "title": "Convention Hall Overbooked",
    "message": "Convention Hall Overbooked: Requested 950, Capacity 800 for Hist: Open Source Festival",
    "event_id": 40,
    "venue_id": 3
  },
  "... (1 more items)"
]
```

### `POST /api/optimization/recommend`
- **Summary:** Recommend ranked venues and verify resource availability with reasons
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/optimization/recommend
{
  "date": "2027-03-01",
  "start_time": "10:00",
  "end_time": "13:00",
  "expected_attendees": 150,
  "resources": [
    {
      "name": "Projector",
      "quantity": 2
    }
  ]
}
```

**Example Response (`HTTP 200`):**
```json
{
  "ranked_venues": [
    {
      "venue_id": 2,
      "name": "Seminar Hall A",
      "capacity": 200,
      "cost_per_day": 20000.0,
      "fill_percent": 75,
      "quarterly_utilization_percent": 1,
      "score": 0.9319,
      "reason": "Fits 150 guests at 75% full, free 10:00 to 13:00, \u20b920,000 per day, used 1% this quarter"
    },
    {
      "venue_id": 6,
      "name": "Doc Hall",
      "capacity": 300,
      "cost_per_day": 25000.0,
      "fill_percent": 50,
      "quarterly_utilization_percent": 0,
      "score": 0.75,
      "reason": "Fits 150 guests at 50% full, free 10:00 to 13:00, \u20b925,000 per day, used 0% this quarter"
    },
    "... (3 more items)"
  ],
  "next_available_slots": [],
  "resource_recommendations": [
    {
      "requested": {
        "name": "Projector",
        "quantity": 2
      },
      "matched": true,
      "resource_id": 1,
      "name": "Projector",
      "type": "Equipment",
      "requested_quantity": 2,
      "available_quantity": 5,
      "conflict": false,
      "available": true,
      "message": "Projector available: 5 units free.",
      "substitutes": []
    }
  ]
}
```

### `GET /api/optimization/suggestions`
- **Summary:** Get right-sizing venue suggestions for upcoming events with low or near-capacity fill
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/optimization/suggestions
```

**Example Response (`HTTP 200`):**
```json
{
  "suggestions": [
    {
      "event_id": 35,
      "event_name": "Hist: NextGen AI Developer Day",
      "date": "2026-12-18",
      "expected_attendees": 800,
      "current_venue": {
        "id": 4,
        "name": "Open Air Amphitheatre",
        "capacity": 2500,
        "cost_per_day": 90000.0,
        "fill_percent": 32.0
      },
      "suggested_venue": {
        "id": 1,
        "name": "Main Auditorium",
        "capacity": 1500,
        "cost_per_day": 75000.0,
        "fill_percent": 53.3
      },
      "action": "Downsize",
      "fill_improvement_percentage_points": 21.3,
      "cost_difference": -15000.0,
      "reason": "Downsize from Open Air Amphitheatre (32.0% full) to Main Auditorium (53.3% full) for 800 attendees with \u20b915,000 saving."
    },
    {
      "event_id": 3,
      "event_name": "Startup Pitch & Demo Day",
      "date": "2026-12-29",
      "expected_attendees": 180,
      "current_venue": {
        "id": 5,
        "name": "Executive Boardroom & Lounge",
        "capacity": 60,
        "cost_per_day": 18000.0,
        "fill_percent": 300.0
      },
      "suggested_venue": {
        "id": 2,
        "name": "Seminar Hall A",
        "capacity": 200,
        "cost_per_day": 20000.0,
        "fill_percent": 90.0
      },
      "action": "Upsize",
      "fill_improvement_percentage_points": 210.0,
      "cost_difference": 2000.0,
      "reason": "Upsize from Executive Boardroom & Lounge (300.0% full) to Seminar Hall A (90.0% full) for 180 attendees with \u20b92,000 extra."
    },
    "... (2 more items)"
  ],
  "optimization_result_percent": 84.8,
  "message": "85% improved utilization"
}
```

### `GET /api/optimization/summary`
- **Summary:** Get resource utilization summary cards and high-level optimization metrics
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `from` (query, optional), `to` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/optimization/summary
```

**Example Response (`HTTP 200`):**
```json
{
  "cards": [
    {
      "name": "Venues",
      "utilization_percent": 0.5,
      "total_units": 6,
      "allocated_units": 3
    },
    {
      "name": "Equipment",
      "total_units": 70,
      "allocated_units": 33,
      "utilization_percent": 0.3
    },
    "... (2 more items)"
  ],
  "unused_resources_count": 4,
  "unused_resources": [
    {
      "id": 5,
      "name": "LED Video Wall Display",
      "type": "Equipment",
      "total_quantity": 4,
      "available_quantity": 4,
      "idle_units": 4
    },
    {
      "id": 6,
      "name": "Wireless Lapel & Headset Mics",
      "type": "Equipment",
      "total_quantity": 16,
      "available_quantity": 16,
      "idle_units": 16
    },
    "... (2 more items)"
  ],
  "alerts_count": 3,
  "alerts_by_severity": {
    "critical": 2,
    "warning": 0,
    "info": 1
  },
  "optimization_result": {
    "improvement_percent": 84.8,
    "message": "85% improved utilization"
  },
  "days_in_window": 91,
  "from": "2026-09-02",
  "to": "2026-12-01"
}
```

### `GET /api/optimization/utilization-trend`
- **Summary:** Get monthly resource utilization trend per category
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `from` (query, optional), `to` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/optimization/utilization-trend
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "month": "2026-09",
    "venues_utilization": 0.4,
    "equipment_utilization": 0.3,
    "staff_utilization": 0.5,
    "transport_utilization": 0.5
  },
  {
    "month": "2026-10",
    "venues_utilization": 0.4,
    "equipment_utilization": 0.2,
    "staff_utilization": 0.8,
    "transport_utilization": 0.2
  },
  "... (2 more items)"
]
```

## Resources

### `GET /api/resources`
- **Summary:** List resources with optional search and pagination
- **Allowed Roles:** Admin, Organizer
- **Parameters:** `page` (query, optional), `page_size` (query, optional), `search` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/resources
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "name": "Projector",
    "type": "Equipment",
    "total_quantity": 10,
    "available_quantity": 5,
    "status": "Available",
    "description": null,
    "id": 1
  },
  {
    "name": "Microphone",
    "type": "Equipment",
    "total_quantity": 20,
    "available_quantity": 5,
    "status": "Available",
    "description": null,
    "id": 2
  },
  "... (7 more items)"
]
```

## Sponsors

### `GET /api/events/{event_id}/sponsorship`
- **Summary:** Get Event Sponsorship
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `event_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/events/41/sponsorship
```

**Example Response (`HTTP 200`):**
```json
{
  "event_id": 41,
  "event_name": "API Doc Event",
  "total": 50000.0,
  "total_sponsorship": 50000.0,
  "received": 0.0,
  "pledged": 50000.0,
  "sponsors_count": 1,
  "sponsors": [
    {
      "id": 31,
      "event_id": 41,
      "event_name": "API Doc Event",
      "name": "Doc Sponsor",
      "contact_person": "Ravi",
      "email": "ravi@docspon.example",
      "phone": "9777766666",
      "amount": 50000.0,
      "amount_paise": 5000000,
      "category": "Silver",
      "payment_status": "Pledged",
      "received_at": null,
      "...": "1 more keys"
    }
  ]
}
```

### `GET /api/sponsors`
- **Summary:** List Sponsors
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `event_id` (query, optional), `category` (query, optional), `payment_status` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/sponsors
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "id": 31,
    "event_id": 41,
    "event_name": "API Doc Event",
    "name": "Doc Sponsor",
    "contact_person": "Ravi",
    "email": "ravi@docspon.example",
    "phone": "9777766666",
    "amount": 50000.0,
    "amount_paise": 5000000,
    "category": "Silver",
    "payment_status": "Pledged",
    "received_at": null,
    "...": "1 more keys"
  },
  {
    "id": 30,
    "event_id": 40,
    "event_name": "Hist: Open Source Festival",
    "name": "FuturePartner 6",
    "contact_person": "Sponsor Rep 6",
    "email": "sponsor6@futurepartner.com",
    "phone": "9876502222",
    "amount": 210000.0,
    "amount_paise": 21000000,
    "category": "Gold",
    "payment_status": "Pledged",
    "received_at": null,
    "...": "1 more keys"
  },
  "... (29 more items)"
]
```

### `POST /api/sponsors`
- **Summary:** Create Sponsor
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
POST /api/sponsors
{
  "event_id": 41,
  "name": "Doc Sponsor",
  "contact_person": "Ravi",
  "email": "ravi@docspon.example",
  "phone": "9777766666",
  "amount": 50000.0,
  "category": "Silver",
  "payment_status": "Pledged"
}
```

**Example Response (`HTTP 201`):**
```json
{
  "id": 31,
  "event_id": 41,
  "event_name": "API Doc Event",
  "name": "Doc Sponsor",
  "contact_person": "Ravi",
  "email": "ravi@docspon.example",
  "phone": "9777766666",
  "amount": 50000.0,
  "amount_paise": 5000000,
  "category": "Silver",
  "payment_status": "Pledged",
  "received_at": null,
  "...": "1 more keys"
}
```

### `DELETE /api/sponsors/{sponsor_id}`
- **Summary:** Delete Sponsor
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `sponsor_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
DELETE /api/sponsors/31
```

**Example Response (`HTTP 404`):**
```json
{
  "detail": "Sponsor not found"
}
```

### `GET /api/sponsors/{sponsor_id}`
- **Summary:** Get Sponsor
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `sponsor_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
GET /api/sponsors/31
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 31,
  "event_id": 41,
  "event_name": "API Doc Event",
  "name": "Doc Sponsor",
  "contact_person": "Ravi",
  "email": "ravi@docspon.example",
  "phone": "9777766666",
  "amount": 50000.0,
  "amount_paise": 5000000,
  "category": "Silver",
  "payment_status": "Pledged",
  "received_at": null,
  "...": "1 more keys"
}
```

### `PUT /api/sponsors/{sponsor_id}`
- **Summary:** Update Sponsor
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `sponsor_id` (path, required), `authorization` (header, optional), JSON Request Body

**Example Request:**
```http
PUT /api/sponsors/31
{
  "category": "Gold"
}
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 31,
  "event_id": 41,
  "event_name": "API Doc Event",
  "name": "Doc Sponsor",
  "contact_person": "Ravi",
  "email": "ravi@docspon.example",
  "phone": "9777766666",
  "amount": 50000.0,
  "amount_paise": 5000000,
  "category": "Gold",
  "payment_status": "Pledged",
  "received_at": null,
  "...": "1 more keys"
}
```

### `PUT /api/sponsors/{sponsor_id}/received`
- **Summary:** Mark Sponsor Received
- **Allowed Roles:** Authenticated / Scoped
- **Parameters:** `sponsor_id` (path, required), `authorization` (header, optional)

**Example Request:**
```http
PUT /api/sponsors/31/received
```

**Example Response (`HTTP 200`):**
```json
{
  "id": 31,
  "event_id": 41,
  "event_name": "API Doc Event",
  "name": "Doc Sponsor",
  "contact_person": "Ravi",
  "email": "ravi@docspon.example",
  "phone": "9777766666",
  "amount": 50000.0,
  "amount_paise": 5000000,
  "category": "Gold",
  "payment_status": "Received",
  "received_at": "2026-12-01 18:24:58",
  "...": "1 more keys"
}
```

## System

### `GET /api/health`
- **Summary:** Health Check
- **Allowed Roles:** Public
- **Parameters:** None

**Example Request:**
```http
GET /api/health
```

**Example Response (`HTTP 200`):**
```json
{
  "status": "healthy",
  "version": "2.0.0",
  "uptime_seconds": 12.72,
  "database": "connected"
}
```

### `GET /api/system/test-results`
- **Summary:** Get System Test Results
- **Allowed Roles:** Admin
- **Parameters:** `authorization` (header, optional)

**Example Request:**
```http
GET /api/system/test-results
```

**Example Response (`HTTP 200`):**
```json
{
  "status": "All tests passed",
  "total_suites": 15,
  "total_tests": 330,
  "passed": 330,
  "failed": 0,
  "results": [
    {
      "suite": "test_brief.py",
      "tests": 21,
      "passed": 21,
      "failed": 0,
      "status": "PASS"
    },
    {
      "suite": "test_milestone2.py",
      "tests": 35,
      "passed": 35,
      "failed": 0,
      "status": "PASS"
    },
    "... (13 more items)"
  ],
  "performance": {
    "testbed": "real HTTP, uvicorn, 1 worker",
    "dataset": "10,000 attendees / 200 events",
    "total_endpoints": 15,
    "sla_passed": 15,
    "sla_compliance_percent": 100.0,
    "endpoints": [
      {
        "name": "Attendee List (50 rows pagination)",
        "p50_ms": 20.86,
        "p95_ms": 23.61,
        "p99_ms": 33.74,
        "peak_ms": 39.72,
        "sla_ms": 300,
        "sla_met": true
      },
      {
        "name": "Attendee Search by Name ('Sharma')",
        "p50_ms": 53.57,
        "p95_ms": 69.55,
        "p99_ms": 78.74,
        "peak_ms": 79.35,
        "sla_ms": 300,
        "sla_met": true
      },
      "... (13 more items)"
    ],
    "concurrent_20vu_60s": {
      "vus": 20,
      "duration_s": 60.36,
      "total_requests": 2169,
      "total_errors": 0,
      "overall_err_rate": 0.0,
      "throughput_rps": 35.94,
      "overall_ms": {
        "p50": 246.33,
        "p95": 988.91,
        "p99": 1323.28,
        "max": 2015.43
      },
      "sla_p95_target_ms": 300,
      "sla_met": false
    }
  },
  "end_to_end": {
    "total_flows": 5,
    "passed_flows": 5,
    "flows": [
      {
        "flow_number": 1,
        "flow_name": "Event Creation & Conflict Detection",
        "status": "PASS",
        "details": "Overlapping bookings blocked with HTTP 409 conflict; rescheduled booking succeeds."
      },
      {
        "flow_number": 2,
        "flow_name": "Registration & Ticket Check-in",
        "status": "PASS",
        "details": "Registered attendee, verified ticket EVT1009, and recorded live check-in. Duplicate returns 409."
      },
      "... (3 more items)"
    ],
    "total_ui_flows": 6,
    "passed_ui_flows": 6,
    "ui_flows": [
      {
        "flow_number": 1,
        "flow_name": "Organizer Authentication",
        "status": "PASS",
        "details": "Navigated to login, typed organizer credentials, authenticated and verified Dashboard rendered."
      },
      {
        "flow_number": 2,
        "flow_name": "UI Event Creation",
        "status": "PASS",
        "details": "Navigated to Events page, filled form inputs for \"Summit UI 5876\", submitted, and refreshed event list."
      },
      "... (4 more items)"
    ]
  },
  "accessibility": {
    "total_audited_views": 108,
    "views_count": 92,
    "dialogs_count": 16,
    "serious_or_critical_violations": 0,
    "summary": "No serious or critical issues found by automated axe-core scanning on 92 views and 16 dialogs. Manual keyboard and screen-reader testing is not covered."
  },
  "postman_newman": {
    "requests_executed": 41,
    "requests_failed": 0,
    "assertions_executed": 87,
    "assertions_failed": 0,
    "status": "PASS"
  }
}
```

## Testing

### `POST /api/test/reset-rate-limit`
- **Summary:** Reset Rate Limit Endpoint
- **Allowed Roles:** Public
- **Parameters:** None

**Example Request:**
```http
POST /api/test/reset-rate-limit
```

**Example Response (`HTTP 200`):**
```json
{
  "status": "ok"
}
```

## Venues

### `GET /api/venues`
- **Summary:** List venues with optional search and pagination
- **Allowed Roles:** Authenticated (All roles; action scoped)
- **Parameters:** `page` (query, optional), `page_size` (query, optional), `search` (query, optional), `authorization` (header, optional)

**Example Request:**
```http
GET /api/venues
```

**Example Response (`HTTP 200`):**
```json
[
  {
    "name": "Main Auditorium",
    "location": "Chennai",
    "capacity": 1500,
    "cost_per_day": 75000.0,
    "availability": "Available",
    "description": null,
    "id": 1
  },
  {
    "name": "Seminar Hall A",
    "location": "Chennai",
    "capacity": 200,
    "cost_per_day": 20000.0,
    "availability": "Available",
    "description": null,
    "id": 2
  },
  "... (4 more items)"
]
```
