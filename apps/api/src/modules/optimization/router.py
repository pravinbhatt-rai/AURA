from __future__ import annotations

import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.core.exceptions.base import ForbiddenError, NotFoundError, ValidationError
from src.modules.optimization.schemas import (
    BeforeAfterResponse,
    OptimizationDetailResponse,
    OptimizationFindingResponse,
    OptimizationRecommendationResponse,
    OptimizationRunResponse,
    OptimizationScoreResponse,
    PatchResponse,
    SimulationResponse,
    StartOptimizationRequest,
)
from src.modules.repositories.models import IngestionStatus
from src.modules.users.models import User
from src.repositories.optimization_repository import OptimizationRepository
from src.repositories.project_repository import ProjectRepository
from src.repositories.repository_repository import RepositoryRepository
from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/optimization", tags=["Optimization"])
repo_optimization_router = APIRouter(prefix="/repositories", tags=["Optimization"])


# ─── Helpers ──────────────────────────────────────────────────────────────────


async def _resolve_run(
    run_id: uuid.UUID,
    current_user: User,
    session: AsyncSession,
) -> object:
    """
    Load an OptimizationRun and verify the current user has access via project membership.
    Raises NotFoundError or ForbiddenError as appropriate.
    """
    opt_repo = OptimizationRepository(session)
    run = await opt_repo.get_by_id(run_id)
    if run is None:
        raise NotFoundError("OptimizationRun", run_id)

    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(run.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this optimization run")

    return run


# ─── Endpoints ────────────────────────────────────────────────────────────────


@router.post(
    "/start",
    response_model=OptimizationRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start an optimization run",
    description=(
        "Trigger an optimization analysis on a ready repository. "
        "Repository must belong to the user's project. "
        "Returns 202 Accepted immediately; poll GET /optimization/{run_id} for results."
    ),
)
async def start_optimization(
    data: StartOptimizationRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> OptimizationRunResponse:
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
                f"Repository is not ready for optimization. "
                f"Current ingestion status: {repo.ingestion_status.value}"
            )
        )

    # Create the optimization run record
    opt_repo = OptimizationRepository(session)
    run = await opt_repo.create_run(
        project_id=data.project_id,
        repo_id=data.repository_id,
        triggered_by=current_user.id,
        analysis_run_id=data.analysis_run_id,
        eval_run_id=data.evaluation_run_id,
        config=data.config,
    )

    # Enqueue the optimization task
    try:
        celery_app.send_task(
            "src.workers.optimization_tasks.run_optimization_task",
            kwargs={"optimization_run_id": str(run.id)},
            queue="default",
        )
    except Exception as exc:
        logger.warning(
            "Failed to enqueue optimization task — run created but not yet processing",
            optimization_run_id=str(run.id),
            error=str(exc),
        )

    logger.info(
        "Optimization run initiated",
        optimization_run_id=str(run.id),
        repository_id=str(data.repository_id),
        user_id=str(current_user.id),
    )

    return OptimizationRunResponse.model_validate(run)


