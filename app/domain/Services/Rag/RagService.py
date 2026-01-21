from __future__ import annotations

import asyncio
import hashlib
import os
from typing import Any

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.document_loaders import DirectoryLoader, PyPDFLoader

from app.core.Config import settings
from app.domain.Services.Rag.RagContextPack import RagContextPack
from app.domain.Services.Rag.Parsing.CitationBuilder import CitationBuilder
from app.domain.Services.Rag.Stores.CardStore import CardStore
from app.domain.Services.Rag.Stores.ContentStore import ContentStore
from app.domain.Services.Rag.Stores.ParentStore import ParentStore


class RagService:
    """
    B안 핵심을 ‘서비스’로 이식한 최소 구현.
    - route: 카드 스토어로 doc 후보를 뽑는다(보조)
    - retrieve: content 스토어에서 child 검색 → parent 복원 → context/citations 생성
    - ingest: 최초 1회(마커 파일)만 수행
    """

    def __init__(self):
        self._lock = asyncio.Lock()

        self._childSplitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHILD_CHUNK_SIZE,
            chunk_overlap=settings.CHILD_CHUNK_OVERLAP,
            length_function=len,
        )
        self._parentSplitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.PARENT_CHUNK_SIZE,
            chunk_overlap=settings.PARENT_CHUNK_OVERLAP,
            length_function=len,
        )

        # 임베딩(로컬)
        self._embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

        # stores
        self._cardStore = CardStore(settings.META_DIR, settings.CHROMA_DIR, settings.COLL_CARDS, self._embeddings)
        self._contentStore = ContentStore(settings.CHROMA_DIR, settings.COLL_CONTENT, self._embeddings)

        # parent store
        self._parentStorePath = os.path.join(settings.CHROMA_DIR, "parent_store.json")
        self._parentStore = ParentStore(self._parentStorePath)

        self._citationBuilder = CitationBuilder()

        # ingest marker
        self._cardMark = os.path.join(settings.CHROMA_DIR, ".card_ingested")
        self._contentMark = os.path.join(settings.CHROMA_DIR, ".content_ingested")

    def _mark(self, path: str) -> None:
        os.makedirs(settings.CHROMA_DIR, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("ok")

    def _marked(self, path: str) -> bool:
        return os.path.exists(path)

    def _hash(self, s: str) -> str:
        return hashlib.sha1(s.encode("utf-8")).hexdigest()

    def _makeParentId(self, docId: str, contentSource: str, parentText: str) -> str:
        return self._hash(f"{docId}|{contentSource}|{parentText}")

    async def ingestIfNeeded(self) -> None:
        """
        최초 1회만 ingest.
        - meta -> card vector
        - pdf -> parent/child -> content vector + parentStore json
        """
        async with self._lock:
            needCards = not self._marked(self._cardMark)
            needContent = not self._marked(self._contentMark)

            if not needCards and not needContent:
                return

            # 1) cards
            if needCards:
                cardDocs = self._cardStore.loadCardDocuments()
                await asyncio.to_thread(self._cardStore.addDocuments, cardDocs)
                self._mark(self._cardMark)

            # 2) content (PDF)
            if needContent:
                # PDF 로드: settings.CONTENT_DIR 아래의 모든 pdf
                loader = DirectoryLoader(
                    settings.CONTENT_DIR,
                    glob="**/*.pdf",
                    loader_cls=PyPDFLoader,
                )
                pdfDocs = loader.load()

                childDocs: list[Document] = []

                for d in pdfDocs:
                    src = (d.metadata.get("source") or "").replace("\\", "/")
                    try:
                        rel = os.path.relpath(src, settings.DATA_DIR).replace("\\", "/")
                    except Exception:
                        rel = src

                    # docId: 최소 구현은 pdf 파일명 기반
                    base = os.path.splitext(os.path.basename(rel))[0]
                    docId = base.strip()

                    parents = self._parentSplitter.split_text(d.page_content)
                    for ptxt in parents:
                        parentId = self._makeParentId(docId, rel, ptxt)
                        self._parentStore.putParent(
                            docId,
                            parentId,
                            {
                                "doc_id": docId,
                                "source": rel,
                                "page": d.metadata.get("page", None),
                                "text": ptxt,
                            },
                        )

                        childs = self._childSplitter.split_text(ptxt)
                        for ci, ctxt in enumerate(childs):
                            childDocs.append(
                                Document(
                                    page_content=ctxt,
                                    metadata={
                                        "doc_id": docId,
                                        "source": rel,
                                        "page": d.metadata.get("page", None),
                                        "parent_id": parentId,
                                        "child_index": ci,
                                    },
                                )
                            )

                if childDocs:
                    await asyncio.to_thread(self._contentStore._vs.add_documents, childDocs)  # Thin Slice: 내부 접근
                self._parentStore.save()
                self._mark(self._contentMark)

    def routeDocIds(self, query: str) -> list[str]:
        # ingest는 호출자가 먼저 하게 두거나, 여기서 보장해도 됨
        docIds = self._cardStore.searchDocIds(query, settings.ROUTE_K_CARDS)[: settings.ROUTE_DOC_LIMIT]
        return docIds

    async def retrieveContextPack(self, query: str, docIds: list[str]) -> RagContextPack:
        # 1) doc filter 우선 검색
        childHits = []
        if docIds:
            perK = max(3, (settings.RETRIEVE_K // max(1, len(docIds))) + 6)
            for did in docIds:
                try:
                    hits = await asyncio.to_thread(self._contentStore.similaritySearchWithScore, query, perK, did)
                    childHits.extend(hits)
                except Exception:
                    continue

        # 2) fallback: 전체 검색
        if not childHits:
            childHits = await asyncio.to_thread(
                self._contentStore.similaritySearchWithScore, query, settings.RETRIEVE_K, None
            )

        childHits.sort(key=lambda x: x[1])

        # 3) parent 복원
        parentRecords = []
        seen = set()
        for doc, _score in childHits:
            md = doc.metadata or {}
            did = md.get("doc_id")
            pid = md.get("parent_id")
            if not did or not pid:
                continue

            key = f"{did}:{pid}"
            if key in seen:
                continue
            seen.add(key)

            rec = self._parentStore.getParent(did, pid)
            if rec:
                parentRecords.append(rec)
            if len(parentRecords) >= 20:
                break

        context = self._formatContextFromParents(parentRecords, settings.MAX_CONTEXT_CHARS)
        citations = [self._citationBuilder.buildFromParent(r) for r in parentRecords]

        debugInfo = {
            "routedDocIds": docIds,
            "hitCount": len(childHits),
            "parentCount": len(parentRecords),
            "contextChars": len(context),
        }
        return RagContextPack(context=context, citations=citations, debugInfo=debugInfo)

    async def buildContext(self, query: str) -> RagContextPack:
        await self.ingestIfNeeded()
        docIds = self.routeDocIds(query)
        return await self.retrieveContextPack(query=query, docIds=docIds)

    def _formatContextFromParents(self, parents: list[dict[str, Any]], maxChars: int) -> str:
        parts: list[str] = []
        total = 0
        for r in parents:
            head = f"[pdf | source={r.get('source','')}] "
            chunk = head + (r.get("text") or "")
            if total + len(chunk) > maxChars:
                break
            parts.append(chunk)
            total += len(chunk)
        return "\n\n".join(parts)

    async def invokeLlm(self, llm, systemPrompt: str, userPrompt: str) -> str:
        """
        LLM 호출은 여기서 통일(나중에 재시도/관측성 붙이기 쉬움)
        """
        # ChatGoogleGenerativeAI는 .invoke()가 동기이므로 thread로 감싼다
        from langchain_core.messages import SystemMessage, HumanMessage

        result = await asyncio.to_thread(
            llm.invoke,
            [SystemMessage(content=systemPrompt), HumanMessage(content=userPrompt)],
        )
        return (result.content or "").strip()
