from __future__ import annotations

import os
import shutil
import json
import threading
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.tools import tool
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableLambda, RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain.agents import create_agent
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma

from app.core.config import settings, PDF_DIR, META_DIR, VDB_DIR


# ============================================================
# 0) Utilities
# ============================================================

_index_lock = threading.Lock()
_cached_index = None


def _j(obj: Dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _try_json(s: str) -> Optional[dict]:
    try:
        return json.loads(s)
    except Exception:
        return None


def _read_text_file(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        with open(path, "r", encoding="cp949") as f:
            return f.read()


def _safe_mkdir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


# ============================================================
# 1) RAG Index (PDF + META TXT)
#   - meta_vs: "문서카드" 검색용 (제목/설명/예상질문/키워드)
#   - content_vs: 본문 청크 검색용
#
#   doc_id = PDF 파일명 (예: "AB12-BR_법인카드 ...pdf")
# ============================================================

class RagIndex:
    def __init__(self):
        # ✅ Embedding은 API 키가 반드시 들어가야 함 (3차에서도 그랬음)
        self.emb = GoogleGenerativeAIEmbeddings(
            model="text-embedding-004",
            google_api_key=settings.GOOGLE_API_KEY,
        )

        self.meta_vs = Chroma(
            collection_name="brique_meta",
            persist_directory=VDB_DIR,
            embedding_function=self.emb,
        )
        self.content_vs = Chroma(
            collection_name="brique_content",
            persist_directory=VDB_DIR,
            embedding_function=self.emb,
        )

    def reopen_vectorstores(self) -> None:
        """Windows 파일락 회피 + 핸들 갱신 (3차 스타일)"""
        self.meta_vs = Chroma(
            collection_name="brique_meta",
            persist_directory=VDB_DIR,
            embedding_function=self.emb,
        )
        self.content_vs = Chroma(
            collection_name="brique_content",
            persist_directory=VDB_DIR,
            embedding_function=self.emb,
        )

    @staticmethod
    def instance() -> "RagIndex":
        global _cached_index
        if _cached_index is not None:
            return _cached_index

        with _index_lock:
            if _cached_index is not None:
                return _cached_index

            idx = RagIndex()
            meta_count = idx.meta_vs._collection.count()
            content_count = idx.content_vs._collection.count()
            if meta_count == 0 or content_count == 0:
                idx.build_from_disk()

            _cached_index = idx
            return idx

    def build_from_disk(self) -> None:
        if not os.path.isdir(PDF_DIR):
            raise RuntimeError(f"PDF_DIR 경로가 없습니다: {PDF_DIR}")
        if not os.path.isdir(META_DIR):
            raise RuntimeError(f"META_DIR 경로가 없습니다: {META_DIR}")

        pdf_files = sorted([f for f in os.listdir(PDF_DIR) if f.lower().endswith(".pdf")])
        meta_files = sorted([f for f in os.listdir(META_DIR) if f.lower().endswith(".txt")])

        if not pdf_files:
            raise RuntimeError(f"PDF 파일이 없습니다. 경로 확인: {PDF_DIR}")
        if not meta_files:
            print(f"[WARN] META txt가 없습니다. 경로 확인: {META_DIR}")

        # --------------------
        # 1) META: 문서카드 구축
        #   - doc_id를 PDF 파일명 기반으로 매칭 시도
        #   - 매칭 실패해도 meta는 들어가지만, 라우팅 정확도 떨어질 수 있음
        # --------------------
        # 간단 매칭 규칙:
        #  - meta 파일명에서 "메타데이터" 제거하고
        #  - 그 문자열이 pdf 파일명에 포함되면 연결
        def guess_doc_id_from_meta(meta_fn: str) -> str:
            base = meta_fn.replace("메타데이터", "").replace(".txt", "").strip()
            base_low = base.lower()
            for pdf in pdf_files:
                if base_low and base_low in pdf.lower():
                    return pdf
            # 못 찾으면 빈 값 -> LLM rerank에서 source/snippet로만 판단
            return ""

        meta_texts: List[str] = []
        meta_metas: List[Dict[str, Any]] = []
        meta_ids: List[str] = []

        for fn in meta_files:
            path = os.path.join(META_DIR, fn)
            text = _read_text_file(path).strip()
            if not text:
                continue

            doc_id = guess_doc_id_from_meta(fn)
            meta_ids.append(f"meta::{fn}")
            meta_texts.append(text)
            meta_metas.append({
                "doc_type": "meta",
                "source": fn,
                "path": path,
                "doc_id": doc_id,  # ✅ 중요: 라우팅 결과를 본문 필터로 쓰기 위해
            })

        if meta_texts:
            self.meta_vs.add_texts(texts=meta_texts, metadatas=meta_metas, ids=meta_ids)

        # --------------------
        # 2) PDF 본문 청크 구축
        # --------------------
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=350,
            chunk_overlap=120,
            separators=["\n\n", "\n", " ", ""],
        )

        from pypdf import PdfReader

        content_texts: List[str] = []
        content_metas: List[Dict[str, Any]] = []
        content_ids: List[str] = []

        for pdf_fn in pdf_files:
            pdf_path = os.path.join(PDF_DIR, pdf_fn)
            reader = PdfReader(pdf_path)

            for page_idx, page in enumerate(reader.pages):
                raw = (page.extract_text() or "").strip()
                if not raw:
                    continue

                chunks = splitter.split_text(raw)
                for ci, chunk in enumerate(chunks):
                    _id = f"pdf::{pdf_fn}::p{page_idx}::c{ci}"
                    content_ids.append(_id)
                    content_texts.append(chunk)
                    content_metas.append({
                        "doc_type": "pdf",
                        "doc_id": pdf_fn,         # ✅ 본문 필터 키(가장 중요)
                        "source": pdf_fn,
                        "path": pdf_path,
                        "page": page_idx + 1,
                        "page_idx": page_idx,
                        "chunk_idx": ci,
                    })

        if not content_texts:
            raise RuntimeError("PDF에서 추출된 텍스트가 없습니다. (스캔 PDF면 OCR 필요)")

        self.content_vs.add_texts(texts=content_texts, metadatas=content_metas, ids=content_ids)

        print(f"[Ingest] meta={len(meta_texts)} / content_chunks={len(content_texts)} 저장 완료: {VDB_DIR}")

    # --------------------
    # Retrieval helpers
    # --------------------
    def meta_candidates(self, question: str, k: int = 6) -> List[Dict[str, Any]]:
        """메타 벡터검색으로 후보를 뽑아 구조화해서 반환"""
        hits = self.meta_vs.similarity_search(question, k=k)
        out: List[Dict[str, Any]] = []
        for d in hits:
            out.append({
                "doc_id": d.metadata.get("doc_id", "") or "",
                "meta_source": d.metadata.get("source", "") or "",
                "snippet": (d.page_content or "")[:900],
            })
        # 중복 제거( doc_id 우선, 없으면 meta_source로 )
        seen = set()
        uniq = []
        for c in out:
            key = c["doc_id"] or c["meta_source"]
            if key and key not in seen:
                seen.add(key)
                uniq.append(c)
        return uniq

    def search_pdf(self, question: str, doc_id: str, k: int = 6) -> Tuple[str, List[Dict[str, Any]]]:
        """선택된 doc_id(=pdf 파일명) 내부에서만 본문 검색"""
        # langchain-chroma의 filter 키워드는 버전에 따라 다를 수 있음 → try 2종
        hits = None
        try:
            hits = self.content_vs.similarity_search_with_relevance_scores(
                question, k=k, filter={"doc_id": doc_id}
            )
        except TypeError:
            # 일부 버전에서는 filter 대신 where를 쓰는 경우가 있음
            hits = self.content_vs.similarity_search_with_relevance_scores(
                question, k=k, where={"doc_id": doc_id}
            )

        sources: List[Dict[str, Any]] = []
        parts: List[str] = []
        for i, (doc, score) in enumerate(hits, start=1):
            m = doc.metadata
            sources.append({
                "rank": i,
                "source": m.get("source"),
                "page": m.get("page"),
                "score": round(float(score), 4),
            })
            parts.append(
                f"[{i}] {m.get('source')} p.{m.get('page')} (score={round(float(score), 4)})\n{doc.page_content}"
            )

        return "\n\n---\n\n".join(parts), sources

    def search_pdf_global(self, question: str, k: int = 6) -> Tuple[str, List[Dict[str, Any]]]:
        """fallback: 전체 pdf에서 검색"""
        hits = self.content_vs.similarity_search_with_relevance_scores(question, k=k)
        sources: List[Dict[str, Any]] = []
        parts: List[str] = []
        for i, (doc, score) in enumerate(hits, start=1):
            m = doc.metadata
            sources.append({
                "rank": i,
                "source": m.get("source"),
                "page": m.get("page"),
                "score": round(float(score), 4),
            })
            parts.append(
                f"[{i}] {m.get('source')} p.{m.get('page')} (score={round(float(score), 4)})\n{doc.page_content}"
            )
        return "\n\n---\n\n".join(parts), sources


# ============================================================
# 2) Chains (LangChain "체이닝"을 명확히 쓰는 부분)
#   - route_chain: meta 후보 -> LLM rerank -> selected doc_id
# ============================================================

def _build_router_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
        temperature=0.15,
        max_output_tokens=450,
    )


