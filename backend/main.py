import os
import logging
from datetime import datetime
from dotenv import load_dotenv

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import AIMessage, ToolMessage, HumanMessage, SystemMessage

load_dotenv(".env")

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GOOGLE_API_KEY:
    raise RuntimeError("GOOGLE_API_KEY가 .env에 없습니다.")

logger = logging.getLogger(__name__)

@wrap_tool_call
def log_tool_execution(request, handler):
    """도구 실행을 로깅하는 미들웨어"""
    tool_name = request.tool_call.get("name", "unknown")
    args = request.tool_call.get("args", {})

    # 실행 전 로깅
    start_time = datetime.now()
    logger.info(f"도구 실행 시작: {tool_name}, 인자: {args}")

    try:
        # 도구 실행
        result = handler(request)

        # 성공 로깅
        duration = (datetime.now() - start_time).total_seconds()
        logger.info(f"도구 실행 성공: {tool_name}, 소요시간: {duration}초")

        return result
    except Exception as e:
        # 실패 로깅
        duration = (datetime.now() - start_time).total_seconds()
        logger.error(f"도구 실행 실패: {tool_name}, 소요시간: {duration}초, 오류: {str(e)}")
        raise

# 로깅 설정
logging.basicConfig(level=logging.INFO)

@tool
def search_web(query: str) -> str:
    """웹에서 정보를 검색해 요약 결과를 반환한다."""
    # 웹 검색 로직
    return "검색 결과..."

@tool
def calculate_prime_sum(start: int, end: int) -> str:
    """Calculate the sum of prime numbers in a range."""
    def is_prime(n):
        if n < 2:
            return False
        for i in range(2, int(n**0.5) + 1):
            if n % i == 0:
                return False
        return True

    return str(sum(n for n in range(start, end + 1) if is_prime(n)))

llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash-lite"
)

agent = create_agent(
    model=llm,
    tools=[search_web, calculate_prime_sum],
    middleware=[log_tool_execution],
    system_prompt=(
      "You are a helpful assistant. "
      "After using tools, ALWAYS write a final answer to the user in natural language."
    )
)

def invoke_with_final_answer(agent, llm, user_text: str) -> str:
    # 1) 에이전트 실행 (툴 호출 포함)
    result = agent.invoke({
        "messages": [{"role": "user", "content": user_text}]
    })
    msgs = result["messages"]

    # 2) 정상적으로 최종 답변이 있으면 그대로 반환
    last_ai = next((m for m in reversed(msgs) if isinstance(m, AIMessage)), None)
    if last_ai and isinstance(last_ai.content, str) and last_ai.content.strip():
        return last_ai.content.strip()

    # 3) 비어있으면(지금 너 상황), 마지막 ToolMessage를 찾아서
    last_tool = next((m for m in reversed(msgs) if isinstance(m, ToolMessage)), None)
    tool_out = last_tool.content if last_tool else ""

    # 4) 같은 LLM에게 “최종 답변 문장”을 강제 생성
    final = llm.invoke([
        SystemMessage(content=(
            "너는 한국어로 자연스럽게 최종 답변을 작성하는 어시스턴트다. "
            "도구 결과를 바탕으로 사용자의 질문에 한두 문장으로 답해라."
        )),
        HumanMessage(content=f"사용자 질문: {user_text}\n도구 결과: {tool_out}\n\n최종 답변:")
    ])
    return final.content.strip()

# 사용
answer = invoke_with_final_answer(
    agent, llm, "start : 40 end : 100 사이에 있는 소수의 합"
)
print(answer, flush=True)