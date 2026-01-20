import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.health_controller import router as health_router
from app.api.routes.agent_controller import router as agent_router
from app.core.config import settings

def create_app() -> FastAPI:
    app = FastAPI()

    if settings.CORS_ALLOW_ALL:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[ "http://localhost", "http://localhost:8080" ],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # 헬스체크
    app.include_router(health_router)
    # 실제 API 호출 라우터
    app.include_router(agent_router, prefix="/api")

    return app

app = create_app()

if __name__ == "__main__":
    uvicorn.run("app.main:app",
        host="0.0.0.0",
        port=8080,)
