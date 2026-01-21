from __future__ import annotations

from typing import Any
from langchain_core.messages import AIMessage, ToolMessage, HumanMessage, SystemMessage


class FinalAnswerInvoker:
    def invoke(self, agent, llm, user_text: str) -> str:
        result: dict[str, Any] = agent.invoke({
            "messages": [{"role": "user", "content": user_text}]
        })

        msgs = result.get("messages", [])

        # 1) 최종 AIMessage가 있으면 그대로 반환
        last_ai = next((m for m in reversed(msgs) if isinstance(m, AIMessage)), None)
        if last_ai is not None:
            content = last_ai.content
            if isinstance(content, str) and content.strip():
                return content.strip()

        # 2) 없거나 비어있으면 마지막 ToolMessage 결과를 뽑아서
        last_tool = next((m for m in reversed(msgs) if isinstance(m, ToolMessage)), None)
        tool_out = last_tool.content if last_tool else ""

        # tool_out이 문자열이 아닐 수도 있으니 안전하게 문자열화
        tool_out_str = tool_out if isinstance(tool_out, str) else str(tool_out)

        # 3) 같은 LLM에게 “최종 답변 문장” 강제 생성
        final = llm.invoke([
            SystemMessage(content=(
                "너는 한국어로 자연스럽게 최종 답변을 작성하는 어시스턴트다. "
                "도구 결과를 바탕으로 사용자의 질문에 한두 문장으로 답해라."
            )),
            HumanMessage(content=(
                f"사용자 질문: {user_text}\n"
                f"도구 결과: {tool_out_str}\n\n"
                f"최종 답변:"
            ))
        ])

        return (final.content or "").strip()
