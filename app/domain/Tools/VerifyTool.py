from __future__ import annotations

from app.domain.Services.Rag.RagContextPack import RagContextPack


class VerifyTool:
    """
    결과 품질/목적 달성 판정.
    - Thin Slice: 근거 수 + 문맥 길이만 본다.
    """

    def __init__(self, minSources: int, minContextChars: int):
        self._minSources = minSources
        self._minContextChars = minContextChars

    def verify(self, pack: RagContextPack) -> tuple[bool, list[str]]:
        reasons: list[str] = []

        if len(pack.citations) < self._minSources:
            reasons.append(f"citations 부족({len(pack.citations)} < {self._minSources})")

        if len(pack.context or "") < self._minContextChars:
            reasons.append(f"context 길이 부족({len(pack.context or '')} < {self._minContextChars})")

        return (len(reasons) == 0), reasons
