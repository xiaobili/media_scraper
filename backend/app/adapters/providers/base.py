from __future__ import annotations

import threading
import time

HttpParam = str | int | float | bool | None


class IntervalRateLimiter:
    """Serialize calls so that at most one starts per interval."""

    def __init__(self, interval_seconds: float) -> None:
        self._interval = interval_seconds
        self._last = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        if self._interval <= 0:
            return
        with self._lock:
            now = time.monotonic()
            delay = self._last + self._interval - now
            if delay > 0:
                time.sleep(delay)
            self._last = time.monotonic()


def retry_delay(attempt: int) -> float:
    return float(min(0.25 * (2**attempt), 2.0))
