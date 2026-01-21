from __future__ import annotations

from pydantic import BaseModel
from app.api.schemas.ChatResponse import ChatResponse
from app.api.schemas.Citation import Citation


class MergeInput(BaseModel):
    originalQuestion: str
    subAnswers: list[ChatResponse]


class MergeAnswerTool:
    """
    복수 응답 병합 Tool (최소 구현)
    - 답변은 섹션으로 합치고
    - citations는 합쳐서 중복 제거(단순)
    """

    def run(self, inp: MergeInput) -> ChatResponse:
        lines: list[str] = []
        citations: list[Citation] = []
        seen = set()

        for i, resp in enumerate(inp.subAnswers, start=1):
            title = resp.intent or f"part{i}"
            lines.append(f"### {i}) {title}")
            lines.append(resp.answer.strip() if resp.answer else "(답변 없음)")
            lines.append("")

            for c in (resp.citations or []):
                key = (c.source, c.page, c.snippet)
                if key not in seen:
                    seen.add(key)
                    citations.append(c)

        mergedText = "\n".join(lines).strip() if lines else "처리할 질문을 찾지 못했습니다."

        # intent는 multi로 고정
        return ChatResponse(
            answer=mergedText,
            citations=citations,
            intent="multi",
            debugInfo=None,
        )
