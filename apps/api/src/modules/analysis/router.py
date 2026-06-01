from __future__ import annotations

import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.core.exceptions.base import ForbiddenError, NotFoundError, ValidationError
from src.modules.analysis.models import (
    AnalysisStatus,
    FindingCategory,
    FindingSeverity,
)
from src.modules.analysis.schemas import (
    AnalysisDetailResponse,
    AnalysisRunResponse,
    BeforeAfterImprovement,
    BeforeAfterResponse,
    CostReportResponse,
    FindingResponse,
    LatencyReportResponse,
    RecommendationResponse,
    ScoreResponse,
    SecurityReportResponse,
)
from src.modules.repositories.models import IngestionStatus
from src.modules.users.models import User
from src.repositories.analysis_repository import AnalysisRepository
from src.repositories.project_repository import ProjectRepository
from src.repositories.repository_repository import RepositoryRepository
from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/analysis", tags=["Analysis"])


# ─── Helpers ──────────────────────────────────────────────────────────────────


async def _resolve_run(
    run_id: uuid.UUID,
    current_user: User,
    session: AsyncSession,
) -> object:
    """
    Load an AnalysisRun and verify the current user has access via project membership.
    Raises NotFoundError or ForbiddenError as appropriate.
    """
    analysis_repo = AnalysisRepository(session)
    run = await analysis_repo.get_by_id(run_id)
    if run is None:
        raise NotFoundError("AnalysisRun", run_id)

    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(run.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this analysis run")

    return run


# ─── Endpoints ────────────────────────────────────────────────────────────────


@router.post(
    "/start",
    response_model=AnalysisRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start an analysis run",
    description=(
        "Trigger analysis on an indexed repository. "
        "Repository must be in 'ready' status. "
        "Returns 202 Accepted immediately; poll GET /analysis/{run_id} for results."
    ),
)
async def start_analysis(
    data: "StartAnalysisRequest",  # noqa: F821 — imported below to avoid circular ref
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> AnalysisRunResponse:
    from src.modules.analysis.schemas import StartAnalysisRequest  # local import avoids F821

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
        raise ForbiddenError(message="Repository does not belong to the specified project")
    if repo.ingestion_status != IngestionStatus.ready:
        raise ValidationError(
            message=(
                f"Repository is not ready for analysis. "
                f"Current ingestion status: {repo.ingestion_status.value}"
            )
        )

    # Create the analysis run record
    analysis_repo = AnalysisRepository(session)
    run = await analysis_repo.create_run(
        project_id=data.project_id,
        repo_id=data.repository_id,
        triggered_by_id=current_user.id,
        settings=data.settings,
    )

    # Enqueue the analysis task
    try:
        celery_app.send_task(
            "src.workers.analysis_tasks.run_analysis_task",
            kwargs={"analysis_run_id": str(run.id)},
            queue="default",
        )
    except Exception as exc:
        logger.warning(
            "Failed to enqueue analysis task — run created but not yet processing",
            analysis_run_id=str(run.id),
            error=str(exc),
        )

    logger.info(
        "Analysis run initiated",
        analysis_run_id=str(run.id),
        repository_id=str(data.repository_id),
        user_id=str(current_user.id),
    )

    return AnalysisRunResponse.model_validate(run)


@router.get(
    "/{run_id}",
    response_model=AnalysisDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full analysis result",
    description="Return a complete analysis run with all sub-reports, scores, findings, and recommendations.",
)
async def get_analysis(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> AnalysisDetailResponse:
    from src.modules.analysis.schemas import (
        CostReportResponse,
        FindingResponse,
        LatencyReportResponse,
        MemoryReportResponse,
        ModelReportResponse,
        PromptReportResponse,
        RecommendationResponse,
        ReliabilityReportResponse,
        ScoreResponse,
        SecurityReportResponse,
        ToolReportResponse,
    )

    analysis_repo = AnalysisRepository(session)
    run = await analysis_repo.get_with_reports(run_id)
    if run is None:
        raise NotFoundError("AnalysisRun", run_id)

    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(run.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this analysis run")

    run_response = AnalysisRunResponse.model_validate(run)
    scores = [ScoreResponse.model_validate(s) for s in (run.scores or [])]
    findings = [FindingResponse.model_validate(f) for f in (run.findings or [])]
    recommendations = sorted(
        [RecommendationResponse.model_validate(r) for r in (run.recommendations or [])],
        key=lambda r: r.priority,
    )

    cost_report = (
        CostReportResponse.model_validate(run.cost_report) if run.cost_report else None
    )
    latency_report = (
        LatencyReportResponse.model_validate(run.latency_report)
        if run.latency_report
        else None
    )
    prompt_report = (
        PromptReportResponse.model_validate(run.prompt_report)
        if run.prompt_report
        else None
    )
    model_report = (
        ModelReportResponse.model_validate(run.model_report) if run.model_report else None
    )
    tool_report = (
        ToolReportResponse.model_validate(run.tool_report) if run.tool_report else None
    )
    memory_report = (
        MemoryReportResponse.model_validate(run.memory_report)
        if run.memory_report
        else None
    )
    security_report = (
        SecurityReportResponse.model_validate(run.security_report)
        if run.security_report
        else None
    )
    reliability_report = (
        ReliabilityReportResponse.model_validate(run.reliability_report)
        if run.reliability_report
        else None
    )

    before_after = _build_before_after(run_id, run, run.cost_report, run.latency_report)

    return AnalysisDetailResponse(
        run=run_response,
        scores=scores,
        findings=findings,
        recommendations=recommendations,
        cost_report=cost_report,
        latency_report=latency_report,
        prompt_report=prompt_report,
        model_report=model_report,
        tool_report=tool_report,
        memory_report=memory_report,
        security_report=security_report,
        reliability_report=reliability_report,
        before_after=before_after,
    )


@router.get(
    "/{run_id}/findings",
    response_model=list[FindingResponse],
    status_code=status.HTTP_200_OK,
    summary="List findings for an analysis run",
    description="Return all findings for a run, optionally filtered by category and/or severity.",
)
async def list_findings(
    run_id: uuid.UUID,
    category: Optional[FindingCategory] = Query(
        default=None,
        description="Filter by finding category",
    ),
    severity: Optional[FindingSeverity] = Query(
        default=None,
        description="Filter by finding severity",
    ),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[FindingResponse]:
    await _resolve_run(run_id, current_user, session)

    analysis_repo = AnalysisRepository(session)
    findings = await analysis_repo.get_findings(
        run_id=run_id,
        category=category,
        severity=severity,
    )
    return [FindingResponse.model_validate(f) for f in findings]


@router.get(
    "/{run_id}/scores",
    response_model=list[ScoreResponse],
    status_code=status.HTTP_200_OK,
    summary="List dimension scores",
    description="Return all dimension scores for an analysis run.",
)
async def list_scores(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[ScoreResponse]:
    await _resolve_run(run_id, current_user, session)

    analysis_repo = AnalysisRepository(session)
    run = await analysis_repo.get_by_id(run_id)
    # Reload scores via relationship (already loaded lazily above)
    from sqlalchemy import select
    from src.modules.analysis.models import AnalysisScore

    result = await session.execute(
        select(AnalysisScore).where(AnalysisScore.analysis_run_id == run_id)
    )
    scores = list(result.scalars().all())
    return [ScoreResponse.model_validate(s) for s in scores]


@router.get(
    "/{run_id}/recommendations",
    response_model=list[RecommendationResponse],
    status_code=status.HTTP_200_OK,
    summary="List recommendations",
    description="Return all recommendations for a run, ordered by priority ascending (1 = highest).",
)
async def list_recommendations(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[RecommendationResponse]:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from src.modules.analysis.models import AnalysisRecommendation

    result = await session.execute(
        select(AnalysisRecommendation)
        .where(AnalysisRecommendation.analysis_run_id == run_id)
        .order_by(AnalysisRecommendation.priority.asc())
    )
    recs = list(result.scalars().all())
    return [RecommendationResponse.model_validate(r) for r in recs]


@router.get(
    "/{run_id}/cost-report",
    response_model=CostReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get cost report",
    description="Return the cost analysis sub-report for a completed analysis run.",
)
async def get_cost_report(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> CostReportResponse:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from src.modules.analysis.models import AnalysisCostReport

    result = await session.execute(
        select(AnalysisCostReport).where(AnalysisCostReport.analysis_run_id == run_id)
    )
    report = result.scalar_one_or_none()
    if report is None:
        raise NotFoundError("CostReport", run_id)
    return CostReportResponse.model_validate(report)


@router.get(
    "/{run_id}/latency-report",
    response_model=LatencyReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get latency report",
    description="Return the latency analysis sub-report for a completed analysis run.",
)
async def get_latency_report(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> LatencyReportResponse:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from src.modules.analysis.models import AnalysisLatencyReport

    result = await session.execute(
        select(AnalysisLatencyReport).where(
            AnalysisLatencyReport.analysis_run_id == run_id
        )
    )
    report = result.scalar_one_or_none()
    if report is None:
        raise NotFoundError("LatencyReport", run_id)
    return LatencyReportResponse.model_validate(report)


@router.get(
    "/{run_id}/security-report",
    response_model=SecurityReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Get security report",
    description="Return the security analysis sub-report for a completed analysis run.",
)
async def get_security_report(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> SecurityReportResponse:
    await _resolve_run(run_id, current_user, session)

    from sqlalchemy import select
    from src.modules.analysis.models import AnalysisSecurityReport

    result = await session.execute(
        select(AnalysisSecurityReport).where(
            AnalysisSecurityReport.analysis_run_id == run_id
        )
    )
    report = result.scalar_one_or_none()
    if report is None:
        raise NotFoundError("SecurityReport", run_id)
    return SecurityReportResponse.model_validate(report)


@router.get(
    "/{run_id}/before-after",
    response_model=BeforeAfterResponse,
    status_code=status.HTTP_200_OK,
    summary="Get before/after projections",
    description=(
        "Return current vs optimized projections for latency, cost, reliability, "
        "and overall score derived from the completed analysis."
    ),
)
async def get_before_after(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> BeforeAfterResponse:
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from src.modules.analysis.models import AnalysisRun

    run = await _resolve_run(run_id, current_user, session)

    # Reload with reports eagerly
    result = await session.execute(
        select(AnalysisRun)
        .where(AnalysisRun.id == run_id)
        .options(
            selectinload(AnalysisRun.cost_report),
            selectinload(AnalysisRun.latency_report),
            selectinload(AnalysisRun.reliability_report),
        )
    )
    full_run = result.scalar_one_or_none()
    if full_run is None:
        raise NotFoundError("AnalysisRun", run_id)

    before_after = _build_before_after(
        run_id, full_run, full_run.cost_report, full_run.latency_report
    )
    if before_after is None:
        raise NotFoundError(
            "BeforeAfter projections — analysis must be completed with reports present",
        )
    return before_after


# ─── Repository-scoped endpoint ───────────────────────────────────────────────

repo_analysis_router = APIRouter(prefix="/repositories", tags=["Analysis"])


@repo_analysis_router.get(
    "/{repo_id}/analyses",
    response_model=list[AnalysisRunResponse],
    status_code=status.HTTP_200_OK,
    summary="List analysis runs for a repository",
    description="Return all analysis runs for a repository, most recent first.",
)
async def list_repository_analyses(
    repo_id: uuid.UUID,
    skip: int = Query(default=0, ge=0, description="Pagination offset"),
    limit: int = Query(default=20, ge=1, le=100, description="Pagination limit"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[AnalysisRunResponse]:
    # Verify repository exists and user has access
    repo_repo = RepositoryRepository(session)
    repo = await repo_repo.get_by_id(repo_id)
    if repo is None:
        raise NotFoundError("Repository", repo_id)

    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(repo.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this repository")

    analysis_repo = AnalysisRepository(session)
    runs = await analysis_repo.get_by_repository(repo_id=repo_id, skip=skip, limit=limit)
    return [AnalysisRunResponse.model_validate(r) for r in runs]


# ─── Private helpers ──────────────────────────────────────────────────────────


def _build_before_after(
    run_id: uuid.UUID,
    run: object,
    cost_report: object,
    latency_report: object,
) -> Optional[BeforeAfterResponse]:
    """
    Build a BeforeAfterResponse from an AnalysisRun and its sub-reports.
    Returns None if there is insufficient data (run not completed or no reports).
    """
    from src.modules.analysis.models import AnalysisRun

    if not isinstance(run, AnalysisRun):
        return None
    if run.status != AnalysisStatus.completed:
        return None

    current_latency = (
        latency_report.estimated_total_latency_ms
        if latency_report and latency_report.estimated_total_latency_ms is not None
        else 0.0
    )
    projected_latency = (
        latency_report.optimized_latency_ms
        if latency_report and latency_report.optimized_latency_ms is not None
        else current_latency
    )
    current_cost = (
        cost_report.estimated_cost_per_request_usd
        if cost_report and cost_report.estimated_cost_per_request_usd is not None
        else 0.0
    )
    projected_cost = (
        cost_report.optimized_cost_per_request_usd
        if cost_report and cost_report.optimized_cost_per_request_usd is not None
        else current_cost
    )

    # Pull reliability score from the reliability report if available
    reliability_score: float = 0.0
    if hasattr(run, "reliability_report") and run.reliability_report is not None:
        reliability_score = run.reliability_report.reliability_score or 0.0

    overall_score = run.overall_score or 0.0

    current_state = {
        "latency_ms": current_latency,
        "cost_per_request_usd": current_cost,
        "reliability_score": reliability_score,
        "overall_score": overall_score,
    }

    # Estimate optimised overall score as a 10-point uplift if savings are present
    savings_pct = (
        cost_report.potential_savings_percent
        if cost_report and cost_report.potential_savings_percent is not None
        else 0.0
    )
    latency_reduction_pct = (
        latency_report.latency_reduction_percent
        if latency_report and latency_report.latency_reduction_percent is not None
        else 0.0
    )
    projected_overall = min(
        100.0,
        overall_score + (savings_pct + latency_reduction_pct) / 20.0,
    )

    projected_state = {
        "latency_ms": projected_latency,
        "cost_per_request_usd": projected_cost,
        "reliability_score": min(100.0, reliability_score + 5.0),
        "overall_score": projected_overall,
    }

    improvements: list[BeforeAfterImprovement] = []

    if current_latency > 0 and projected_latency < current_latency:
        improvements.append(
            BeforeAfterImprovement(
                dimension="latency",
                current_value=current_latency,
                projected_value=projected_latency,
                improvement_percent=round(
                    (current_latency - projected_latency) / current_latency * 100, 2
                ),
                key_change="Parallelise independent tool calls and remove sequential bottlenecks",
            )
        )

    if current_cost > 0 and projected_cost < current_cost:
        improvements.append(
            BeforeAfterImprovement(
                dimension="cost",
                current_value=current_cost,
                projected_value=projected_cost,
                improvement_percent=round(savings_pct, 2),
                key_change="Downsize overpowered model usages to appropriate tier",
            )
        )

    if overall_score > 0 and projected_overall > overall_score:
        improvements.append(
            BeforeAfterImprovement(
                dimension="overall_score",
                current_value=overall_score,
                projected_value=projected_overall,
                improvement_percent=round(
                    (projected_overall - overall_score) / overall_score * 100, 2
                ),
                key_change="Apply all recommended improvements",
            )
        )

    return BeforeAfterResponse(
        repository_id=run.repository_id,
        analysis_run_id=run_id,
        current=current_state,
        projected=projected_state,
        improvements=improvements,
    )


# ─── Fix forward reference in start_analysis ──────────────────────────────────
# Re-annotate so FastAPI uses the real schema class at runtime.
from src.modules.analysis.schemas import StartAnalysisRequest  # noqa: E402

start_analysis.__annotations__["data"] = StartAnalysisRequest
