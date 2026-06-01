from __future__ import annotations

import asyncio
import structlog
from uuid import UUID

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(
    name="copilot.generate_report",
    queue="copilot",
    soft_time_limit=120,
    max_retries=2,
)
def generate_executive_report_task(repository_id: str, report_type: str = "full") -> None:
    """Generate an executive report for a repository."""

    async def _run():
        from src.core.database.session import AsyncSessionFactory
        from src.services.copilot.executive_report_service import ExecutiveReportService

        async with AsyncSessionFactory() as session:
            svc = ExecutiveReportService(session)
            result = await svc.generate(UUID(repository_id), report_type)
            logger.info("Executive report generated",
                        repository_id=repository_id,
                        report_type=report_type)
            return result

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    except Exception as exc:
        logger.error("Report generation failed", repository_id=repository_id, error=str(exc))
    finally:
        loop.close()
