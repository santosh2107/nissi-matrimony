from typing import Any


class AppException(Exception):
    """Base class for all application-raised exceptions.

    Each subclass maps to an HTTP status in main.py's exception handler.
    """

    status_code: int = 500
    code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, details: Any | None = None) -> None:
        self.message = message
        self.details = details
        super().__init__(message)


class NotFoundException(AppException):
    status_code = 404
    code = "NOT_FOUND"


class ValidationException(AppException):
    status_code = 422
    code = "VALIDATION_ERROR"


class UnauthorizedException(AppException):
    status_code = 401
    code = "UNAUTHORIZED"


class ForbiddenException(AppException):
    status_code = 403
    code = "FORBIDDEN"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        if code is not None:
            self.code = code


class ConflictException(AppException):
    status_code = 409
    code = "CONFLICT"


class RateLimitException(AppException):
    status_code = 429
    code = "RATE_LIMITED"

    def __init__(self, retry_after: int) -> None:
        super().__init__(
            "Too many attempts. Please try again later", details={"retry_after": retry_after}
        )


class ServiceUnavailableException(AppException):
    status_code = 503
    code = "SERVICE_UNAVAILABLE"
