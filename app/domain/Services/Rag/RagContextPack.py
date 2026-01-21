from __future__ import annotations
from dataclasses import dataclass
from typing import Any


@dataclass
class CitationItem:
    source: str
    page: int | None = None
    snippet: str | None = None


@dataclass
class RagContextPack:
    """
    LLM에 넣을 컨텍스트 + citations + debugInfo를 묶는다.
    """
    context: str
    citations: list[CitationItem]
    debugInfo: dict[str, Any] | None = None
