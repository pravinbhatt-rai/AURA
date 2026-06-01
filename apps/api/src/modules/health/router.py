from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import structlog
from fastapi import APIRouter, Response, status

from src.core.config import get_settings
from src.core.database.session import check_database_health

logger = structlog.get_logger(__name__)
_settings = get_settings()

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    status_code=status.HTTP_200_OK,
    summary="Full health check",
    description="Check the health of the API and its dependencies (DB, Redis).",
    include_in_schema=True,
)
async def health_check() -> dict[str, Any]:
    """Full health check including database and Redis connectivity."""
    db_status = await check_database_health()

    redis_status = await _check_redis_health()

    overall_healthy = (
        db_status.get("connected", False)
        and redis_status.get("connected", False)
    )

    return {
        "status": "healthy" if overall_healthy else "degraded",
        "version": _settings.VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": _settings.ENVIRONMENT,
        "services": {
            "database": db_status,
            "redis": redis_status,
        },
    }


@router.get(
    "/health/ready",
    summary="Readiness probe",
    description="Kubernetes readiness probe — returns 200 if ready, 503 if not.",
    include_in_schema=True,
)
async def readiness_check(response: Response) -> dict[str, str]:
    """Readiness probe: checks if the service is ready to handle traffic."""
    db_status = await check_database_health()

    if not db_status.get("connected", False):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "reason": "database_unavailable"}

    return {"status": "ready"}


@router.get(
    "/health/ollama",
    summary="Ollama LLM status",
    description="Check if Ollama is running and which models are available.",
    include_in_schema=True,
)
async def ollama_health() -> dict[str, Any]:
    """Check Ollama local LLM availability."""
    from src.utils.llm import is_ollama_running, list_ollama_models
    running = await is_ollama_running()
    models = await list_ollama_models() if running else []
    return {
        "running": running,
        "url": _settings.OLLAMA_BASE_URL,
        "default_model": _settings.OLLAMA_DEFAULT_MODEL,
        "available_models": models,
        "llm_summaries_enabled": _settings.ENABLE_LLM_SUMMARIES,
    }


@router.get(
    "/health/live",
    status_code=status.HTTP_200_OK,
    summary="Liveness probe",
    description="Kubernetes liveness probe — always returns 200 if the process is running.",
    include_in_schema=True,
)
async def liveness_check() -> dict[str, str]:
    """Liveness probe: always returns healthy if the process is alive."""
    return {"status": "alive"}


async def _check_redis_health() -> dict[str, Any]:
    """Check Redis connectivity."""
    try:
        import redis.asyncio as aioredis

        from src.core.config import get_settings

        settings = get_settings()
        client = aioredis.from_url(settings.REDIS_URL, socket_timeout=2.0)
        await client.ping()
        await client.aclose()
        return {"status": "healthy", "connected": True}
    except Exception as exc:
        logger.warning("Redis health check failed", error=str(exc))
        return {"status": "unhealthy", "connected": False, "error": "Redis unreachable"}
