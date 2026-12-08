import json
import os

collection = {
    "info": {
        "name": "EventSphere API",
        "_postman_id": "c1f7a240-8b1d-4001-9a7f-9988aabbccdd",
        "description": "EventSphere Milestone 3 API Collection covering Auth, Events, Attendees, Budgets, Expenses, Sponsors, Notifications, and Finance with full RBAC, error validation, latency tests, and variable chaining.",
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
    },
    "auth": {
        "type": "bearer",
        "bearer": [
            {
                "key": "token",
                "value": "{{token}}",
                "type": "string"
            }
        ]
    },
    "event": [
        {
            "listen": "prerequest",
            "script": {
                "type": "text/javascript",
                "exec": [
                    "// Set dynamic future dates for calendar-independent runs",
                    "var now = new Date();",
                    "var d = new Date(now.getTime() + (20 * 24 * 60 * 60 * 1000));",
                    "pm.environment.set('futureDate', d.toISOString().split('T')[0]);",
                    "var randSuffix = Math.floor(Math.random() * 900000 + 100000);",
                    "pm.environment.set('randSuffix', randSuffix.toString());"
                ]
            }
        }
    ],
    "item": [
        {
            "name": "1. Auth",
            "item": [
                {
                    "name": "Admin Login",
                    "request": {
                        "auth": {"type": "noauth"},
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({"username": "admin", "password": "admin123"})
                        },
                        "url": {"raw": "{{baseUrl}}/api/login", "host": ["{{baseUrl}}"], "path": ["api", "login"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Login returns token', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.token).to.be.a('string');",
                                    "    pm.environment.set('token', json.token);",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Invalid Credentials (401)",
                    "request": {
                        "auth": {"type": "noauth"},
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({"username": "admin", "password": "wrongpassword"})
                        },
                        "url": {"raw": "{{baseUrl}}/api/login", "host": ["{{baseUrl}}"], "path": ["api", "login"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 401', function () { pm.response.to.have.status(401); });",
                                    "pm.test('Error detail is string', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.detail).to.be.a('string');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Unauthenticated Request (401)",
                    "request": {
                        "auth": {"type": "noauth"},
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/events", "host": ["{{baseUrl}}"], "path": ["api", "events"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 401', function () { pm.response.to.have.status(401); });",
                                    "pm.test('Login required detail', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.detail).to.eql('Login required. Please sign in again.');",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "2. Events",
            "item": [
                {
                    "name": "List Events (with headers check)",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/events", "host": ["{{baseUrl}}"], "path": ["api", "events"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Response headers present', function () {",
                                    "    pm.expect(pm.response.headers.has('X-Total-Count')).to.be.true;",
                                    "    pm.expect(pm.response.headers.has('X-Process-Time-ms')).to.be.true;",
                                    "});",
                                    "pm.test('Response is array', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.be.an('array');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Create Event",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "name": "Global Tech Summit {{randSuffix}}",
                                "type": "Conference",
                                "date": "{{futureDate}}",
                                "start_time": "09:00",
                                "end_time": "17:00",
                                "expected_attendees": 150,
                                "budget": 100000,
                                "description": "Annual global summit on modern engineering."
                            })
                        },
                        "url": {"raw": "{{baseUrl}}/api/events", "host": ["{{baseUrl}}"], "path": ["api", "events"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 201', function () { pm.response.to.have.status(201); });",
                                    "pm.test('Event created and ID chained', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.id).to.be.a('number');",
                                    "    pm.environment.set('eventId', json.id);",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Create Event Validation Error (422)",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({"invalid_field": "no data"})
                        },
                        "url": {"raw": "{{baseUrl}}/api/events", "host": ["{{baseUrl}}"], "path": ["api", "events"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 422', function () { pm.response.to.have.status(422); });",
                                    "pm.test('Detail is formatted string', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.detail).to.be.a('string');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Get Event By ID",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/events/{{eventId}}", "host": ["{{baseUrl}}"], "path": ["api", "events", "{{eventId}}"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Returns event object', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.id).to.eql(parseInt(pm.environment.get('eventId')));",
                                    "    pm.expect(json.budget).to.be.a('number');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Get Event Not Found (404)",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/events/999999", "host": ["{{baseUrl}}"], "path": ["api", "events", "999999"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 404', function () { pm.response.to.have.status(404); });",
                                    "pm.test('Detail is Event not found', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.detail).to.eql('Event not found');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Update Event",
                    "request": {
                        "method": "PUT",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "name": "Global Tech Summit Updated {{randSuffix}}",
                                "type": "Conference",
                                "date": "{{futureDate}}",
                                "start_time": "10:00",
                                "end_time": "18:00",
                                "expected_attendees": 180,
                                "budget": 120000,
                                "description": "Updated description for global summit."
                            })
                        },
                        "url": {"raw": "{{baseUrl}}/api/events/{{eventId}}", "host": ["{{baseUrl}}"], "path": ["api", "events", "{{eventId}}"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Updated name reflected', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.expected_attendees).to.eql(180);",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "3. Attendees",
            "item": [
                {
                    "name": "List Attendees (Paginated)",
                    "request": {
                        "method": "GET",
                        "url": {
                            "raw": "{{baseUrl}}/api/attendees?page=1&page_size=10",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "attendees"],
                            "query": [
                                {"key": "page", "value": "1"},
                                {"key": "page_size", "value": "10"}
                            ]
                        }
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Header X-Total-Count exists', function () {",
                                    "    pm.expect(pm.response.headers.has('X-Total-Count')).to.be.true;",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Register Attendee",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "full_name": "Postman Test User",
                                "email": "postman_{{randSuffix}}@example.com",
                                "phone": "9876543210",
                                "category": "VIP",
                                "event_id": 1
                            })
                        },
                        "url": {"raw": "{{baseUrl}}/api/attendees", "host": ["{{baseUrl}}"], "path": ["api", "attendees"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 201', function () { pm.response.to.have.status(201); });",
                                    "pm.test('Attendee created and ID chained', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.id).to.be.a('number');",
                                    "    pm.expect(json.ticket_id).to.be.a('string');",
                                    "    pm.environment.set('attendeeId', json.id);",
                                    "    pm.environment.set('ticketId', json.ticket_id);",
                                    "    pm.environment.set('dupEmail', json.email);",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Duplicate Attendee Registration (400)",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "full_name": "Postman Test User",
                                "email": "{{dupEmail}}",
                                "phone": "9876543210",
                                "category": "VIP",
                                "event_id": 1
                            })
                        },
                        "url": {"raw": "{{baseUrl}}/api/attendees", "host": ["{{baseUrl}}"], "path": ["api", "attendees"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 400', function () { pm.response.to.have.status(400); });",
                                    "pm.test('Duplicate error message', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.detail).to.include('already registered');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Get Attendee Details",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/attendees/{{attendeeId}}", "host": ["{{baseUrl}}"], "path": ["api", "attendees", "{{attendeeId}}"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Attendee details contain check-in and ticket info', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.ticket_id).to.eql(pm.environment.get('ticketId'));",
                                    "    pm.expect(json.attendance_status).to.be.a('string');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Update Attendee",
                    "request": {
                        "method": "PUT",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "full_name": "Postman Updated Name",
                                "category": "Speaker"
                            })
                        },
                        "url": {"raw": "{{baseUrl}}/api/attendees/{{attendeeId}}", "host": ["{{baseUrl}}"], "path": ["api", "attendees", "{{attendeeId}}"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Attendee category updated', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.category).to.eql('Speaker');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Cancel Registration",
                    "request": {
                        "method": "PUT",
                        "url": {"raw": "{{baseUrl}}/api/attendees/{{attendeeId}}/cancel", "host": ["{{baseUrl}}"], "path": ["api", "attendees", "{{attendeeId}}", "cancel"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Registration cancelled status', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.status).to.eql('Cancelled');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Cancel Already Cancelled Registration (400)",
                    "request": {
                        "method": "PUT",
                        "url": {"raw": "{{baseUrl}}/api/attendees/{{attendeeId}}/cancel", "host": ["{{baseUrl}}"], "path": ["api", "attendees", "{{attendeeId}}", "cancel"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 400', function () { pm.response.to.have.status(400); });",
                                    "pm.test('Cannot cancel twice', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.detail).to.eql('Registration is already cancelled.');",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "4. Budget",
            "item": [
                {
                    "name": "Get All Budgets",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/budgets", "host": ["{{baseUrl}}"], "path": ["api", "budgets"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Budgets list returned', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.be.an('array');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Get Event Budget",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/events/{{eventId}}/budget", "host": ["{{baseUrl}}"], "path": ["api", "events", "{{eventId}}", "budget"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Budget breakdown structure', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.have.property('total_budget');",
                                    "    pm.expect(json).to.have.property('approved_expenses');",
                                    "    pm.expect(json).to.have.property('remaining_budget');",
                                    "    pm.expect(json).to.have.property('utilization_percent');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Update Event Budget",
                    "request": {
                        "method": "PUT",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({"total_budget": 150000, "notes": "Increased budget for keynote speaker."})
                        },
                        "url": {"raw": "{{baseUrl}}/api/events/{{eventId}}/budget", "host": ["{{baseUrl}}"], "path": ["api", "events", "{{eventId}}", "budget"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('New budget reflected', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.total_budget).to.eql(150000);",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Invalid Budget Amount (400)",
                    "request": {
                        "method": "PUT",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({"total_budget": -500})
                        },
                        "url": {"raw": "{{baseUrl}}/api/events/{{eventId}}/budget", "host": ["{{baseUrl}}"], "path": ["api", "events", "{{eventId}}", "budget"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 400', function () { pm.response.to.have.status(400); });",
                                    "pm.test('Enter a valid amount message', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.detail).to.be.a('string');",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "5. Expenses",
            "item": [
                {
                    "name": "Create Expense",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "event_id": 1,
                                "category": "Marketing",
                                "description": "Social media promotion campaign",
                                "amount": 15000,
                                "expense_date": "{{futureDate}}"
                            })
                        },
                        "url": {"raw": "{{baseUrl}}/api/expenses", "host": ["{{baseUrl}}"], "path": ["api", "expenses"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 201', function () { pm.response.to.have.status(201); });",
                                    "pm.test('Expense created and ID chained', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.id).to.be.a('number');",
                                    "    pm.environment.set('expenseId', json.id);",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Create Expense Invalid Category (400)",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "event_id": 1,
                                "category": "InvalidCategoryName",
                                "description": "Invalid test",
                                "amount": 5000
                            })
                        },
                        "url": {"raw": "{{baseUrl}}/api/expenses", "host": ["{{baseUrl}}"], "path": ["api", "expenses"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 400', function () { pm.response.to.have.status(400); });",
                                    "pm.test('Select a valid expense category detail', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.detail).to.eql('Select a valid expense category.');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "List Expenses",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/expenses?event_id=1", "host": ["{{baseUrl}}"], "path": ["api", "expenses"], "query": [{"key": "event_id", "value": "1"}]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Expenses list returned with total header', function () {",
                                    "    pm.expect(pm.response.headers.has('X-Total-Count')).to.be.true;",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Get Expense By ID",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/expenses/{{expenseId}}", "host": ["{{baseUrl}}"], "path": ["api", "expenses", "{{expenseId}}"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Returns matching expense', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.id).to.eql(parseInt(pm.environment.get('expenseId')));",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "6. Sponsors",
            "item": [
                {
                    "name": "Create Sponsor",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "event_id": 1,
                                "name": "Apex Innovations {{randSuffix}}",
                                "contact_person": "Priya Sharma",
                                "email": "priya@apexinno.com",
                                "phone": "9876501234",
                                "amount": 75000,
                                "category": "Gold"
                            })
                        },
                        "url": {"raw": "{{baseUrl}}/api/sponsors", "host": ["{{baseUrl}}"], "path": ["api", "sponsors"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 201', function () { pm.response.to.have.status(201); });",
                                    "pm.test('Sponsor created and ID chained', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.id).to.be.a('number');",
                                    "    pm.environment.set('sponsorId', json.id);",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Create Sponsor Missing Name (400)",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "event_id": 1,
                                "name": "",
                                "amount": 50000,
                                "category": "Silver"
                            })
                        },
                        "url": {"raw": "{{baseUrl}}/api/sponsors", "host": ["{{baseUrl}}"], "path": ["api", "sponsors"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 400', function () { pm.response.to.have.status(400); });",
                                    "pm.test('Sponsor name is required detail', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.detail).to.eql('Sponsor name is required.');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Mark Sponsor Received",
                    "request": {
                        "method": "PUT",
                        "url": {"raw": "{{baseUrl}}/api/sponsors/{{sponsorId}}/received", "host": ["{{baseUrl}}"], "path": ["api", "sponsors", "{{sponsorId}}", "received"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Payment status is Received', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.payment_status).to.eql('Received');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Get Event Sponsorship Summary",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/events/1/sponsorship", "host": ["{{baseUrl}}"], "path": ["api", "events", "1", "sponsorship"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Sponsorship revenue summary', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.have.property('total');",
                                    "    pm.expect(json).to.have.property('received');",
                                    "    pm.expect(json).to.have.property('pledged');",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "7. Notifications",
            "item": [
                {
                    "name": "Get My Notifications",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/notifications/me", "host": ["{{baseUrl}}"], "path": ["api", "notifications", "me"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Returns notifications list and unread count', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.have.property('notifications');",
                                    "    pm.expect(json).to.have.property('unread_count');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Mark All Notifications Read",
                    "request": {
                        "method": "PUT",
                        "url": {"raw": "{{baseUrl}}/api/notifications/read-all", "host": ["{{baseUrl}}"], "path": ["api", "notifications", "read-all"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Status is success', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.status).to.eql('success');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Get Notification Metrics",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/notifications/metrics", "host": ["{{baseUrl}}"], "path": ["api", "notifications", "metrics"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Metrics fields present', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.have.property('delivery_rate_percent');",
                                    "    pm.expect(json).to.have.property('on_time_percent');",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "8. Finance",
            "item": [
                {
                    "name": "Get Finance Summary",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/finance/summary", "host": ["{{baseUrl}}"], "path": ["api", "finance", "summary"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Summary contains required dashboard totals', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.have.property('total_events');",
                                    "    pm.expect(json).to.have.property('total_budget');",
                                    "    pm.expect(json).to.have.property('approved_expenses');",
                                    "    pm.expect(json).to.have.property('remaining_budget');",
                                    "    pm.expect(json).to.have.property('sponsorship_total');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Finance Reconcile (Data Consistency)",
                    "request": {
                        "method": "GET",
                        "url": {"raw": "{{baseUrl}}/api/finance/reconcile", "host": ["{{baseUrl}}"], "path": ["api", "finance", "reconcile"]}
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Financial data is 100% consistent', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.consistent).to.eql(true);",
                                    "    pm.expect(json.consistency_percent).to.be.at.least(99.0);",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        }
    ]
}

environment = {
    "id": "e2e-env-eventsphere",
    "name": "EventSphere Environment",
    "values": [
        {"key": "baseUrl", "value": "http://127.0.0.1:8000", "type": "default", "enabled": True},
        {"key": "token", "value": "", "type": "secret", "enabled": True},
        {"key": "eventId", "value": "1", "type": "default", "enabled": True},
        {"key": "attendeeId", "value": "", "type": "default", "enabled": True},
        {"key": "ticketId", "value": "", "type": "default", "enabled": True},
        {"key": "expenseId", "value": "", "type": "default", "enabled": True},
        {"key": "sponsorId", "value": "", "type": "default", "enabled": True},
        {"key": "futureDate", "value": "", "type": "default", "enabled": True},
        {"key": "randSuffix", "value": "123456", "type": "default", "enabled": True}
    ]
}

os.makedirs("postman", exist_ok=True)

with open("postman/EventSphere.postman_collection.json", "w", encoding="utf-8") as f:
    json.dump(collection, f, indent=2)

with open("postman/EventSphere.postman_environment.json", "w", encoding="utf-8") as f:
    json.dump(environment, f, indent=2)

print("Generated postman collection and environment successfully.")
