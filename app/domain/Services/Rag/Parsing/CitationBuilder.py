from __future__ import annotations

import os
from app.domain.Services.Rag.RagContextPack import CitationItem


class CitationBuilder:
    """
    Parent record -> CitationItem 변환
    """

    def buildFromParent(self, parentRecord: dict) -> CitationItem:
        src = parentRecord.get("source", "UNKNOWN_SOURCE")
        base = os.path.basename(src) if isinstance(src, str) else str(src)
        page = parentRecord.get("page", None)
        snippet = (parentRecord.get("text") or "").strip()
        snippet = snippet[:180] if snippet else None

        # page는 로더가 0-index일 수 있으니 UI용은 +1
        if isinstance(page, int):
            page = page + 1

        return CitationItem(source=base, page=page, snippet=snippet)
