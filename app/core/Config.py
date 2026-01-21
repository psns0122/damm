from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    .env + 환경변수 기반 설정
    - .env를 자동 로드
    - 타입 검증/기본값 관리가 깔끔함
    """

    # pydantic-settings 설정
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM
    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash-lite"

    # 데이터 경로
    DATA_DIR: str = "./data"
    META_DIR: str = ""
    CONTENT_DIR: str = ""
    CHROMA_DIR: str = ""

    # Chroma collection
    COLL_CARDS: str = "brique_cards"
    COLL_CONTENT: str = "brique_content"

    # Chunking / Retrieval
    CHILD_CHUNK_SIZE: int = 300
    CHILD_CHUNK_OVERLAP: int = 100
    PARENT_CHUNK_SIZE: int = 1200
    PARENT_CHUNK_OVERLAP: int = 200

    # TopK
    ROUTE_K_CARDS: int = 8
    ROUTE_DOC_LIMIT: int = 4
    RETRIEVE_K: int = 36

    # Verification
    MIN_SOURCES: int = 3
    MIN_CONTEXT_CHARS: int = 1200

    # Prompt
    MAX_CONTEXT_CHARS: int = 6000

    def model_post_init(self, __context) -> None:
        # 파생 경로 자동 계산(사용자가 직접 지정 안 했을 때만)
        if not self.META_DIR:
            self.META_DIR = f"{self.DATA_DIR}/meta"
        if not self.CONTENT_DIR:
            self.CONTENT_DIR = f"{self.DATA_DIR}/docs"
        if not self.CHROMA_DIR:
            self.CHROMA_DIR = f"{self.DATA_DIR}/chroma_db"


settings = Settings()
