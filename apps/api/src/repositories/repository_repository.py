from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.repositories.models import (
    IngestionStatus,
    Repository,
    RepositoryClass,
    RepositoryEmbedding,
    RepositoryFile,
    RepositoryFinding,
    RepositoryFunction,
    RepositoryGraphEdge,
    RepositoryGraphNode,
    RepositoryModelUsage,
    RepositoryPrompt,
    RepositorySummary,
    RepositoryTool,
)
from src.repositories.base import BaseRepository


class RepositoryRepository(BaseRepository[Repository]):
    """Repository for Repository and all child intelligence entities."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Repository, session)

    # ─── Repository-level queries ─────────────────────────────────────────────

    async def get_by_project(
        self,
        project_id: uuid.UUID,
        status: Optional[IngestionStatus] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[Repository], int]:
        """
        Return all repositories for a project, optionally filtered by ingestion status.
        Returns (repositories, total_count).
        """
        base_q = select(Repository).where(
            Repository.project_id == project_id,
            Repository.ingestion_status != IngestionStatus.failed,
        )
        if status is not None:
            base_q = base_q.where(Repository.ingestion_status == status)

        count_result = await self.session.execute(
            select(func.count()).select_from(base_q.subquery())
        )
        total = count_result.scalar_one()

        result = await self.session.execute(
            base_q.order_by(Repository.created_at.desc()).offset(skip).limit(limit)
        )
        repos = list(result.scalars().all())
        return repos, total

    async def get_by_github_url(self, github_url: str) -> Optional[Repository]:
        """Find a repository by its GitHub URL."""
        result = await self.session.execute(
            select(Repository).where(Repository.github_url == github_url)
        )
        return result.scalar_one_or_none()

    async def update_status(
        self,
        id: uuid.UUID,
        status: IngestionStatus,
        error: Optional[str] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
    ) -> Optional[Repository]:
        """Update the ingestion status and associated timestamps."""
        values: dict[str, Any] = {"ingestion_status": status}
        if error is not None:
            values["ingestion_error"] = error
        if started_at is not None:
            values["ingestion_started_at"] = started_at
        if completed_at is not None:
            values["ingestion_completed_at"] = completed_at

        await self.session.execute(
            update(Repository).where(Repository.id == id).values(**values)
        )
        await self.session.flush()
        return await self.get_by_id(id)

    async def update_ingestion_progress(
        self,
        id: uuid.UUID,
        **kwargs: Any,
    ) -> Optional[Repository]:
        """
        Update arbitrary ingestion-related fields.
        Accepted kwargs: primary_language, detected_frameworks, file_count,
        total_lines, last_commit_sha, last_indexed_at, architecture_summary,
        ingestion_error.
        """
        allowed_fields = {
            "primary_language",
            "detected_frameworks",
            "file_count",
            "total_lines",
            "last_commit_sha",
            "last_indexed_at",
            "architecture_summary",
            "ingestion_error",
            "ingestion_status",
            "ingestion_started_at",
            "ingestion_completed_at",
            "local_path",
        }
        values = {k: v for k, v in kwargs.items() if k in allowed_fields}
        if not values:
            return await self.get_by_id(id)

        await self.session.execute(
            update(Repository).where(Repository.id == id).values(**values)
        )
        await self.session.flush()
        return await self.get_by_id(id)

    async def archive(self, id: uuid.UUID) -> Optional[Repository]:
        """Mark a repository as archived (soft delete)."""
        # IngestionStatus doesn't have 'archived' — store it via a dedicated
        # field or map to failed + set error. In the full model, RepositoryStatus
        # has archived; we update ingestion_status to indicate terminal state.
        await self.session.execute(
            update(Repository)
            .where(Repository.id == id)
            .values(
                ingestion_status=IngestionStatus.failed,
                ingestion_error="Repository archived by user",
            )
        )
        await self.session.flush()
        return await self.get_by_id(id)

    # ─── File queries ─────────────────────────────────────────────────────────

    async def get_files(
        self,
        repo_id: uuid.UUID,
        language: Optional[str] = None,
        file_type: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> list[RepositoryFile]:
        """Return repository files with optional filters."""
        q = select(RepositoryFile).where(RepositoryFile.repository_id == repo_id)
        if language is not None:
            q = q.where(RepositoryFile.language == language)
        if file_type is not None:
            q = q.where(RepositoryFile.file_type == file_type)
        q = q.order_by(RepositoryFile.path).offset(skip).limit(limit)
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def count_files(self, repo_id: uuid.UUID) -> int:
        """Count all files for a repository."""
        result = await self.session.execute(
            select(func.count())
            .select_from(RepositoryFile)
            .where(RepositoryFile.repository_id == repo_id)
        )
        return result.scalar_one()

    async def upsert_file(
        self,
        repo_id: uuid.UUID,
        path: str,
        **data: Any,
    ) -> RepositoryFile:
        """
        Insert a repository file or update it if the (repository_id, path) already exists.
        Returns the upserted RepositoryFile.
        """
        stmt = (
            pg_insert(RepositoryFile)
            .values(
                repository_id=repo_id,
                path=path,
                **data,
            )
            .on_conflict_do_update(
                constraint="uq_repository_files_repo_path",
                set_={k: v for k, v in data.items()},
            )
            .returning(RepositoryFile)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        row = result.scalar_one()
        return row

    async def delete_stale_files(
        self,
        repo_id: uuid.UUID,
        current_paths: set[str],
    ) -> int:
        """
        Delete repository file records whose paths are NOT in current_paths.
        Returns the count of deleted records.
        """
        result = await self.session.execute(
            delete(RepositoryFile)
            .where(
                RepositoryFile.repository_id == repo_id,
                RepositoryFile.path.not_in(current_paths),
            )
            .returning(RepositoryFile.id)
        )
        await self.session.flush()
        return len(result.all())

    # ─── Function queries ─────────────────────────────────────────────────────

    async def get_functions(
        self,
        repo_id: uuid.UUID,
        skip: int = 0,
        limit: int = 50,
    ) -> list[RepositoryFunction]:
        """Return repository functions (paginated)."""
        result = await self.session.execute(
            select(RepositoryFunction)
            .where(RepositoryFunction.repository_id == repo_id)
            .order_by(RepositoryFunction.qualified_name)
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    # ─── Prompt queries ───────────────────────────────────────────────────────

    async def get_prompts(
        self,
        repo_id: uuid.UUID,
        prompt_type: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> list[RepositoryPrompt]:
        """Return prompts for a repository with optional type filter."""
        q = select(RepositoryPrompt).where(RepositoryPrompt.repository_id == repo_id)
        if prompt_type is not None:
            q = q.where(RepositoryPrompt.prompt_type == prompt_type)
        q = q.order_by(RepositoryPrompt.created_at.desc()).offset(skip).limit(limit)
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def get_prompts_paginated(
        self,
        repo_id: uuid.UUID,
        prompt_type: Optional[str] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[RepositoryPrompt], int]:
        """Return prompts with total count for pagination."""
        base_q = select(RepositoryPrompt).where(
            RepositoryPrompt.repository_id == repo_id
        )
        if prompt_type is not None:
            base_q = base_q.where(RepositoryPrompt.prompt_type == prompt_type)

        count_result = await self.session.execute(
            select(func.count()).select_from(base_q.subquery())
        )
        total = count_result.scalar_one()

        result = await self.session.execute(
            base_q.order_by(RepositoryPrompt.created_at.desc()).offset(skip).limit(limit)
        )
        prompts = list(result.scalars().all())
        return prompts, total

    # ─── Model usage queries ──────────────────────────────────────────────────

    async def get_models(
        self,
        repo_id: uuid.UUID,
    ) -> list[RepositoryModelUsage]:
        """Return all model usages for a repository."""
        result = await self.session.execute(
            select(RepositoryModelUsage)
            .where(RepositoryModelUsage.repository_id == repo_id)
            .order_by(
                RepositoryModelUsage.usage_count.desc(),  # type: ignore[attr-defined]
                RepositoryModelUsage.model_identifier,
            )
        )
        return list(result.scalars().all())

    # ─── Tool queries ─────────────────────────────────────────────────────────

    async def get_tools(
        self,
        repo_id: uuid.UUID,
    ) -> list[RepositoryTool]:
        """Return all tools defined in a repository."""
        result = await self.session.execute(
            select(RepositoryTool)
            .where(RepositoryTool.repository_id == repo_id)
            .order_by(RepositoryTool.name)
        )
        return list(result.scalars().all())

    # ─── Graph queries ────────────────────────────────────────────────────────

    async def get_graph_nodes(
        self,
        repo_id: uuid.UUID,
        node_type: Optional[str] = None,
        limit: int = 500,
    ) -> list[RepositoryGraphNode]:
        """Return graph nodes for a repository, optionally filtered by type."""
        q = select(RepositoryGraphNode).where(
            RepositoryGraphNode.repository_id == repo_id
        )
        if node_type is not None:
            q = q.where(RepositoryGraphNode.node_type == node_type)
        q = q.order_by(RepositoryGraphNode.node_type, RepositoryGraphNode.label).limit(limit)
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def get_graph_edges(
        self,
        repo_id: uuid.UUID,
        source_node_id: Optional[str] = None,
    ) -> list[RepositoryGraphEdge]:
        """Return graph edges, optionally filtered by source node."""
        q = select(RepositoryGraphEdge).where(
            RepositoryGraphEdge.repository_id == repo_id
        )
        if source_node_id is not None:
            q = q.where(RepositoryGraphEdge.source_node_id == source_node_id)
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def bulk_create_nodes(
        self,
        nodes: list[dict[str, Any]],
    ) -> int:
        """
        Bulk insert graph nodes.
        Skips duplicates based on (repository_id, node_id) unique constraint.
        Returns the number of rows actually inserted.
        """
        if not nodes:
            return 0

        stmt = (
            pg_insert(RepositoryGraphNode)
            .values(nodes)
            .on_conflict_do_nothing(
                constraint="uq_graph_nodes_repo_node"
            )
            .returning(RepositoryGraphNode.id)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return len(result.all())

    async def bulk_create_edges(
        self,
        edges: list[dict[str, Any]],
    ) -> int:
        """
        Bulk insert graph edges.
        Returns the number of rows inserted.
        """
        if not edges:
            return 0

        stmt = insert(RepositoryGraphEdge).values(edges)
        await self.session.execute(stmt)
        await self.session.flush()
        return len(edges)

    # ─── Summary queries ──────────────────────────────────────────────────────

    async def get_summaries(
        self,
        repo_id: uuid.UUID,
        summary_type: Optional[str] = None,
    ) -> list[RepositorySummary]:
        """Return summaries for a repository."""
        q = select(RepositorySummary).where(
            RepositorySummary.repository_id == repo_id
        )
        if summary_type is not None:
            q = q.where(RepositorySummary.summary_type == summary_type)
        q = q.order_by(RepositorySummary.summary_type, RepositorySummary.created_at.desc())
        result = await self.session.execute(q)
        return list(result.scalars().all())

    # ─── Finding queries ──────────────────────────────────────────────────────

    async def get_findings(
        self,
        repo_id: uuid.UUID,
        finding_type: Optional[str] = None,
        severity: Optional[str] = None,
    ) -> list[RepositoryFinding]:
        """Return findings for a repository."""
        q = select(RepositoryFinding).where(
            RepositoryFinding.repository_id == repo_id
        )
        if finding_type is not None:
            q = q.where(RepositoryFinding.finding_type == finding_type)
        if severity is not None:
            q = q.where(RepositoryFinding.severity == severity)
        q = q.order_by(RepositoryFinding.severity, RepositoryFinding.created_at.desc())
        result = await self.session.execute(q)
        return list(result.scalars().all())

    # ─── Embedding queries ────────────────────────────────────────────────────

    async def get_embeddings_by_hash(
        self,
        repo_id: uuid.UUID,
        content_hash: str,
    ) -> list[RepositoryEmbedding]:
        """Return embeddings matching the given content hash for a repository."""
        result = await self.session.execute(
            select(RepositoryEmbedding).where(
                RepositoryEmbedding.repository_id == repo_id,
                RepositoryEmbedding.content_hash == content_hash,
            )
        )
        return list(result.scalars().all())

    async def count_embeddings(self, repo_id: uuid.UUID) -> int:
        """Count all embedding records for a repository."""
        result = await self.session.execute(
            select(func.count())
            .select_from(RepositoryEmbedding)
            .where(RepositoryEmbedding.repository_id == repo_id)
        )
        return result.scalar_one()

    async def upsert_embedding(
        self,
        repo_id: uuid.UUID,
        chunk_type: str,
        source_id: str,
        content_hash: str,
        qdrant_point_id: str,
        embedding_model: str,
    ) -> RepositoryEmbedding:
        """
        Insert an embedding record or update qdrant_point_id if content_hash changed.
        Uses (repository_id, source_id, chunk_type) as the logical unique key.
        """
        # Check for existing record by source_id + chunk_type
        result = await self.session.execute(
            select(RepositoryEmbedding).where(
                RepositoryEmbedding.repository_id == repo_id,
                RepositoryEmbedding.source_id == source_id,
                RepositoryEmbedding.chunk_type == chunk_type,
            )
        )
        existing = result.scalar_one_or_none()

        if existing is not None:
            existing.content_hash = content_hash
            existing.qdrant_point_id = qdrant_point_id
            existing.embedding_model = embedding_model
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        new_embedding = RepositoryEmbedding(
            repository_id=repo_id,
            chunk_type=chunk_type,
            source_id=source_id,
            content_hash=content_hash,
            qdrant_point_id=qdrant_point_id,
            embedding_model=embedding_model,
        )
        self.session.add(new_embedding)
        await self.session.flush()
        await self.session.refresh(new_embedding)
        return new_embedding

    # ─── Bulk deletion for class/function cleanup ─────────────────────────────

    async def delete_functions_for_file(self, file_id: uuid.UUID) -> int:
        """Delete all functions belonging to a file (used during incremental reindex)."""
        result = await self.session.execute(
            delete(RepositoryFunction)
            .where(RepositoryFunction.file_id == file_id)
            .returning(RepositoryFunction.id)
        )
        await self.session.flush()
        return len(result.all())

    async def delete_classes_for_file(self, file_id: uuid.UUID) -> int:
        """Delete all classes belonging to a file (used during incremental reindex)."""
        result = await self.session.execute(
            delete(RepositoryClass)
            .where(RepositoryClass.file_id == file_id)
            .returning(RepositoryClass.id)
        )
        await self.session.flush()
        return len(result.all())

    async def clear_graph(self, repo_id: uuid.UUID) -> None:
        """Delete all graph nodes and edges for a repository (full reindex)."""
        await self.session.execute(
            delete(RepositoryGraphEdge).where(
                RepositoryGraphEdge.repository_id == repo_id
            )
        )
        await self.session.execute(
            delete(RepositoryGraphNode).where(
                RepositoryGraphNode.repository_id == repo_id
            )
        )
        await self.session.flush()
