import os
from datetime import datetime, date, timedelta


def get_day_offset() -> int:
    try:
        return int(os.environ.get("APP_DAY_OFFSET", "0"))
    except ValueError:
        return 0


def now() -> datetime:
    """Returns local naive datetime adjusted by APP_DAY_OFFSET days."""
    return datetime.now() + timedelta(days=get_day_offset())


def today() -> date:
    """Returns local naive date adjusted by APP_DAY_OFFSET days."""
    return now().date()
