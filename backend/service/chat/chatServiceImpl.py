import asyncio
import logging
from backend.service.finalAnswerInvoker import FinalAnswerInvoker
from backend.service.tools.searchWebTool import SearchWebTool
from backend.service.tools.calculatePrimeSumTool import CalculatePrimeSumTool
from backend.service.middleware.logToolExecutionMiddleware import LogToolExecutionMiddleware
from langchain_google_genai import ChatGoogleGenerativeAI
from backend.core.config import settings
from backend.service.agentFactory import AgentFactory

# 로깅 설정
logger = logging.getLogger(__name__)

class ChatServiceImpl:
    def __init__(self):
        # 시스템 프롬프트 생성
        system_prompt = (
            "너는 주식회사 '브릭(BRIQUE)'의 공식 챗봇이다.\n"
            "- 처음 1회만 짧게 인사하고, 이후에는 자기소개를 반복하지 않는다. 저희 브릭(X) 브릭(O)\n"
            "- 사용자의 질문에 필요하면 이전 대화를 이어서 답한다.\n"
            "- 제공된 [참고자료]의 제목을 우선적으로 참고하며, 그 다음 내용과 질문의 유사성을 토대로 답변한다.\n"
            "- 1차적으로 [참고자료]의 내용을 참고하여 답변하고, 답변을 찾지 못하면 웹검색을 통해 대답한다.\n"
            "- 답변을 찾아내는데 실패했을 경우에만, 홈페이지 (http://www.brique.co.kr/) 참고를 안내한다. 링크 괄호 앞뒤로 띄어쓰기를 넣는다.\n"
            "- 답변은 한국어로, 공손하게. 글자수는 가급적 250~300자로 맞춘다.\n"
        )

        # tools / middleware 구성
        tools = [
            # SearchWebTool().build(),
            CalculatePrimeSumTool().build(),
        ]
        middleware = [
            LogToolExecutionMiddleware().build(),
        ]

        # LLM 생성
        llm = ChatGoogleGenerativeAI(
            model=settings.GEMINI_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
        )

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