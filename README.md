# BRIQUE ChatBot (v.1.4.0)

## 프로젝트 개요
- MVP : 사내 정책을 챗봇을 통해 검색할 수 있다.
- 기타 : 월급계산기, 가벼운 일상뉴스 검색 등의 기능.

## 프로젝트 구조
```
app/  # 애플리케이션 루트(진입점 + API + 도메인 + 공통설정)
  AppMain.py  # FastAPI 앱 생성/라우팅/DI(서비스·오케스트레이터 주입) 엔트리포인트

  Api/  # HTTP 레이어(입출력만 담당, 비즈니스 로직 금지)
    ChatController.py  # /api/chat 같은 엔드포인트. ChatOrchestrator만 호출하고 응답 반환
    Schemas/  # 요청/응답 DTO(외부 계약). 내부 도메인 객체와 분리
      ChatRequest.py   # { sessionId, message, debug? } 등 입력 스키마
      ChatResponse.py  # { answer, citations, followUpQuestion, intent, debugInfo } 등 출력 스키마
      Citation.py      # 출처 단위(문서명/페이지/스니펫/식별자)
      DebugInfo.py     # 디버그 옵션 켰을 때 체인 실행 정보/스코어/툴 호출 요약 등

  Core/  # 전역 설정/상수/로깅/에러(어디서든 import 가능, 도메인 의존 금지)
    Config.py      # B안에서 검증된 설정값 유지(temperature/topK/chunkSize/minSources 등)
    Constants.py   # intent 이름, toolName, 기본 정책값 같은 상수
    Logging.py     # 로거 설정(레벨/포맷/핸들러). Tool middleware와 연동
    Errors.py      # 공통 예외 타입(ValidationError 등)

  Domain/  # 도메인(핵심 로직). API/인프라와 분리된 “두뇌”
    Agents/  # LangChain agent 조립/후처리/미들웨어(오케스트레이터가 주입해 사용)
      AgentFactory.py  # createAgent(model, tools, middleware, systemPrompt)만 책임(조립 전용)
      FinalAnswerInvoker.py  # agent 결과에서 최종 답변 텍스트/메타 추출 + 필요 시 후처리
      Middleware/
        LogToolExecutionMiddleware.py  # 툴 실행 로깅/트레이싱(횡단관심사)

    Orchestrators/  # “유형판단 + 체인선택 + 검증루프”의 본체(프로젝트의 컨트롤 타워)
      ChatOrchestrator.py  # handleChat(): intent 분류→chain 실행→verify 기반 재시도→메모리 저장
      Policies/  # 반복/검증/분류 규칙(코드로 고정되는 정책들)
        IntentClassifier.py      # 규정/계산/문서생성/웹/모호/다중질의 판별(룰+LLM 가능)
        RetryPolicy.py           # maxAttempts, rerun 조건, nextAction 처리(무한루프 방지)
        VerificationPolicy.py    # 최소 근거 수/최소 문맥 길이/출처 포맷 등 기준
      Chains/  # “유형별 tool 호출 순서”를 캡슐화(체이닝의 설계도)
        PolicyChain.py       # 유형1: KeywordRewrite→RagRoute→RagRetrieve→RagExpand→Answer→Verify
        CalculatorChain.py   # 유형2: SlotFill→SalaryCalc(+optional RAG 근거)→Verify
        DraftChain.py        # 유형3: SlotFill→RAG 근거→DocDraft→Verify (중간우선)
        WebChain.py          # 유형4: WebSearchBriqueFirst→Answer→Verify (중간우선)
        MultiQueryChain.py   # 유형5: Decompose→subChains→Merge→Verify (최하위)

    Tools/  # 에이전트가 “선택적으로 호출”하는 능력 단위(얇게, 서비스 호출만)
      KeywordRewriteTool.py        # 동의어/사내용어 치환 + 필요 시 구체화 질문 생성
      RagRouteTool.py              # cardStore 기반 후보 문서(docIds) 선택
      RagRetrieveTool.py           # contentStore 검색 + parent 복원 + citations 포함 contextPack 반환
      RagExpandTool.py             # 앞뒤 페이지/별첨 탐색으로 contextPack 확장
      SlotFillTool.py              # 범용 슬롯 추출/저장/누락질문 생성(세션 메모리 연동)
      SalaryCalcTool.py            # 월급 계산(세전/세후, 이번달/향후 기대) + 가정 명시
      VerifyTool.py                # 결과 품질/목적달성 판정 → { ok, nextAction, reasons }
      WebSearchBriqueFirstTool.py  # brique.co.kr 우선 웹검색 + 관련성 판정(유형4)
      DocDraftTool.py              # 시말서/정산 체크리스트 등 문서 초안 생성(유형3)
      DecomposeQueryTool.py        # 다중질의 분해(유형5)
      MergeAnswerTool.py           # 다중질의 결과 병합/중복 제거/충돌 조정(유형5)

    Services/  # 구현 디테일(툴/체인이 호출하는 “엔진”). B안 코어는 여기로 이식
      Memory/  # 세션 히스토리 + 슬롯 저장(사용자 입력값 보존 핵심)
        SessionMemory.py     # conversationMessages + slotState 구조(세션 단위)
        MemoryRepository.py  # 저장소 추상화(inMemory → redis/file 등 교체 가능)
        MemoryKey.py         # 슬롯 키 상수(baseSalary/tripDays/tripLocation 등)

      Rag/  # B안 핵심: Chroma 2-스토어 + Parent/Child + Expand + 출처(근거) 생성
        RagService.py        # route/retrieve/expand 통합 API(오케스트레이터·툴이 호출)
        IngestService.py     # PDF ingest/rebuild(벡터스토어/parentStore 생성)
        RagContextPack.py    # LLM에 넣을 컨텍스트 + citations + debugScores 묶음
        RagQueryPlan.py      # rewrite 결과/필터/docIds 등 “검색 계획” 캡슐화

        Stores/  # 실제 저장소 핸들러(Chroma/ParentStore)
          CardStore.py       # 카드 벡터스토어(문서 라우팅용: title/desc/expectedQ/keywords)
          ContentStore.py    # 본문 벡터스토어(child 청크 검색용)
          ParentStore.py     # parent 원문 저장/로드(문맥 복원용 단일 진실)

        Expand/  # 문맥 확장(앞뒤 페이지, 별첨/부록)
          AdjacentPageExpander.py  # top page 기준 앞뒤 페이지 문맥 이어짐 검사 후 확장
          AppendixFinder.py        # 별첨/붙임/서식/별표 트리거로 멀리 떨어진 페이지 탐색

        Scoring/  # 점수/적합도 보정(“유사도”만이 아닌 “질의 적합도” 반영)
          RagScorer.py            # 기본 유사도 + 적합도/규칙 기반 보정
          TableFirstHeuristic.py  # 표로 추정되면 표 영역 우선 context 구성(서비스 내부 규칙)
          KeywordBooster.py       # keywords는 필터가 아니라 “가산점”(안전한 보정)

        Parsing/  # PDF 파싱·청킹·ID·출처 생성(순수 구현 디테일)
          PdfTextExtractor.py   # 페이지 단위 텍스트 추출/정규화
          ChunkBuilder.py       # parent/child 청크 생성(B안 전략 그대로)
          IdBuilder.py          # stable docId/parentId/childId 생성(재빌드해도 동일)
          CitationBuilder.py    # citations 표준화(문서명/페이지/스니펫/식별자)

```