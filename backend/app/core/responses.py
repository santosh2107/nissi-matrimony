from typing import Any

from pydantic import BaseModel


class ApiErrorDetail(BaseModel):
    code: str
    message: str
    details: Any | None = None


class ApiResponse[T](BaseModel):
    """Standard response envelope used by every endpoint in the API."""

    success: bool
    data: T | None = None
    error: ApiErrorDetail | None = None
    meta: dict | None = None


def success_response(data: Any = None, meta: dict | None = None) -> dict:
    return {"success": True, "data": data, "error": None, "meta": meta}


def error_response(code: str, message: str, details: Any = None) -> dict:
    return {
        "success": False,
        "data": None,
        "error": {"code": code, "message": message, "details": details},
        "meta": None,
    }
