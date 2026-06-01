"""Capability extraction Celery tasks."""
from __future__ import annotations

import asyncio

import structlog

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(name="capabilities.extract", bind=True, max_retries=2, queue="analysis")
def extract_capabilities_task(self, run_id: str, repository_id: str, repo_path: str) -> dict:
    """Run full capability extraction pipeline for a repository."""
    from src.core.database.session import AsyncSessionFactory
    from src.modules.capabilities.models import CapabilityExtractionRun
    from src.services.capabilities.pipeline import CapabilityPipeline
    from src.modules.capabilities.router import _persist_result
    from datetime import datetime, timezone
    import uuid

    async def _run():
        async with AsyncSessionFactory() as session:
            run = await session.get(CapabilityExtractionRun, uuid.UUID(run_id))
            if not run:
                logger.error("Run not found", run_id=run_id)
                return {"error": "run_not_found"}

            run.status = "running"
            run.started_at = datetime.now(timezone.utc)
            await session.commit()

            try:
                pipeline = CapabilityPipeline()
                result = pipeline.run(repository_id=repository_id, repo_path=repo_path)

                run.status = "completed" if not result.error else "failed"
                run.files_analyzed = result.files_analyzed
                run.signals_found = result.signals_found
                run.capabilities_found = len(result.capabilities)
                run.skills_found = len(result.skills)
                run.duration_ms = result.duration_ms
                run.error_message = result.error
                run.completed_at = datetime.now(timezone.utc)
                await session.flush()

                await _persist_result(session, run.id, uuid.UUID(repository_id), result)
                await session.commit()

                return {
                    "run_id": run_id,
                    "status": run.status,
                    "capabilities": len(result.capabilities),
                    "skills": len(result.skills),
                    "duration_ms": result.duration_ms,
                }

            except Exception as exc:
                run.status = "failed"
                run.error_message = str(exc)
                run.completed_at = datetime.now(timezone.utc)
                await session.commit()
                raise

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_run())
    except Exception as exc:
        logger.error("Capability extraction task failed", error=str(exc))
        raise self.retry(exc=exc, countdown=60)
    finally:
        loop.close()
