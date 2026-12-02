"""Minimal in-memory session state for the retry loop.

Slice 1 keeps only a failure counter and the result ids shown in each session.
It stores no photo or personal data. The full Session & Privacy Manager with
retention-based deletion (NFR-01) arrives in a later slice.
"""

from dataclasses import dataclass, field
from threading import Lock


@dataclass
class SessionState:
    failures: int = 0
    result_ids: set[str] = field(default_factory=set)
    closed: bool = False  # True after accept or fallback


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionState] = {}
        self._lock = Lock()

    def get(self, session_id: str) -> SessionState:
        with self._lock:
            return self._sessions.setdefault(session_id, SessionState())

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()


store = SessionStore()
