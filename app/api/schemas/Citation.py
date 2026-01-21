from __future__ import annotations
from pydantic import BaseModel


class Citation(BaseModel):
    """
    출처 단위.
    - 최소 구현: 문서명(source) / page / snippet(optional)
    """
    source: str
    page: int | None = None
    snippet: str | None = None
