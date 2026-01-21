from __future__ import annotations

from app.api.schemas.ChatRequest import ChatRequest
from app.api.schemas.ChatResponse import ChatResponse
from app.domain.Orchestrators.Chains.PolicyChain import PolicyChain
from app.domain.Orchestrators.Chains.CalculatorChain import CalculatorChain
from app.domain.Orchestrators.Chains.MultiCalcPolicyChain import MultiCalcPolicyChain
from app.domain.Orchestrators.Policies.IntentClassifier import IntentClassifier
from app.domain.Services.Memory.SessionMemory import SessionMemory
from app.core.Constants import INTENT_POLICY, INTENT_CALC, INTENT_WEB, INTENT_UNKNOWN


class ChatOrchestrator:
    """
    컨트롤 타워.
    - intent 분류 → chain 선택
    - Thin Slice: policy만 실제 실행, 나머지는 안내 메시지
    """

    def __init__(self):
        self._memory = SessionMemory()
        self._intentClassifier = IntentClassifier()
        self._policyChain = PolicyChain()
        self._calculatorChain = CalculatorChain()
        self._multiChain = MultiCalcPolicyChain(self._policyChain, self._calculatorChain)

    async def handleChat(self, req: ChatRequest) -> ChatResponse:
        state = self._memory.get(req.sessionId)
        intent = self._intentClassifier.classify(req.message)

        # 후속 질문(짧은 응답/정정)은 이전 intent를 따라간다
        # ex) "오천만원 말한건데", "그럼 세후는?", "출장 포함하면?"
        followWords = ["그럼", "그러면", "그거", "아니", "오천", "맞아", "세후", "포함", "추가", "출장"]
        if intent == "unknown" and state.lastIntent and any(w in req.message for w in followWords):
            intent = state.lastIntent

        # intent별 처리 (모든 분기 공통으로 state 저장)
        if intent == INTENT_MULTI:
            resp = await self._multiChain.run(req.sessionId, req.message, req.debug, state.slots)
            state.lastIntent = INTENT_MULTI
            state.slots.update(resp.debugInfo.get("slots", {}) if req.debug and resp.debugInfo else {})
            self._memory.put(req.sessionId, state)
            return resp

        if intent == INTENT_CALC:
            resp = self._calculatorChain.run(req.sessionId, req.message, req.debug, state.slots)
            state.lastIntent = INTENT_CALC
            state.slots.update(resp.debugInfo.get("slots", {}) if req.debug and resp.debugInfo else {})
            self._memory.put(req.sessionId, state)
            return resp

        if intent == INTENT_POLICY:
            resp = await self._policyChain.run(req.sessionId, req.message, req.debug)
            state.lastIntent = INTENT_POLICY
            self._memory.put(req.sessionId, state)
            return resp

        return ChatResponse(
            answer="질문을 규정/급여/출장 중 무엇인지 조금만 더 구체적으로 써줘. 예: '연봉 5000 세후', '구미 출장 수당', '복리후생 중식쿠폰'.",
            citations=[],
            intent=INTENT_UNKNOWN,
            debugInfo={"intent": intent} if req.debug else None,
        )