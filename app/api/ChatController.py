from __future__ import annotations

from fastapi import APIRouter, HTTPException
from app.api.schemas.ChatRequest import ChatRequest
from app.api.schemas.ChatResponse import ChatResponse
from app.domain.Orchestrators.ChatOrchestrator import ChatOrchestrator

router = APIRouter()

orchestrator = ChatOrchestrator()

@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    """
    HTTP 레이어는 입출력만 담당.
    비즈니스 로직은 ChatOrchestrator로 위임.
    """
    try:
        return await orchestrator.handleChat(req)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
