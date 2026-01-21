from __future__ import annotations

from fastapi import APIRouter, HTTPException
from backend.dto.chatRequest import ChatRequest

# 서비스 인터페이스 사용
from backend.service.service.chatServiceContainer import service

router = APIRouter()

@router.post("/get-gemini")
async def get_gemini(req: ChatRequest):
    try:
        answer_text = await service.ask(req.sessionId, req.message)
        sources = service.list_sources()  # 지금은 빈 리스트/혹은 너 구현대로
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": answer_text}
                    ]
                }
            }
        ],
        "sources": sources
    }


@router.get("/sources")
def list_sources():
    try:
        src = service.list_sources()
        # Streamlit 코드는 f['name']을 기대하니까 dict 형태로 맞춤
        files = [{"name": x} if isinstance(x, str) else x for x in (src or [])]
        return {"files": files}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ingest/rebuild")
def rebuild():
    try:
        service.rebuild()
        return "rebuild ok"
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
