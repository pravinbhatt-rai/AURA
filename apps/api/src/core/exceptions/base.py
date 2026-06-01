from __future__ import annotations

from typing import Any


class AuraBaseException(Exception):
    """Base exception for all Aura application exceptions."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"
    message: str = "An unexpected error occurred"

    def __init__(
        self,
        message: str | None = None,
        detail: Any = None,
        error_code: str | None = None,
    ) -> None:
        self.message = message or self.__class__.message
        self.detail = detail
        if error_code:
            self.error_code = error_code
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": False,
            "error": {
                "code": self.error_code,
                "message": self.message,
                "detail": self.detail,
            },
        }


class NotFoundError(AuraBaseException):
    """Resource not found."""

    status_code = 404
    error_code = "NOT_FOUND"
    message = "The requested resource was not found"

    def __init__(
        self,
        resource: str = "Resource",
        resource_id: Any = None,
        detail: Any = None,
    ) -> None:
        if resource_id is not None:
            msg = f"{resource} with id '{resource_id}' was not found"
        else:
            msg = f"{resource} was not found"
        super().__init__(message=msg, detail=detail)


class UnauthorizedError(AuraBaseException):
    """Authentication required or failed."""

    status_code = 401
    error_code = "UNAUTHORIZED"
    message = "Authentication is required"

    def __init__(
        self,
        message: str = "Authentication is required",
        detail: Any = None,
    ) -> None:
        super().__init__(message=message, detail=detail)


class ForbiddenError(AuraBaseException):
    """Access to resource is forbidden."""

    status_code = 403
    error_code = "FORBIDDEN"
    message = "You do not have permission to perform this action"

    def __init__(
        self,
        message: str = "You do not have permission to perform this action",
        detail: Any = None,
    ) -> None:
        super().__init__(message=message, detail=detail)


class ConflictError(AuraBaseException):
    """Resource conflict (e.g., duplicate)."""

    status_code = 409
    error_code = "CONFLICT"
    message = "A conflict occurred with the current state of the resource"

    def __init__(
        self,
        message: str = "A conflict occurred with the current state of the resource",
        detail: Any = None,
    ) -> None:
        super().__init__(message=message, detail=detail)


class ValidationError(AuraBaseException):
    """Request validation failed."""

    status_code = 422
    error_code = "VALIDATION_ERROR"
    message = "The request data is invalid"

    def __init__(
        self,
        message: str = "The request data is invalid",
        detail: Any = None,
    ) -> None:
        super().__init__(message=message, detail=detail)


class InternalServerError(AuraBaseException):
    """Internal server error."""

    status_code = 500
    error_code = "INTERNAL_SERVER_ERROR"
    message = "An internal server error occurred"

    def __init__(
        self,
        message: str = "An internal server error occurred",
        detail: Any = None,
    ) -> None:
        super().__init__(message=message, detail=detail)


class RateLimitError(AuraBaseException):
    """Rate limit exceeded."""

    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"
    message = "Too many requests. Please try again later"

    def __init__(
        self,
        message: str = "Too many requests. Please try again later",
        detail: Any = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message=message, detail=detail)
        self.retry_after = retry_after


class ServiceUnavailableError(AuraBaseException):
    """Service temporarily unavailable."""

    status_code = 503
    error_code = "SERVICE_UNAVAILABLE"
    message = "Service is temporarily unavailable"

    def __init__(
        self,
        message: str = "Service is temporarily unavailable",
        detail: Any = None,
    ) -> None:
        super().__init__(message=message, detail=detail)
