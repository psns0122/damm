from __future__ import annotations
from pydantic import BaseModel
from app.api.schemas.Citation import Citation


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation] = []
    intent: str = "policy"
    debugInfo: dict | None = None