def _router_prompt(inp: Dict[str, Any]) -> str:
    question = inp["question"]
    candidates = inp["candidates"]

    # ✅ 3차 감각: "제목/설명/예상질문(메타)"과 질문 유사도를 LLM이 판단해서 1위 선정
    return f"""너는 사내 규정 문서 라우터다.
사용자 질문과 가장 유사한 문서 1개를 고른다. (가능하면 doc_id가 있는 후보를 우선)
반드시 JSON만 출력해라.

출력 형식:
{{"doc_id":"<PDF파일명>", "meta_source":"<메타파일명>", "reason":"한줄"}}

[사용자 질문]
{question}

[후보 문서(메타 검색 결과)]
{json.dumps(candidates, ensure_ascii=False)}
"""


def _router_parse(text: str) -> Dict[str, Any]:
    j = _try_json(text) or {}
    return {
        "doc_id": j.get("doc_id", "") or "",
        "meta_source": j.get("meta_source", "") or "",
        "reason": j.get("reason", "") or "",
        "raw": text,
    }


router_chain = (
    RunnablePassthrough.assign(
        candidates=RunnableLambda(lambda x: RagIndex.instance().meta_candidates(x["question"], k=6))
    )
    | RunnableLambda(_router_prompt)
    | _build_router_llm()
    | StrOutputParser()
    | RunnableLambda(_router_parse)
)


