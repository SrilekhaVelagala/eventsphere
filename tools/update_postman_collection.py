import json
import os

POSTMAN_COL_PATH = os.path.join(os.path.dirname(__file__), "..", "postman", "EventSphere.postman_collection.json")

def build_new_folders():
    return [
        {
            "name": "9. Analytics",
            "item": [
                {
                    "name": "Get Analytics Dashboard",
                    "request": {
                        "method": "GET",
                        "url": {
                            "raw": "{{baseUrl}}/api/analytics/dashboard",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "analytics", "dashboard"]
                        }
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Analytics dashboard contains cards and breakdowns', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.have.property('cards');",
                                    "    pm.expect(json).to.have.property('events_timeline');",
                                    "    pm.expect(json).to.have.property('registrations_trend');",
                                    "    pm.expect(json).to.have.property('budget_utilization');",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "10. Reports",
            "item": [
                {
                    "name": "Download Attendee Registrations CSV",
                    "request": {
                        "method": "GET",
                        "url": {
                            "raw": "{{baseUrl}}/api/reports/attendee_registrations?format=csv",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "reports", "attendee_registrations"],
                            "query": [
                                {
                                    "key": "format",
                                    "value": "csv"
                                }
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
                                    "pm.test('Content-Type is text/csv', function () {",
                                    "    var ct = pm.response.headers.get('Content-Type') || '';",
                                    "    pm.expect(ct).to.include('text/csv');",
                                    "});",
                                    "pm.test('Content-Disposition header indicates attachment', function () {",
                                    "    var cd = pm.response.headers.get('Content-Disposition') || '';",
                                    "    pm.expect(cd).to.include('attachment');",
                                    "});",
                                    "pm.test('CSV response body is non-empty', function () {",
                                    "    pm.expect(pm.response.text().length).to.be.above(0);",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Download Event Performance PDF",
                    "request": {
                        "method": "GET",
                        "url": {
                            "raw": "{{baseUrl}}/api/reports/event_performance?format=pdf",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "reports", "event_performance"],
                            "query": [
                                {
                                    "key": "format",
                                    "value": "pdf"
                                }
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
                                    "pm.test('Content-Type is application/pdf', function () {",
                                    "    var ct = pm.response.headers.get('Content-Type') || '';",
                                    "    pm.expect(ct).to.include('application/pdf');",
                                    "});",
                                    "pm.test('Content-Disposition header indicates attachment', function () {",
                                    "    var cd = pm.response.headers.get('Content-Disposition') || '';",
                                    "    pm.expect(cd).to.include('attachment');",
                                    "});",
                                    "pm.test('PDF response body is non-empty', function () {",
                                    "    pm.expect(pm.response.text().length).to.be.above(0);",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "11. Optimization",
            "item": [
                {
                    "name": "Get Resource Optimization Summary",
                    "request": {
                        "method": "GET",
                        "url": {
                            "raw": "{{baseUrl}}/api/optimization/summary",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "optimization", "summary"]
                        }
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Contains optimization summary cards', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.have.property('cards');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Get Optimization Alerts",
                    "request": {
                        "method": "GET",
                        "url": {
                            "raw": "{{baseUrl}}/api/optimization/alerts",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "optimization", "alerts"]
                        }
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Contains alerts array', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.be.an('array');",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "12. Forecasting",
            "item": [
                {
                    "name": "Get Operational Forecast Summary",
                    "request": {
                        "method": "GET",
                        "url": {
                            "raw": "{{baseUrl}}/api/forecast/summary",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "forecast", "summary"]
                        }
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Contains forecasting summary cards', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.have.property('cards');",
                                    "});"
                                ]
                            }
                        }
                    ]
                },
                {
                    "name": "Get Monthly Attendance Series Forecast",
                    "request": {
                        "method": "GET",
                        "url": {
                            "raw": "{{baseUrl}}/api/forecast/attendance",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "forecast", "attendance"]
                        }
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('Contains historical and forecast series', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json).to.have.property('historical_series');",
                                    "    pm.expect(json).to.have.property('forecast_series');",
                                    "    pm.expect(json).to.have.property('method');",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        },
        {
            "name": "13. Health",
            "item": [
                {
                    "name": "System Health Check",
                    "request": {
                        "auth": {
                            "type": "noauth"
                        },
                        "method": "GET",
                        "url": {
                            "raw": "{{baseUrl}}/api/health",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "health"]
                        }
                    },
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": [
                                    "pm.test('Status code is 200', function () { pm.response.to.have.status(200); });",
                                    "pm.test('System is healthy', function () {",
                                    "    var json = pm.response.json();",
                                    "    pm.expect(json.status).to.eql('healthy');",
                                    "});"
                                ]
                            }
                        }
                    ]
                }
            ]
        }
    ]

def update_collection():
    with open(POSTMAN_COL_PATH, "r", encoding="utf-8") as f:
        col = json.load(f)

    # Filter out existing 9-13 or duplicates
    existing_items = [
        item for item in col.get("item", [])
        if not any(k in item.get("name", "") for k in ["Analytics", "Reports", "Optimization", "Forecasting", "Health"])
    ]

    new_folders = build_new_folders()
    col["item"] = existing_items + new_folders

    with open(POSTMAN_COL_PATH, "w", encoding="utf-8") as f:
        json.dump(col, f, indent=2)

    print(f"Updated {POSTMAN_COL_PATH} successfully with {len(col['item'])} top-level folders.")

if __name__ == "__main__":
    update_collection()
