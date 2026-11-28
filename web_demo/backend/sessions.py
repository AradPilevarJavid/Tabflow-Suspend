"""In-memory directory with bounded live sessions and per-session locks."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Lock
from uuid import uuid4

from tabflow.session import Session


class SessionCapacity(Exception):
    """The directory has reached its live-session limit."""


class SessionMissing(Exception):
    """A session ID is unknown or has expired."""


class CommandLimit(Exception):
    """The session has reached its lifetime command limit."""


@dataclass(slots=True)
class _Entry:
    session: Session
    last_used: float
    lock: Lock = field(default_factory=Lock)
    leases: int = 0
    commands: int = 0


class SessionStore:
    def __init__(
        self, ttl_seconds: float, max_sessions: int, clock: Callable[[], float], *,
        max_commands: int = 1000,
    ) -> None:
        if ttl_seconds <= 0 or max_sessions <= 0 or max_commands <= 0:
            raise ValueError("session TTL, capacity and command limit must be positive")
        self._ttl = ttl_seconds
        self._capacity = max_sessions
        self._max_commands = max_commands
        self._clock = clock
        self._sessions: dict[str, _Entry] = {}
        self._lock = Lock()

    def create(self) -> tuple[str, Session]:
        with self._lock:
            now = self._clock()
            self._expire(now)
            if len(self._sessions) >= self._capacity:
                raise SessionCapacity()
            session_id = str(uuid4())
            while session_id in self._sessions:
                session_id = str(uuid4())
            session = Session("binary")
            self._sessions[session_id] = _Entry(session, now)
            return session_id, session

    @contextmanager
    def lease(self, session_id: str, *, for_command: bool = False) -> Iterator[Session]:
        with self._lock:
            self._expire(self._clock())
            entry = self._sessions.get(session_id)
            if entry is None:
                raise SessionMissing()
            # Pin the record before blocking on its lock so expiry cannot
            # discard a session with pending or running work.
            entry.leases += 1
        try:
            with entry.lock:
                if for_command and not entry.session.ended:
                    if entry.commands >= self._max_commands:
                        raise CommandLimit()
                    entry.commands += 1
                yield entry.session
        finally:
            with self._lock:
                entry.last_used = self._clock()
                entry.leases -= 1

    def _expire(self, now: float) -> None:
        expired = [
            session_id
            for session_id, entry in self._sessions.items()
            if not entry.leases and now - entry.last_used >= self._ttl
        ]
        for session_id in expired:
            del self._sessions[session_id]