@router.get(
    "/{run_id}",
    response_model=OptimizationDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full optimization result",
    description="Return a complete optimization run with findings, recommendations, simulation, scores, and before/after summary.",
)
async def get_optimization(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> OptimizationDetailResponse:
    opt_repo = OptimizationRepository(session)
    run = await opt_repo.get_with_all(run_id)
    if run is None:
        raise NotFoundError("OptimizationRun", run_id)

    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(run.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this optimization run")

    run_response = OptimizationRunResponse.model_validate(run)
    findings = [
        OptimizationFindingResponse.model_validate(f) for f in (run.findings or [])
    ]
    recommendations = [
        OptimizationRecommendationResponse.model_validate(r)
        for r in (run.recommendations or [])
    ]
    simulation = (
        SimulationResponse.model_validate(run.simulation) if run.simulation else None
    )
    scores = [
        OptimizationScoreResponse.model_validate(s) for s in (run.scores or [])
    ]
    before_after = (
        BeforeAfterResponse.model_validate(run.before_after)
        if run.before_after
        else None
    )

    return OptimizationDetailResponse(
        run=run_response,
        findings=findings,
        recommendations=recommendations,
        simulation=simulation,
        scores=scores,
        before_after=before_after,
    )


@router.get(
    "/{run_id}/findings",
    response_model=list[OptimizationFindingResponse],
    status_code=status.HTTP_200_OK,
    summary="List findings for an optimization run",
    description="Return all findings for the given optimization run, optionally filtered by category and severity.",
)
async def get_findings(
    run_id: uuid.UUID,
    category: Optional[str] = Query(default=None, description="Filter by category"),
    severity: Optional[str] = Query(default=None, description="Filter by severity"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[OptimizationFindingResponse]:
    await _resolve_run(run_id, current_user, session)

    opt_repo = OptimizationRepository(session)
    findings = await opt_repo.get_findings(run_id, category=category, severity=severity)
    return [OptimizationFindingResponse.model_validate(f) for f in findings]


@router.get(
    "/{run_id}/recommendations",
    response_model=list[OptimizationRecommendationResponse],
    status_code=status.HTTP_200_OK,
    summary="List recommendations for an optimization run",
    description="Return recommendations ordered by priority ascending, optionally filtered by category.",
)
async def get_recommendations(
    run_id: uuid.UUID,
    category: Optional[str] = Query(default=None, description="Filter by category"),
    priority_max: int = Query(default=20, ge=1, description="Maximum priority value to include"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[OptimizationRecommendationResponse]:
    await _resolve_run(run_id, current_user, session)

    opt_repo = OptimizationRepository(session)
    recs = await opt_repo.get_recommendations(
        run_id, category=category, priority_max=priority_max
    )
    return [OptimizationRecommendationResponse.model_validate(r) for r in recs]


@router.get(
    "/{run_id}/simulation",
    response_model=SimulationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get simulation for an optimization run",
    description="Return the before/after simulation metrics for the given optimization run.",
)
async def get_simulation(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> SimulationResponse:
    run = await _resolve_run(run_id, current_user, session)

    if not run.simulation:  # type: ignore[union-attr]
        raise NotFoundError("OptimizationSimulation", run_id)

    return SimulationResponse.model_validate(run.simulation)  # type: ignore[union-attr]


@router.get(
    "/{run_id}/before-after",
    response_model=BeforeAfterResponse,
    status_code=status.HTTP_200_OK,
    summary="Get before/after summary for an optimization run",
    description="Return the human-readable before/after summary for the given optimization run.",
)
async def get_before_after(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> BeforeAfterResponse:
    run = await _resolve_run(run_id, current_user, session)

    if not run.before_after:  # type: ignore[union-attr]
        raise NotFoundError("OptimizationBeforeAfter", run_id)

    return BeforeAfterResponse.model_validate(run.before_after)  # type: ignore[union-attr]


@router.get(
    "/{run_id}/patches",
    response_model=list[PatchResponse],
    status_code=status.HTTP_200_OK,
    summary="List code patches for an optimization run",
    description="Return suggested (non-executable) code patches, optionally filtered by patch_type.",
)
async def get_patches(
    run_id: uuid.UUID,
    patch_type: Optional[str] = Query(default=None, description="Filter by patch type"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[PatchResponse]:
    await _resolve_run(run_id, current_user, session)

    opt_repo = OptimizationRepository(session)
    patches = await opt_repo.get_patches(run_id, patch_type=patch_type)
    return [PatchResponse.model_validate(p) for p in patches]


@router.get(
    "/{run_id}/architecture",
    response_model=list[OptimizationRecommendationResponse],
    status_code=status.HTTP_200_OK,
    summary="Get architecture recommendations for an optimization run",
    description="Return all recommendations in the 'architecture' category, ordered by priority.",
)
async def get_architecture_recommendations(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[OptimizationRecommendationResponse]:
    await _resolve_run(run_id, current_user, session)

    opt_repo = OptimizationRepository(session)
    recs = await opt_repo.get_recommendations(run_id, category="architecture")
    return [OptimizationRecommendationResponse.model_validate(r) for r in recs]


# ─── Repository-scoped endpoint ───────────────────────────────────────────────


@repo_optimization_router.get(
    "/{repo_id}/optimizations",
    response_model=list[OptimizationRunResponse],
    status_code=status.HTTP_200_OK,
    summary="List optimization runs for a repository",
    description="Return all optimization runs for a repository, newest first (max 20).",
    tags=["Optimization"],
)
async def list_repository_optimizations(
    repo_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[OptimizationRunResponse]:
    # Validate repository exists and user has project access
    repo_repo = RepositoryRepository(session)
    repo = await repo_repo.get_by_id(repo_id)
    if repo is None:
        raise NotFoundError("Repository", repo_id)

    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(repo.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(
            message="You do not have access to this repository's optimization runs"
        )

    opt_repo = OptimizationRepository(session)
    runs = await opt_repo.get_by_repository(repo_id, skip=0, limit=20)
    return [OptimizationRunResponse.model_validate(r) for r in runs]
