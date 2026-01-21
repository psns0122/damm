from __future__ import annotations
from langchain.agents import create_agent


class AgentFactory:
    """
    Thin Slice에서는 chain 기반으로 먼저 간다.
    다음 슬라이스에서: Tools(RagRouteTool/RagRetrieveTool)를 agent tool-call로 붙일 때 사용.
    """

    def __init__(self, llm, systemPrompt: str):
        self._llm = llm
        self._systemPrompt = systemPrompt

    @property
    def llm(self):
        return self._llm

    def build(self, tools: list, middleware: list):
        return create_agent(
            model=self._llm,
            tools=tools,
            middleware=middleware,
            system_prompt=self._systemPrompt,
        )
