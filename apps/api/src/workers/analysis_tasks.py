from __future__ import annotations

import asyncio
import structlog
from uuid import UUID

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


class _AsyncTask:
    """Mixin to run async coroutines from a Celery task."""

    def run_async(self, coro):
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()


@celery_app.task(
    bind=True,
    name="analysis.run",
    max_retries=2,
    default_retry_delay=30,
    queue="analysis",
    soft_time_limit=1800,   # 30 min
    time_limit=1900,
)
def run_analysis_task(self, analysis_run_id: str):
    """
    Execute the full analysis pipeline for a repository.

    Reads from repository_intelligence data, runs all analyzers,
    persists findings/scores/recommendations.
    """

    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from src.services.analysis.pipeline import AnalysisPipeline

        async with AsyncSessionLocal() as session:
            pipeline = AnalysisPipeline(session)
            await pipeline.run(UUID(analysis_run_id))

    try:
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(_run())
        finally:
            loop.close()
    except Exception as exc:
        logger.error(
            "Analysis task failed",
            analysis_run_id=analysis_run_id,
            error=str(exc),
            exc_info=True,
        )
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="analysis.cleanup",
    queue="default",
)
def cleanup_old_analyses_task(self):
    """Periodic task: delete analysis runs older than 90 days."""

    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from sqlalchemy import delete, text

        async with AsyncSessionLocal() as session:
            await session.execute(
                text(
                    "DELETE FROM analysis_runs "
                    "WHERE created_at < NOW() - INTERVAL '90 days' "
                    "AND status IN ('completed', 'failed')"
                )
            )
            await session.commit()

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()
