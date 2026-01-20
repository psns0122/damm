from langchain.agents import create_agent
from langchain.tools import tool

@tool
def search_web(query: str) -> str:
    """Search the web for information."""
    # 웹 검색 로직
    return "검색 결과..."

agent = create_agent(
    model="gpt-4o",
    tools=[search_web],
    system_prompt="You are a helpful assistant."
)