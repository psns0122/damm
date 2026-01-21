from __future__ import annotations


class IntentClassifier:
    """
    Thin Slice용 intent 분류기(룰 기반).
    - 정책/규정 질문이면 policy
    - 계산 키워드면 calc
    - 웹/뉴스 키워드면 web
    - 애매하면 unknown
    """

    def classify(self, message: str) -> str:
        q = (message or "").strip()

        policyWords = ["규정", "정책", "복리후생", "출장", "법인카드", "보안", "숙소", "시차출퇴근", "취업규칙", "교육"]
        calcWords = ["월급", "연봉", "세후", "세전", "급여", "실수령", "공제", "4대보험", "퇴직금"]
        webWords = ["뉴스", "기사", "요약", "검색", "최신", "오늘의"]

        hasPolicy = any(w in q for w in policyWords)
        hasCalc = any(w in q for w in calcWords)

        if hasPolicy and hasCalc:
            return "multi"
        if hasCalc:
            return "calc"
        if hasPolicy:
            return "policy"
        return "unknown"
