from __future__ import annotations

from pydantic import BaseModel
from app.domain.Services.Rag.RagService import RagService


class RagRouteInput(BaseModel):
    query: str


class RagRouteOutput(BaseModel):
    docIds: list[str]


class RagRouteTool:
    """
    카드 스토어 기반 문서 라우팅 Tool.
    - query → 후보 docIds
    """

    def __init__(self, ragService: RagService):
        self._ragService = ragService

    def run(self, query: str) -> RagRouteOutput:
        docIds = self._ragService.routeDocIds(query)
        return RagRouteOutput(docIds=docIds)
