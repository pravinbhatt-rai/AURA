from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.core.config import get_settings
from src.core.exceptions import (
    AuraBaseException,
    aura_exception_handler,
    generic_exception_handler,
    http_exception_handler,
    validation_exception_handler,
)
from src.core.middleware import LoggingMiddleware, SecurityHeadersMiddleware
from src.utils.logging import configure_logging

_settings = get_settings()

# Configure structured logging before anything else
configure_logging(
    log_level=_settings.LOG_LEVEL,
    json_logs=_settings.JSON_LOGS,
)

logger = structlog.get_logger(__name__)


# ─── Lifespan ─────────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[type-arg]
    """Application lifespan handler for startup and shutdown events."""
    # ── Startup ──────────────────────────────────────────────────────────────────
    logger.info(
        "Starting Aura API",
        version=_settings.VERSION,
        environment=_settings.ENVIRONMENT,
    )

    # Verify database connectivity
    from src.core.database.session import check_database_health, engine

    db_health = await check_database_health()
    if db_health.get("connected"):
        logger.info("Database connection established")
    else:
        logger.error("Database connection FAILED", detail=db_health)

    # Verify Redis connectivity
    try:
        import redis.asyncio as aioredis

        redis_client = aioredis.from_url(
            _settings.REDIS_URL,
            max_connections=_settings.REDIS_MAX_CONNECTIONS,
            socket_timeout=5.0,
        )
        await redis_client.ping()
        await redis_client.aclose()
        # Store client in app state for use in rate limiter
        app.state.redis = aioredis.from_url(
            _settings.REDIS_URL,
            max_connections=_settings.REDIS_MAX_CONNECTIONS,
        )
        logger.info("Redis connection established")
    except Exception as exc:
        logger.warning("Redis connection failed — rate limiting may be unavailable", error=str(exc))
        app.state.redis = None

    logger.info("Aura API started successfully")

    yield

    # ── Shutdown ──────────────────────────────────────────────────────────────────
    logger.info("Shutting down Aura API")

    # Close Redis connection pool
    if hasattr(app.state, "redis") and app.state.redis:
        await app.state.redis.aclose()

    # Dispose SQLAlchemy engine pool
    await engine.dispose()

    logger.info("Aura API shutdown complete")


# ─── App Factory ──────────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=_settings.APP_NAME,
        description=(
            "Aura — AI Agent Engineering Platform API.\n\n"
            "Build, deploy, and monitor AI agents at scale."
        ),
        version=_settings.VERSION,
        docs_url="/docs" if not _settings.is_production else None,
        redoc_url="/redoc" if not _settings.is_production else None,
        openapi_url="/openapi.json" if not _settings.is_production else None,
        lifespan=lifespan,
        swagger_ui_parameters={
            "persistAuthorization": True,
            "displayRequestDuration": True,
        },
        contact={
            "name": "Aura Support",
            "email": "doctar.cloud@gmail.com",
        },
        license_info={
            "name": "Proprietary",
        },
    )

    # ── Middleware (order matters — outermost executes first) ─────────────────────

    # CORS must be first so preflight requests are handled
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Request-ID",
            "X-API-Key",
            "Accept",
            "Accept-Language",
            "Cache-Control",
        ],
        expose_headers=["X-Request-ID", "X-Total-Count", "Retry-After"],
    )

    # Security headers
    app.add_middleware(SecurityHeadersMiddleware)

    # Request/response logging
    app.add_middleware(LoggingMiddleware)

    # Rate limiting (slowapi)
    if _settings.RATE_LIMIT_ENABLED:
        _configure_rate_limiting(app)

    # ── Exception Handlers ────────────────────────────────────────────────────────

    app.add_exception_handler(AuraBaseException, aura_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, generic_exception_handler)

    # ── Routers ───────────────────────────────────────────────────────────────────

    from src.api.v1.router import api_v1_router
    from src.modules.health.router import router as health_router

    app.include_router(health_router)
    app.include_router(api_v1_router)

    # ── Root endpoint ─────────────────────────────────────────────────────────────

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, Any]:
        return {
            "name": _settings.APP_NAME,
            "version": _settings.VERSION,
            "status": "operational",
            "docs": "/docs" if not _settings.is_production else None,
        }

    return app


def _configure_rate_limiting(app: FastAPI) -> None:
    """Configure slowapi rate limiting."""
    try:
        from slowapi import Limiter, _rate_limit_exceeded_handler
        from slowapi.errors import RateLimitExceeded
        from slowapi.middleware import SlowAPIMiddleware
        from slowapi.util import get_remote_address

        limiter = Limiter(
            key_func=get_remote_address,
            default_limits=[_settings.RATE_LIMIT_DEFAULT],
            storage_uri=_settings.REDIS_URL,
        )
        app.state.limiter = limiter
        app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
        app.add_middleware(SlowAPIMiddleware)
        logger.info("Rate limiting configured", default_limit=_settings.RATE_LIMIT_DEFAULT)
    except Exception as exc:
        logger.warning("Failed to configure rate limiting", error=str(exc))


# ─── Create application instance ──────────────────────────────────────────────────

app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=_settings.HOST,
        port=_settings.PORT,
        reload=_settings.is_development,
        log_level=_settings.LOG_LEVEL.lower(),
        access_log=False,  # We have our own logging middleware
    )
