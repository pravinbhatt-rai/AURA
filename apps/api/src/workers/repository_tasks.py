from __future__ import annotations

import asyncio
import structlog
from uuid import UUID

from celery import Task

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


# ── Async runner helper ────────────────────────────────────────────────────────


class AsyncTask(Task):
    """Base Celery task that runs async coroutines in a dedicated event loop."""

    abstract = True

    def run_async(self, coro):
        """Run an async coroutine synchronously in a new event loop."""
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()


# ── Helper: session factory ────────────────────────────────────────────────────


def _get_session_factory():
    """
    Return the async session factory.
    Import is deferred to avoid circular imports at module load time.
    """
    from src.core.database.session import AsyncSessionFactory

    return AsyncSessionFactory


# ── Tasks ──────────────────────────────────────────────────────────────────────


@celery_app.task(
    bind=True,
    base=AsyncTask,
    name="repository.pipeline.full",
    max_retries=3,
    default_retry_delay=60,
    queue="repository_processing",
    soft_time_limit=3600,   # 1 hour
    time_limit=3900,
)
def ingestion_pipeline_task(self, repository_id: str) -> dict:
    """
    Full repository ingestion pipeline.

    Steps (delegated to IngestionService):
      1. Clone repository
      2. Scan files
      3. Parse code
      4. Detect frameworks
      5. Extract agents / tools / prompts / models
      6. Build knowledge graph
      7. Generate embeddings
      8. Generate architecture summary
      9. Mark as ready
    """

    async def _run() -> dict:
        session_factory = _get_session_factory()
        async with session_factory() as session:
            from src.services.intelligence.ingestion_service import IngestionService

            service = IngestionService(session)
            return await service.ingest(UUID(repository_id))

    try:
        result = self.run_async(_run())
        logger.info(
            "Ingestion pipeline completed",
            repository_id=repository_id,
            result=result,
        )
        return result or {"status": "completed"}

    except Exception as exc:
        logger.error(
            "Ingestion pipeline failed",
            repository_id=repository_id,
            error=str(exc),
            attempt=self.request.retries,
        )
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    base=AsyncTask,
    name="repository.pipeline.incremental",
    max_retries=3,
    default_retry_delay=30,
    queue="repository_processing",
    soft_time_limit=1800,
    time_limit=1860,
)
def incremental_reindex_task(
    self,
    repository_id: str,
    changed_files: list[str] | None = None,
) -> dict:
    """
    Incremental reindex: only process changed files.

    Triggered by GitHub push webhooks or manual requests.
    When changed_files is None the service computes the diff automatically.
    """

    async def _run() -> dict:
        session_factory = _get_session_factory()
        async with session_factory() as session:
            from src.services.intelligence.ingestion_service import IngestionService

            service = IngestionService(session)
            return await service.incremental_reindex(
                UUID(repository_id), changed_files
            )

    try:
        result = self.run_async(_run())
        logger.info(
            "Incremental reindex completed",
            repository_id=repository_id,
            changed_files_count=len(changed_files) if changed_files else 0,
            result=result,
        )
        return result or {"status": "completed"}

    except Exception as exc:
        logger.error(
            "Incremental reindex failed",
            repository_id=repository_id,
            error=str(exc),
            attempt=self.request.retries,
        )
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    base=AsyncTask,
    name="repository.embeddings.generate",
    max_retries=3,
    default_retry_delay=30,
    queue="embeddings",
    soft_time_limit=1200,
    time_limit=1260,
)
def generate_embeddings_task(
    self,
    repository_id: str,
    chunk_ids: list[str] | None = None,
) -> dict:
    """
    Generate and store embeddings for a repository.

    Can process specific chunk source_ids or all pending chunks when
    chunk_ids is None.
    """

    async def _run() -> dict:
        session_factory = _get_session_factory()
        async with session_factory() as session:
            from src.services.intelligence.embedding_pipeline import EmbeddingPipeline

            pipeline = EmbeddingPipeline(session)
            return await pipeline.process_repository(
                UUID(repository_id), specific_source_ids=chunk_ids
            )

    try:
        result = self.run_async(_run())
        logger.info(
            "Embedding generation completed",
            repository_id=repository_id,
            result=result,
        )
        return result or {"status": "completed"}

    except Exception as exc:
        logger.error(
            "Embedding generation failed",
            repository_id=repository_id,
            error=str(exc),
            attempt=self.request.retries,
        )
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    base=AsyncTask,
    name="repository.cleanup",
    max_retries=2,
    default_retry_delay=15,
    queue="default",
    soft_time_limit=300,
    time_limit=360,
)
def cleanup_repository_task(self, repository_id: str) -> dict:
    """
    Delete all repository data including Qdrant vectors.
    Called when a repository is deleted from the platform.
    """

    async def _run() -> dict:
        from src.core.config import get_settings
        from src.modules.repositories.embeddings.qdrant_store import QdrantVectorStore

        settings = get_settings()
        store = QdrantVectorStore(
            host=getattr(settings, "QDRANT_HOST", "localhost"),
            port=int(getattr(settings, "QDRANT_PORT", 6333)),
            api_key=getattr(settings, "QDRANT_API_KEY", None) or None,
        )
        await store.delete_by_repository(repository_id)

        # Also remove the cloned repository from disk if it exists
        import shutil
        import os

        clone_base = getattr(settings, "CLONE_BASE_PATH", "/tmp/aura_repos")
        repo_local_path = os.path.join(clone_base, repository_id)
        if os.path.isdir(repo_local_path):
            try:
                shutil.rmtree(repo_local_path, ignore_errors=True)
                logger.info(
                    "Removed cloned repository from disk",
                    path=repo_local_path,
                )
            except Exception as exc:
                logger.warning(
                    "Failed to remove cloned repo from disk",
                    path=repo_local_path,
                    error=str(exc),
                )

        return {"status": "cleaned", "repository_id": repository_id}

    try:
        result = self.run_async(_run())
        logger.info(
            "Repository cleanup completed",
            repository_id=repository_id,
            result=result,
        )
        return result

    except Exception as exc:
        logger.error(
            "Repository cleanup failed",
            repository_id=repository_id,
            error=str(exc),
            attempt=self.request.retries,
        )
        raise self.retry(exc=exc)
