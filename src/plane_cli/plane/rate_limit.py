from __future__ import annotations

import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, max_requests: int = 60, window_seconds: float = 60.0) -> None:
        if max_requests <= 0:
            raise ValueError("max_requests must be positive")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")

        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._timestamps: deque[float] = deque()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        while True:
            with self._lock:
                now = time.monotonic()
                self._evict_old(now)
                if len(self._timestamps) < self._max_requests:
                    self._timestamps.append(now)
                    return

                oldest = self._timestamps[0]
                sleep_for = self._window_seconds - (now - oldest)

            if sleep_for > 0:
                time.sleep(sleep_for)
            else:
                time.sleep(0)

    def _evict_old(self, now: float) -> None:
        threshold = now - self._window_seconds
        while self._timestamps and self._timestamps[0] <= threshold:
            self._timestamps.popleft()
