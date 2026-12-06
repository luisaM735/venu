"""Retention job (NFR-01; report §7.5 "Session & Privacy Manager", "Retention-job audit").

Runs every few minutes in the background and deletes anything that holds diner input
and is older than the retention window (24 h by default):
  - sessions (retry counts and result ids; no text, but they shouldn't pile up)
  - the translation cache (it keys on the menu text the diner typed or photographed)

Not touched, because they hold no diner data: the photo and description caches (keyed by
dish id, filled with public Wikipedia/Commons facts). Photos are never stored at all.

Each run is recorded (time and counts only, no content) so the privacy checklist can show
the job runs on schedule; /api/health reports the last run.
"""

import threading
import time
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Protocol


class Purgeable(Protocol):
    def purge(self, older_than: float) -> int: ...


@dataclass(frozen=True)
class RetentionRun:
    ran_at: str  # ISO time, UTC
    cutoff: str  # anything stored before this was deleted
    deleted: dict[str, int]


class RetentionJob:
    def __init__(self, targets: dict[str, Purgeable], retention_hours: float, interval_seconds: float) -> None:
        self._targets = targets
        self._window = retention_hours * 3600
        self._interval = interval_seconds
        self._runs: deque[RetentionRun] = deque(maxlen=50)  # audit trail of recent runs
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def run_once(self, now: float | None = None) -> RetentionRun:
        now = time.time() if now is None else now
        cutoff = now - self._window
        deleted = {name: target.purge(cutoff) for name, target in self._targets.items()}
        run = RetentionRun(
            ran_at=datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
            cutoff=datetime.fromtimestamp(cutoff, timezone.utc).isoformat(timespec="seconds"),
            deleted=deleted,
        )
        self._runs.append(run)
        return run

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.run_once()
            self._stop.wait(self._interval)

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="venu-retention", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None

    def status(self) -> dict:
        last = self._runs[-1] if self._runs else None
        return {
            "window_hours": self._window / 3600,
            "interval_minutes": self._interval / 60,
            "runs_recorded": len(self._runs),
            "last_run": asdict(last) if last else None,
        }
