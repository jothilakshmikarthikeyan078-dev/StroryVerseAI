"""Simple thread-safe sliding-window rate limiter for AI endpoints."""
from __future__ import annotations

from collections import defaultdict, deque
import threading
import time


class SlidingWindowRateLimiter:
    """Tracks per-key timestamps over a 60-second window."""

    def __init__(self, max_per_minute: int = 25) -> None:
        self.max_per_minute = max_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_per_minute:
                retry_after = max(1, int(60 - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0
