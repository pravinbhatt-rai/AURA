from __future__ import annotations

import re
import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.core.exceptions.base import ForbiddenError, NotFoundError, ValidationError
from src.modules.deployments.models import DeploymentStatus
from src.modules.deployments.schemas import (
    AddSecretRequest,
    BuildResponse,
    CreateDeploymentRequest,
    DeploymentDetailResponse,
    DeploymentLogResponse,
    DeploymentResponse,
    DeploymentVersionResponse,
    RedeployRequest,
    RollbackRequest,
    RuntimeMetricResponse,
    ScaleRequest,
    SecretResponse,
)
from src.modules.users.models import User
from src.repositories.deployment_repository import DeploymentRepository
from src.repositories.project_repository import ProjectRepository
from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/deployments", tags=["Deployments"])
project_deployments_router = APIRouter(prefix="/projects", tags=["Deployments"])

_SLUG_RE = re.compile(r"[^a-z0-9-]")


def _make_slug(name: str) -> str:
    return _SLUG_RE.sub("-", name.lower())


def _make_endpoint_url(slug: str) -> str:
    return f"https://api.aura.run/{slug}"


# ─── Helpers ──────────────────────────────────────────────────────────────────


async def _resolve_deployment(
    deployment_id: uuid.UUID,
    current_user: User,
    session: AsyncSession,
) -> object:
    dep_repo = DeploymentRepository(session)
    deployment = await dep_repo.get_by_id(deployment_id)
    if deployment is None:
        raise NotFoundError("Deployment", deployment_id)

    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(deployment.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this deployment")

    return deployment


# ─── Deployment CRUD ──────────────────────────────────────────────────────────


@router.post("", response_model=DeploymentResponse, status_code=status.HTTP_201_CREATED)
async def create_deployment(
    body: CreateDeploymentRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> DeploymentResponse:
    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(body.project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this project")

    dep_repo = DeploymentRepository(session)
    slug = _make_slug(body.name)

    existing = await dep_repo.get_by_slug(slug)
    if existing is not None:
        raise ValidationError(f"A deployment with slug '{slug}' already exists")

    endpoint_url = _make_endpoint_url(slug)

    deployment = await dep_repo.create_deployment(
        {
            "project_id": body.project_id,
            "repository_id": body.repository_id,
            "triggered_by": current_user.id,
            "name": body.name,
            "slug": slug,
            "description": body.description,
            "status": DeploymentStatus.pending,
            "tier": body.tier,
            "env_vars": body.env_vars,
            "endpoint_url": endpoint_url,
        }
    )

    celery_app.send_task(
        "src.workers.tasks.build_and_deploy_task",
        args=[str(deployment.id)],
    )

    return DeploymentResponse.model_validate(deployment)


@router.get("", response_model=list[DeploymentResponse])
async def list_deployments(
    project_id: uuid.UUID = Query(...),
    dep_status: Optional[str] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[DeploymentResponse]:
    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this project")

    dep_repo = DeploymentRepository(session)
    status_filter = DeploymentStatus(dep_status) if dep_status else None
    deployments = await dep_repo.get_by_project(
        project_id, status=status_filter, skip=skip, limit=limit
    )
    return [DeploymentResponse.model_validate(d) for d in deployments]


@router.get("/{deployment_id}", response_model=DeploymentDetailResponse)
async def get_deployment(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> DeploymentDetailResponse:
    deployment = await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    detail = await dep_repo.get_with_details(deployment_id)

    current_build = None
    if detail.current_build_id:  # type: ignore[union-attr]
        build = await dep_repo.get_build(detail.current_build_id)  # type: ignore[union-attr]
        if build:
            current_build = BuildResponse.model_validate(build)

    recent_logs = await dep_repo.get_logs(deployment_id, limit=50)
    metrics = await dep_repo.get_metrics_summary(deployment_id)
    versions = await dep_repo.get_versions(deployment_id)

    return DeploymentDetailResponse(
        deployment=DeploymentResponse.model_validate(detail),
        current_build=current_build,
        recent_logs=[DeploymentLogResponse.model_validate(l) for l in recent_logs],
        metrics_summary=RuntimeMetricResponse.model_validate(metrics) if metrics else None,
        versions=[DeploymentVersionResponse.model_validate(v) for v in versions],
    )


@router.post(
    "/{deployment_id}/redeploy",
    response_model=BuildResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def redeploy(
    deployment_id: uuid.UUID,
    body: RedeployRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> BuildResponse:
    deployment = await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    build = await dep_repo.create_build(
        deployment_id,
        {
            "version": f"v{deployment.current_version or '0.0.0'}",  # type: ignore[union-attr]
            "commit_sha": body.commit_sha,
            "triggered_by": body.reason,
        },
    )

    celery_app.send_task(
        "src.workers.tasks.build_and_deploy_task",
        args=[str(deployment_id), str(build.id)],
    )

    return BuildResponse.model_validate(build)


@router.post(
    "/{deployment_id}/rollback",
    response_model=DeploymentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def rollback(
    deployment_id: uuid.UUID,
    body: RollbackRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> DeploymentResponse:
    deployment = await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    target = await dep_repo.get_version(deployment_id, body.version)
    if target is None:
        raise NotFoundError("DeploymentVersion", body.version)

    celery_app.send_task(
        "src.workers.tasks.rollback_task",
        args=[str(deployment_id), body.version],
    )

    return DeploymentResponse.model_validate(deployment)


@router.get("/{deployment_id}/logs", response_model=list[DeploymentLogResponse])
async def get_logs(
    deployment_id: uuid.UUID,
    limit: int = Query(100, ge=1, le=500),
    level: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[DeploymentLogResponse]:
    await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    logs = await dep_repo.get_logs(deployment_id, limit=limit, level=level, source=source)
    return [DeploymentLogResponse.model_validate(l) for l in logs]


@router.get("/{deployment_id}/metrics", response_model=RuntimeMetricResponse)
async def get_metrics(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RuntimeMetricResponse:
    await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    metrics = await dep_repo.get_metrics_summary(deployment_id)
    if metrics is None:
        raise NotFoundError("RuntimeMetric", deployment_id)
    return RuntimeMetricResponse.model_validate(metrics)


@router.get("/{deployment_id}/versions", response_model=list[DeploymentVersionResponse])
async def get_versions(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[DeploymentVersionResponse]:
    await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    versions = await dep_repo.get_versions(deployment_id)
    return [DeploymentVersionResponse.model_validate(v) for v in versions]


@router.post("/{deployment_id}/scale", response_model=DeploymentResponse)
async def scale(
    deployment_id: uuid.UUID,
    body: ScaleRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> DeploymentResponse:
    deployment = await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    await dep_repo.add_scaling_event(
        deployment_id,
        from_replicas=deployment.replicas,  # type: ignore[union-attr]
        to_replicas=body.replicas,
        reason="manual",
        triggered_by=current_user.id,
    )
    updated = await dep_repo.update(deployment_id, {"replicas": body.replicas})
    return DeploymentResponse.model_validate(updated)


@router.post("/{deployment_id}/stop", response_model=DeploymentResponse)
async def stop_deployment(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> DeploymentResponse:
    await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    updated = await dep_repo.update_status(deployment_id, DeploymentStatus.stopped)
    return DeploymentResponse.model_validate(updated)


@router.post(
    "/{deployment_id}/start",
    response_model=DeploymentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_deployment(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> DeploymentResponse:
    await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    updated = await dep_repo.update_status(deployment_id, DeploymentStatus.deploying)

    celery_app.send_task(
        "src.workers.tasks.build_and_deploy_task",
        args=[str(deployment_id)],
    )

    return DeploymentResponse.model_validate(updated)


@router.delete("/{deployment_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_deployment(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    await dep_repo.update_status(deployment_id, DeploymentStatus.archived)


# ─── Build Logs ───────────────────────────────────────────────────────────────


@router.get("/{deployment_id}/builds/{build_id}/logs", response_model=str)
async def get_build_logs(
    deployment_id: uuid.UUID,
    build_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> str:
    await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    build = await dep_repo.get_build(build_id)
    if build is None or build.deployment_id != deployment_id:
        raise NotFoundError("DeploymentBuild", build_id)
    return build.build_log


# ─── Secrets ──────────────────────────────────────────────────────────────────


@router.get("/{deployment_id}/secrets", response_model=list[SecretResponse])
async def list_secrets(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[SecretResponse]:
    await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    secrets = await dep_repo.get_secrets(deployment_id)
    return [SecretResponse.model_validate(s) for s in secrets]


@router.post(
    "/{deployment_id}/secrets",
    response_model=SecretResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_secret(
    deployment_id: uuid.UUID,
    body: AddSecretRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> SecretResponse:
    await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    # Placeholder encryption — real implementation uses Fernet
    encrypted_value = body.value
    secret = await dep_repo.create_secret(
        deployment_id,
        key_name=body.key_name,
        encrypted_value=encrypted_value,
        description=body.description,
    )
    return SecretResponse.model_validate(secret)


@router.delete(
    "/{deployment_id}/secrets/{secret_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
)
async def delete_secret(
    deployment_id: uuid.UUID,
    secret_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    await _resolve_deployment(deployment_id, current_user, session)

    dep_repo = DeploymentRepository(session)
    deleted = await dep_repo.delete_secret(secret_id)
    if not deleted:
        raise NotFoundError("RuntimeSecret", secret_id)


# ─── Project-scoped deployments ───────────────────────────────────────────────


@project_deployments_router.get(
    "/{project_id}/deployments",
    response_model=list[DeploymentResponse],
    tags=["Deployments"],
)
async def list_project_deployments(
    project_id: uuid.UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[DeploymentResponse]:
    project_repo = ProjectRepository(session)
    role = await project_repo.get_member_role(project_id, current_user.id)
    if role is None:
        raise ForbiddenError(message="You do not have access to this project")

    dep_repo = DeploymentRepository(session)
    deployments = await dep_repo.get_by_project(project_id, skip=skip, limit=limit)
    return [DeploymentResponse.model_validate(d) for d in deployments]
