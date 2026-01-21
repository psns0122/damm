from __future__ import annotations

from pydantic import BaseModel
from app.domain.Services.Rag.RagService import RagService
from app.domain.Services.Rag.RagContextPack import RagContextPack


class RagRetrieveInput(BaseModel):
    query: str
    docIds: list[str] = []


class RagRetrieveTool:
    """
    본문 스토어 검색 + parent 복원 Tool.
    - query + docIds → RagContextPack(context + citations + debugInfo)
    """

    def __init__(self, ragService: RagService):
        self._ragService = ragService

    async def run(self, query: str, docIds: list[str]) -> RagContextPack:
        return await self._ragService.retrieveContextPack(query=query, docIds=docIds)
