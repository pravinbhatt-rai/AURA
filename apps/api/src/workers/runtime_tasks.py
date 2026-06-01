"""
Runtime Celery Tasks — async provisioning pipeline.

Provision flow:
  provision_runtime_task
    → clone_repository_task (if github_url)
    → analyze_runtime_task
    → build_runtime_task
    → (optional) start_runtime_task
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import structlog

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(name="runtime.provision", bind=True, max_retries=2, queue="deployments")
def provision_runtime_task(self, runtime_id: str, repository_id: str) -> dict:
    """
    Full auto-provisioning pipeline:
    1. Resolve repo path from Aura repository record
    2. Detect framework
    3. Generate build artifacts
    4. Update runtime status
    """
    import asyncio
    from src.core.database.session import AsyncSessionFactory
    from src.repositories.runtime_repository import RuntimeRepository
    from src.repositories.repository_repository import RepositoryRepository
    from src.services.runtime.runtime_service import RuntimeService

    async def _run():
        async with AsyncSessionFactory() as session:
            rr = RepositoryRepository(session)
            repo = await rr.get_by_id(repository_id)
            if not repo:
                raise ValueError(f"Repository {repository_id} not found")

            repo_path = getattr(repo, "local_path", None) or getattr(repo, "clone_path", None)
            if not repo_path or not Path(repo_path).exists():
                logger.warning("No local repo path; skipping file-based detection", repo_id=repository_id)
                return {"status": "skipped", "reason": "no_local_path"}

            service = RuntimeService(session)
            import uuid
            rid = uuid.UUID(runtime_id)

            detection = await service.analyze_repository(rid, repo_path)
            await service.build_package(rid, repo_path, detection)

            return {"status": "built", "framework": detection.framework}

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_run())
    except Exception as exc:
        logger.error("Provision task failed", runtime_id=runtime_id, error=str(exc))
        raise self.retry(exc=exc, countdown=30)
    finally:
        loop.close()


@celery_app.task(name="runtime.clone", queue="repository_processing")
def clone_repository_task(runtime_id: str, github_url: str) -> dict:
    """Clone a GitHub repository and return the local path."""
    import asyncio
    from src.core.database.session import AsyncSessionFactory
    from src.repositories.runtime_repository import RuntimeRepository

    clone_base = os.environ.get("RUNTIME_CLONE_DIR", "/tmp/aura_runtimes")
    clone_dir = Path(clone_base) / runtime_id[:8]
    clone_dir.mkdir(parents=True, exist_ok=True)

    try:
        result = subprocess.run(
            ["git", "clone", "--depth=1", github_url, str(clone_dir)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            raise RuntimeError(f"git clone failed: {result.stderr}")

        # Get commit SHA
        sha_result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(clone_dir),
            capture_output=True,
            text=True,
        )
        commit_sha = sha_result.stdout.strip()[:40]

        async def _update():
            async with AsyncSessionFactory() as session:
                import uuid
                repo = RuntimeRepository(session)
                await repo.update_runtime(uuid.UUID(runtime_id), {
                    "commit_sha": commit_sha,
                    "status": "analyzing",
                })

        asyncio.run(_update())

        logger.info("Repository cloned", runtime_id=runtime_id, path=str(clone_dir))
        return {"path": str(clone_dir), "commit_sha": commit_sha}

    except Exception as exc:
        async def _fail():
            async with AsyncSessionFactory() as session:
                import uuid
                repo = RuntimeRepository(session)
                await repo.update_runtime(uuid.UUID(runtime_id), {
                    "status": "failed",
                    "error_message": str(exc),
                })
        asyncio.run(_fail())
        raise


@celery_app.task(name="runtime.health_check_all", queue="default")
def scheduled_health_check() -> dict:
    """
    Periodic task: health-check all running runtimes.
    Register in celery beat schedule.
    """
    import asyncio
    from src.core.database.session import AsyncSessionFactory
    from src.repositories.runtime_repository import RuntimeRepository
    from src.services.runtime.runtime_service import RuntimeService

    async def _run():
        async with AsyncSessionFactory() as session:
            from sqlalchemy import select
            from src.modules.runtime.models import AgentRuntime
            stmt = select(AgentRuntime).where(AgentRuntime.status == "running")
            result = await session.execute(stmt)
            runtimes = result.scalars().all()

            service = RuntimeService(session)
            results = []
            for rt in runtimes:
                health = await service.health_check(rt.id)
                results.append(health)
            return {"checked": len(results)}

    return asyncio.run(_run())
