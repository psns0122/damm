from __future__ import annotations

import logging
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.Logging import initLogging
from app.core.Config import settings
from app.api.ChatController import router


def createApp() -> FastAPI:
    """
    FastAPI 앱 팩토리.
    - 로깅/미들웨어/라우터만 세팅(비즈니스 로직 금지)
    """
    initLogging()

    app = FastAPI()
    @app.get("/")
    def root():
        return {"status": "ok", "service": "BRIQUE ChatBot"}

    # CORS: 운영에서는 제한 권장
    # - settings로 제어(추후 확장 포인트)
    allowAll = getattr(settings, "CORS_ALLOW_ALL", True)

    if allowAll:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    else:
        # 필요하면 .env에서 허용 origin 목록을 분리해서 받도록 확장 가능
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["http://localhost", "http://localhost:8080"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.include_router(router, prefix="/api")
    return app


app = createApp()

if __name__ == "__main__":
    # "python app/AppMain.py" 로 실행하는 케이스
    # uvicorn CLI로 실행할 때는: uvicorn app.AppMain:app --reload
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(getattr(settings, "PORT", 8080)),
        log_level="info",
    )
