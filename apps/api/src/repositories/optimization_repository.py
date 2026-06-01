from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.modules.optimization.models import (
    EffortLevel,
    OptimizationBeforeAfter,
    OptimizationFinding,
    OptimizationKnowledge,
    OptimizationPatch,
    OptimizationRecommendation,
    OptimizationRun,
    OptimizationScore,
    OptimizationSimulation,
    OptimizationStatus,
)
from src.repositories.base import BaseRepository


class OptimizationRepository(BaseRepository[OptimizationRun]):
    """Repository for all optimization-related database operations."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(OptimizationRun, session)

    # ── OptimizationRun ───────────────────────────────────────────────────────

    async def get_by_repository(
        self,
        repo_id: uuid.UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[OptimizationRun]:
        """Return all optimization runs for a repository, most recent first."""
        result = await self.session.execute(
            select(OptimizationRun)
            .where(OptimizationRun.repository_id == repo_id)
            .order_by(OptimizationRun.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_with_all(
        self, run_id: uuid.UUID
    ) -> Optional[OptimizationRun]:
        """
        Return an OptimizationRun with all sub-relationships eagerly loaded.
        Recommendations are limited to top 20 by priority via post-load filtering.
        Returns None if not found.
        """
        result = await self.session.execute(
            select(OptimizationRun)
            .where(OptimizationRun.id == run_id)
            .options(
                selectinload(OptimizationRun.findings),
                selectinload(OptimizationRun.recommendations),
                selectinload(OptimizationRun.simulation),
                selectinload(OptimizationRun.scores),
                selectinload(OptimizationRun.patches),
                selectinload(OptimizationRun.before_after),
            )
        )
        run = result.scalar_one_or_none()
        if run is not None and run.recommendations:
            # Enforce top-20 by priority in memory
            run.recommendations = sorted(
                run.recommendations, key=lambda r: r.priority
            )[:20]
        return run

    async def create_run(
        self,
        project_id: uuid.UUID,
        repo_id: uuid.UUID,
        triggered_by: Optional[uuid.UUID],
        analysis_run_id: Optional[uuid.UUID],
        eval_run_id: Optional[uuid.UUID],
        config: dict[str, Any],
    ) -> OptimizationRun:
        """Create a new OptimizationRun record in pending status."""
        run = OptimizationRun(
            project_id=project_id,
            repository_id=repo_id,
            triggered_by=triggered_by,
            analysis_run_id=analysis_run_id,
            evaluation_run_id=eval_run_id,
            status=OptimizationStatus.pending,
        )
        self.session.add(run)
        await self.session.flush()
        await self.session.refresh(run)
        return run

    async def update_status(
        self,
        run_id: uuid.UUID,
        status: OptimizationStatus,
        **kwargs: Any,
    ) -> OptimizationRun:
        """
        Update the status of an OptimizationRun and optionally update any other fields.

        Supported kwargs:
            overall_opportunity_score, projected_cost_savings_percent,
            projected_latency_reduction_percent, projected_reliability_gain_percent,
            projected_hallucination_reduction_percent, confidence_score,
            total_recommendations, high_impact_count, estimated_monthly_savings_usd,
            summary, started_at, completed_at, error
        """
        run = await self.get_by_id_or_404(run_id)
        run.status = status
        for field, value in kwargs.items():
            setattr(run, field, value)
        self.session.add(run)
        await self.session.flush()
        await self.session.refresh(run)
        return run

    # ── Bulk creation helpers ─────────────────────────────────────────────────

    async def bulk_create_findings(
        self, findings: list[dict[str, Any]]
    ) -> list[OptimizationFinding]:
        """Bulk-insert OptimizationFinding records."""
        objs = [OptimizationFinding(**f) for f in findings]
        self.session.add_all(objs)
        await self.session.flush()
        for obj in objs:
            await self.session.refresh(obj)
        return objs

    async def bulk_create_recommendations(
        self, recs: list[dict[str, Any]]
    ) -> list[OptimizationRecommendation]:
        """Bulk-insert OptimizationRecommendation records."""
        objs = [OptimizationRecommendation(**r) for r in recs]
        self.session.add_all(objs)
        await self.session.flush()
        for obj in objs:
            await self.session.refresh(obj)
        return objs

    async def bulk_create_patches(
        self, patches: list[dict[str, Any]]
    ) -> list[OptimizationPatch]:
        """Bulk-insert OptimizationPatch records."""
        objs = [OptimizationPatch(**p) for p in patches]
        self.session.add_all(objs)
        await self.session.flush()
        for obj in objs:
            await self.session.refresh(obj)
        return objs

    async def bulk_create_scores(
        self, scores: list[dict[str, Any]]
    ) -> list[OptimizationScore]:
        """Bulk-insert OptimizationScore records."""
        objs = [OptimizationScore(**s) for s in scores]
        self.session.add_all(objs)
        await self.session.flush()
        for obj in objs:
            await self.session.refresh(obj)
        return objs

    # ── Upsert helpers ────────────────────────────────────────────────────────

    async def upsert_simulation(
        self, run_id: uuid.UUID, data: dict[str, Any]
    ) -> OptimizationSimulation:
        """Create or update the OptimizationSimulation for a run."""
        result = await self.session.execute(
            select(OptimizationSimulation).where(
                OptimizationSimulation.optimization_run_id == run_id
            )
        )
        sim = result.scalar_one_or_none()
        if sim is None:
            sim = OptimizationSimulation(optimization_run_id=run_id, **data)
            self.session.add(sim)
        else:
            for field, value in data.items():
                setattr(sim, field, value)
            self.session.add(sim)
        await self.session.flush()
        await self.session.refresh(sim)
        return sim

    async def upsert_score(
        self,
        run_id: uuid.UUID,
        dimension: str,
        opportunity_score: float,
        **kwargs: Any,
    ) -> OptimizationScore:
        """Create or update a single OptimizationScore for a run/dimension pair."""
        result = await self.session.execute(
            select(OptimizationScore).where(
                OptimizationScore.optimization_run_id == run_id,
                OptimizationScore.dimension == dimension,
            )
        )
        score = result.scalar_one_or_none()
        if score is None:
            score = OptimizationScore(
                optimization_run_id=run_id,
                dimension=dimension,
                opportunity_score=opportunity_score,
                **kwargs,
            )
            self.session.add(score)
        else:
            score.opportunity_score = opportunity_score
            for field, value in kwargs.items():
                setattr(score, field, value)
            self.session.add(score)
        await self.session.flush()
        await self.session.refresh(score)
        return score

    async def upsert_before_after(
        self, run_id: uuid.UUID, data: dict[str, Any]
    ) -> OptimizationBeforeAfter:
        """Create or update the OptimizationBeforeAfter for a run."""
        result = await self.session.execute(
            select(OptimizationBeforeAfter).where(
                OptimizationBeforeAfter.optimization_run_id == run_id
            )
        )
        ba = result.scalar_one_or_none()
        if ba is None:
            ba = OptimizationBeforeAfter(optimization_run_id=run_id, **data)
            self.session.add(ba)
        else:
            for field, value in data.items():
                setattr(ba, field, value)
            self.session.add(ba)
        await self.session.flush()
        await self.session.refresh(ba)
        return ba

    async def create_knowledge_entry(
        self,
        repo_id: uuid.UUID,
        run_id: Optional[uuid.UUID],
        data: dict[str, Any],
    ) -> OptimizationKnowledge:
        """Create a new OptimizationKnowledge entry for a repository."""
        entry = OptimizationKnowledge(
            repository_id=repo_id,
            optimization_run_id=run_id,
            **data,
        )
        self.session.add(entry)
        await self.session.flush()
        await self.session.refresh(entry)
        return entry

    # ── Filtered queries ──────────────────────────────────────────────────────

    async def get_findings(
        self,
        run_id: uuid.UUID,
        category: Optional[str] = None,
        severity: Optional[str] = None,
    ) -> list[OptimizationFinding]:
        """Return findings for a run, optionally filtered by category and/or severity."""
        stmt = select(OptimizationFinding).where(
            OptimizationFinding.optimization_run_id == run_id
        )
        if category is not None:
            stmt = stmt.where(OptimizationFinding.category == category)
        if severity is not None:
            stmt = stmt.where(OptimizationFinding.severity == severity)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_recommendations(
        self,
        run_id: uuid.UUID,
        category: Optional[str] = None,
        priority_max: int = 20,
    ) -> list[OptimizationRecommendation]:
        """
        Return recommendations for a run ordered by priority ASC.
        Optionally filter by category and/or max priority value.
        """
        stmt = (
            select(OptimizationRecommendation)
            .where(OptimizationRecommendation.optimization_run_id == run_id)
            .where(OptimizationRecommendation.priority <= priority_max)
            .order_by(OptimizationRecommendation.priority.asc())
        )
        if category is not None:
            stmt = stmt.where(OptimizationRecommendation.category == category)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_patches(
        self,
        run_id: uuid.UUID,
        patch_type: Optional[str] = None,
    ) -> list[OptimizationPatch]:
        """Return patches for a run, optionally filtered by patch_type."""
        stmt = select(OptimizationPatch).where(
            OptimizationPatch.optimization_run_id == run_id
        )
        if patch_type is not None:
            stmt = stmt.where(OptimizationPatch.patch_type == patch_type)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
