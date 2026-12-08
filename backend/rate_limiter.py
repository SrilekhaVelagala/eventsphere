import time
from typing import Dict, List, Tuple
from fastapi import HTTPException, status

FAILED_LOGINS: Dict[Tuple[str, str], List[float]] = {}
RATE_LIMIT_WINDOW_SECONDS = 600  # 10 minutes
MAX_FAILED_ATTEMPTS = 5


def check_login_rate_limit(username: str, client_ip: str):
    """
    Checks if the user + IP has exceeded the max failed login attempts in the window.
    Raises 429 if exceeded.
    """
    now = time.time()
    clean_user = (username or "").strip().lower()
    clean_ip = (client_ip or "127.0.0.1").strip()
    key = (clean_user, clean_ip)

    attempts = FAILED_LOGINS.get(key, [])
    # Filter attempts within window
    attempts = [t for t in attempts if now - t < RATE_LIMIT_WINDOW_SECONDS]
    FAILED_LOGINS[key] = attempts

    if len(attempts) >= MAX_FAILED_ATTEMPTS:
        elapsed = now - attempts[0]
        remaining_minutes = max(1, int((RATE_LIMIT_WINDOW_SECONDS - elapsed) // 60) + 1)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed attempts. Try again in {remaining_minutes} minutes."
        )


def record_login_failure(username: str, client_ip: str):
    """Record a failed login attempt for (username, ip)."""
    now = time.time()
    clean_user = (username or "").strip().lower()
    clean_ip = (client_ip or "127.0.0.1").strip()
    key = (clean_user, clean_ip)

    attempts = FAILED_LOGINS.get(key, [])
    attempts = [t for t in attempts if now - t < RATE_LIMIT_WINDOW_SECONDS]
    attempts.append(now)
    FAILED_LOGINS[key] = attempts


def record_login_success(username: str, client_ip: str):
    """Reset the failure counter on a successful login."""
    clean_user = (username or "").strip().lower()
    clean_ip = (client_ip or "127.0.0.1").strip()
    key = (clean_user, clean_ip)
    FAILED_LOGINS.pop(key, None)


def reset_all_rate_limits():
    """Reset all rate limit counters (for server restart / tests)."""
    FAILED_LOGINS.clear()
