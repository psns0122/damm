import asyncio
import logging

from backend.service.service.chatService import ChatService
from backend.service.finalAnswerInvoker import FinalAnswerInvoker

from backend.service.tools.searchWebTool import SearchWebTool
from backend.service.tools.calculatePrimeSumTool import CalculatePrimeSumTool
from backend.service.middleware.logToolExecutionMiddleware import LogToolExecutionMiddleware
from langchain_google_genai import ChatGoogleGenerativeAI
from backend.core.config import settings
from backend.service.agentFactory import AgentFactory

logger = logging.getLogger(__name__)

class ChatServiceImpl(ChatService):
    def __init__(self):
        # 로깅 설정(원하면 main.py로 옮겨도 됨)
        logging.basicConfig(level=logging.INFO)

        # 시스템 프롬프트 생성
        system_prompt = (
            "You are a helpful assistant. "
            "After using tools, ALWAYS write a final answer to the user in natural language."
        )

        # LLM 생성
        llm = ChatGoogleGenerativeAI(
            model=settings.GEMINI_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
        )

        # tools / middleware 구성
        tools = [
            SearchWebTool().build(),
            CalculatePrimeSumTool().build(),
        ]
        middleware = [
            LogToolExecutionMiddleware().build(),
        ]

        # 최종 AI Agent 조립
        self._factory = AgentFactory(llm=llm, system_prompt=system_prompt)
        self._agent = self._factory.build(tools=tools, middleware=middleware)
        self._llm = self._factory.llm

        self._final_invoker = FinalAnswerInvoker()

        # 소스 목록 같은 거 유지하려면 여기에 저장
        self._sources: list[str] = []

    # 챗봇 질의응답
    async def ask(self, session_id: str, question: str) -> str:
        # agent.invoke 자체는 동기이므로, FastAPI async 환경이면 to_thread 권장
        return await asyncio.to_thread(
            self._final_invoker.invoke,
            self._agent,
            self._llm,
            question,
        )

    # 백터스토어 재구성
    def rebuild(self) -> None:
        # 여기서 벡터스토어 rebuild 같은 로직 연결하면 됨
        logger.info("rebuild() called - TODO: implement")

    # 참고자료 리스트
    def list_sources(self) -> list[str]:
        return list(self._sources)