# ============================================================
# 3) Tools (Agent가 호출)
#   - 각 tool은 JSON 문자열 반환
# ============================================================

@tool
async def route_docs(question: str) -> str:
    """(체인) 메타 후보를 뽑고 LLM이 1위 문서를 선택한다."""
    out = await router_chain.ainvoke({"question": question})

    # doc_id가 비었으면 후보 중 doc_id 있는 걸 fallback으로 하나 고르기
    if not out.get("doc_id"):
        cands = RagIndex.instance().meta_candidates(question, k=6)
        for c in cands:
            if c.get("doc_id"):
                out["doc_id"] = c["doc_id"]
                out["meta_source"] = c.get("meta_source", "")
                out["reason"] = out.get("reason") or "fallback: first candidate with doc_id"
                break

    return _j({
        "tool": "route_docs",
        "selected_doc_id": out.get("doc_id", ""),
        "meta_source": out.get("meta_source", ""),
        "route_reason": out.get("reason", ""),
        "router_raw": out.get("raw", ""),
    })


@tool
def retrieve_context(question: str, route_json: str) -> str:
    """라우팅된 1위 문서 doc_id에서 본문 컨텍스트를 우선 탐색한다."""
    idx = RagIndex.instance()

    route = _try_json(route_json) or {}
    doc_id = route.get("selected_doc_id", "") or ""

    # 1) 우선: doc_id 내부 검색
    if doc_id:
        context, sources = idx.search_pdf(question, doc_id=doc_id, k=7)
        # 너무 빈약하면 fallback도 섞는다
        if len(context) < settings.MIN_CONTEXT_CHARS:
            ctx2, src2 = idx.search_pdf_global(question, k=5)
            context = (context + "\n\n---\n\n" + ctx2).strip()
            sources = sources + src2
        return _j({"tool": "retrieve_context", "doc_id": doc_id, "context": context, "sources": sources})

    # 2) 라우팅 실패: 전역 검색
    context, sources = idx.search_pdf_global(question, k=8)
    return _j({"tool": "retrieve_context", "doc_id": "", "context": context, "sources": sources})


