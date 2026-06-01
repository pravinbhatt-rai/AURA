from __future__ import annotations

from typing import Any

import structlog
from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.core.config import get_settings
from src.core.exceptions.base import AuraBaseException, RateLimitError

logger = structlog.get_logger(__name__)
_settings = get_settings()


def _error_response(
    status_code: int,
    error_code: str,
    message: str,
    detail: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Build standardized error JSON response."""
    content: dict[str, Any] = {
        "success": False,
        "error": {
            "code": error_code,
            "message": message,
        },
    }
    # Only include detail in non-production environments or when explicitly set
    if detail is not None and not _settings.is_production:
        content["error"]["detail"] = detail
    elif detail is not None and _settings.is_production:
        # In production, only include non-sensitive details (list of field errors)
        if isinstance(detail, list):
            content["error"]["detail"] = detail

    return JSONResponse(
        status_code=status_code,
        content=content,
        headers=headers,
    )


async def aura_exception_handler(request: Request, exc: AuraBaseException) -> JSONResponse:
    """Handle all Aura application-specific exceptions."""
    headers = {}

    if isinstance(exc, RateLimitError) and exc.retry_after:
        headers["Retry-After"] = str(exc.retry_after)

    logger.warning(
        "Application exception",
        error_code=exc.error_code,
        status_code=exc.status_code,
        path=request.url.path,
        method=request.method,
    )

    return _error_response(
        status_code=exc.status_code,
        error_code=exc.error_code,
        message=exc.message,
        detail=exc.detail,
        headers=headers or None,
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Handle Pydantic request validation errors."""
    errors = []
    for error in exc.errors():
        field_path = " -> ".join(str(loc) for loc in error["loc"])
        errors.append(
            {
                "field": field_path,
                "message": error["msg"],
                "type": error["type"],
            }
        )

    logger.info(
        "Request validation error",
        path=request.url.path,
        method=request.method,
        error_count=len(errors),
    )

    return _error_response(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        error_code="VALIDATION_ERROR",
        message="The request data is invalid",
        detail=errors,
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """Handle standard HTTP exceptions."""
    error_code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        408: "REQUEST_TIMEOUT",
        409: "CONFLICT",
        422: "UNPROCESSABLE_ENTITY",
        429: "RATE_LIMIT_EXCEEDED",
        500: "INTERNAL_SERVER_ERROR",
        502: "BAD_GATEWAY",
        503: "SERVICE_UNAVAILABLE",
    }

    error_code = error_code_map.get(exc.status_code, "HTTP_ERROR")

    headers = {}
    if hasattr(exc, "headers") and exc.headers:
        headers = dict(exc.headers)

    logger.info(
        "HTTP exception",
        status_code=exc.status_code,
        path=request.url.path,
        method=request.method,
    )

    return _error_response(
        status_code=exc.status_code,
        error_code=error_code,
        message=str(exc.detail),
        headers=headers or None,
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle all unhandled exceptions — prevents leaking stack traces."""
    logger.error(
        "Unhandled exception",
        exc_info=exc,
        path=request.url.path,
        method=request.method,
        error_type=type(exc).__name__,
    )

    # Never expose internal error details to the client in production
    message = "An internal server error occurred"
    detail = None
    if not _settings.is_production:
        detail = str(exc)

    return _error_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code="INTERNAL_SERVER_ERROR",
        message=message,
        detail=detail,
    )
