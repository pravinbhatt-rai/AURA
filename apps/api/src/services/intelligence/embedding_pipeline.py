from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.modules.repositories.embeddings.chunker import RepositoryChunker
from src.modules.repositories.embeddings.openai_provider import OpenAIEmbeddingProvider
from src.modules.repositories.embeddings.qdrant_store import QdrantVectorStore
from src.modules.repositories.embeddings.base import Chunk

logger = structlog.get_logger(__name__)


class EmbeddingPipeline:
    """
    Coordinates chunking, embedding generation, and Qdrant storage.

    Handles deduplication using content hashes stored in the
    repository_embeddings table — content that has not changed
    since the last run is never re-embedded.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        settings = get_settings()
        self.settings = settings
        self.chunker = RepositoryChunker()
        self.provider = OpenAIEmbeddingProvider(
            api_key=getattr(settings, "OPENAI_API_KEY", "")
        )
        self.store = QdrantVectorStore(
            host=getattr(settings, "QDRANT_HOST", "localhost"),
            port=int(getattr(settings, "QDRANT_PORT", 6333)),
            api_key=getattr(settings, "QDRANT_API_KEY", None) or None,
        )
        self.batch_size: int = int(
            getattr(settings, "EMBEDDING_BATCH_SIZE", 50)
        )

    # ── Public API ────────────────────────────────────────────────────────────

    async def process_repository(
        self,
        repository_id: UUID,
        specific_source_ids: list[str] | None = None,
    ) -> dict:
        """
        Generate and store embeddings for an entire repository or specific items.

        Returns:
            {"total": int, "created": int, "skipped": int, "failed": int}
        """
        openai_key = getattr(self.settings, "OPENAI_API_KEY", "")
        if not openai_key:
            logger.warning(
                "Skipping embedding pipeline — OPENAI_API_KEY not configured",
                repository_id=str(repository_id),
            )
            return {"total": 0, "created": 0, "skipped": 0, "failed": 0}

        # Ensure Qdrant collection exists before writing
        await self.store.ensure_collection(
            dimensions=self.provider.dimensions
        )

        logger.info(
            "Starting embedding pipeline",
            repository_id=str(repository_id),
            specific_source_ids=len(specific_source_ids)
            if specific_source_ids
            else "all",
        )

        try:
            all_chunks = await self._get_chunks_to_embed(
                repository_id, specific_source_ids
            )
        except Exception as exc:
            logger.error(
                "Failed to gather chunks for embedding",
                repository_id=str(repository_id),
                error=str(exc),
            )
            return {"total": 0, "created": 0, "skipped": 0, "failed": 0}

        # Filter out already-embedded chunks
        pending_chunks: list[Chunk] = []
        skipped = 0
        for chunk in all_chunks:
            if chunk.is_empty:
                skipped += 1
                continue
            already_done = await self._is_already_embedded(chunk)
            if already_done:
                skipped += 1
            else:
                pending_chunks.append(chunk)

        total = len(all_chunks)
        logger.info(
            "Chunks to embed",
            total=total,
            pending=len(pending_chunks),
            skipped=skipped,
        )

        if not pending_chunks:
            return {
                "total": total,
                "created": 0,
                "skipped": skipped,
                "failed": 0,
            }

        stats = await self._embed_and_store(pending_chunks)
        return {
            "total": total,
            "created": stats.get("created", 0),
            "skipped": skipped,
            "failed": stats.get("failed", 0),
        }

    # ── Private helpers ───────────────────────────────────────────────────────

    async def _get_chunks_to_embed(
        self,
        repository_id: UUID,
        specific_source_ids: list[str] | None = None,
    ) -> list[Chunk]:
        """
        Build Chunk objects for all embeddable records in the repository.
        When specific_source_ids is supplied, only those records are chunked.
        """
        from src.modules.repositories.models import (
            RepositoryFile,
            RepositoryFunction,
            RepositoryClass,
            RepositoryPrompt,
            RepositorySummary,
        )

        chunks: list[Chunk] = []

        # ── Files ─────────────────────────────────────────────────────────────
        try:
            file_q = select(RepositoryFile).where(
                RepositoryFile.repository_id == repository_id
            )
            if specific_source_ids:
                from sqlalchemy import cast
                from sqlalchemy.dialects.postgresql import UUID as PG_UUID
                file_q = file_q.where(
                    RepositoryFile.id.in_(
                        [UUID(sid) for sid in specific_source_ids if self._is_uuid(sid)]
                    )
                )
            file_result = await self.session.execute(file_q)
            files = file_result.scalars().all()

            for f in files:
                try:
                    file_chunks = self.chunker.chunk_file(
                        repository_id,
                        {
                            "id": f.id,
                            "path": f.path,
                            "language": f.language,
                            "content_preview": f.content_preview,
                            "line_count": f.line_count,
                            "size_bytes": f.size_bytes,
                            "file_type": f.file_type,
                            "is_entry_point": f.is_entry_point,
                            "content_hash": f.content_hash,
                        },
                    )
                    chunks.extend(file_chunks)
                except Exception as exc:
                    logger.warning(
                        "Failed to chunk file — skipping",
                        file_path=f.path,
                        error=str(exc),
                    )
        except Exception as exc:
            logger.error("Failed to query files for chunking", error=str(exc))

        # ── Functions ─────────────────────────────────────────────────────────
        try:
            func_q = select(RepositoryFunction, RepositoryFile.path).join(
                RepositoryFile,
                RepositoryFunction.file_id == RepositoryFile.id,
                isouter=True,
            ).where(RepositoryFunction.repository_id == repository_id)
            if specific_source_ids:
                func_q = func_q.where(
                    RepositoryFunction.id.in_(
                        [UUID(sid) for sid in specific_source_ids if self._is_uuid(sid)]
                    )
                )
            func_result = await self.session.execute(func_q)
            for func, file_path in func_result.all():
                try:
                    chunk = self.chunker.chunk_function(
                        repository_id,
                        {
                            "id": func.id,
                            "name": func.name,
                            "qualified_name": func.qualified_name,
                            "signature": func.signature,
                            "docstring": func.docstring,
                            "language": func.language,
                            "is_async": func.is_async,
                            "is_method": func.is_method,
                            "parent_class": func.parent_class,
                            "decorators": func.decorators,
                            "parameters": func.parameters,
                            "return_type": func.return_type,
                            "start_line": func.start_line,
                            "end_line": func.end_line,
                            "content_hash": func.content_hash,
                        },
                        file_path or "",
                    )
                    chunks.append(chunk)
                except Exception as exc:
                    logger.warning(
                        "Failed to chunk function — skipping",
                        function=func.qualified_name,
                        error=str(exc),
                    )
        except Exception as exc:
            logger.error(
                "Failed to query functions for chunking", error=str(exc)
            )

        # ── Classes ───────────────────────────────────────────────────────────
        try:
            class_q = select(RepositoryClass, RepositoryFile.path).join(
                RepositoryFile,
                RepositoryClass.file_id == RepositoryFile.id,
                isouter=True,
            ).where(RepositoryClass.repository_id == repository_id)
            if specific_source_ids:
                class_q = class_q.where(
                    RepositoryClass.id.in_(
                        [UUID(sid) for sid in specific_source_ids if self._is_uuid(sid)]
                    )
                )
            class_result = await self.session.execute(class_q)
            for cls, file_path in class_result.all():
                try:
                    chunk = self.chunker.chunk_class(
                        repository_id,
                        {
                            "id": cls.id,
                            "name": cls.name,
                            "qualified_name": cls.qualified_name,
                            "docstring": cls.docstring,
                            "language": cls.language,
                            "base_classes": cls.base_classes,
                            "decorators": cls.decorators,
                            "method_count": cls.method_count,
                            "start_line": cls.start_line,
                            "end_line": cls.end_line,
                            "content_hash": cls.content_hash,
                        },
                        file_path or "",
                    )
                    chunks.append(chunk)
                except Exception as exc:
                    logger.warning(
                        "Failed to chunk class — skipping",
                        class_name=cls.qualified_name,
                        error=str(exc),
                    )
        except Exception as exc:
            logger.error(
                "Failed to query classes for chunking", error=str(exc)
            )

        # ── Prompts ───────────────────────────────────────────────────────────
        try:
            prompt_q = select(RepositoryPrompt).where(
                RepositoryPrompt.repository_id == repository_id
            )
            if specific_source_ids:
                prompt_q = prompt_q.where(
                    RepositoryPrompt.id.in_(
                        [UUID(sid) for sid in specific_source_ids if self._is_uuid(sid)]
                    )
                )
            prompt_result = await self.session.execute(prompt_q)
            for prompt in prompt_result.scalars().all():
                try:
                    chunk = self.chunker.chunk_prompt(
                        repository_id,
                        {
                            "id": prompt.id,
                            "name": prompt.name,
                            "prompt_type": prompt.prompt_type,
                            "content": prompt.content,
                            "content_hash": prompt.content_hash,
                            "function_name": prompt.function_name,
                            "class_name": prompt.class_name,
                            "model_used": prompt.model_used,
                            "template_variables": prompt.template_variables,
                            "line_number": prompt.line_number,
                        },
                    )
                    chunks.append(chunk)
                except Exception as exc:
                    logger.warning(
                        "Failed to chunk prompt — skipping",
                        prompt_id=str(prompt.id),
                        error=str(exc),
                    )
        except Exception as exc:
            logger.error(
                "Failed to query prompts for chunking", error=str(exc)
            )

        # ── Summaries ─────────────────────────────────────────────────────────
        try:
            summary_q = select(RepositorySummary).where(
                RepositorySummary.repository_id == repository_id
            )
            summary_result = await self.session.execute(summary_q)
            for summary in summary_result.scalars().all():
                try:
                    chunk = self.chunker.chunk_summary(
                        repository_id,
                        {
                            "id": summary.id,
                            "summary_type": summary.summary_type,
                            "title": summary.title,
                            "content": summary.content,
                            "scope": summary.scope,
                            "generated_by": summary.generated_by,
                            "model_used": summary.model_used,
                        },
                    )
                    chunks.append(chunk)
                except Exception as exc:
                    logger.warning(
                        "Failed to chunk summary — skipping",
                        summary_id=str(summary.id),
                        error=str(exc),
                    )
        except Exception as exc:
            logger.error(
                "Failed to query summaries for chunking", error=str(exc)
            )

        return chunks

    async def _embed_and_store(self, chunks: list[Chunk]) -> dict:
        """
        Batch-embed chunks and store vectors to Qdrant.
        Also records each embedding in the repository_embeddings table
        for future deduplication.
        """
        from src.modules.repositories.models import RepositoryEmbedding

        created = 0
        failed = 0

        for i in range(0, len(chunks), self.batch_size):
            batch = chunks[i : i + self.batch_size]
            texts = [c.content for c in batch]

            try:
                vectors = await self.provider.embed_batch(texts)
            except Exception as exc:
                logger.error(
                    "Embedding batch failed",
                    batch_start=i,
                    batch_size=len(batch),
                    error=str(exc),
                )
                failed += len(batch)
                continue

            # Store to Qdrant
            try:
                await self.store.upsert_batch(batch, vectors)
            except Exception as exc:
                logger.error(
                    "Qdrant upsert failed for batch",
                    batch_start=i,
                    error=str(exc),
                )
                failed += len(batch)
                continue

            # Record embeddings in DB for deduplication tracking
            for chunk, vector in zip(batch, vectors):
                if not vector or all(v == 0.0 for v in vector):
                    failed += 1
                    continue
                try:
                    from src.modules.repositories.embeddings.qdrant_store import (
                        QdrantVectorStore,
                    )
                    from uuid import uuid5, NAMESPACE_DNS

                    qdrant_point_id = str(
                        uuid5(NAMESPACE_DNS, chunk.chunk_id)
                    )
                    embedding_record = RepositoryEmbedding(
                        repository_id=UUID(chunk.repository_id),
                        chunk_type=chunk.chunk_type.value,
                        source_id=chunk.source_id,
                        content_hash=chunk.content_hash,
                        qdrant_point_id=qdrant_point_id,
                        embedding_model=self.provider.model,
                    )
                    self.session.add(embedding_record)
                    created += 1
                except Exception as exc:
                    logger.warning(
                        "Failed to record embedding metadata",
                        chunk_id=chunk.chunk_id,
                        error=str(exc),
                    )

            # Flush DB records after each batch
            try:
                await self.session.flush()
            except Exception as exc:
                logger.error(
                    "DB flush failed after embedding batch", error=str(exc)
                )

        try:
            await self.session.commit()
        except Exception as exc:
            logger.error("DB commit failed after embedding pipeline", error=str(exc))

        logger.info(
            "Embedding pipeline batch complete",
            created=created,
            failed=failed,
        )
        return {"created": created, "failed": failed}

    async def _is_already_embedded(self, chunk: Chunk) -> bool:
        """
        Check if this exact content hash is already in the repository_embeddings table.
        Returns True when the content hasn't changed and embedding exists.
        """
        from src.modules.repositories.models import RepositoryEmbedding

        try:
            result = await self.session.execute(
                select(RepositoryEmbedding.id).where(
                    and_(
                        RepositoryEmbedding.repository_id
                        == UUID(chunk.repository_id),
                        RepositoryEmbedding.source_id == chunk.source_id,
                        RepositoryEmbedding.content_hash == chunk.content_hash,
                    )
                ).limit(1)
            )
            return result.first() is not None
        except Exception as exc:
            logger.warning(
                "Failed to check existing embedding — will re-embed",
                chunk_id=chunk.chunk_id,
                error=str(exc),
            )
            return False

    @staticmethod
    def _is_uuid(value: str) -> bool:
        """Return True if value is a valid UUID string."""
        try:
            UUID(value)
            return True
        except (ValueError, AttributeError):
            return False
