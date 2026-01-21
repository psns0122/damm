from __future__ import annotations


class AppError(Exception):
    """프로젝트 공통 에러 베이스"""

    def __init__(self, code: str, message: str, cause: Exception | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.cause = cause


class ValidationError(AppError):
    def __init__(self, message: str):
        super().__init__(code="VALIDATION_ERROR", message=message)
