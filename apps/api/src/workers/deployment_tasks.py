from __future__ import annotations

import asyncio
import structlog
from uuid import UUID

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(
    bind=True,
    name="deployment.build_and_deploy",
    max_retries=2,
    default_retry_delay=30,
    queue="deployments",
    soft_time_limit=900,   # 15 min
    time_limit=960,
)
def build_and_deploy_task(
    self,
    deployment_id: str,
    build_id: str | None = None,
    commit_sha: str | None = None,
    triggered_by: str = "manual",
    deployed_by_user_id: str | None = None,
):
    """Build and deploy an agent."""

    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from src.services.deployments.build_pipeline import BuildPipeline
        from src.services.deployments.deployment_engine import DeploymentEngine

        async with AsyncSessionLocal() as session:
            pipeline = BuildPipeline(session)
            engine = DeploymentEngine(session)

            build_result = await pipeline.build(
                deployment_id=UUID(deployment_id),
                build_id=UUID(build_id) if build_id else None,
                commit_sha=commit_sha,
                triggered_by=triggered_by,
            )

            await engine.deploy(
                deployment_id=UUID(deployment_id),
                build_result=build_result,
                deployed_by=UUID(deployed_by_user_id) if deployed_by_user_id else None,
            )

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    except Exception as exc:
        logger.error("build_and_deploy failed",
                     deployment_id=deployment_id, error=str(exc))
        raise self.retry(exc=exc)
    finally:
        loop.close()


@celery_app.task(
    bind=True,
    name="deployment.rollback",
    max_retries=1,
    queue="deployments",
    soft_time_limit=120,
)
def rollback_task(self, deployment_id: str, target_version: str):
    """Roll back a deployment to a previous version."""

    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from src.services.deployments.deployment_engine import DeploymentEngine

        async with AsyncSessionLocal() as session:
            engine = DeploymentEngine(session)
            await engine.rollback(UUID(deployment_id), target_version)

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    except Exception as exc:
        logger.error("rollback failed",
                     deployment_id=deployment_id, version=target_version, error=str(exc))
        raise self.retry(exc=exc)
    finally:
        loop.close()
