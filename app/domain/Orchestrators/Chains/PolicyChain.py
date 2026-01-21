from __future__ import annotations

from app.api.schemas.ChatResponse import ChatResponse
from app.api.schemas.Citation import Citation
from app.domain.Services.Rag.RagService import RagService
from app.domain.Tools.RagRouteTool import RagRouteTool
from app.domain.Tools.RagRetrieveTool import RagRetrieveTool
from app.domain.Tools.VerifyTool import VerifyTool
from app.core.Config import settings
from langchain_google_genai import ChatGoogleGenerativeAI


class PolicyChain:
    """
    유형1 체인 (최소 구현)
    - RagService로 context/citations 만든다
    - LLM으로 답변 생성
    - VerifyTool로 품질 검사(통과 못하면 '근거 부족' 안내)
    """

    def __init__(self):
        self._ragService = RagService()
        self._routeTool = RagRouteTool(self._ragService)
        self._retrieveTool = RagRetrieveTool(self._ragService)
        self._verifyTool = VerifyTool(minSources=settings.MIN_SOURCES, minContextChars=settings.MIN_CONTEXT_CHARS)

        self._llm = ChatGoogleGenerativeAI(
            model=settings.GEMINI_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
        )

        self._systemPrompt = (
            "너는 주식회사 '브릭(BRIQUE)'의 사내 규정 챗봇이다.\n"
            "- 답변은 반드시 제공된 [참고자료] 근거 기반으로 작성한다.\n"
            "- 근거가 부족하면 '근거를 찾지 못했다'고 말하고 추가 질문을 요청한다.\n"
            "- 답변은 한국어로 공손하게, 가능한 250~350자 내외로.\n"
        )

    async def run(self, sessionId: str, message: str, debug: bool) -> ChatResponse:
        # 1) RAG: context + citations
        await self._ragService.ingestIfNeeded()

        routeOut = self._routeTool.run(message)
        contextPack = await self._retrieveTool.run(message, routeOut.docIds)

        # 2) 검증: 컨텍스트가 너무 약하면 바로 실패 응답(Thin Slice)
        ok, reasons = self._verifyTool.verify(contextPack)
        if not ok:
            debugInfo = contextPack.debugInfo if debug else None
            if debug and debugInfo is not None:
                debugInfo = {**debugInfo, "verifyReasons": reasons}

            return ChatResponse(
                answer=(
                    "관련 규정 근거를 충분히 찾지 못했습니다. "
                    "질문에 포함된 대상(규정명/상황/금액/기간)을 조금 더 구체적으로 알려주시면 다시 확인해드릴게요."
                ),
                citations=[Citation(source=c.source, page=c.page, snippet=c.snippet) for c in contextPack.citations],
                intent="policy",
                debugInfo=debugInfo,
            )

        # 3) 답변 생성
        userPrompt = (
            "[참고자료]\n"
            f"{contextPack.context}\n\n"
            f"사용자 질문: {message}\n\n"
            "답변:"
        )

        ai = await self._ragService.invokeLlm(self._llm, self._systemPrompt, userPrompt)
        answer = (ai or "").strip()

        return ChatResponse(
            answer=answer,
            citations=[Citation(source=c.source, page=c.page, snippet=c.snippet) for c in contextPack.citations],
            intent="policy",
            debugInfo=(contextPack.debugInfo if debug else None),
        )
