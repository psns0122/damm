from __future__ import annotations

import logging
import os


def initLogging() -> None:
    """
    로깅은 한 번만 초기화.
    Tool middleware도 이 포맷을 그대로 쓴다.
    """
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
