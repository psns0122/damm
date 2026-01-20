from fastapi import APIRouter
from fastapi.responses import Response
import json

from app.domain.models.agent_models import AskRequest, AskResponse
from app.domain.services.interface.agent_service import service

router = APIRouter()

@router.post("/agent/ask", response_model=AskResponse)
async def ask(req: AskRequest):
    result = await service.ask(session_id=req.session_id, question=req.question)
    payload = json.dumps(result, ensure_ascii=False)
    return Response(
        content=payload,
        media_type="application/json; charset=utf-8",
    )

@router.get("/sources")
def sources():
    return service.list_sources()

@router.post("/ingest/rebuild")
def rebuild():
    return service.rebuild()