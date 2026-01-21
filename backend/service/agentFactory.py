from langchain.agents import create_agent


class AgentFactory:
    def __init__(self, llm, system_prompt: str):
        self._llm = llm
        self._system_prompt = system_prompt

    @property
    def llm(self):
        return self._llm

    def build(self, tools: list, middleware: list):
        return create_agent(
            model=self._llm,
            tools=tools,
            middleware=middleware,
            system_prompt=self._system_prompt,
        )
