# EventSphere API – Postman Collection & Test Suite

This directory contains the official Postman v2.1 collection and environment for testing all EventSphere REST APIs.

## Files
- `EventSphere.postman_collection.json`: Complete collection covering Auth, Events, Attendees, Budgets, Expenses, Sponsors, Notifications, and Finance.
- `EventSphere.postman_environment.json`: Environment configuration with variables (`baseUrl`, `token`, `eventId`, `attendeeId`, `ticketId`, `expenseId`, `sponsorId`, `futureDate`, `randSuffix`).
- `newman_report.txt`: Automated Newman execution test report.

---

## Folders & Test Flow
The collection executes in an automated logical sequence with variables chained dynamically:
1. **1. Auth**:
   - `Admin Login`: Authenticates and extracts the Bearer token into `{{token}}`.
   - `Invalid Credentials (401)`: Tests authentication rejection with string `detail`.
   - `Unauthenticated Request (401)`: Tests protected endpoint rejection without a token.
2. **2. Events**:
   - `List Events`: Verifies event list, `X-Total-Count`, and `X-Process-Time-ms` headers.
   - `Create Event`: Dynamically generates an event using a calendar-independent future date and chains `{{eventId}}`.
   - `Create Event Validation Error (422)`: Asserts Pydantic validation errors return formatted readable string `detail`.
   - `Get Event By ID`: Verifies event retrieval by ID with budget and venue details.
   - `Get Event Not Found (404)`: Verifies JSON 404 for non-existent IDs.
   - `Update Event`: Updates event details.
3. **3. Attendees**:
   - `List Attendees (Paginated)`: Tests pagination parameters and `X-Total-Count` header.
   - `Register Attendee`: Registers attendee and chains `{{attendeeId}}` and `{{ticketId}}`.
   - `Duplicate Attendee Registration (400)`: Tests rejection of duplicate registration.
   - `Get Attendee Details`: Verifies attendee details including check-in status and ticket info.
   - `Update Attendee`: Tests updating attendee attributes.
   - `Cancel Registration`: Cancels registration and checks status update.
   - `Cancel Already Cancelled Registration (400)`: Asserts double-cancellation refusal.
4. **4. Budget**:
   - `Get All Budgets`: Lists all event budgets.
   - `Get Event Budget`: Retrieves budget breakdown (`total_budget`, `approved_expenses`, `remaining_budget`, `utilization_percent`).
   - `Update Event Budget`: Updates event budget.
   - `Invalid Budget Amount (400)`: Validates rejection of negative amounts.
5. **5. Expenses**:
   - `Create Expense`: Submits expense and chains `{{expenseId}}`.
   - `Create Expense Invalid Category (400)`: Validates category enum constraint.
   - `List Expenses`: Lists expenses for event with `X-Total-Count`.
   - `Get Expense By ID`: Retrieves expense line item.
6. **6. Sponsors**:
   - `Create Sponsor`: Registers sponsor with amount and category and chains `{{sponsorId}}`.
   - `Create Sponsor Missing Name (400)`: Validates name requirement.
   - `Mark Sponsor Received`: Marks pledge as received with timestamp.
   - `Get Event Sponsorship Summary`: Retrieves total, received, and pledged sponsorship.
7. **7. Notifications**:
   - `Get My Notifications`: Retrieves user notifications and `unread_count`.
   - `Mark All Notifications Read`: Marks notifications read and asserts unread count is 0.
   - `Get Notification Metrics`: Checks delivery rate and on-time percentages.
8. **8. Finance**:
   - `Get Finance Summary`: Retrieves system-wide financial overview.
   - `Finance Reconcile (Data Consistency)`: Verifies financial data consistency across all ledger items.

---

## How to Import in Postman UI
1. Open the Postman Desktop App.
2. Click **Import** (top left).
3. Drag and drop both `postman/EventSphere.postman_collection.json` and `postman/EventSphere.postman_environment.json`.
4. In the top right environment dropdown, select **EventSphere Environment**.
5. Click on the collection name and click **Run collection**.

---

## Automated Execution via Newman CLI

Run against a running EventSphere backend (`http://127.0.0.1:8000`):

```bash
# Run newman and export report
npx --yes newman run postman/EventSphere.postman_collection.json \
  -e postman/EventSphere.postman_environment.json \
  --reporters cli \
  > postman/newman_report.txt
```