@tool
def verify_evidence(question: str, retrieve_json: str) -> str:
    """근거 충분성 검증."""
    payload = _try_json(retrieve_json) or {}
    context = payload.get("context", "") or ""
    sources = payload.get("sources", []) or []

    ok = (len(sources) >= settings.MIN_SOURCES) and (len(context) >= settings.MIN_CONTEXT_CHARS)
    reason = "" if ok else f"weak_evidence(sources={len(sources)}, ctx_chars={len(context)})"
    return _j({"tool": "verify_evidence", "verified": ok, "verify_reason": reason})


def _build_answer_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
        temperature=0.25,
        max_output_tokens=900,
    )


@tool
async def generate_answer(question: str, retrieve_json: str, verify_json: str) -> str:
    """근거 기반 답변 생성."""
    r = _try_json(retrieve_json) or {}
    v = _try_json(verify_json) or {}

    context = r.get("context", "") or ""
    sources = r.get("sources", []) or []
    verified = bool(v.get("verified", False))
    verify_reason = v.get("verify_reason", "") or ""

    if not verified:
        answer = (
            "근거가 부족해서 확답하기 어려워요.\n"
            "아래 중 1~2개만 더 알려주면 정확히 찾아볼게요:\n"
            "- 대상(누구 기준인지)\n"
            "- 금액/기간/예외(있다면)\n"
            f"(사유: {verify_reason})"
        )
        return _j({"tool": "generate_answer", "answer": answer})

    llm = _build_answer_llm()

    prompt = f"""너는 주식회사 브릭(BRIQUE)의 규정 Q&A 챗봇이다.

규칙:
- 반드시 [참고자료]에 포함된 내용으로만 답한다.
- 추측 금지. 근거가 부족하면 부족하다고 말하고 추가 질문 1~2개만 한다.
- 답변은 보기 좋게 표/목록을 사용해도 된다.
- 답변 마지막에 [근거] 섹션을 만들고 sources를 그대로 붙여라.

[질문]
{question}

[참고자료]
{context}

[sources]
{json.dumps(sources, ensure_ascii=False)}
"""
    res = await llm.ainvoke(prompt)
    text = (res.content if hasattr(res, "content") else str(res)).strip()
    return _j({"tool": "generate_answer", "answer": text})


TOOLS = [route_docs, retrieve_context, verify_evidence, generate_answer]


# ============================================================
# 4) Agent + Parser
# ============================================================

SYSTEM_PROMPT = """너는 규정 Q&A 에이전트다.
반드시 도구를 사용해 단계적으로 처리하라.

절차:
1) route_docs(question)
2) retrieve_context(question, route_json)
3) verify_evidence(question, retrieve_json)
4) generate_answer(question, retrieve_json, verify_json)로 종료

주의:
- 도구 출력은 모두 JSON 문자열이다.
- 최종 응답은 generate_answer가 반환한 JSON의 answer만 사용하라.
"""


