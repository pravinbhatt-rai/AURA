from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings

logger = structlog.get_logger(__name__)


class RepositoryMemoryStore:
    """
    Repository memory provides cached, structured access to repository knowledge.

    Before calling an LLM for analysis, check memory first.

    Memory types:
    - structural: file layout, class/function inventory (queried from DB)
    - semantic:   embeddings in Qdrant (vector similarity search)
    - summary:    generated summaries (stored in repository_summaries)
    - findings:   past analysis results (stored in repository_findings)
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    # ── Structural context ────────────────────────────────────────────────────

    async def get_structural_context(self, repository_id: UUID) -> dict:
        """
        Get structured context about the repository without embeddings.

        Returns a dict with keys:
          files, functions, classes, prompts, tools, models, summaries,
          graph_summary (node/edge counts).
        """
        from src.modules.repositories.models import (
            Repository,
            RepositoryFile,
            RepositoryFunction,
            RepositoryClass,
            RepositoryPrompt,
            RepositoryTool,
            RepositoryModelUsage,
            RepositorySummary,
            RepositoryGraphNode,
            RepositoryGraphEdge,
        )

        try:
            # Repository meta
            repo_result = await self.session.execute(
                select(Repository).where(Repository.id == repository_id)
            )
            repo = repo_result.scalar_one_or_none()
            if repo is None:
                return {}

            # File list (path + language + file_type)
            file_result = await self.session.execute(
                select(
                    RepositoryFile.path,
                    RepositoryFile.language,
                    RepositoryFile.file_type,
                    RepositoryFile.line_count,
                    RepositoryFile.is_entry_point,
                ).where(RepositoryFile.repository_id == repository_id)
            )
            files = [
                {
                    "path": r.path,
                    "language": r.language,
                    "file_type": r.file_type,
                    "line_count": r.line_count,
                    "is_entry_point": r.is_entry_point,
                }
                for r in file_result.all()
            ]

            # Functions (qualified_name, language, is_async)
            func_result = await self.session.execute(
                select(
                    RepositoryFunction.qualified_name,
                    RepositoryFunction.language,
                    RepositoryFunction.is_async,
                    RepositoryFunction.is_method,
                    RepositoryFunction.parent_class,
                ).where(RepositoryFunction.repository_id == repository_id)
            )
            functions = [
                {
                    "qualified_name": r.qualified_name,
                    "language": r.language,
                    "is_async": r.is_async,
                    "is_method": r.is_method,
                    "parent_class": r.parent_class,
                }
                for r in func_result.all()
            ]

            # Classes
            class_result = await self.session.execute(
                select(
                    RepositoryClass.qualified_name,
                    RepositoryClass.language,
                    RepositoryClass.base_classes,
                    RepositoryClass.method_count,
                ).where(RepositoryClass.repository_id == repository_id)
            )
            classes = [
                {
                    "qualified_name": r.qualified_name,
                    "language": r.language,
                    "base_classes": r.base_classes,
                    "method_count": r.method_count,
                }
                for r in class_result.all()
            ]

            # Prompts (name, type)
            prompt_result = await self.session.execute(
                select(
                    RepositoryPrompt.name,
                    RepositoryPrompt.prompt_type,
                    RepositoryPrompt.model_used,
                ).where(RepositoryPrompt.repository_id == repository_id)
            )
            prompts = [
                {
                    "name": r.name,
                    "prompt_type": r.prompt_type,
                    "model_used": r.model_used,
                }
                for r in prompt_result.all()
            ]

            # Tools
            tool_result = await self.session.execute(
                select(
                    RepositoryTool.name,
                    RepositoryTool.tool_type,
                    RepositoryTool.description,
                    RepositoryTool.framework,
                ).where(RepositoryTool.repository_id == repository_id)
            )
            tools = [
                {
                    "name": r.name,
                    "tool_type": r.tool_type,
                    "description": r.description,
                    "framework": r.framework,
                }
                for r in tool_result.all()
            ]

            # Models
            model_result = await self.session.execute(
                select(
                    RepositoryModelUsage.model_identifier,
                    RepositoryModelUsage.provider,
                    RepositoryModelUsage.usage_type,
                    RepositoryModelUsage.usage_count,
                ).where(RepositoryModelUsage.repository_id == repository_id)
            )
            models = [
                {
                    "model_identifier": r.model_identifier,
                    "provider": r.provider,
                    "usage_type": r.usage_type,
                    "usage_count": r.usage_count,
                }
                for r in model_result.all()
            ]

            # Graph counts
            node_count_result = await self.session.execute(
                select(RepositoryGraphNode.id).where(
                    RepositoryGraphNode.repository_id == repository_id
                )
            )
            edge_count_result = await self.session.execute(
                select(RepositoryGraphEdge.id).where(
                    RepositoryGraphEdge.repository_id == repository_id
                )
            )
            node_count = len(node_count_result.all())
            edge_count = len(edge_count_result.all())

            return {
                "repository_id": str(repository_id),
                "name": repo.name,
                "primary_language": repo.primary_language,
                "detected_frameworks": repo.detected_frameworks,
                "file_count": repo.file_count,
                "total_lines": repo.total_lines,
                "last_commit_sha": repo.last_commit_sha,
                "ingestion_status": repo.ingestion_status.value,
                "files": files,
                "functions": functions,
                "classes": classes,
                "prompts": prompts,
                "tools": tools,
                "models": models,
                "graph_summary": {
                    "node_count": node_count,
                    "edge_count": edge_count,
                },
            }

        except Exception as exc:
            logger.error(
                "Failed to get structural context",
                repository_id=str(repository_id),
                error=str(exc),
            )
            return {}

    # ── Semantic context ──────────────────────────────────────────────────────

    async def get_relevant_context(
        self,
        repository_id: UUID,
        query: str,
        max_tokens: int = 4000,
    ) -> str:
        """
        Get context for a specific query, keeping within the token budget.

        Uses Qdrant for semantic retrieval + the architecture summary for overview.
        Returns a formatted string ready to inject into an LLM prompt.
        """
        parts: list[str] = []

        # Always include the architecture summary at the top
        arch_summary = await self.get_architecture_context(repository_id)
        if arch_summary:
            parts.append(f"=== Architecture Summary ===\n{arch_summary}")

        # Estimate tokens used so far (~4 chars/token)
        used_chars = sum(len(p) for p in parts)
        budget_chars = max_tokens * 4 - used_chars - 200  # leave headroom

        if budget_chars <= 0:
            return "\n\n".join(parts)

        # Semantic search via Qdrant
        try:
            from src.modules.repositories.embeddings.openai_provider import (
                OpenAIEmbeddingProvider,
            )
            from src.modules.repositories.embeddings.qdrant_store import (
                QdrantVectorStore,
            )

            settings = self.settings
            if not getattr(settings, "OPENAI_API_KEY", ""):
                logger.debug("Skipping semantic search — no OPENAI_API_KEY")
            else:
                provider = OpenAIEmbeddingProvider(
                    api_key=settings.OPENAI_API_KEY
                )
                store = QdrantVectorStore(
                    host=getattr(settings, "QDRANT_HOST", "localhost"),
                    port=getattr(settings, "QDRANT_PORT", 6333),
                    api_key=getattr(settings, "QDRANT_API_KEY", None) or None,
                )

                query_vector = await provider.embed_single(query)
                if query_vector and any(v != 0.0 for v in query_vector):
                    hits = await store.search(
                        query_vector=query_vector,
                        repository_id=str(repository_id),
                        limit=10,
                        score_threshold=0.3,
                    )

                    if hits:
                        semantic_parts: list[str] = []
                        remaining = budget_chars
                        for hit in hits:
                            preview = hit.get("content_preview", "")
                            meta = hit.get("metadata", {})
                            chunk_type = hit.get("chunk_type", "unknown")
                            score = hit.get("score", 0.0)
                            label = meta.get("file_path") or meta.get(
                                "function_name"
                            ) or meta.get("class_name") or chunk_type

                            snippet = (
                                f"[{chunk_type}] {label} (score: {score:.2f})\n"
                                f"{preview}"
                            )
                            if len(snippet) <= remaining:
                                semantic_parts.append(snippet)
                                remaining -= len(snippet)
                            else:
                                semantic_parts.append(snippet[:remaining])
                                break

                        if semantic_parts:
                            parts.append(
                                "=== Relevant Code Sections ===\n"
                                + "\n\n---\n".join(semantic_parts)
                            )

        except Exception as exc:
            logger.warning(
                "Semantic context retrieval failed — continuing without it",
                repository_id=str(repository_id),
                error=str(exc),
            )

        return "\n\n".join(parts)

    # ── Architecture summary ──────────────────────────────────────────────────

    async def get_architecture_context(self, repository_id: UUID) -> str:
        """
        Get the pre-computed architecture summary string.
        Checks repository.architecture_summary first, then repository_summaries table.
        """
        from src.modules.repositories.models import Repository, RepositorySummary

        try:
            repo_result = await self.session.execute(
                select(Repository.architecture_summary).where(
                    Repository.id == repository_id
                )
            )
            row = repo_result.first()
            if row and row[0]:
                return row[0]

            # Fallback: look in summaries table for an "architecture" type
            summary_result = await self.session.execute(
                select(RepositorySummary.content).where(
                    and_(
                        RepositorySummary.repository_id == repository_id,
                        RepositorySummary.summary_type == "architecture",
                    )
                ).limit(1)
            )
            summary_row = summary_result.first()
            if summary_row and summary_row[0]:
                return summary_row[0]

        except Exception as exc:
            logger.error(
                "Failed to get architecture context",
                repository_id=str(repository_id),
                error=str(exc),
            )

        return ""

    # ── Findings ──────────────────────────────────────────────────────────────

    async def update_finding(
        self,
        repository_id: UUID,
        finding_type: str,
        data: dict,
    ) -> None:
        """
        Store an analysis finding.
        If a finding of the same type and title already exists, update it;
        otherwise insert a new record.
        """
        from src.modules.repositories.models import RepositoryFinding

        try:
            title = data.get("title", finding_type)
            description = data.get("description", "")
            severity = data.get("severity")
            file_path = data.get("file_path")
            line_number = data.get("line_number")
            metadata = {
                k: v
                for k, v in data.items()
                if k not in ("title", "description", "severity", "file_path", "line_number")
            }

            # Check if a finding with the same title already exists
            existing_result = await self.session.execute(
                select(RepositoryFinding).where(
                    and_(
                        RepositoryFinding.repository_id == repository_id,
                        RepositoryFinding.finding_type == finding_type,
                        RepositoryFinding.title == title,
                    )
                ).limit(1)
            )
            existing = existing_result.scalar_one_or_none()

            if existing:
                existing.description = description
                existing.severity = severity
                existing.file_path = file_path
                existing.line_number = line_number
                existing.metadata = metadata
            else:
                finding = RepositoryFinding(
                    repository_id=repository_id,
                    finding_type=finding_type,
                    title=title,
                    description=description,
                    severity=severity,
                    file_path=file_path,
                    line_number=line_number,
                    metadata=metadata,
                )
                self.session.add(finding)

            await self.session.flush()

        except Exception as exc:
            logger.error(
                "Failed to update finding",
                repository_id=str(repository_id),
                finding_type=finding_type,
                error=str(exc),
            )

    async def get_findings(
        self,
        repository_id: UUID,
        finding_type: str | None = None,
    ) -> list:
        """
        Retrieve analysis findings, optionally filtered by type.
        Returns a list of dicts.
        """
        from src.modules.repositories.models import RepositoryFinding

        try:
            conditions = [RepositoryFinding.repository_id == repository_id]
            if finding_type:
                conditions.append(RepositoryFinding.finding_type == finding_type)

            result = await self.session.execute(
                select(RepositoryFinding).where(and_(*conditions))
            )
            findings = result.scalars().all()

            return [
                {
                    "id": str(f.id),
                    "finding_type": f.finding_type,
                    "severity": f.severity,
                    "title": f.title,
                    "description": f.description,
                    "file_path": f.file_path,
                    "line_number": f.line_number,
                    "metadata": f.metadata,
                }
                for f in findings
            ]

        except Exception as exc:
            logger.error(
                "Failed to get findings",
                repository_id=str(repository_id),
                error=str(exc),
            )
            return []

    # ── Readiness check ───────────────────────────────────────────────────────

    async def is_ready(self, repository_id: UUID) -> bool:
        """
        Check if the repository has been fully indexed and is ready for queries.
        A repository is ready when ingestion_status == 'ready'.
        """
        from src.modules.repositories.models import Repository, IngestionStatus

        try:
            result = await self.session.execute(
                select(Repository.ingestion_status).where(
                    Repository.id == repository_id
                )
            )
            row = result.first()
            if row is None:
                return False
            return row[0] == IngestionStatus.ready

        except Exception as exc:
            logger.error(
                "Failed to check repository readiness",
                repository_id=str(repository_id),
                error=str(exc),
            )
            return False
