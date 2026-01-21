from __future__ import annotations
from typing import Any
from langchain_core.messages import AIMessage, ToolMessage, HumanMessage, SystemMessage


class FinalAnswerInvoker:
    """
    Agent 기반일 때 최종 답변을 안정적으로 뽑는 유틸.
    (지금 Thin Slice에서는 PolicyChain이 직접 LLM 호출하므로 당장 안 써도 됨)
    """

    def invoke(self, agent, llm, userText: str) -> str:
        result: dict[str, Any] = agent.invoke({"messages": [{"role": "user", "content": userText}]})
        msgs = result.get("messages", [])

        lastAi = next((m for m in reversed(msgs) if isinstance(m, AIMessage)), None)
        if lastAi is not None and isinstance(lastAi.content, str) and lastAi.content.strip():
            return lastAi.content.strip()

        lastTool = next((m for m in reversed(msgs) if isinstance(m, ToolMessage)), None)
        toolOut = lastTool.content if lastTool else ""
        toolOutStr = toolOut if isinstance(toolOut, str) else str(toolOut)

        final = llm.invoke([
            SystemMessage(content="너는 한국어로 자연스럽게 최종 답변을 작성하는 어시스턴트다."),
            HumanMessage(content=f"사용자 질문: {userText}\n도구 결과: {toolOutStr}\n\n최종 답변:")
        ])
        return (final.content or "").strip()
