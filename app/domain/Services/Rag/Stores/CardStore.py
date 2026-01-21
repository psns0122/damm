from __future__ import annotations

import glob
import json
import os
from typing import Any

from langchain_chroma import Chroma
from langchain_core.documents import Document


class CardStore:
    """
    카드 벡터스토어:
    - meta 폴더의 *.txt/*.json (JSON 형태)을 읽어서 title/description/keywords/expected_q를 임베딩
    - Thin Slice: doc_id 매칭이 완벽하지 않아도 작동(라우팅은 보조 신호)
    """

    def __init__(self, metaDir: str, chromaDir: str, collectionName: str, embeddings):
        self._metaDir = metaDir
        self._vs = Chroma(
            collection_name=collectionName,
            persist_directory=chromaDir,
            embedding_function=embeddings,
        )

    def loadCardDocuments(self) -> list[Document]:
        files = []
        files.extend(glob.glob(os.path.join(self._metaDir, "*.txt")))
        files.extend(glob.glob(os.path.join(self._metaDir, "*.json")))

        docs: list[Document] = []
        for fp in files:
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data: dict[str, Any] = json.load(f)
            except Exception:
                continue

            title = (data.get("title") or "").strip()
            desc = (data.get("description") or "").strip()
            expected = data.get("expected_q") or []
            keywords = data.get("keywords") or []

            # doc_id: meta에 있으면 사용, 없으면 파일명 기반
            docId = (data.get("doc_id") or os.path.splitext(os.path.basename(fp))[0]).strip()

            text = (
                f"[Title]\n{title}\n\n"
                f"[Description]\n{desc}\n\n"
                f"[Expected Questions]\n- " + "\n- ".join([str(x).strip() for x in expected[:15] if str(x).strip()]) + "\n\n"
                f"[Keywords]\n" + ", ".join([str(x).strip() for x in keywords[:30] if str(x).strip()])
            )

            docs.append(
                Document(
                    page_content=text,
                    metadata={
                        "doc_id": docId,
                        "title": title,
                    },
                )
            )

        return docs

    def addDocuments(self, docs: list[Document]) -> None:
        if docs:
            self._vs.add_documents(docs)

    def searchDocIds(self, query: str, k: int) -> list[str]:
        hits = self._vs.similarity_search_with_score(query, k)
        scored: list[tuple[str, float]] = []
        for doc, score in hits:
            md = doc.metadata or {}
            did = (md.get("doc_id") or "").strip()
            if did:
                scored.append((did, float(score)))

        scored.sort(key=lambda x: x[1])
        out: list[str] = []
        seen = set()
        for did, _ in scored:
            if did not in seen:
                seen.add(did)
                out.append(did)
        return out
