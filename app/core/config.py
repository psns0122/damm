from pydantic import BaseModel
from dotenv import load_dotenv
import os

load_dotenv()

# 각종 경로
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))  # BriqueBot/app/core -> BriqueBot
DATA_DIR = os.getenv("DATA_DIR", os.path.join(BASE_DIR, "data", "docs"))
PDF_DIR  = os.path.join(DATA_DIR, "pdf")
META_DIR = os.path.join(DATA_DIR, "meta")
VDB_DIR  = os.getenv("VDB_DIR", os.path.join(BASE_DIR, "storage", "chroma"))

class Settings(BaseModel):
    CORS_ALLOW_ALL: bool = os.getenv("CORS_ALLOW_ALL", "true").lower() == "true"

    # 에이전트 루프
    AGENT_MAX_STEPS: int = int(os.getenv("AGENT_MAX_STEPS", "2"))

    # 검증 기준
    MIN_SOURCES: int = int(os.getenv("MIN_SOURCES", "1"))
    MIN_CONTEXT_CHARS: int = int(os.getenv("MIN_CONTEXT_CHARS", "300"))

    # 제미나이 API키
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY")
    if not GOOGLE_API_KEY:
        raise RuntimeError("GOOGLE_API_KEY가 .env에 없습니다.")

settings = Settings()