def parse_messages(messages: List[Any]) -> Dict[str, Any]:
    selected_doc_id = ""
    route_reason = ""
    sources: List[Dict[str, Any]] = []
    verified: bool = False
    verify_reason: str = ""
    answer: str = ""
    debug_steps: List[Dict[str, Any]] = []

    for m in messages:
        content = getattr(m, "content", None)
        if not isinstance(content, str):
            continue

        j = _try_json(content)
        if not j or "tool" not in j:
            continue

        debug_steps.append({"tool": j.get("tool"), "payload": j})

        if j["tool"] == "route_docs":
            selected_doc_id = j.get("selected_doc_id", "") or selected_doc_id
            route_reason = j.get("route_reason", "") or route_reason
        elif j["tool"] == "retrieve_context":
            sources = j.get("sources", []) or sources
        elif j["tool"] == "verify_evidence":
            verified = bool(j.get("verified", verified))
            verify_reason = j.get("verify_reason", verify_reason) or verify_reason
        elif j["tool"] == "generate_answer":
            answer = j.get("answer", answer) or answer

    if not answer and messages:
        answer = getattr(messages[-1], "content", "") or ""

    return {
        "answer": answer,
        "routed_docs": [selected_doc_id] if selected_doc_id else [],
        "sources": sources,
        "verified": verified,
        "verify_reason": verify_reason,
        "route_reason": route_reason,
        "debug_steps": debug_steps,
    }


# ============================================================
# 5) Service Impl (단일 파일 유지)
# ============================================================

class AgentServiceImpl:
    def __init__(self):
        # 인덱스 준비(없으면 빌드)
        RagIndex.instance()

        # Agent 두뇌
        llm = ChatGoogleGenerativeAI(
            model=settings.GEMINI_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
            temperature=0.3,
            max_output_tokens=800,
        )

        self.agent = create_agent(
            model=llm,
            tools=TOOLS,
            system_prompt=SYSTEM_PROMPT,
        )

    async def ask(self, session_id: str, question: str) -> Dict[str, Any]:
        result = await self.agent.ainvoke({"messages": [HumanMessage(content=question)]})
        messages = result.get("messages", [])
        parsed = parse_messages(messages)

        return {
            "ok": True,
            "answer": parsed["answer"],
            "routed_docs": parsed["routed_docs"],
            "sources": parsed["sources"],
            "verified": parsed["verified"],
            "verify_reason": parsed["verify_reason"],
            "route_reason": parsed["route_reason"],
            "debug_steps": parsed["debug_steps"],
        }

    def list_sources(self) -> Dict[str, Any]:
        files = []
        if os.path.isdir(PDF_DIR):
            for fn in sorted(os.listdir(PDF_DIR)):
                if fn.lower().endswith(".pdf"):
                    files.append({"name": fn, "type": "pdf"})
        if os.path.isdir(META_DIR):
            for fn in sorted(os.listdir(META_DIR)):
                if fn.lower().endswith(".txt"):
                    files.append({"name": fn, "type": "meta"})
        return {"ok": True, "files": files}

    def rebuild(self) -> Dict[str, Any]:
        """
        3차 스타일:
        - 벡터DB 폴더 삭제 시도(ignore_errors)
        - 새 RagIndex 생성 + reopen + 재적재
        """
        global _cached_index

        # 캐시 끊기
        _cached_index = None

        try:
            shutil.rmtree(VDB_DIR, ignore_errors=True)
        except Exception as e:
            print("[WARN] rmtree failed but ignored:", e)

        _safe_mkdir(VDB_DIR)

        idx2 = RagIndex()
        idx2.reopen_vectorstores()
        idx2.build_from_disk()

        _cached_index = idx2

        return {
            "ok": True,
            "message": "rebuild complete (3rd-style)",
            "meta_count": idx2.meta_vs._collection.count(),
            "content_count": idx2.content_vs._collection.count(),
            "vdb_dir": VDB_DIR,
        }
