from __future__ import annotations

from pydantic import BaseModel, Field


class SalaryCalcInput(BaseModel):
    # 입력: 둘 중 하나는 있어야 함
    monthlyGross: int | None = Field(default=None, ge=0, description="월 세전(원)")
    annualGross: int | None = Field(default=None, ge=0, description="연 세전(원)")

    # 옵션
    deductionKnown: int | None = Field(default=None, ge=0, description="월 공제액 합계(원) - 알면 정확 계산")
    includeBonus: bool = Field(default=False, description="상여 포함 여부(최소 구현에서는 안내만)")


class SalaryCalcResult(BaseModel):
    ok: bool
    followUpQuestion: str | None = None
    summary: str | None = None
    details: dict | None = None


class SalaryCalcTool:
    """
    월급/연봉 계산 Tool (최소 구현)
    - 월세전 또는 연세전이 없으면 추가질문
    - 공제액을 알면 정확한 세후 제공
    - 공제액 없으면 '대략'만 제공(가정 명시)
    """

    def run(self, data: SalaryCalcInput) -> SalaryCalcResult:
        monthlyGross = data.monthlyGross
        annualGross = data.annualGross

        # 1) 입력 부족 체크
        if monthlyGross is None and annualGross is None:
            return SalaryCalcResult(
                ok=False,
                followUpQuestion="월 세전 금액(원) 또는 연 세전 금액(원) 중 하나를 알려주세요. 예: '월 세전 350만원' 또는 '연봉 5,000만원'",
            )

        # 2) 월 세전으로 통일
        if monthlyGross is None and annualGross is not None:
            monthlyGross = int(annualGross // 12)

        # 3) 세후 계산
        if data.deductionKnown is not None:
            net = max(0, monthlyGross - data.deductionKnown)
            summary = f"월 세전 {monthlyGross:,}원 기준, 공제액 {data.deductionKnown:,}원을 적용하면 월 실수령액은 약 {net:,}원입니다."
            details = {
                "monthlyGross": monthlyGross,
                "monthlyDeduction": data.deductionKnown,
                "monthlyNet": net,
                "note": "공제액(세금+4대보험 등)을 사용자가 제공한 값으로 계산했습니다.",
            }
            return SalaryCalcResult(ok=True, summary=summary, details=details)

        # 공제액 모르면: 대략치(가정) — 너무 단정하지 말기
        # 한국 급여는 개인/부양/공제/지자체세 등으로 변동 커서 '대략 8~12%' 정도 안내
        low = int(monthlyGross * 0.88)
        high = int(monthlyGross * 0.92)

        summary = (
            f"월 세전 {monthlyGross:,}원 기준, 공제액을 모르면 월 실수령액은 보통 대략 {low:,}원 ~ {high:,}원 범위로 추정됩니다.\n"
            f"정확히 계산하려면 월 공제액(세금+4대보험 합계)을 알려주세요."
        )
        details = {
            "monthlyGross": monthlyGross,
            "estimatedNetRange": [low, high],
            "assumption": "개인별 공제 조건에 따라 변동이 커서 대략 범위로만 안내",
        }
        return SalaryCalcResult(ok=True, summary=summary, details=details)
