from __future__ import annotations

import re
from app.api.schemas.ChatResponse import ChatResponse
from app.domain.Tools.SalaryCalcTool import SalaryCalcTool, SalaryCalcInput
from app.core.Constants import INTENT_CALC


class CalculatorChain:
    """
    유형2 체인(최소 구현)
    - 메시지에서 월/연 세전 숫자 추출
    - SalaryCalcTool 실행
    - followUpQuestion 있으면 그대로 반환
    """

    def __init__(self):
        self._tool = SalaryCalcTool()

    def _parseMoney(self, text: str) -> int | None:
        """
        단순 파서 개선판
        - '350만원' -> 3,500,000
        - '5000만' -> 50,000,000
        - '연봉 5000' -> (단위 없으면 만원으로 가정) -> 50,000,000
        - '3500000' -> 3,500,000
        """
        t = (text or "").replace(",", "").replace(" ", "")

        import re

        # 1) 숫자 + 단위
        m = re.search(r"(\d+)(억원|천만원|만원|만|원)?", t)
        if not m:
            return None

        n = int(m.group(1))
        unit = m.group(2) or ""

        if unit in ["만원", "만"]:
            return n * 10000
        if unit == "천만원":
            return n * 10000000
        if unit == "억원":
            return n * 100000000
        if unit == "원":
            return n

        # 2) 단위가 없으면(핵심): 연봉/월급 컨텍스트면 만원으로 간주
        # - 연봉 5000 => 5000만원
        # - 월급 350 => 350만원 같은 케이스도 커버
        if ("연봉" in t or "월급" in t or "세전" in t or "세후" in t or "실수령" in t):
            # 사람이 숫자만 쓰는 경우 대부분 '만원 단위'라 가정
            # 단, 이미 원 단위처럼 큰 숫자면 그대로 둠(예: 50000000)
            if n < 1000000:
                return n * 10000

        # 3) 그냥 숫자면 그대로(원 단위로 간주)
        return n

    def run(self, sessionId: str, message: str, debug: bool) -> ChatResponse:
        text = message or ""

        # 월/연 판별(최소)
        isAnnual = "연봉" in text
        money = self._parseMoney(text)

        if isAnnual and money:
            inp = SalaryCalcInput(annualGross=money, monthlyGross=None)
        elif money:
            inp = SalaryCalcInput(monthlyGross=money, annualGross=None)
        else:
            inp = SalaryCalcInput(monthlyGross=None, annualGross=None)

        # 우선순위: 연봉 키워드가 있으면 '연봉'으로만 처리
        if isAnnual and money:
            inp = SalaryCalcInput(annualGross=money, monthlyGross=None)
        elif money:
            # 월급 키워드거나, 아무 키워드 없으면 기본은 월로 처리
            inp = SalaryCalcInput(monthlyGross=money, annualGross=None)
        else:
            inp = SalaryCalcInput(monthlyGross=None, annualGross=None)

        result = self._tool.run(inp)

        if not result.ok:
            return ChatResponse(
                answer=result.followUpQuestion or "추가 정보가 필요합니다.",
                citations=[],
                intent=INTENT_CALC,
                debugInfo={"parsed": inp.model_dump()} if debug else None,
            )

        return ChatResponse(
            answer=result.summary or "계산 결과를 만들지 못했습니다.",
            citations=[],
            intent=INTENT_CALC,
            debugInfo={"parsed": inp.model_dump(), "details": result.details} if debug else None,
        )
