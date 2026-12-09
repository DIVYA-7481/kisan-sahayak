"""Domain errors shared by mock and real implementations, and the one error-body shape the API returns.

Every non-validation error response is ``{"detail": {"code": "UPPER_SNAKE", "message": "...", ...extra}}``.
Request validation errors keep FastAPI's list shape: ``{"detail": [{"loc", "msg", "type"}, ...]}``.
"""
from http import HTTPStatus
from typing import Any


def error_detail(code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"code": code, "message": message, **extra}


def status_code_name(status_code: int) -> str:
    """404 -> NOT_FOUND, 405 -> METHOD_NOT_ALLOWED; unknown codes -> HTTP_<n>."""
    try:
        return HTTPStatus(status_code).name
    except ValueError:
        return f"HTTP_{status_code}"


class ResourceNotFound(Exception):
    """Raised when a requested entity (crop, source, doc...) does not exist. Mapped to HTTP 404."""

    def __init__(self, message: str, code: str = "NOT_FOUND"):
        super().__init__(message)
        self.code = code
