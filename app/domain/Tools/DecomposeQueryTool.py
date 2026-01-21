from __future__ import annotations

import json
from pydantic import BaseModel, Field
from langchain_google_genai import ChatGoogleGenerativeAI


class DecomposeResult(BaseModel):
    subQueries: list[str] = Field(default_factory=list)
    rationale: str | None = None


class DecomposeQueryTool:
    """
    복합 질문 분해 Tool (LLM 기반)
    - 입력 질문을 1~3개의 독립 질문으로 분해
    - 반드시 JSON으로만 출력하도록 강제
    """

    def __init__(self, llm: ChatGoogleGenerativeAI):
        self._llm = llm

        self._system = (
            "너는 사용자 질문을 '서로 독립적으로 처리 가능한 하위 질문들'로 분해하는 도우미다.\n"
            "규칙:\n"
            "1) 하위 질문은 최대 3개.\n"
            "2) 각 하위 질문은 한 문장으로, 원 질문의 핵심 의도를 보존.\n"
            "3) 계산/규정/웹 등 서로 다른 유형이면 각각 분리.\n"
            "4) 출력은 반드시 JSON만. 다른 텍스트 금지.\n"
            '출력 스키마: {"subQueries":["...","..."], "rationale":"..."}\n'
        )

    async def run(self, message: str) -> DecomposeResult:
        user = (
            f"사용자 질문:\n{message}\n\n"
            "JSON으로만 출력해."
        )

        resp = await self._llm.ainvoke(
            [
                ("system", self._system),
                ("user", user),
            ]
        )

        text = (resp.content or "").strip()

        # 안전 파싱: JSON 부분만 뽑기
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            # LLM이 규칙을 어겼을 때 fallback: 질문 전체를 하나로 취급
            return DecomposeResult(subQueries=[message], rationale="fallback:no_json")

        try:
            data = json.loads(text[start : end + 1])
            sub = data.get("subQueries") or []
            sub = [s.strip() for s in sub if isinstance(s, str) and s.strip()]
            if not sub:
                sub = [message]
            if len(sub) > 3:
                sub = sub[:3]
            return DecomposeResult(subQueries=sub, rationale=data.get("rationale"))
        except Exception:
            return DecomposeResult(subQueries=[message], rationale="fallback:json_parse_error")
