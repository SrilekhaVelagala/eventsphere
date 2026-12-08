# EventSphere Database Schema

Auto-generated from SQLAlchemy metadata in [backend/models.py](file:///c:/Users/Srilekha%20Reddy/Desktop/eventsphere/backend/models.py) via `tools/generate_erd.py`.

**Total Tables:** 15

## Entity-Relationship Diagram

```mermaid
erDiagram
    resources {
        INTEGER id PK
        VARCHAR name
        VARCHAR type
        INTEGER total_quantity
        INTEGER available_quantity
        VARCHAR status
        TEXT description
    }
    vendors {
        INTEGER id PK
        VARCHAR company_name
        VARCHAR contact_person
        VARCHAR email UK
        VARCHAR phone
        VARCHAR address
        VARCHAR service_category
        VARCHAR status
        VARCHAR contract_id
        VARCHAR contract_status
        VARCHAR contract_start
        VARCHAR contract_end
        VARCHAR payment_terms
        TEXT contract_terms
        VARCHAR renewal_terms
    }
    venues {
        INTEGER id PK
        VARCHAR name
        VARCHAR location
        INTEGER capacity
        FLOAT cost_per_day
        VARCHAR availability
        TEXT description
    }
    events {
        INTEGER id PK
        VARCHAR name
        VARCHAR type
        VARCHAR date
        VARCHAR start_time
        VARCHAR end_time
        INTEGER expected_attendees
        FLOAT budget
        VARCHAR status
        TEXT description
        INTEGER venue_id FK
    }
    users {
        INTEGER id PK
        VARCHAR username UK
        VARCHAR password
        VARCHAR role
        VARCHAR name
        VARCHAR email
        INTEGER vendor_id FK
        BOOLEAN is_active
        BOOLEAN must_change_password
        VARCHAR created_at
    }
    attendees {
        INTEGER id PK
        VARCHAR full_name
        VARCHAR email
        VARCHAR phone
        VARCHAR category
        INTEGER event_id FK
        VARCHAR ticket_id UK
        VARCHAR status
        VARCHAR registered_at
        VARCHAR cancelled_at
    }
    event_budgets {
        INTEGER id PK
        INTEGER event_id FK
        BIGINT total_paise
        TEXT notes
        VARCHAR updated_at
        INTEGER updated_by_user_id FK
    }
    event_resource_allocations {
        INTEGER id PK
        INTEGER event_id FK
        INTEGER resource_id FK
        INTEGER quantity_allocated
    }
    event_vendor_assignments {
        INTEGER id PK
        INTEGER event_id FK
        INTEGER vendor_id FK
        VARCHAR assigned_date
        VARCHAR service_status
        TEXT notes
    }
    expenses {
        INTEGER id PK
        INTEGER event_id FK
        VARCHAR category
        VARCHAR description
        BIGINT amount_paise
        VARCHAR expense_date
        INTEGER vendor_id FK
        INTEGER requested_by_user_id FK
        VARCHAR status
        INTEGER decided_by_user_id FK
        VARCHAR decided_at
        TEXT decision_note
        VARCHAR created_at
        VARCHAR updated_at
    }
    forecast_runs {
        INTEGER id PK
        VARCHAR method
        VARCHAR confidence
        TEXT parameters
        TEXT summary
        INTEGER created_by_user_id FK
        VARCHAR created_by
        VARCHAR created_at
    }
    generated_reports {
        INTEGER id PK
        VARCHAR name
        VARCHAR report_type
        VARCHAR format
        TEXT parameters
        VARCHAR file_path
        BIGINT file_size
        INTEGER generated_by_user_id FK
        VARCHAR generated_by
        VARCHAR generated_at
    }
    notifications {
        INTEGER id PK
        INTEGER vendor_id FK
        INTEGER event_id FK
        VARCHAR type
        TEXT message
        VARCHAR created_at
        BOOLEAN is_read
        INTEGER recipient_user_id FK
        VARCHAR recipient_email
        VARCHAR channel
        VARCHAR template_key
        VARCHAR title
        VARCHAR status
        INTEGER attempts
        TEXT last_error
        VARCHAR scheduled_for
        VARCHAR sent_at
        VARCHAR dedupe_key UK
    }
    sponsors {
        INTEGER id PK
        INTEGER event_id FK
        VARCHAR name
        VARCHAR contact_person
        VARCHAR email
        VARCHAR phone
        BIGINT amount_paise
        VARCHAR category
        VARCHAR payment_status
        VARCHAR received_at
        VARCHAR created_at
    }
    attendance_records {
        INTEGER id PK
        INTEGER attendee_id FK
        INTEGER event_id FK
        VARCHAR checked_in_at
        VARCHAR status
    }
    attendees ||--o{ attendance_records : "attendee_id"
    events |o--o{ notifications : "event_id"
    events ||--o{ attendance_records : "event_id"
    events ||--o{ attendees : "event_id"
    events ||--o{ event_budgets : "event_id"
    events ||--o{ event_resource_allocations : "event_id"
    events ||--o{ event_vendor_assignments : "event_id"
    events ||--o{ expenses : "event_id"
    events ||--o{ sponsors : "event_id"
    resources ||--o{ event_resource_allocations : "resource_id"
    users |o--o{ event_budgets : "updated_by_user_id"
    users |o--o{ expenses : "decided_by_user_id"
    users |o--o{ forecast_runs : "created_by_user_id"
    users |o--o{ generated_reports : "generated_by_user_id"
    users |o--o{ notifications : "recipient_user_id"
    users ||--o{ expenses : "requested_by_user_id"
    vendors |o--o{ expenses : "vendor_id"
    vendors |o--o{ notifications : "vendor_id"
    vendors |o--o{ users : "vendor_id"
    vendors ||--o{ event_vendor_assignments : "vendor_id"
    venues |o--o{ events : "venue_id"
```

## Table Dictionary

### `resources`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `name` | `VARCHAR(100)` | NO | - | - |
| `type` | `VARCHAR(50)` | NO | - | - |
| `total_quantity` | `INTEGER` | NO | - | - |
| `available_quantity` | `INTEGER` | NO | - | - |
| `status` | `VARCHAR(20)` | YES | `Available` | - |
| `description` | `TEXT` | YES | - | - |

**Indexes:** `ix_resources_id` (id)

### `vendors`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `company_name` | `VARCHAR(100)` | NO | - | - |
| `contact_person` | `VARCHAR(100)` | NO | - | - |
| `email` | `VARCHAR(100)` | NO | - | UNIQUE |
| `phone` | `VARCHAR(20)` | NO | - | - |
| `address` | `VARCHAR(200)` | YES | - | - |
| `service_category` | `VARCHAR(100)` | NO | - | - |
| `status` | `VARCHAR(20)` | YES | `Pending` | - |
| `contract_id` | `VARCHAR(30)` | YES | - | - |
| `contract_status` | `VARCHAR(30)` | YES | `None` | - |
| `contract_start` | `VARCHAR(30)` | YES | - | - |
| `contract_end` | `VARCHAR(30)` | YES | - | - |
| `payment_terms` | `VARCHAR(100)` | YES | - | - |
| `contract_terms` | `TEXT` | YES | - | - |
| `renewal_terms` | `VARCHAR(100)` | YES | - | - |

**Indexes:** `ix_vendors_id` (id)

### `venues`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `name` | `VARCHAR(100)` | NO | - | - |
| `location` | `VARCHAR(100)` | NO | - | - |
| `capacity` | `INTEGER` | NO | - | - |
| `cost_per_day` | `FLOAT` | NO | - | - |
| `availability` | `VARCHAR(20)` | YES | `Available` | - |
| `description` | `TEXT` | YES | - | - |

**Indexes:** `ix_venues_id` (id)

### `events`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `name` | `VARCHAR(100)` | NO | - | - |
| `type` | `VARCHAR(50)` | NO | - | - |
| `date` | `VARCHAR(50)` | NO | - | - |
| `start_time` | `VARCHAR(10)` | YES | `09:00` | - |
| `end_time` | `VARCHAR(10)` | YES | `17:00` | - |
| `expected_attendees` | `INTEGER` | YES | `0` | - |
| `budget` | `FLOAT` | YES | `0.0` | - |
| `status` | `VARCHAR(20)` | YES | `Planned` | - |
| `description` | `TEXT` | YES | - | - |
| `venue_id` | `INTEGER` | YES | - | FK -> `venues.id` |

**Indexes:** `ix_events_date` (date), `ix_events_id` (id)

### `users`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `username` | `VARCHAR(50)` | NO | - | UNIQUE |
| `password` | `VARCHAR(200)` | NO | - | - |
| `role` | `VARCHAR(20)` | NO | - | - |
| `name` | `VARCHAR(100)` | NO | - | - |
| `email` | `VARCHAR(100)` | YES | - | - |
| `vendor_id` | `INTEGER` | YES | - | FK -> `vendors.id` |
| `is_active` | `BOOLEAN` | NO | `True` | - |
| `must_change_password` | `BOOLEAN` | NO | `False` | - |
| `created_at` | `VARCHAR(30)` | YES | `<callable>` | - |

**Indexes:** `ix_users_id` (id)

### `attendees`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `full_name` | `VARCHAR(100)` | NO | - | - |
| `email` | `VARCHAR(100)` | NO | - | - |
| `phone` | `VARCHAR(20)` | NO | - | - |
| `category` | `VARCHAR(30)` | YES | `General` | - |
| `event_id` | `INTEGER` | NO | - | FK -> `events.id` |
| `ticket_id` | `VARCHAR(20)` | NO | - | UNIQUE, INDEX |
| `status` | `VARCHAR(20)` | YES | `Confirmed` | - |
| `registered_at` | `VARCHAR(30)` | YES | `<callable>` | - |
| `cancelled_at` | `VARCHAR(30)` | YES | - | - |

**Indexes:** `ix_attendees_email` (email), `ix_attendees_full_name` (full_name), `ix_attendees_id` (id), `ix_attendees_lookup` (event_id, email, ticket_id, status), `ix_attendees_ticket_id` (ticket_id)

### `event_budgets`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `event_id` | `INTEGER` | NO | - | UNIQUE, FK -> `events.id` |
| `total_paise` | `BIGINT` | NO | `0` | - |
| `notes` | `TEXT` | YES | - | - |
| `updated_at` | `VARCHAR(30)` | YES | `<callable>` | - |
| `updated_by_user_id` | `INTEGER` | YES | - | FK -> `users.id` |

**Indexes:** `ix_event_budgets_id` (id)

### `event_resource_allocations`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `event_id` | `INTEGER` | NO | - | FK -> `events.id` |
| `resource_id` | `INTEGER` | NO | - | FK -> `resources.id` |
| `quantity_allocated` | `INTEGER` | NO | - | - |

**Indexes:** `ix_event_resource_allocations_id` (id)

### `event_vendor_assignments`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `event_id` | `INTEGER` | NO | - | FK -> `events.id` |
| `vendor_id` | `INTEGER` | NO | - | FK -> `vendors.id` |
| `assigned_date` | `VARCHAR(30)` | YES | `<callable>` | - |
| `service_status` | `VARCHAR(20)` | YES | `Assigned` | - |
| `notes` | `TEXT` | YES | - | - |

**Indexes:** `ix_event_vendor_assignments_id` (id), `ix_vendor_assignments_event_vendor` (event_id, vendor_id)

### `expenses`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `event_id` | `INTEGER` | NO | - | FK -> `events.id` |
| `category` | `VARCHAR(50)` | NO | - | - |
| `description` | `VARCHAR(255)` | NO | - | - |
| `amount_paise` | `BIGINT` | NO | - | - |
| `expense_date` | `VARCHAR(30)` | NO | - | - |
| `vendor_id` | `INTEGER` | YES | - | FK -> `vendors.id` |
| `requested_by_user_id` | `INTEGER` | NO | - | FK -> `users.id` |
| `status` | `VARCHAR(20)` | NO | `Approved` | - |
| `decided_by_user_id` | `INTEGER` | YES | - | FK -> `users.id` |
| `decided_at` | `VARCHAR(30)` | YES | - | - |
| `decision_note` | `TEXT` | YES | - | - |
| `created_at` | `VARCHAR(30)` | YES | `<callable>` | - |
| `updated_at` | `VARCHAR(30)` | YES | `<callable>` | - |

**Indexes:** `ix_expenses_event_status` (event_id, status), `ix_expenses_id` (id)

### `forecast_runs`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `method` | `VARCHAR(100)` | NO | `OLS Linear Regression` | - |
| `confidence` | `VARCHAR(50)` | NO | `Medium` | - |
| `parameters` | `TEXT` | YES | - | - |
| `summary` | `TEXT` | YES | - | - |
| `created_by_user_id` | `INTEGER` | YES | - | FK -> `users.id` |
| `created_by` | `VARCHAR(100)` | YES | - | - |
| `created_at` | `VARCHAR(30)` | YES | `<callable>` | - |

**Indexes:** `ix_forecast_runs_id` (id)

### `generated_reports`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `name` | `VARCHAR(255)` | NO | - | - |
| `report_type` | `VARCHAR(50)` | NO | - | - |
| `format` | `VARCHAR(10)` | NO | - | - |
| `parameters` | `TEXT` | YES | - | - |
| `file_path` | `VARCHAR(500)` | NO | - | - |
| `file_size` | `BIGINT` | NO | `0` | - |
| `generated_by_user_id` | `INTEGER` | YES | - | FK -> `users.id` |
| `generated_by` | `VARCHAR(100)` | YES | - | - |
| `generated_at` | `VARCHAR(30)` | YES | `<callable>` | - |

**Indexes:** `ix_generated_reports_id` (id)

### `notifications`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `vendor_id` | `INTEGER` | YES | - | FK -> `vendors.id` |
| `event_id` | `INTEGER` | YES | - | FK -> `events.id` |
| `type` | `VARCHAR(50)` | YES | - | - |
| `message` | `TEXT` | NO | - | - |
| `created_at` | `VARCHAR(30)` | YES | `<callable>` | - |
| `is_read` | `BOOLEAN` | YES | `False` | - |
| `recipient_user_id` | `INTEGER` | YES | - | FK -> `users.id` |
| `recipient_email` | `VARCHAR(100)` | YES | - | - |
| `channel` | `VARCHAR(20)` | YES | `in_app` | - |
| `template_key` | `VARCHAR(50)` | YES | - | - |
| `title` | `VARCHAR(200)` | YES | - | - |
| `status` | `VARCHAR(20)` | YES | `Sent` | - |
| `attempts` | `INTEGER` | YES | `1` | - |
| `last_error` | `TEXT` | YES | - | - |
| `scheduled_for` | `VARCHAR(30)` | YES | - | - |
| `sent_at` | `VARCHAR(30)` | YES | - | - |
| `dedupe_key` | `VARCHAR(150)` | YES | - | UNIQUE |

**Indexes:** `ix_notifications_filter` (recipient_user_id, status, template_key, dedupe_key), `ix_notifications_id` (id)

### `sponsors`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `event_id` | `INTEGER` | NO | - | FK -> `events.id` |
| `name` | `VARCHAR(100)` | NO | - | - |
| `contact_person` | `VARCHAR(100)` | YES | - | - |
| `email` | `VARCHAR(100)` | YES | - | - |
| `phone` | `VARCHAR(20)` | YES | - | - |
| `amount_paise` | `BIGINT` | NO | - | - |
| `category` | `VARCHAR(30)` | NO | - | - |
| `payment_status` | `VARCHAR(20)` | NO | `Pledged` | - |
| `received_at` | `VARCHAR(30)` | YES | - | - |
| `created_at` | `VARCHAR(30)` | YES | `<callable>` | - |

**Indexes:** `ix_sponsors_event_id` (event_id), `ix_sponsors_id` (id)

### `attendance_records`

| Column | Type | Nullable | Default | Constraints / References |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | NO | - | PRIMARY KEY, INDEX |
| `attendee_id` | `INTEGER` | NO | - | UNIQUE, FK -> `attendees.id` |
| `event_id` | `INTEGER` | NO | - | FK -> `events.id` |
| `checked_in_at` | `VARCHAR(30)` | YES | `<callable>` | - |
| `status` | `VARCHAR(20)` | YES | `Present` | - |

**Indexes:** `ix_attendance_records_id` (id)
