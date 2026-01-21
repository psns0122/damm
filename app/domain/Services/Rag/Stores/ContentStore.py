from __future__ import annotations

from langchain_chroma import Chroma


class ContentStore:
    """
    본문 벡터스토어(child 청크 검색용).
    """

    def __init__(self, chromaDir: str, collectionName: str, embeddings):
        self._vs = Chroma(
            collection_name=collectionName,
            persist_directory=chromaDir,
            embedding_function=embeddings,
        )

    def similaritySearchWithScore(self, query: str, k: int, docId: str | None = None):
        if docId:
            return self._vs.similarity_search_with_score(query, k, filter={"doc_id": docId})
        return self._vs.similarity_search_with_score(query, k)
