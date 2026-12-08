import os
from urllib.parse import urlparse

# Single-worker constraint: ACTIVE_TOKENS, rate limits, analytics cache, and
# the reminder scheduler live in process memory. Always run uvicorn with 1 worker.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
EVENTSPHERE_DB = os.getenv("EVENTSPHERE_DB", os.path.join(BASE_DIR, "eventsphere.db"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip()
]
ALLOW_LOCALHOST_CORS = os.getenv("ALLOW_LOCALHOST_CORS", "false").lower() in ("true", "1", "yes")
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "")
TRUST_PROXY = os.getenv("TRUST_PROXY", "false").lower() in ("true", "1", "yes")
SEED_ON_EMPTY = os.getenv("SEED_ON_EMPTY", "false").lower() in ("true", "1", "yes")
DEMO_HISTORY_ON_EMPTY = os.getenv("DEMO_HISTORY_ON_EMPTY", "false").lower() in ("true", "1", "yes")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
REPORTS_DIR = os.getenv("REPORTS_DIR", os.path.join(BASE_DIR, "generated_reports"))
OUTBOX_DIR = os.getenv("OUTBOX_DIR", os.path.join(BASE_DIR, "outbox"))
BACKUPS_DIR = os.getenv(
    "BACKUPS_DIR",
    "/data/backups" if os.path.isdir("/data") else os.path.join(os.path.dirname(os.path.abspath(EVENTSPHERE_DB)), "backups"),
)

# Notification & scheduler settings
DISABLE_SCHEDULER = os.getenv("DISABLE_SCHEDULER", "0") == "1"
REMINDER_INTERVAL_SECONDS = int(os.getenv("REMINDER_INTERVAL_SECONDS", "60"))

MIN_DEMO_PASSWORD_LENGTH = 12


def is_production(environment: str | None = None) -> bool:
    val = ENVIRONMENT if environment is None else environment
    return str(val or "").strip().lower() == "production"


def validate_cors_origins(
    origins: list[str] | None = None,
    environment: str | None = None,
    allow_localhost: bool | None = None,
) -> None:
    """Validate CORS_ORIGINS when ENVIRONMENT=production."""
    if not is_production(environment):
        return
    cors_list = CORS_ORIGINS if origins is None else origins
    allow_local = ALLOW_LOCALHOST_CORS if allow_localhost is None else allow_localhost

    cleaned = [str(o).strip() for o in (cors_list or []) if str(o).strip()]
    if not cleaned:
        raise RuntimeError("Invalid production configuration: CORS_ORIGINS must not be empty when ENVIRONMENT=production.")
    if any(o == "*" for o in cleaned):
        raise RuntimeError("Invalid production configuration: CORS_ORIGINS must not be '*' when ENVIRONMENT=production.")
    if not allow_local:
        for origin in cleaned:
            parsed = urlparse(origin)
            host = (parsed.hostname or "").lower()
            if host in ("localhost", "127.0.0.1", "::1") or "localhost" in origin.lower():
                raise RuntimeError(
                    f"Invalid production configuration: CORS_ORIGINS contains localhost entry '{origin}'. "
                    "Use public domain origins or set ALLOW_LOCALHOST_CORS=true."
                )


def resolve_seed_passwords(
    environment: str | None = None,
    demo_password: str | None = None,
    default_fallback: str = "EventSphere@123",
) -> dict[str, str]:
    """Return passwords for seeded accounts.

    In production, DEMO_PASSWORD (>= 12 chars) is required for every seeded account.
    In development/testing, standard demo defaults remain unchanged.
    """
    if is_production(environment):
        pwd = DEMO_PASSWORD if demo_password is None else demo_password
        if not pwd or len(pwd) < MIN_DEMO_PASSWORD_LENGTH:
            raise ValueError(
                f"Refusing to seed in production: DEMO_PASSWORD must be set and at least {MIN_DEMO_PASSWORD_LENGTH} characters long."
            )
        return {
            "admin": pwd,
            "organizer": pwd,
            "vendor": pwd,
            "attendee": pwd,
            "default": pwd,
        }
    return {
        "admin": "admin123",
        "organizer": "org123",
        "vendor": "vendor123",
        "attendee": "att123",
        "default": default_fallback,
    }
