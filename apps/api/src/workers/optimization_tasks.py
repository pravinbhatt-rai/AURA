from __future__ import annotations

import asyncio
import structlog
from uuid import UUID

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(
    bind=True,
    name="optimization.run",
    max_retries=2,
    default_retry_delay=30,
    queue="optimization",
    soft_time_limit=1800,
    time_limit=1900,
)
def run_optimization_task(self, optimization_run_id: str):
    """Execute the full optimization pipeline for a repository."""

    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from src.services.optimization.pipeline import OptimizationPipeline

        async with AsyncSessionLocal() as session:
            pipeline = OptimizationPipeline(session)
            await pipeline.run(UUID(optimization_run_id))

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    except Exception as exc:
        logger.error("Optimization task failed", run_id=optimization_run_id, error=str(exc))
        raise self.retry(exc=exc)
    finally:
        loop.close()
