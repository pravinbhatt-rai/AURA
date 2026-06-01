"""
Repository Memory Service
--------------------------
Stores and retrieves persistent layered memory for repositories.

Memory is the "why" — it records decisions, failures, and successful patterns
that aren't visible in the code structure itself.

Memory layers:
  structural    — how the code is organized
  architectural — why architecture decisions were made
  execution     — what happened at runtime (from observability)
  optimization  — what was changed and why (from optimization engine)
  evaluation    — how the agent performed (from evaluation engine)
  deployment    — deployment history and incidents
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


class RepositoryMemoryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def remember(
        self,
        repository_id: UUID,
        layer: str,
        key: str,
        content: str,
        source: str = "system",
        importance: int = 5,
        confidence: float = 0.8,
        tags: list[str] | None = None,
    ) -> dict:
        """Store a memory. Overwrites if key already exists."""
        from src.repositories.reasoning_repository import ReasoningRepository
        repo = ReasoningRepository(self.session)

        mem = await repo.upsert_memory(repository_id, layer, key, {
            "content": content,
            "source": source,
            "importance": importance,
            "confidence": confidence,
            "tags": tags or [],
        })
        return {"id": str(mem.id), "key": key, "layer": layer}

    async def recall(
        self,
        repository_id: UUID,
        layer: str | None = None,
        query_concepts: list[str] | None = None,
        min_importance: int = 1,
    ) -> list[dict]:
        """
        Retrieve memory entries.
        If query_concepts provided, filter by tags/key matching.
        """
        from src.repositories.reasoning_repository import ReasoningRepository
        repo = ReasoningRepository(self.session)

        entries = await repo.get_memory(repository_id, layer)

        # Filter by importance
        entries = [e for e in entries if e.importance >= min_importance]

        # Filter by concepts if provided
        if query_concepts:
            query_lower = [c.lower() for c in query_concepts]
            filtered = []
            for e in entries:
                key_lower = e.key.lower()
                tags_lower = [t.lower() for t in (e.tags or [])]
                content_lower = (e.content or "").lower()[:200]
                if any(
                    c in key_lower or c in " ".join(tags_lower) or c in content_lower
                    for c in query_lower
                ):
                    filtered.append(e)
            entries = filtered

        # Sort by importance desc
        entries = sorted(entries, key=lambda x: x.importance, reverse=True)

        return [
            {
                "layer": e.layer,
                "key": e.key,
                "content": e.content,
                "source": e.source,
                "importance": e.importance,
                "confidence": e.confidence,
                "tags": e.tags or [],
            }
            for e in entries[:20]
        ]

    async def absorb_from_analysis(self, repository_id: UUID, analysis_run_id: UUID) -> int:
        """
        Absorb relevant findings from an analysis run into memory.
        Converts findings into persistent memory entries.
        """
        from src.repositories.analysis_repository import AnalysisRepository
        analysis_repo = AnalysisRepository(self.session)

        findings = await analysis_repo.get_findings(analysis_run_id)
        absorbed = 0

        for finding in findings:
            if finding.severity in ("critical", "high"):
                await self.remember(
                    repository_id,
                    layer="architectural",
                    key=f"analysis_{finding.category}_{finding.id!s:.8}",
                    content=f"[{finding.severity.upper()}] {finding.title}: {finding.description[:300]}",
                    source="analysis",
                    importance=9 if finding.severity == "critical" else 7,
                    tags=[finding.category, finding.severity],
                )
                absorbed += 1

        return absorbed

    async def absorb_from_evaluation(self, repository_id: UUID, evaluation_run_id: UUID) -> int:
        """Absorb evaluation certification and scores into memory."""
        from src.repositories.evaluation_repository import EvaluationRepository
        eval_repo = EvaluationRepository(self.session)

        run = await eval_repo.get_by_id(evaluation_run_id)
        if not run:
            return 0

        content = (
            f"Evaluation completed: {run.tests_passed}/{run.total_tests} tests passed. "
            f"Overall score: {run.overall_score:.1f}/100. "
            f"Certification: {run.certification_level}."
        )

        await self.remember(
            repository_id,
            layer="evaluation",
            key=f"eval_{str(evaluation_run_id)[:8]}",
            content=content,
            source="evaluation",
            importance=7,
            tags=["evaluation", run.certification_level or "none"],
        )
        return 1

    async def take_snapshot(
        self,
        repository_id: UUID,
        snapshot_type: str = "manual",
        notes: str | None = None,
    ) -> dict:
        """Take a point-in-time snapshot of the repository's current state."""
        from src.repositories.reasoning_repository import ReasoningRepository
        from src.repositories.repository_repository import RepositoryRepository
        from src.repositories.learning_repository import LearningRepository

        reason_repo = ReasoningRepository(self.session)
        repo_repo = RepositoryRepository(self.session)
        learn_repo = LearningRepository(self.session)

        repo = await repo_repo.get_by_id(repository_id)
        if not repo:
            raise ValueError(f"Repository {repository_id} not found")

        dna = await learn_repo.get_agent_dna(repository_id)

        state = {
            "name": repo.name,
            "framework": repo.detected_frameworks or [],
            "file_count": repo.file_count,
            "status": repo.ingestion_status,
            "agent_dna": {
                "agent_type": dna.agent_type if dna else None,
                "complexity_score": dna.complexity_score if dna else None,
                "risk_score": dna.risk_score if dna else None,
            } if dna else {},
        }

        snap = await reason_repo.create_snapshot(
            repository_id,
            snapshot_type,
            state,
            notes=notes,
        )

        return {"id": str(snap.id), "snapshot_type": snapshot_type, "taken_at": snap.taken_at.isoformat()}
