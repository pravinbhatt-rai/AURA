from __future__ import annotations

import asyncio
import structlog
from uuid import UUID

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(
    bind=True,
    name="evaluation.run",
    max_retries=2,
    default_retry_delay=30,
    queue="evaluation",
    soft_time_limit=3600,
    time_limit=3700,
)
def run_evaluation_task(self, evaluation_run_id: str):
    """Execute the full evaluation pipeline for a repository."""

    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from src.services.evaluation.pipeline import EvaluationPipeline

        async with AsyncSessionLocal() as session:
            pipeline = EvaluationPipeline(session)
            await pipeline.run(UUID(evaluation_run_id))

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    except Exception as exc:
        logger.error("Evaluation task failed", run_id=evaluation_run_id, error=str(exc))
        raise self.retry(exc=exc)
    finally:
        loop.close()


@celery_app.task(
    name="evaluation.cleanup",
    queue="maintenance",
)
def cleanup_old_evaluations_task():
    """Periodic: delete evaluation runs older than 180 days."""

    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from sqlalchemy import text

        async with AsyncSessionLocal() as session:
            await session.execute(
                text(
                    "DELETE FROM evaluation_runs "
                    "WHERE created_at < NOW() - INTERVAL '180 days' "
                    "AND status IN ('completed', 'failed')"
                )
            )
            await session.commit()

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()
