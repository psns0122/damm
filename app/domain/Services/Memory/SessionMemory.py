from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SessionState:
    lastIntent: str | None = None
    slots: dict[str, Any] = field(default_factory=dict)
    # 필요하면 대화 히스토리도 여기 넣을 수 있는데, 이번 슬라이스는 슬롯만으로 충분


class SessionMemory:
    """
    Thin Slice용 인메모리 세션 저장소
    - 모든 분기에서 동일하게 사용
    """

    def __init__(self):
        self._store: dict[str, SessionState] = {}

    def get(self, sessionId: str) -> SessionState:
        if sessionId not in self._store:
            self._store[sessionId] = SessionState()
        return self._store[sessionId]

    def put(self, sessionId: str, state: SessionState) -> None:
        self._store[sessionId] = state
