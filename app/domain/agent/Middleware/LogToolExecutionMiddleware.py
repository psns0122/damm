from __future__ import annotations

import logging
from datetime import datetime
from langchain.agents.middleware import wrap_tool_call

logger = logging.getLogger(__name__)


class LogToolExecutionMiddleware:
    def build(self):
        @wrap_tool_call
        def logToolExecution(request, handler):
            toolName = request.tool_call.get("name", "unknown")
            args = request.tool_call.get("args", {})

            start = datetime.now()
            logger.info(f"[TOOL] start name={toolName} args={args}")

            try:
                result = handler(request)
                duration = (datetime.now() - start).total_seconds()
                logger.info(f"[TOOL] ok name={toolName} sec={duration}")
                return result
            except Exception as e:
                duration = (datetime.now() - start).total_seconds()
                logger.exception(f"[TOOL] fail name={toolName} sec={duration} err={e}")
                raise

        return logToolExecution
