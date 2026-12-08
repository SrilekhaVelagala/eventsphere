"""Centralized 30-second in-memory TTL cache and cross-service invalidation helpers."""
import threading
import time
from typing import Any, Callable, Dict, Tuple

CACHE_TTL_SECONDS = 30.0

_TICKET_SEQ_LOCK = threading.Lock()
_TICKET_SEQ_BY_DB: Dict[str, int] = {}


def reset_ticket_seq_cache() -> None:
    """Clears in-memory ticket sequence counters (called on schema drop/recreate)."""
    with _TICKET_SEQ_LOCK:
        _TICKET_SEQ_BY_DB.clear()


class TTLCache:
    """Thread-safe in-memory 30-second TTL cache with single-flight miss coalescing."""

    def __init__(self, ttl_seconds: float = CACHE_TTL_SECONDS):
        self.ttl_seconds = ttl_seconds
        self._store: Dict[Any, Tuple[float, Any]] = {}
        self._lock = threading.Lock()
        self._inflight: Dict[Any, threading.Event] = {}

    def get(self, key: Any) -> Any:
        now = time.time()
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                return None
            ts, value = entry
            if now - ts < self.ttl_seconds:
                return value
            self._store.pop(key, None)
            return None

    def set(self, key: Any, value: Any) -> None:
        with self._lock:
            self._store[key] = (time.time(), value)

    def get_or_compute(self, key: Any, compute_fn: Callable[[], Any]) -> Any:
        """
        Returns cached value or coordinates concurrent misses so only one thread
        computes a key at a time (prevents cache stampedes under concurrency).
        """
        while True:
            event_to_wait = None
            is_leader = False
            with self._lock:
                entry = self._store.get(key)
                if entry is not None:
                    ts, value = entry
                    if time.time() - ts < self.ttl_seconds:
                        return value
                    self._store.pop(key, None)
                existing_evt = self._inflight.get(key)
                if existing_evt is None:
                    existing_evt = threading.Event()
                    self._inflight[key] = existing_evt
                    is_leader = True
                else:
                    event_to_wait = existing_evt

            if is_leader:
                try:
                    value = compute_fn()
                    with self._lock:
                        self._store[key] = (time.time(), value)
                    return value
                finally:
                    with self._lock:
                        self._inflight.pop(key, None)
                    existing_evt.set()
            else:
                event_to_wait.wait(timeout=5.0)
                cached = self.get(key)
                if cached is not None:
                    return cached

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def clear_matching(self, predicate: Callable[[Any], bool]) -> None:
        with self._lock:
            keys = [k for k in self._store.keys() if predicate(k)]
            for k in keys:
                self._store.pop(k, None)


def invalidate_all_read_caches() -> None:
    """Clears analytics, optimization, and forecast 30-second read caches on writes."""
    try:
        from services.analytics_service import clear_analytics_cache
        clear_analytics_cache()
    except Exception:
        pass
    try:
        from services.optimization_service import clear_optimization_cache
        clear_optimization_cache()
    except Exception:
        pass
    try:
        from services.forecast_service import clear_forecast_cache
        clear_forecast_cache()
    except Exception:
        pass


def invalidate_attendee_write_caches(include_check_in: bool = False) -> None:
    """
    Invalidates caches affected by attendee registration, cancellation, or check-in.
    Upcoming attendee registrations/cancellations cannot alter historical Completed-event
    regression series in forecast summary/attendance/resources, so only fc_events is cleared
    unless check-in occurred.
    """
    try:
        from services.analytics_service import clear_analytics_cache
        clear_analytics_cache()
    except Exception:
        pass
    try:
        from services.optimization_service import clear_optimization_attendee_cache
        clear_optimization_attendee_cache()
    except Exception:
        pass
    try:
        from services.forecast_service import clear_forecast_cache, clear_forecast_events_cache
        if include_check_in:
            clear_forecast_cache()
        else:
            clear_forecast_events_cache()
    except Exception:
        pass
