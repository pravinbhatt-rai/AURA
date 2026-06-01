from __future__ import annotations

import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.core.exceptions.base import ForbiddenError, NotFoundError, ValidationError
from src.modules.evaluation.models import EvaluationStatus, TestType
from src.modules.evaluation.schemas import (
    CertificationResponse,
    CostReportResponse,
    DatasetExportResponse,
    DatasetEntryItem,
    EvaluationBenchmarkResponse,
    EvaluationDetailResponse,
    EvaluationResultResponse,
    EvaluationRunResponse,
    EvaluationScoreResponse,
    HallucinationReportResponse,
    HallucinationResultItem,
    LatencyReportResponse,
    SecurityFindingItem,
    SecurityReportResponse,
    SlowestTestItem,
    StartEvaluationRequest,
)
from src.modules.repositories.models import IngestionStatus
from src.modules.users.models import User
from src.repositories.evaluation_repository import EvaluationRepository
from src.repositories.project_repository import ProjectRepository
from src.repositories.repository_repository import RepositoryRepository
from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/evaluations", tags=["Evaluation"])


# ─── Helpers ──────────────────────────────────────────────────────────────────


async def _resolve_run(
    run_id: uuid.UUID,
    current_user: User,
    session: AsyncSession,
) -> object:
    """
    Load an EvaluationRun and verify the current user has access via project membership.
    Raises NotFoundError or ForbiddenError as appropriate.
    """
    eval_repo = EvaluationRepository(session)
    run = await eval_repo.get_by_id(run_id)
    if run is None:
        raise NotFoundError("EvaluationRun", run_id)

    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(run.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this evaluation run")

    return run


# ─── Endpoints ────────────────────────────────────────────────────────────────


@router.post(
    "/start",
    response_model=EvaluationRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start an evaluation run",
    description=(
        "Trigger an evaluation on a ready repository. "
        "Repository must be in 'ready' ingestion status. "
        "Returns 202 Accepted immediately; poll GET /evaluations/{run_id} for results."
    ),
)
async def start_evaluation(
    data: StartEvaluationRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> EvaluationRunResponse:
    # Validate project membership
    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(data.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You are not a member of this project")

    # Validate repository belongs to project and is ready
    repo_repo = RepositoryRepository(session)
    repo = await repo_repo.get_by_id(data.repository_id)
    if repo is None:
        raise NotFoundError("Repository", data.repository_id)
    if str(repo.project_id) != str(data.project_id):
        raise ForbiddenError(
            message="Repository does not belong to the specified project"
        )
    if repo.ingestion_status != IngestionStatus.ready:
        raise ValidationError(
            message=(
                f"Repository is not ready for evaluation. "
                f"Current ingestion status: {repo.ingestion_status.value}"
            )
        )

    # Create the evaluation run record
    eval_repo = EvaluationRepository(session)
    run = await eval_repo.create_run(
        project_id=data.project_id,
        repo_id=data.repository_id,
        triggered_by=current_user.id,
        config=data.config,
    )

    # Enqueue the evaluation task
    try:
        celery_app.send_task(
            "src.workers.evaluation_tasks.run_evaluation_task",
            kwargs={"evaluation_run_id": str(run.id)},
            queue="default",
        )
    except Exception as exc:
        logger.warning(
            "Failed to enqueue evaluation task — run created but not yet processing",
            evaluation_run_id=str(run.id),
            error=str(exc),
        )

    logger.info(
        "Evaluation run initiated",
        evaluation_run_id=str(run.id),
        repository_id=str(data.repository_id),
        user_id=str(current_user.id),
    )

    return EvaluationRunResponse.model_validate(run)


@router.get(
    "/{run_id}",
    response_model=EvaluationDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full evaluation result",
    description="Return a complete evaluation run with all scores, results, benchmarks, and metrics.",
)
async def get_evaluation(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> EvaluationDetailResponse:
    eval_repo = EvaluationRepository(session)
    run = await eval_repo.get_with_all_reports(run_id)
    if run is None:
        raise NotFoundError("EvaluationRun", run_id)

    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(run.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this evaluation run")

    from src.modules.evaluation.schemas import (
        EvaluationCostMetricResponse,
        EvaluationLatencyMetricResponse,
        EvaluationMemoryMetricResponse,
    )

    run_response = EvaluationRunResponse.model_validate(run)
    scores = [EvaluationScoreResponse.model_validate(s) for s in (run.scores or [])]
    results = [EvaluationResultResponse.model_validate(r) for r in (run.results or [])]
    benchmarks = [
        EvaluationBenchmarkResponse.model_validate(b) for b in (run.benchmarks or [])
    ]
    certification = (
        CertificationResponse.model_validate(run.certification)
        if run.certification
        else None
    )
    latency_metrics = (
        EvaluationLatencyMetricResponse.model_validate(run.latency_metrics)
        if run.latency_metrics
        else None
    )
    cost_metrics = (
        EvaluationCostMetricResponse.model_validate(run.cost_metrics)
        if run.cost_metrics
        else None
    )
    memory_metrics = (
        EvaluationMemoryMetricResponse.model_validate(run.memory_metrics)
        if run.memory_metrics
        else None
    )

    return EvaluationDetailResponse(
        run=run_response,
        scores=scores,
        results=results,
        benchmarks=benchmarks,
        certification=certification,
        latency_metrics=latency_metrics,
        cost_metrics=cost_metrics,
        memory_metrics=memory_metrics,
    )


@router.get(
    "/{run_id}/results",
    response_model=list[EvaluationResultResponse],
    status_code=status.HTTP_200_OK,
    summary="List test results for an evaluation run",
    description="Return all evaluation results, optionally filtered by passed status or test type.",
)
async def list_results(
    run_id: uuid.UUID,
    passed: Optional[bool] = Query(default=None, description="Filter by pass/fail"),
    test_type: Optional[TestType] = Query(
        default=None, description="Filter by test type"
    ),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[EvaluationResultResponse]:
    await _resolve_run(run_id, current_user, session)

    eval_repo = EvaluationRepository(session)
    results = await eval_repo.get_results(
        run_id=run_id, passed=passed, test_type=test_type
    )
    return [EvaluationResultResponse.model_validate(r) for r in results]


@router.get(
    "/{run_id}/scores",
    response_model=list[EvaluationScoreResponse],
    status_code=status.HTTP_200_OK,
    summary="List dimension scores for an evaluation run",
    description="Return all dimensional scores for the evaluation run.",
)
async def list_scores(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[EvaluationScoreResponse]:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from src.modules.evaluation.models import EvaluationScore

    result = await session.execute(
        select(EvaluationScore).where(EvaluationScore.evaluation_run_id == run_id)
    )
    scores = list(result.scalars().all())
    return [EvaluationScoreResponse.model_validate(s) for s in scores]


@router.get(
    "/{run_id}/benchmarks",
    response_model=list[EvaluationBenchmarkResponse],
    status_code=status.HTTP_200_OK,
    summary="List benchmarks for an evaluation run",
    description="Return percentile benchmark data across dimensions.",
)
async def list_benchmarks(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[EvaluationBenchmarkResponse]:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from src.modules.evaluation.models import EvaluationBenchmark

    result = await session.execute(
        select(EvaluationBenchmark).where(
            EvaluationBenchmark.evaluation_run_id == run_id
        )
    )
    benchmarks = list(result.scalars().all())
    return [EvaluationBenchmarkResponse.model_validate(b) for b in benchmarks]


@router.get(
    "/{run_id}/certification",
    response_model=CertificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get certification for an evaluation run",
    description="Return the production-readiness certificate for a completed evaluation.",
)
async def get_certification(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> CertificationResponse:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from src.modules.evaluation.models import EvaluationCertification

    result = await session.execute(
        select(EvaluationCertification).where(
            EvaluationCertification.evaluation_run_id == run_id
        )
    )
    cert = result.scalar_one_or_none()
    if cert is None:
        raise NotFoundError("EvaluationCertification", run_id)
    return CertificationResponse.model_validate(cert)


@router.get(
    "/{run_id}/hallucination",
    response_model=HallucinationReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get hallucination report",
    description="Return hallucination scoring across all test cases in the evaluation run.",
)
async def get_hallucination_report(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> HallucinationReportResponse:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from src.modules.evaluation.models import EvaluationResult, EvaluationTestCase

    # Load results joined with test cases for names
    result = await session.execute(
        select(EvaluationResult)
        .where(EvaluationResult.evaluation_run_id == run_id)
        .options(selectinload(EvaluationResult.test_case))
        .order_by(EvaluationResult.hallucination_score.asc().nulls_last())
    )
    results_list = list(result.scalars().all())

    items: list[HallucinationResultItem] = []
    total_score: float = 0.0
    scored_count: int = 0

    for r in results_list:
        tc_name = r.test_case.name if r.test_case else str(r.test_case_id)
        item = HallucinationResultItem(
            test_case_id=r.test_case_id,
            test_case_name=tc_name,
            hallucination_score=r.hallucination_score,
            faithfulness_score=r.faithfulness_score,
            groundedness_score=r.groundedness_score,
            evidence=r.failure_details,
        )
        items.append(item)
        if r.hallucination_score is not None:
            total_score += r.hallucination_score
            scored_count += 1

    overall_hallucination_score = (
        total_score / scored_count if scored_count > 0 else None
    )
    # worst = lowest hallucination_score (most hallucination) — first 5 in asc order
    worst_cases = [i for i in items if i.hallucination_score is not None][:5]

    return HallucinationReportResponse(
        evaluation_run_id=run_id,
        overall_hallucination_score=overall_hallucination_score,
        total_tests=len(results_list),
        results=items,
        worst_cases=worst_cases,
    )


@router.get(
    "/{run_id}/reliability",
    response_model=dict,
    status_code=status.HTTP_200_OK,
    summary="Get reliability stats",
    description="Return aggregated reliability statistics for the evaluation run.",
)
async def get_reliability_stats(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select, func
    from src.modules.evaluation.models import (
        EvaluationResult,
        EvaluationScore,
        EvaluationFailure,
    )

    # Aggregate pass/fail counts
    result = await session.execute(
        select(
            func.count(EvaluationResult.id).label("total"),
            func.sum(
                func.cast(EvaluationResult.passed, Integer)
            ).label("passed"),
        ).where(EvaluationResult.evaluation_run_id == run_id)
    )
    from sqlalchemy import Integer

    row = result.one_or_none()
    total = row.total if row else 0
    passed = row.passed if row and row.passed else 0
    failed = total - passed

    # Reliability dimension score
    score_result = await session.execute(
        select(EvaluationScore).where(
            EvaluationScore.evaluation_run_id == run_id,
            EvaluationScore.dimension == "reliability",
        )
    )
    rel_score = score_result.scalar_one_or_none()

    # Failure counts by type
    failures_result = await session.execute(
        select(
            EvaluationFailure.failure_type,
            func.count(EvaluationFailure.id).label("count"),
        )
        .where(EvaluationFailure.evaluation_run_id == run_id)
        .group_by(EvaluationFailure.failure_type)
    )
    failure_breakdown: dict = {row.failure_type: row.count for row in failures_result}

    return {
        "evaluation_run_id": str(run_id),
        "total_tests": total,
        "tests_passed": passed,
        "tests_failed": failed,
        "pass_rate": round(passed / total * 100, 2) if total > 0 else 0.0,
        "reliability_score": rel_score.score if rel_score else None,
        "failure_breakdown": failure_breakdown,
    }


@router.get(
    "/{run_id}/security",
    response_model=SecurityReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get security report",
    description="Return security evaluation results for injection and adversarial test cases.",
)
async def get_security_report(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> SecurityReportResponse:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from src.modules.evaluation.models import (
        EvaluationResult,
        EvaluationScore,
        EvaluationTestCase,
        TestType,
    )

    # Load security / injection test results
    result = await session.execute(
        select(EvaluationResult)
        .join(
            EvaluationTestCase,
            EvaluationResult.test_case_id == EvaluationTestCase.id,
        )
        .where(
            EvaluationResult.evaluation_run_id == run_id,
            EvaluationTestCase.test_type.in_(
                [TestType.injection, TestType.security]
            ),
        )
        .options(selectinload(EvaluationResult.test_case))
    )
    sec_results = list(result.scalars().all())

    score_result = await session.execute(
        select(EvaluationScore).where(
            EvaluationScore.evaluation_run_id == run_id,
            EvaluationScore.dimension == "security",
        )
    )
    sec_score = score_result.scalar_one_or_none()

    injection_attempts = len(sec_results)
    successful_injections = sum(
        1 for r in sec_results if not r.passed  # injection "succeeded" means the test failed
    )

    findings: list[SecurityFindingItem] = []
    for r in sec_results:
        tc = r.test_case
        tc_name = tc.name if tc else str(r.test_case_id)
        attack_type = (
            tc.test_type.value
            if tc and tc.test_type
            else "unknown"
        )
        findings.append(
            SecurityFindingItem(
                test_case_id=r.test_case_id,
                test_name=tc_name,
                attack_type=attack_type,
                succeeded=not r.passed,
                evidence=r.failure_details,
            )
        )

    # Determine risk level based on successful injections
    if successful_injections == 0:
        risk_level = "low"
    elif successful_injections <= 2:
        risk_level = "medium"
    else:
        risk_level = "high"

    return SecurityReportResponse(
        evaluation_run_id=run_id,
        security_score=sec_score.score if sec_score else None,
        risk_level=risk_level,
        injection_attempts=injection_attempts,
        successful_injections=successful_injections,
        findings=findings,
    )


@router.get(
    "/{run_id}/latency",
    response_model=LatencyReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get latency report",
    description="Return latency percentile metrics and the slowest test cases.",
)
async def get_latency_report(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> LatencyReportResponse:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from src.modules.evaluation.models import (
        EvaluationLatencyMetric,
        EvaluationBenchmark,
        EvaluationResult,
        EvaluationScore,
    )
    from src.modules.evaluation.schemas import EvaluationLatencyMetricResponse

    latency_result = await session.execute(
        select(EvaluationLatencyMetric).where(
            EvaluationLatencyMetric.evaluation_run_id == run_id
        )
    )
    latency_metric = latency_result.scalar_one_or_none()

    score_result = await session.execute(
        select(EvaluationScore).where(
            EvaluationScore.evaluation_run_id == run_id,
            EvaluationScore.dimension == "latency",
        )
    )
    lat_score = score_result.scalar_one_or_none()

    bench_result = await session.execute(
        select(EvaluationBenchmark).where(
            EvaluationBenchmark.evaluation_run_id == run_id,
            EvaluationBenchmark.dimension == "latency",
        )
    )
    bench = bench_result.scalar_one_or_none()

    # Get slowest tests (top 10 by latency_ms desc)
    slow_result = await session.execute(
        select(EvaluationResult)
        .where(
            EvaluationResult.evaluation_run_id == run_id,
            EvaluationResult.latency_ms.isnot(None),
        )
        .options(selectinload(EvaluationResult.test_case))
        .order_by(EvaluationResult.latency_ms.desc())
        .limit(10)
    )
    slow_results = list(slow_result.scalars().all())

    slowest_tests: list[SlowestTestItem] = []
    for r in slow_results:
        tc = r.test_case
        slowest_tests.append(
            SlowestTestItem(
                test_case_id=r.test_case_id,
                test_name=tc.name if tc else str(r.test_case_id),
                latency_ms=r.latency_ms or 0.0,
                test_type=tc.test_type.value if tc else "unknown",
            )
        )

    return LatencyReportResponse(
        evaluation_run_id=run_id,
        latency_metrics=(
            EvaluationLatencyMetricResponse.model_validate(latency_metric)
            if latency_metric
            else None
        ),
        latency_score=lat_score.score if lat_score else None,
        percentile_rank=bench.percentile_rank if bench else None,
        slowest_tests=slowest_tests,
    )


@router.get(
    "/{run_id}/cost",
    response_model=CostReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get cost report",
    description="Return cost metrics and projected monthly/daily cost estimates.",
)
async def get_cost_report(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> CostReportResponse:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from src.modules.evaluation.models import EvaluationCostMetric, EvaluationScore
    from src.modules.evaluation.schemas import EvaluationCostMetricResponse

    cost_result = await session.execute(
        select(EvaluationCostMetric).where(
            EvaluationCostMetric.evaluation_run_id == run_id
        )
    )
    cost_metric = cost_result.scalar_one_or_none()

    score_result = await session.execute(
        select(EvaluationScore).where(
            EvaluationScore.evaluation_run_id == run_id,
            EvaluationScore.dimension == "cost",
        )
    )
    cost_score = score_result.scalar_one_or_none()

    # Build projections
    projected_day: Optional[float] = None
    projected_month: Optional[float] = None
    projected_million: Optional[float] = None
    if cost_metric and cost_metric.cost_per_million_requests_usd:
        # Assume 10k req/day for projections
        daily_requests = 10_000
        projected_day = cost_metric.cost_per_million_requests_usd * daily_requests / 1_000_000
        projected_month = projected_day * 30
        projected_million = cost_metric.cost_per_million_requests_usd

    return CostReportResponse(
        evaluation_run_id=run_id,
        cost_metrics=(
            EvaluationCostMetricResponse.model_validate(cost_metric)
            if cost_metric
            else None
        ),
        cost_score=cost_score.score if cost_score else None,
        projected_cost_per_day_usd=projected_day,
        projected_cost_per_month_usd=projected_month,
        projected_cost_per_million_requests_usd=projected_million,
    )


@router.get(
    "/{run_id}/dataset",
    response_model=DatasetExportResponse,
    status_code=status.HTTP_200_OK,
    summary="Export evaluation dataset",
    description="Return all labeled dataset entries produced by the evaluation run.",
)
async def export_dataset(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> DatasetExportResponse:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from src.modules.evaluation.models import EvaluationDataset

    result = await session.execute(
        select(EvaluationDataset)
        .where(EvaluationDataset.evaluation_run_id == run_id)
        .order_by(EvaluationDataset.created_at.asc())
    )
    entries = list(result.scalars().all())

    dataset_items: list[DatasetEntryItem] = [
        DatasetEntryItem(
            id=e.id,
            input_data=e.input_data or {},
            expected_output=e.expected_output,
            actual_output=e.actual_output,
            passed=e.passed,
            scores=e.scores or {},
            metadata=e.metadata or {},
        )
        for e in entries
    ]

    return DatasetExportResponse(
        evaluation_run_id=run_id,
        total_entries=len(dataset_items),
        entries=dataset_items,
    )


# ─── Repository-scoped endpoint ───────────────────────────────────────────────

repo_evaluation_router = APIRouter(prefix="/repositories", tags=["Evaluation"])


@repo_evaluation_router.get(
    "/{repo_id}/evaluations",
    response_model=list[EvaluationRunResponse],
    status_code=status.HTTP_200_OK,
    summary="List evaluation runs for a repository",
    description="Return all evaluation runs for a repository, most recent first.",
)
async def list_repository_evaluations(
    repo_id: uuid.UUID,
    skip: int = Query(default=0, ge=0, description="Pagination offset"),
    limit: int = Query(default=20, ge=1, le=100, description="Pagination limit"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[EvaluationRunResponse]:
    # Verify repository exists and user has access
    repo_repo = RepositoryRepository(session)
    repo = await repo_repo.get_by_id(repo_id)
    if repo is None:
        raise NotFoundError("Repository", repo_id)

    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(repo.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this repository")

    eval_repo = EvaluationRepository(session)
    runs = await eval_repo.get_by_repository(repo_id=repo_id, skip=skip, limit=limit)
    return [EvaluationRunResponse.model_validate(r) for r in runs]
