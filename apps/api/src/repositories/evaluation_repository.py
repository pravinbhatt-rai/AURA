from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions.base import NotFoundError
from src.modules.evaluation.models import (
    CertificationLevel,
    EvaluationCertification,
    EvaluationCostMetric,
    EvaluationDataset,
    EvaluationFailure,
    EvaluationLatencyMetric,
    EvaluationMemoryMetric,
    EvaluationResult,
    EvaluationRun,
    EvaluationScore,
    EvaluationBenchmark,
    EvaluationStatus,
    EvaluationTestCase,
    EvaluationToolMetric,
    EvaluationTrace,
    TestType,
)
from src.repositories.base import BaseRepository


class EvaluationRepository(BaseRepository[EvaluationRun]):
    """Repository for all evaluation-related database operations."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(EvaluationRun, session)

    # ── EvaluationRun ─────────────────────────────────────────────────────────

    async def get_by_repository(
        self,
        repo_id: uuid.UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[EvaluationRun]:
        """Return all evaluation runs for a repository, most recent first."""
        result = await self.session.execute(
            select(EvaluationRun)
            .where(EvaluationRun.repository_id == repo_id)
            .order_by(EvaluationRun.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_with_all_reports(
        self, run_id: uuid.UUID
    ) -> Optional[EvaluationRun]:
        """
        Return an EvaluationRun with all sub-relationships eagerly loaded.
        Returns None if not found.
        """
        result = await self.session.execute(
            select(EvaluationRun)
            .where(EvaluationRun.id == run_id)
            .options(
                selectinload(EvaluationRun.test_cases),
                selectinload(EvaluationRun.traces),
                selectinload(EvaluationRun.results),
                selectinload(EvaluationRun.scores),
                selectinload(EvaluationRun.benchmarks),
                selectinload(EvaluationRun.certification),
                selectinload(EvaluationRun.failures),
                selectinload(EvaluationRun.dataset_entries),
                selectinload(EvaluationRun.tool_metrics),
                selectinload(EvaluationRun.memory_metrics),
                selectinload(EvaluationRun.latency_metrics),
                selectinload(EvaluationRun.cost_metrics),
            )
        )
        return result.scalar_one_or_none()

    async def create_run(
        self,
        project_id: uuid.UUID,
        repo_id: uuid.UUID,
        triggered_by: Optional[uuid.UUID],
        config: dict[str, Any],
    ) -> EvaluationRun:
        """Create a new evaluation run record in pending status."""
        run = EvaluationRun(
            project_id=project_id,
            repository_id=repo_id,
            triggered_by=triggered_by,
            status=EvaluationStatus.pending,
            config=config or {},
        )
        self.session.add(run)
        await self.session.flush()
        await self.session.refresh(run)
        return run

    async def update_status(
        self,
        run_id: uuid.UUID,
        status: EvaluationStatus,
        error: Optional[str] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
        overall_score: Optional[float] = None,
        summary: Optional[str] = None,
        certification_level: Optional[CertificationLevel] = None,
        total_tests: Optional[int] = None,
        tests_passed: Optional[int] = None,
        tests_failed: Optional[int] = None,
        total_cost_usd: Optional[float] = None,
        total_tokens: Optional[int] = None,
    ) -> EvaluationRun:
        """Update the status and optional metadata of an evaluation run."""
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
        if certification_level is not None:
            run.certification_level = certification_level
        if total_tests is not None:
            run.total_tests = total_tests
        if tests_passed is not None:
            run.tests_passed = tests_passed
        if tests_failed is not None:
            run.tests_failed = tests_failed
        if total_cost_usd is not None:
            run.total_cost_usd = total_cost_usd
        if total_tokens is not None:
            run.total_tokens = total_tokens
        self.session.add(run)
        await self.session.flush()
        await self.session.refresh(run)
        return run

    # ── EvaluationTestCase ────────────────────────────────────────────────────

    async def bulk_create_test_cases(
        self, cases: list[dict[str, Any]]
    ) -> list[EvaluationTestCase]:
        """Bulk-create EvaluationTestCase records from a list of dicts."""
        db_cases = [EvaluationTestCase(**c) for c in cases]
        self.session.add_all(db_cases)
        await self.session.flush()
        for c in db_cases:
            await self.session.refresh(c)
        return db_cases

    # ── EvaluationTrace ───────────────────────────────────────────────────────

    async def create_trace(
        self,
        run_id: uuid.UUID,
        test_case_id: uuid.UUID,
        data: dict[str, Any],
    ) -> EvaluationTrace:
        """Create a new execution trace for a test case within a run."""
        trace = EvaluationTrace(
            evaluation_run_id=run_id,
            test_case_id=test_case_id,
            **data,
        )
        self.session.add(trace)
        await self.session.flush()
        await self.session.refresh(trace)
        return trace

    async def update_trace(
        self,
        trace_id: uuid.UUID,
        data: dict[str, Any],
    ) -> EvaluationTrace:
        """Update an existing EvaluationTrace by id."""
        result = await self.session.execute(
            select(EvaluationTrace).where(EvaluationTrace.id == trace_id)
        )
        trace = result.scalar_one_or_none()
        if trace is None:
            raise NotFoundError("EvaluationTrace", trace_id)
        for key, value in data.items():
            setattr(trace, key, value)
        self.session.add(trace)
        await self.session.flush()
        await self.session.refresh(trace)
        return trace

    async def get_traces(self, run_id: uuid.UUID) -> list[EvaluationTrace]:
        """Return all traces for an evaluation run."""
        result = await self.session.execute(
            select(EvaluationTrace)
            .where(EvaluationTrace.evaluation_run_id == run_id)
            .order_by(EvaluationTrace.created_at.asc())
        )
        return list(result.scalars().all())

    # ── EvaluationResult ──────────────────────────────────────────────────────

    async def create_result(
        self,
        run_id: uuid.UUID,
        test_case_id: uuid.UUID,
        trace_id: Optional[uuid.UUID],
        data: dict[str, Any],
    ) -> EvaluationResult:
        """Create a scored result record for a test case."""
        result_record = EvaluationResult(
            evaluation_run_id=run_id,
            test_case_id=test_case_id,
            trace_id=trace_id,
            **data,
        )
        self.session.add(result_record)
        await self.session.flush()
        await self.session.refresh(result_record)
        return result_record

    async def get_results(
        self,
        run_id: uuid.UUID,
        passed: Optional[bool] = None,
        test_type: Optional[TestType] = None,
    ) -> list[EvaluationResult]:
        """Return results for a run, optionally filtered by pass status and test type."""
        query = select(EvaluationResult).where(
            EvaluationResult.evaluation_run_id == run_id
        )
        if passed is not None:
            query = query.where(EvaluationResult.passed == passed)
        if test_type is not None:
            # Join through test_case to filter by type
            query = query.join(
                EvaluationTestCase,
                EvaluationResult.test_case_id == EvaluationTestCase.id,
            ).where(EvaluationTestCase.test_type == test_type)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    # ── EvaluationScore ───────────────────────────────────────────────────────

    async def upsert_score(
        self,
        run_id: uuid.UUID,
        dimension: str,
        score: float,
        num_tests: int = 0,
        num_passed: int = 0,
        num_failed: int = 0,
        weight: float = 1.0,
        rationale: Optional[str] = None,
    ) -> EvaluationScore:
        """
        Upsert an EvaluationScore for (run_id, dimension).
        Updates fields if the record already exists.
        """
        result = await self.session.execute(
            select(EvaluationScore).where(
                EvaluationScore.evaluation_run_id == run_id,
                EvaluationScore.dimension == dimension,
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            existing.score = score
            existing.num_tests = num_tests
            existing.num_passed = num_passed
            existing.num_failed = num_failed
            existing.weight = weight
            if rationale is not None:
                existing.rationale = rationale
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        new_score = EvaluationScore(
            evaluation_run_id=run_id,
            dimension=dimension,
            score=score,
            num_tests=num_tests,
            num_passed=num_passed,
            num_failed=num_failed,
            weight=weight,
            rationale=rationale,
        )
        self.session.add(new_score)
        await self.session.flush()
        await self.session.refresh(new_score)
        return new_score

    async def bulk_create_scores(
        self, scores: list[dict[str, Any]]
    ) -> list[EvaluationScore]:
        """Bulk-create EvaluationScore records from a list of dicts."""
        db_scores = [EvaluationScore(**s) for s in scores]
        self.session.add_all(db_scores)
        await self.session.flush()
        for s in db_scores:
            await self.session.refresh(s)
        return db_scores

    # ── EvaluationBenchmark ───────────────────────────────────────────────────

    async def upsert_benchmark(
        self,
        run_id: uuid.UUID,
        repo_id: uuid.UUID,
        dimension: str,
        score: float,
        percentile: Optional[float] = None,
        comparison_group_size: int = 0,
        category: Optional[str] = None,
    ) -> EvaluationBenchmark:
        """
        Upsert an EvaluationBenchmark for (run_id, dimension).
        """
        result = await self.session.execute(
            select(EvaluationBenchmark).where(
                EvaluationBenchmark.evaluation_run_id == run_id,
                EvaluationBenchmark.dimension == dimension,
            )
        )
        existing = result.scalar_one_or_none()
        if existing is not None:
            existing.score = score
            existing.percentile_rank = percentile
            existing.comparison_group_size = comparison_group_size
            if category is not None:
                existing.category = category
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        benchmark = EvaluationBenchmark(
            evaluation_run_id=run_id,
            repository_id=repo_id,
            dimension=dimension,
            score=score,
            percentile_rank=percentile,
            comparison_group_size=comparison_group_size,
            category=category,
        )
        self.session.add(benchmark)
        await self.session.flush()
        await self.session.refresh(benchmark)
        return benchmark

    async def get_all_scores_for_benchmarking(
        self, dimension: str
    ) -> list[dict[str, Any]]:
        """
        Return all (repository_id, score) pairs for a given dimension across all runs.
        Used to calculate percentile rank for a new run.
        Only considers the latest completed run per repository.
        """
        subq = (
            select(
                EvaluationRun.repository_id,
                func.max(EvaluationRun.created_at).label("max_created_at"),
            )
            .where(EvaluationRun.status == EvaluationStatus.completed)
            .group_by(EvaluationRun.repository_id)
            .subquery()
        )
        result = await self.session.execute(
            select(
                EvaluationScore.evaluation_run_id,
                EvaluationRun.repository_id,
                EvaluationScore.score,
            )
            .join(EvaluationRun, EvaluationScore.evaluation_run_id == EvaluationRun.id)
            .join(
                subq,
                (EvaluationRun.repository_id == subq.c.repository_id)
                & (EvaluationRun.created_at == subq.c.max_created_at),
            )
            .where(EvaluationScore.dimension == dimension)
        )
        rows = result.all()
        return [
            {
                "evaluation_run_id": row.evaluation_run_id,
                "repository_id": row.repository_id,
                "score": row.score,
            }
            for row in rows
        ]

    # ── EvaluationCertification ───────────────────────────────────────────────

    async def upsert_certification(
        self,
        run_id: uuid.UUID,
        repo_id: uuid.UUID,
        level: CertificationLevel,
        score: float,
        criteria_met: list[str],
        criteria_failed: list[str],
        certificate_id: Optional[str] = None,
        expires_at: Optional[datetime] = None,
    ) -> EvaluationCertification:
        """
        Create or update the certification for a run.
        Also marks previous certifications for the same repo as not current.
        """
        # Mark previous certs for this repo as not current
        prev_result = await self.session.execute(
            select(EvaluationCertification).where(
                EvaluationCertification.repository_id == repo_id,
                EvaluationCertification.is_current == True,  # noqa: E712
                EvaluationCertification.evaluation_run_id != run_id,
            )
        )
        for prev_cert in prev_result.scalars().all():
            prev_cert.is_current = False
            self.session.add(prev_cert)

        result = await self.session.execute(
            select(EvaluationCertification).where(
                EvaluationCertification.evaluation_run_id == run_id
            )
        )
        existing = result.scalar_one_or_none()

        if certificate_id is None:
            import random
            import string
            suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
            certificate_id = f"AURA-{level.value.upper()}-2026-{suffix}"

        if existing is not None:
            existing.level = level
            existing.overall_score = score
            existing.criteria_met = criteria_met
            existing.criteria_failed = criteria_failed
            existing.certificate_id = certificate_id
            existing.expires_at = expires_at
            existing.is_current = True
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        cert = EvaluationCertification(
            evaluation_run_id=run_id,
            repository_id=repo_id,
            level=level,
            overall_score=score,
            criteria_met=criteria_met,
            criteria_failed=criteria_failed,
            certificate_id=certificate_id,
            expires_at=expires_at,
            is_current=True,
        )
        self.session.add(cert)
        await self.session.flush()
        await self.session.refresh(cert)
        return cert

    async def get_latest_certification(
        self, repo_id: uuid.UUID
    ) -> Optional[EvaluationCertification]:
        """Return the current (most recent) certification for a repository."""
        result = await self.session.execute(
            select(EvaluationCertification)
            .where(
                EvaluationCertification.repository_id == repo_id,
                EvaluationCertification.is_current == True,  # noqa: E712
            )
            .order_by(EvaluationCertification.issued_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    # ── EvaluationFailure ─────────────────────────────────────────────────────

    async def create_failure(
        self,
        run_id: uuid.UUID,
        data: dict[str, Any],
    ) -> EvaluationFailure:
        """Record a failure event for an evaluation run."""
        failure = EvaluationFailure(evaluation_run_id=run_id, **data)
        self.session.add(failure)
        await self.session.flush()
        await self.session.refresh(failure)
        return failure

    # ── EvaluationDataset ─────────────────────────────────────────────────────

    async def create_dataset_entry(
        self,
        run_id: uuid.UUID,
        repo_id: uuid.UUID,
        data: dict[str, Any],
    ) -> EvaluationDataset:
        """Create a labeled dataset entry for a run."""
        entry = EvaluationDataset(
            evaluation_run_id=run_id,
            repository_id=repo_id,
            **data,
        )
        self.session.add(entry)
        await self.session.flush()
        await self.session.refresh(entry)
        return entry

    # ── EvaluationToolMetric ──────────────────────────────────────────────────

    async def upsert_tool_metrics(
        self,
        run_id: uuid.UUID,
        tool_name: str,
        data: dict[str, Any],
    ) -> EvaluationToolMetric:
        """
        Create or update per-tool metrics for a run.
        """
        result = await self.session.execute(
            select(EvaluationToolMetric).where(
                EvaluationToolMetric.evaluation_run_id == run_id,
                EvaluationToolMetric.tool_name == tool_name,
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

        metric = EvaluationToolMetric(
            evaluation_run_id=run_id,
            tool_name=tool_name,
            **data,
        )
        self.session.add(metric)
        await self.session.flush()
        await self.session.refresh(metric)
        return metric

    # ── EvaluationMemoryMetric ────────────────────────────────────────────────

    async def upsert_memory_metrics(
        self,
        run_id: uuid.UUID,
        data: dict[str, Any],
    ) -> EvaluationMemoryMetric:
        """
        Create or replace the memory metrics record for a run.
        """
        result = await self.session.execute(
            select(EvaluationMemoryMetric).where(
                EvaluationMemoryMetric.evaluation_run_id == run_id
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

        metric = EvaluationMemoryMetric(evaluation_run_id=run_id, **data)
        self.session.add(metric)
        await self.session.flush()
        await self.session.refresh(metric)
        return metric

    # ── EvaluationLatencyMetric ───────────────────────────────────────────────

    async def upsert_latency_metrics(
        self,
        run_id: uuid.UUID,
        data: dict[str, Any],
    ) -> EvaluationLatencyMetric:
        """
        Create or replace the latency metrics record for a run.
        """
        result = await self.session.execute(
            select(EvaluationLatencyMetric).where(
                EvaluationLatencyMetric.evaluation_run_id == run_id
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

        metric = EvaluationLatencyMetric(evaluation_run_id=run_id, **data)
        self.session.add(metric)
        await self.session.flush()
        await self.session.refresh(metric)
        return metric

    # ── EvaluationCostMetric ──────────────────────────────────────────────────

    async def upsert_cost_metrics(
        self,
        run_id: uuid.UUID,
        data: dict[str, Any],
    ) -> EvaluationCostMetric:
        """
        Create or replace the cost metrics record for a run.
        """
        result = await self.session.execute(
            select(EvaluationCostMetric).where(
                EvaluationCostMetric.evaluation_run_id == run_id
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

        metric = EvaluationCostMetric(evaluation_run_id=run_id, **data)
        self.session.add(metric)
        await self.session.flush()
        await self.session.refresh(metric)
        return metric
