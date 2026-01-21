import uvicorn
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from controller.chatController import router
from core.config import settings

def create_app() -> FastAPI:
    app = FastAPI()
    logging.basicConfig(level=logging.INFO)

    if settings.CORS_ALLOW_ALL:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[ "http://localhost", "http://localhost:8080" ],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # 실제 API 호출 라우터
    app.include_router(router, prefix="/api")

    return app

app = create_app()
if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8080
    )