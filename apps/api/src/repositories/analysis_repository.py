from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions.base import NotFoundError
from src.modules.analysis.models import (
    AnalysisCostReport,
    AnalysisFinding,
    AnalysisLatencyReport,
    AnalysisMemoryReport,
    AnalysisModelReport,
    AnalysisPromptReport,
    AnalysisRecommendation,
    AnalysisReliabilityReport,
    AnalysisRun,
    AnalysisScore,
    AnalysisSecurityReport,
    AnalysisStatus,
    AnalysisToolReport,
    FindingCategory,
    FindingSeverity,
)
from src.repositories.base import BaseRepository


class AnalysisRepository(BaseRepository[AnalysisRun]):
    """Repository for all analysis-related database operations."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(AnalysisRun, session)

    # ── AnalysisRun ───────────────────────────────────────────────────────────

    async def get_by_repository(
        self,
        repo_id: uuid.UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[AnalysisRun]:
        """Return all analysis runs for a repository, most recent first."""
        result = await self.session.execute(
            select(AnalysisRun)
            .where(AnalysisRun.repository_id == repo_id)
            .order_by(AnalysisRun.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_with_reports(self, run_id: uuid.UUID) -> Optional[AnalysisRun]:
        """
        Return an AnalysisRun with all sub-report relationships eagerly loaded.
        Returns None if not found.
        """
        result = await self.session.execute(
            select(AnalysisRun)
            .where(AnalysisRun.id == run_id)
            .options(
                selectinload(AnalysisRun.findings),
                selectinload(AnalysisRun.scores),
                selectinload(AnalysisRun.recommendations),
                selectinload(AnalysisRun.cost_report),
                selectinload(AnalysisRun.latency_report),
                selectinload(AnalysisRun.prompt_report),
                selectinload(AnalysisRun.model_report),
                selectinload(AnalysisRun.tool_report),
                selectinload(AnalysisRun.memory_report),
                selectinload(AnalysisRun.security_report),
                selectinload(AnalysisRun.reliability_report),
            )
        )
        return result.scalar_one_or_none()

    async def create_run(
        self,
        project_id: uuid.UUID,
        repo_id: uuid.UUID,
        triggered_by_id: Optional[uuid.UUID],
        settings: dict[str, Any],
    ) -> AnalysisRun:
        """Create a new analysis run record in pending status."""
        run = AnalysisRun(
            project_id=project_id,
            repository_id=repo_id,
            triggered_by=triggered_by_id,
            status=AnalysisStatus.pending,
            settings=settings or {},
        )
        self.session.add(run)
        await self.session.flush()
        await self.session.refresh(run)
        return run

    async def update_status(
        self,
        run_id: uuid.UUID,
        status: AnalysisStatus,
        error: Optional[str] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
        overall_score: Optional[float] = None,
        summary: Optional[str] = None,
    ) -> AnalysisRun:
        """Update the status (and optional metadata) of an analysis run."""
        run = await self.get_by_id_or_404(run_id)
        run.status = status
        if error is not None:
            run.error = error
        if started_at is not None:
            run.started_at = started_at
        if completed_at is not None:
            run.completed_at = completed_at
        if overall_score is not None:
            run.overall_score = overall_score
        if summary is not None:
            run.summary = summary
        self.session.add(run)
        await self.session.flush()
        await self.session.refresh(run)
        return run

    # ── Findings ──────────────────────────────────────────────────────────────

    async def get_findings(
        self,
        run_id: uuid.UUID,
        category: Optional[FindingCategory] = None,
        severity: Optional[FindingSeverity] = None,
    ) -> list[AnalysisFinding]:
        """Return findings for a run, optionally filtered by category and/or severity."""
        query = select(AnalysisFinding).where(AnalysisFinding.analysis_run_id == run_id)
        if category is not None:
            query = query.where(AnalysisFinding.category == category)
        if severity is not None:
            query = query.where(AnalysisFinding.severity == severity)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def bulk_create_findings(
        self, findings: list[dict[str, Any]]
    ) -> list[AnalysisFinding]:
        """Bulk-create AnalysisFinding records from a list of dicts."""
        db_findings = [AnalysisFinding(**f) for f in findings]
        self.session.add_all(db_findings)
        await self.session.flush()
        for f in db_findings:
            await self.session.refresh(f)
        return db_findings

    # ── Scores ────────────────────────────────────────────────────────────────

    async def create_or_update_score(
        self,
        run_id: uuid.UUID,
        dimension: str,
        score: float,
        rationale: Optional[str] = None,
        max_score: float = 100.0,
        weight: float = 1.0,
    ) -> AnalysisScore:
        """
        Upsert an AnalysisScore for (run_id, dimension).
        Updates score and rationale if the record already exists.
        """
        result = await self.session.execute(
            select(AnalysisScore).where(
                AnalysisScore.analysis_run_id == run_id,
                AnalysisScore.dimension == dimension,
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            existing.score = score
            existing.max_score = max_score
            existing.weight = weight
            if rationale is not None:
                existing.rationale = rationale
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        new_score = AnalysisScore(
            analysis_run_id=run_id,
            dimension=dimension,
            score=score,
            max_score=max_score,
            weight=weight,
            rationale=rationale,
        )
        self.session.add(new_score)
        await self.session.flush()
        await self.session.refresh(new_score)
        return new_score

    async def bulk_create_scores(self, scores: list[dict[str, Any]]) -> list[AnalysisScore]:
        """Bulk-create AnalysisScore records from a list of dicts."""
        db_scores = [AnalysisScore(**s) for s in scores]
        self.session.add_all(db_scores)
        await self.session.flush()
        for s in db_scores:
            await self.session.refresh(s)
        return db_scores

    # ── Recommendations ───────────────────────────────────────────────────────

    async def bulk_create_recommendations(
        self, recs: list[dict[str, Any]]
    ) -> list[AnalysisRecommendation]:
        """Bulk-create AnalysisRecommendation records from a list of dicts."""
        db_recs = [AnalysisRecommendation(**r) for r in recs]
        self.session.add_all(db_recs)
        await self.session.flush()
        for r in db_recs:
            await self.session.refresh(r)
        return db_recs

    # ── Sub-report upserts ────────────────────────────────────────────────────

    async def upsert_cost_report(
        self, run_id: uuid.UUID, data: dict[str, Any]
    ) -> AnalysisCostReport:
        """Create or fully replace the cost report for a run."""
        result = await self.session.execute(
            select(AnalysisCostReport).where(AnalysisCostReport.analysis_run_id == run_id)
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            for key, value in data.items():
                setattr(existing, key, value)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        new_report = AnalysisCostReport(analysis_run_id=run_id, **data)
        self.session.add(new_report)
        await self.session.flush()
        await self.session.refresh(new_report)
        return new_report

    async def upsert_latency_report(
        self, run_id: uuid.UUID, data: dict[str, Any]
    ) -> AnalysisLatencyReport:
        """Create or fully replace the latency report for a run."""
        result = await self.session.execute(
            select(AnalysisLatencyReport).where(
                AnalysisLatencyReport.analysis_run_id == run_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            for key, value in data.items():
                setattr(existing, key, value)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        new_report = AnalysisLatencyReport(analysis_run_id=run_id, **data)
        self.session.add(new_report)
        await self.session.flush()
        await self.session.refresh(new_report)
        return new_report

    async def upsert_prompt_report(
        self, run_id: uuid.UUID, data: dict[str, Any]
    ) -> AnalysisPromptReport:
        """Create or fully replace the prompt report for a run."""
        result = await self.session.execute(
            select(AnalysisPromptReport).where(
                AnalysisPromptReport.analysis_run_id == run_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            for key, value in data.items():
                setattr(existing, key, value)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        new_report = AnalysisPromptReport(analysis_run_id=run_id, **data)
        self.session.add(new_report)
        await self.session.flush()
        await self.session.refresh(new_report)
        return new_report

    async def upsert_model_report(
        self, run_id: uuid.UUID, data: dict[str, Any]
    ) -> AnalysisModelReport:
        """Create or fully replace the model report for a run."""
        result = await self.session.execute(
            select(AnalysisModelReport).where(
                AnalysisModelReport.analysis_run_id == run_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            for key, value in data.items():
                setattr(existing, key, value)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        new_report = AnalysisModelReport(analysis_run_id=run_id, **data)
        self.session.add(new_report)
        await self.session.flush()
        await self.session.refresh(new_report)
        return new_report

    async def upsert_tool_report(
        self, run_id: uuid.UUID, data: dict[str, Any]
    ) -> AnalysisToolReport:
        """Create or fully replace the tool report for a run."""
        result = await self.session.execute(
            select(AnalysisToolReport).where(
                AnalysisToolReport.analysis_run_id == run_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            for key, value in data.items():
                setattr(existing, key, value)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        new_report = AnalysisToolReport(analysis_run_id=run_id, **data)
        self.session.add(new_report)
        await self.session.flush()
        await self.session.refresh(new_report)
        return new_report

    async def upsert_memory_report(
        self, run_id: uuid.UUID, data: dict[str, Any]
    ) -> AnalysisMemoryReport:
        """Create or fully replace the memory report for a run."""
        result = await self.session.execute(
            select(AnalysisMemoryReport).where(
                AnalysisMemoryReport.analysis_run_id == run_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            for key, value in data.items():
                setattr(existing, key, value)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        new_report = AnalysisMemoryReport(analysis_run_id=run_id, **data)
        self.session.add(new_report)
        await self.session.flush()
        await self.session.refresh(new_report)
        return new_report

    async def upsert_security_report(
        self, run_id: uuid.UUID, data: dict[str, Any]
    ) -> AnalysisSecurityReport:
        """Create or fully replace the security report for a run."""
        result = await self.session.execute(
            select(AnalysisSecurityReport).where(
                AnalysisSecurityReport.analysis_run_id == run_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            for key, value in data.items():
                setattr(existing, key, value)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        new_report = AnalysisSecurityReport(analysis_run_id=run_id, **data)
        self.session.add(new_report)
        await self.session.flush()
        await self.session.refresh(new_report)
        return new_report

    async def upsert_reliability_report(
        self, run_id: uuid.UUID, data: dict[str, Any]
    ) -> AnalysisReliabilityReport:
        """Create or fully replace the reliability report for a run."""
        result = await self.session.execute(
            select(AnalysisReliabilityReport).where(
                AnalysisReliabilityReport.analysis_run_id == run_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            for key, value in data.items():
                setattr(existing, key, value)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        new_report = AnalysisReliabilityReport(analysis_run_id=run_id, **data)
        self.session.add(new_report)
        await self.session.flush()
        await self.session.refresh(new_report)
        return new_report
