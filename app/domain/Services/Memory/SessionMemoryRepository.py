from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SessionState:
    lastIntent: str | None = None
    lastAnnualGross: int | None = None
    lastMonthlyGross: int | None = None


class SessionMemoryRepository:
    """
    Thin Slice용 인메모리 세션 저장소.
    - 서버 재시작하면 날아가도 OK
    """

    def __init__(self):
        self._store: dict[str, SessionState] = {}

    def get(self, sessionId: str) -> SessionState:
        if sessionId not in self._store:
            self._store[sessionId] = SessionState()
        return self._store[sessionId]

    def put(self, sessionId: str, state: SessionState) -> None:
        self._store[sessionId] = state
