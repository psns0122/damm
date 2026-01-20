from __future__ import annotations
from typing import Any, Dict, List
from pydantic import BaseModel

class AskRequest(BaseModel):
    session_id: str
    question: str

class AskResponse(BaseModel):
    ok: bool
    answer: str = ""
    routed_docs: List[str] = []
    sources: List[Dict[str, Any]] = []
    verified: bool = False
    verify_reason: str = ""
    debug_steps: List[Dict[str, Any]] = []
