import logging
from datetime import datetime
from langchain.agents.middleware import wrap_tool_call

logger = logging.getLogger(__name__)


class LogToolExecutionMiddleware:
    def build(self):
        @wrap_tool_call
        def log_tool_execution(request, handler):
            """도구 실행을 로깅하는 미들웨어"""
            tool_name = request.tool_call.get("name", "unknown")
            args = request.tool_call.get("args", {})

            start_time = datetime.now()
            logger.info(f"도구 실행 시작: {tool_name}, 인자: {args}")

            try:
                result = handler(request)
                duration = (datetime.now() - start_time).total_seconds()
                logger.info(f"도구 실행 성공: {tool_name}, 소요시간: {duration}초")
                return result
            except Exception as e:
                duration = (datetime.now() - start_time).total_seconds()
                logger.error(f"도구 실행 실패: {tool_name}, 소요시간: {duration}초, 오류: {str(e)}")
                raise

        return log_tool_execution
