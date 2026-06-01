from __future__ import annotations

import time
import uuid
from collections.abc import Callable

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from src.core.config import get_settings

logger = structlog.get_logger(__name__)
_settings = get_settings()

# Paths to skip verbose logging (health checks, etc.)
_SKIP_PATHS = frozenset({"/health", "/health/live", "/health/ready", "/favicon.ico"})


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Structured request/response logging middleware.

    Logs: method, path, status_code, duration_ms, request_id
    Adds X-Request-ID header to every response.
    """

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:  # type: ignore[type-arg]
        # Generate unique request ID
        request_id = str(uuid.uuid4())

        # Attach to request state for downstream use
        request.state.request_id = request_id

        # Try to extract user_id from Authorization header (best-effort, no failure)
        user_id: str | None = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            try:
                from src.core.security.jwt import verify_token

                token = auth_header[7:]
                payload = verify_token(token)
                user_id = str(payload.user_id)
            except Exception:
                pass  # Token may be invalid — don't fail here

        start_time = time.perf_counter()

        # Skip verbose logging for health check paths
        skip_logging = request.url.path in _SKIP_PATHS

        if not skip_logging:
            logger.info(
                "Request started",
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                query_string=str(request.url.query) if request.url.query else None,
                user_id=user_id,
                client_ip=self._get_client_ip(request),
                user_agent=request.headers.get("User-Agent"),
            )

        response: Response = await call_next(request)

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # Add request ID header to response
        response.headers["X-Request-ID"] = request_id

        if not skip_logging:
            log_fn = logger.warning if response.status_code >= 400 else logger.info
            if response.status_code >= 500:
                log_fn = logger.error

            log_fn(
                "Request completed",
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=duration_ms,
                user_id=user_id,
                client_ip=self._get_client_ip(request),
                response_size=response.headers.get("Content-Length"),
            )

        return response

    @staticmethod
    def _get_client_ip(request: Request) -> str:
        """Extract real client IP, accounting for proxies."""
        # Check X-Forwarded-For first (reverse proxy)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # Take the first (leftmost) IP in the chain
            return forwarded_for.split(",")[0].strip()

        # Check X-Real-IP (nginx)
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip

        # Fall back to direct connection
        if request.client:
            return request.client.host

        return "unknown"
