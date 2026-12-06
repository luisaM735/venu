"""In-memory session state for the retry loop (Session & Privacy Manager, NFR-01, NFR-02).

A session holds only a failure counter and the ids of results shown in it: no photo,
no menu text, nothing that identifies the diner. The session id is a random value the
phone makes per lookup. Sessions are deleted by the retention job (`retention.py`)
once they are older than the retention window.
"""

import time
from dataclasses import dataclass, field
from threading import Lock


@dataclass
class SessionState:
    failures: int = 0
    result_ids: set[str] = field(default_factory=set)
    closed: bool = False  # True after accept or fallback
    created: float = field(default_factory=time.time)


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionState] = {}
        self._lock = Lock()

    def get(self, session_id: str) -> SessionState:
        with self._lock:
            return self._sessions.setdefault(session_id, SessionState())

    def purge(self, older_than: float) -> int:
        """Delete sessions created before `older_than` (a Unix time). Returns how many."""
        with self._lock:
            old = [sid for sid, s in self._sessions.items() if s.created < older_than]
            for sid in old:
                del self._sessions[sid]
            return len(old)

    def __len__(self) -> int:
        with self._lock:
            return len(self._sessions)

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()


store = SessionStore()
