"""
Cloud Runtime Deployment Platform API

Deployment lifecycle:
POST   /cloud/deploy                   Full deploy pipeline (SSE stream)
POST   /cloud/deployments/{id}/stop    Stop deployment
POST   /cloud/deployments/{id}/start   Start stopped deployment
POST   /cloud/deployments/{id}/restart Restart deployment
POST   /cloud/deployments/{id}/scale   Scale replicas
POST   /cloud/deployments/{id}/rollback Rollback to previous version

Query:
GET    /cloud/deployments              List deployments
GET    /cloud/deployments/{id}         Deployment detail + replicas
GET    /cloud/deployments/{id}/logs    Container logs
GET    /cloud/deployments/{id}/metrics Runtime metrics
GET    /cloud/deployments/{id}/events  Deployment events
GET    /cloud/deployments/{id}/health  Health status

Build system:
GET    /cloud/images                   List images
GET    /cloud/images/{id}              Image detail + build log

Secrets:
POST   /cloud/secrets                  Create secret
GET    /cloud/secrets                  List secrets (no values)
DELETE /cloud/secrets/{id}             Delete secret
POST   /cloud/secrets/{id}/rotate      Rotate secret value

Infrastructure:
GET    /cloud/clusters                 List compute clusters
GET    /cloud/clusters/{id}/resources  Resource usage

Autoscaling:
GET    /cloud/deployments/{id}/scaling Scaling policy
PATCH  /cloud/deployments/{id}/scaling Update scaling policy
POST   /cloud/scale/evaluate           Trigger autoscaling evaluation
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/cloud", tags=["Cloud Runtime"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class DeployRequest(BaseModel):
    project_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=255)
    # Source: provide github_url OR repo_path (github_url takes priority)
    github_url: Optional[str] = Field(None, description="GitHub repository URL — Aura will clone it automatically")
    repo_path: Optional[str] = Field(None, description="Local filesystem path (alternative to github_url)")
    framework: Optional[str] = None
    cpu_request: float = Field(0.25, ge=0.1, le=16.0)
    memory_mb: int = Field(256, ge=64, le=32768)
    env_vars: Optional[dict[str, str]] = None


class ScaleRequest(BaseModel):
    replicas: int = Field(..., ge=0, le=100)


class SecretRequest(BaseModel):
    project_id: uuid.UUID
    name: str = Field(..., min_length=1, max_length=255)
    value: str = Field(..., min_length=1)
    secret_type: str = "api_key"
    deployment_id: Optional[uuid.UUID] = None
    description: Optional[str] = None


class RotateSecretRequest(BaseModel):
    new_value: str = Field(..., min_length=1)


class UpdateAutoscalingRequest(BaseModel):
    enabled: Optional[bool] = None
    scale_to_zero: Optional[bool] = None
    cpu_target_pct: Optional[float] = Field(None, ge=10, le=100)
    memory_target_pct: Optional[float] = Field(None, ge=10, le=100)
    min_replicas: Optional[int] = Field(None, ge=0)
    max_replicas: Optional[int] = Field(None, ge=1, le=100)
    cooldown_seconds: Optional[int] = Field(None, ge=30)
    idle_timeout_seconds: Optional[int] = Field(None, ge=60)


class DeploymentResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: Optional[str]
    framework: Optional[str]
    status: str
    port: Optional[int]
    replicas_desired: int
    replicas_ready: int
    cpu_request: float
    memory_request_mb: int
    error_message: Optional[str]
    last_deployed_at: Optional[datetime]
    created_at: datetime
    public_url: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class ImageResponse(BaseModel):
    id: uuid.UUID
    name: str
    tag: str
    framework: Optional[str]
    build_status: str
    size_bytes: Optional[int]
    built_at: Optional[datetime]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Deploy (SSE stream) ───────────────────────────────────────────────────────


@router.post("/deploy", summary="Deploy an agent (streaming)")
async def deploy_agent(
    body: DeployRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    """
    Deploy an agent from a GitHub URL or local path.
    Returns Server-Sent Events stream: clone logs → build logs → deployed event.

    Provide EITHER:
      github_url: "https://github.com/user/repo"  ← Aura clones automatically
      repo_path:  "/path/to/local/repo"            ← use existing local clone
    """
    from src.services.cloud.orchestrator import DeploymentOrchestrator

    if not body.github_url and not body.repo_path:
        async def _err():
            yield f"data: {json.dumps({'type': 'error', 'message': 'Provide github_url or repo_path'})}\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(_err(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache"})

    orchestrator = DeploymentOrchestrator(session)

    async def generate():
        resolved_path = body.repo_path
        github_url = body.github_url

        try:
            # ── Step 1: Clone from GitHub if URL provided ─────────────────
            if github_url:
                yield f"data: {json.dumps({'type': 'status', 'status': 'cloning', 'message': f'Cloning {github_url}...'})}\n\n"
                async for event in orchestrator.clone_from_github(github_url, body.name):
                    yield f"data: {json.dumps(event)}\n\n"
                    if event["type"] == "cloned":
                        resolved_path = event["repo_path"]
                    elif event["type"] == "error":
                        return  # clone failed, error already emitted

            if not resolved_path:
                yield f"data: {json.dumps({'type': 'error', 'message': 'No repository path available after clone'})}\n\n"
                return

            # ── Step 2: Full deploy pipeline ──────────────────────────────
            async for event in orchestrator.deploy(
                project_id=body.project_id,
                name=body.name,
                repo_path=resolved_path,
                github_url=github_url,
                framework=body.framework,
                cpu_request=body.cpu_request,
                memory_mb=body.memory_mb,
                env_vars=body.env_vars,
                created_by=current_user.id,
            ):
                yield f"data: {json.dumps(event)}\n\n"

        except Exception as exc:
            logger.error("Deploy stream error", error=str(exc))
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── Deployment lifecycle ──────────────────────────────────────────────────────


@router.post("/deployments/{deployment_id}/stop")
async def stop_deployment(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.cloud.orchestrator import DeploymentOrchestrator
    result = await DeploymentOrchestrator(session).stop(deployment_id)
    await session.commit()
    return result


@router.post("/deployments/{deployment_id}/restart")
async def restart_deployment(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.cloud.orchestrator import DeploymentOrchestrator
    result = await DeploymentOrchestrator(session).restart(deployment_id)
    await session.commit()
    return result


@router.post("/deployments/{deployment_id}/scale")
async def scale_deployment(
    deployment_id: uuid.UUID,
    body: ScaleRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.cloud.orchestrator import DeploymentOrchestrator
    result = await DeploymentOrchestrator(session).scale(deployment_id, body.replicas)
    await session.commit()
    return result


# ── Query ─────────────────────────────────────────────────────────────────────


@router.get("/deployments", response_model=list[DeploymentResponse])
async def list_deployments(
    project_id: uuid.UUID = Query(...),
    deploy_status: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[DeploymentResponse]:
    from src.modules.cloud.models import CloudDeployment, CloudNetworking

    stmt = select(CloudDeployment).where(
        CloudDeployment.project_id == project_id,
        CloudDeployment.status != "terminated",
    )
    if deploy_status:
        stmt = stmt.where(sa.text(f"cloud_deployments.status::text = '{deploy_status}'"))
    stmt = stmt.order_by(CloudDeployment.created_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()

    results = []
    for dep in rows:
        r = DeploymentResponse.model_validate(dep)
        # Attach public URL
        net_stmt = select(CloudNetworking).where(CloudNetworking.deployment_id == dep.id)
        net = (await session.execute(net_stmt)).scalar_one_or_none()
        r.public_url = net.public_url if net else None
        results.append(r)
    return results


@router.get("/deployments/{deployment_id}", response_model=DeploymentResponse)
async def get_deployment(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> DeploymentResponse:
    from src.modules.cloud.models import CloudDeployment, CloudNetworking
    dep = await session.get(CloudDeployment, deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    r = DeploymentResponse.model_validate(dep)
    net_stmt = select(CloudNetworking).where(CloudNetworking.deployment_id == deployment_id)
    net = (await session.execute(net_stmt)).scalar_one_or_none()
    r.public_url = net.public_url if net else None
    return r


@router.get("/deployments/{deployment_id}/logs")
async def get_logs(
    deployment_id: uuid.UUID,
    tail: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.cloud.orchestrator import DeploymentOrchestrator
    logs = await DeploymentOrchestrator(session).get_logs(deployment_id, tail=tail)
    return {"deployment_id": str(deployment_id), "logs": logs, "count": len(logs)}


@router.get("/deployments/{deployment_id}/metrics")
async def get_metrics(
    deployment_id: uuid.UUID,
    metric_name: Optional[str] = Query(None),
    limit: int = Query(100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.modules.cloud.models import CloudMetric
    stmt = select(CloudMetric).where(CloudMetric.deployment_id == deployment_id)
    if metric_name:
        stmt = stmt.where(CloudMetric.metric_name == metric_name)
    stmt = stmt.order_by(CloudMetric.recorded_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return {
        "deployment_id": str(deployment_id),
        "metrics": [
            {"name": m.metric_name, "value": m.value, "unit": m.unit, "at": m.recorded_at.isoformat()}
            for m in rows
        ],
    }


@router.get("/deployments/{deployment_id}/events")
async def get_events(
    deployment_id: uuid.UUID,
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.modules.cloud.models import CloudEvent
    stmt = select(CloudEvent).where(
        CloudEvent.deployment_id == deployment_id
    ).order_by(CloudEvent.occurred_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return {
        "events": [
            {"type": e.event_type, "severity": e.severity, "message": e.message,
             "at": e.occurred_at.isoformat()}
            for e in rows
        ]
    }


@router.get("/deployments/{deployment_id}/health")
async def get_health(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.modules.cloud.models import CloudDeployment, CloudReplica

    dep = await session.get(CloudDeployment, deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Not found")

    stmt = select(CloudReplica).where(CloudReplica.deployment_id == deployment_id)
    replicas = (await session.execute(stmt)).scalars().all()

    healthy = sum(1 for r in replicas if r.is_healthy)
    return {
        "deployment_id": str(deployment_id),
        "status": dep.status,
        "is_healthy": dep.status == "running" and healthy > 0,
        "replicas_total": len(replicas),
        "replicas_healthy": healthy,
        "last_healthy_at": dep.last_healthy_at.isoformat() if dep.last_healthy_at else None,
    }


# ── Images ────────────────────────────────────────────────────────────────────


@router.get("/images", response_model=list[ImageResponse])
async def list_images(
    project_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[ImageResponse]:
    from src.modules.cloud.models import CloudImage
    stmt = select(CloudImage).where(
        CloudImage.project_id == project_id
    ).order_by(CloudImage.created_at.desc()).limit(50)
    rows = (await session.execute(stmt)).scalars().all()
    return [ImageResponse.model_validate(r) for r in rows]


# ── Secrets ───────────────────────────────────────────────────────────────────


@router.post("/secrets", status_code=status.HTTP_201_CREATED)
async def create_secret(
    body: SecretRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.cloud.secrets_service import SecretsService
    svc = SecretsService(session)
    secret = await svc.create_secret(
        project_id=body.project_id,
        name=body.name,
        value=body.value,
        secret_type=body.secret_type,
        deployment_id=body.deployment_id,
        description=body.description,
        created_by=current_user.id,
    )
    await session.commit()
    return {"id": str(secret.id), "name": secret.name, "hint": secret.value_hint}


@router.get("/secrets")
async def list_secrets(
    project_id: uuid.UUID = Query(...),
    deployment_id: Optional[uuid.UUID] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from src.services.cloud.secrets_service import SecretsService
    return await SecretsService(session).list_secrets(project_id, deployment_id)


@router.delete("/secrets/{secret_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_secret(
    secret_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    from src.services.cloud.secrets_service import SecretsService
    await SecretsService(session).delete_secret(secret_id)
    await session.commit()


@router.post("/secrets/{secret_id}/rotate")
async def rotate_secret(
    secret_id: uuid.UUID,
    body: RotateSecretRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.cloud.secrets_service import SecretsService
    ok = await SecretsService(session).rotate_secret(secret_id, body.new_value)
    if not ok:
        raise HTTPException(status_code=404, detail="Secret not found")
    await session.commit()
    return {"status": "rotated"}


# ── Clusters ──────────────────────────────────────────────────────────────────


@router.get("/clusters")
async def list_clusters(
    project_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from src.modules.cloud.models import CloudCluster
    stmt = select(CloudCluster).where(CloudCluster.project_id == project_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        {
            "id": str(c.id), "name": c.name, "type": c.cluster_type,
            "status": c.status, "phase": c.phase,
            "cpu_used": c.used_cpu_cores, "cpu_total": c.total_cpu_cores,
            "memory_used_gb": c.used_memory_gb, "memory_total_gb": c.total_memory_gb,
        }
        for c in rows
    ]


# ── Autoscaling ───────────────────────────────────────────────────────────────


@router.get("/deployments/{deployment_id}/scaling")
async def get_scaling(
    deployment_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.modules.cloud.models import CloudAutoscaling
    stmt = select(CloudAutoscaling).where(CloudAutoscaling.deployment_id == deployment_id)
    policy = (await session.execute(stmt)).scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="No scaling policy")
    return {
        "enabled": policy.enabled, "scale_to_zero": policy.scale_to_zero,
        "cpu_target_pct": policy.cpu_target_pct, "memory_target_pct": policy.memory_target_pct,
        "cooldown_seconds": policy.cooldown_seconds, "idle_timeout_seconds": policy.idle_timeout_seconds,
        "last_direction": policy.last_direction,
        "last_scale_event_at": policy.last_scale_event_at.isoformat() if policy.last_scale_event_at else None,
    }


@router.patch("/deployments/{deployment_id}/scaling")
async def update_scaling(
    deployment_id: uuid.UUID,
    body: UpdateAutoscalingRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.modules.cloud.models import CloudAutoscaling
    stmt = select(CloudAutoscaling).where(CloudAutoscaling.deployment_id == deployment_id)
    policy = (await session.execute(stmt)).scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=404, detail="No scaling policy")

    for field, value in body.model_dump(exclude_none=True).items():
        setattr(policy, field, value)
    policy.updated_at = datetime.now(timezone.utc)
    await session.commit()
    return {"status": "updated"}


@router.post("/scale/evaluate")
async def evaluate_autoscaling(
    project_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from src.services.cloud.autoscaling_service import AutoscalingService
    results = await AutoscalingService(session).evaluate_all_deployments(project_id)
    await session.commit()
    return results
