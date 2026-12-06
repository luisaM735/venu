"""Per-visitor usage cap for the lookup endpoints (protects the API credit on a public link).

Counts lookups per visitor in a sliding window (default 30 per 10 minutes). The visitor
key is their IP address, held in memory only while it has lookups inside the window and
never written to disk or logs (NFR-02). A capped request doesn't use up a retry.

Behind a proxy (Render), the IP comes from the X-Forwarded-For header that uvicorn reads
with --proxy-headers. A visitor could fake that header, so this is a soft cap; the hard
limit is the spending limit set on the API key in the Claude Console.
"""

import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float = 600.0) -> None:
        self.limit = limit  # 0 = no cap
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._calls = 0

    def allow(self, key: str, now: float | None = None) -> bool:
        if self.limit <= 0:
            return True
        now = time.monotonic() if now is None else now
        cutoff = now - self.window
        with self._lock:
            self._calls += 1
            if self._calls % 200 == 0:
                self._sweep(cutoff)
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True

    def retry_after(self, key: str, now: float | None = None) -> int:
        now = time.monotonic() if now is None else now
        with self._lock:
            hits = self._hits.get(key)
            return max(1, int(hits[0] + self.window - now) + 1) if hits else 1

    def _sweep(self, cutoff: float) -> None:
        """Forget visitors with no lookups left in the window, so their IPs aren't kept."""
        for key in [k for k, h in self._hits.items() if not h or h[-1] <= cutoff]:
            del self._hits[key]

    def __len__(self) -> int:
        with self._lock:
            return len(self._hits)
