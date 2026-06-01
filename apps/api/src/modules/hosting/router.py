"""
Persistent Agent Hosting Platform API (Batch 36 + 37)

POST   /hosted/deployments                Create and start a deployment
GET    /hosted/deployments                List deployments
GET    /hosted/deployments/{id}           Get deployment + sandbox + mounts
POST   /hosted/deployments/{id}/start     Start a stopped deployment
POST   /hosted/deployments/{id}/stop      Stop a running deployment
POST   /hosted/deployments/{id}/restart   Restart deployment
POST   /hosted/deployments/{id}/scale     Scale replicas
POST   /hosted/deployments/{id}/clone     Clone deployment
DELETE /hosted/deployments/{id}           Delete deployment
GET    /hosted/deployments/{id}/events    Deployment event log

POST   /hosted/sandboxes                  Create sandbox directly
GET    /hosted/sandboxes                  List sandboxes
GET    /hosted/sandboxes/{id}             Get sandbox + mounts + events
POST   /hosted/sandboxes/{id}/pause       Pause sandbox
POST   /hosted/sandboxes/{id}/resume      Resume sandbox
POST   /hosted/sandboxes/{id}/restart     Restart sandbox
DELETE /hosted/sandboxes/{id}             Destroy sandbox
GET    /hosted/sandboxes/{id}/events      Sandbox security events
POST   /hosted/sandboxes/{id}/check-path  VFS path security check
POST   /hosted/sandboxes/{id}/check-net   Network policy check
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.hosting.models import (
    AgentDeployment, DeploymentEvent, DeploymentMemoryMount, DeploymentTool,
    Sandbox, SandboxMount, SandboxRtEvent,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/hosted", tags=["Persistent Agent Hosting"])

# ── Singleton engines ─────────────────────────────────────────────────────────
from src.services.hosting.deployment_engine import DeploymentEngine, DeploymentSpec, DeploymentHealthMonitor, SANDBOX_TYPE_LIMITS
from src.services.hosting.sandbox_runtime import SandboxManager, SANDBOX_VFS

_deployment_engine = DeploymentEngine()
_sandbox_manager = SandboxManager()
_health_monitor = DeploymentHealthMonitor()


# ── Schemas ───────────────────────────────────────────────────────────────────

class CreateDeploymentBody(BaseModel):
    project_id: uuid.UUID
    agent_name: str = Field(..., min_length=2, max_length=100)
    framework: str = "custom"
    agent_id: Optional[str] = None
    agent_source: str = "custom"
    agent_source_id: Optional[str] = None
    deployment_type: str = Field("service", pattern="^(sandbox|service|api|worker)$")
    sandbox_profile: str = Field("tool_user",
                                  pattern="^(read_only|tool_user|builder|network_agent|trusted)$")
    tool_names: list[str] = Field(default_factory=list)
    memory_scopes: list[str] = Field(default_factory=lambda: ["workspace"])
    env_vars: dict = Field(default_factory=dict)
    secrets_required: list[str] = Field(default_factory=list)
    description: Optional[str] = None
    org_id: Optional[uuid.UUID] = None
    workspace_id: Optional[uuid.UUID] = None
    replica_count: int = Field(1, ge=1, le=10)
    image: Optional[str] = None
    image_tag: str = "latest"


class ScaleBody(BaseModel):
    replica_count: int = Field(..., ge=0, le=20)


class CreateSandboxBody(BaseModel):
    deployment_id: uuid.UUID
    agent_name: str = Field(..., min_length=2)
    sandbox_profile: str = Field("tool_user",
                                  pattern="^(read_only|tool_user|builder|network_agent|trusted)$")
    sandbox_type: str = Field("standard", pattern="^(tiny|standard|performance)$")
    tool_names: list[str] = Field(default_factory=list)
    memory_scopes: list[str] = Field(default_factory=lambda: ["workspace"])
    secrets_required: list[str] = Field(default_factory=list)
    workspace_id: Optional[uuid.UUID] = None


class PathCheckBody(BaseModel):
    path: str
    operation: str = Field("read", pattern="^(read|write|execute)$")


class NetworkCheckBody(BaseModel):
    target_url: str


# ════════════════════════════════════════════════════════════════════════════════
# DEPLOYMENT ENDPOINTS
# ════════════════════════════════════════════════════════════════════════════════

@router.post("/deployments", status_code=status.HTTP_201_CREATED)
async def create_deployment(
    body: CreateDeploymentBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """
    Deploy an agent. Full pipeline:
    Validate → Scan → Sandbox → Memory Mounts → Tool Mounts → OS Resource → Runtime → RUNNING
    """
    spec = DeploymentSpec(
        project_id=str(body.project_id),
        owner_id=str(current_user.id),
        agent_name=body.agent_name,
        framework=body.framework,
        agent_id=body.agent_id,
        agent_source=body.agent_source,
        agent_source_id=body.agent_source_id,
        deployment_type=body.deployment_type,
        sandbox_profile=body.sandbox_profile,
        tool_names=body.tool_names,
        memory_scopes=body.memory_scopes,
        env_vars=body.env_vars,
        secrets_required=body.secrets_required,
        description=body.description or "",
        org_id=str(body.org_id) if body.org_id else None,
        workspace_id=str(body.workspace_id) if body.workspace_id else None,
        replica_count=body.replica_count,
        image=body.image,
        image_tag=body.image_tag,
    )

    result = _deployment_engine.deploy(spec)

    if result.status == "failed":
        raise HTTPException(status_code=422, detail=result.message)

    # ── Persist AgentDeployment ───────────────────────────────────────────────
    dep = AgentDeployment(
        id=uuid.UUID(result.deployment_id),
        workspace_id=body.workspace_id,
        project_id=body.project_id,
        owner_id=current_user.id,
        org_id=body.org_id,
        agent_id=body.agent_id,
        agent_name=body.agent_name,
        agent_source=body.agent_source,
        agent_source_id=body.agent_source_id,
        framework=body.framework,
        image=body.image,
        image_tag=body.image_tag,
        deployment_name=result.deployment_name,
        deployment_slug=result.deployment_slug,
        description=body.description,
        deployment_type=body.deployment_type,
        status="running",
        os_resource_id=uuid.UUID(result.os_resource_id),
        sandbox_id=uuid.UUID(result.sandbox_id),
        sandbox_profile=result.sandbox_profile,
        endpoint_url=result.endpoint_url,
        internal_address=result.internal_address,
        mesh_address=result.mesh_address,
        cpu_limit=result.resource_limits.get("cpu_limit", "500m"),
        memory_limit=result.resource_limits.get("memory_limit", "512Mi"),
        replica_count=body.replica_count,
        env_vars=body.env_vars,
        secrets_required=body.secrets_required,
        tool_names=body.tool_names,
        memory_scopes=body.memory_scopes,
        health_status="healthy",
        started_at=datetime.now(timezone.utc),
    )
    session.add(dep)
    await session.flush()

    # ── Create Sandbox record ─────────────────────────────────────────────────
    sbx_type = ["read_only", "tool_user"].count(result.sandbox_profile) > 0 and "tiny" or "standard"
    sbx = Sandbox(
        id=uuid.UUID(result.sandbox_id),
        workspace_id=body.workspace_id,
        deployment_id=dep.id,
        sandbox_name=f"sbx-{result.deployment_slug}",
        sandbox_type=sbx_type,
        sandbox_profile=result.sandbox_profile,
        status="running",
        filesystem_root=f"/sandboxes/{result.sandbox_id}",
        allowed_paths=["/agent", "/workspace", "/output", "/tmp", "/memory", "/tools"],
        network_policy=result.resource_limits.get("network_policy", "deny_all"),
        allowed_domains=[],
        resource_limits=result.resource_limits,
        sandbox_address=f"sandbox://{result.sandbox_id}",
        network_identity={"address": f"sandbox://{result.sandbox_id}",
                           "status": "ready"},
        risk_score=0.0, risk_level="low",
        last_heartbeat=datetime.now(timezone.utc),
    )
    session.add(sbx)
    await session.flush()

    # ── Persist memory mounts ─────────────────────────────────────────────────
    for mm in result.memory_mounts:
        session.add(DeploymentMemoryMount(
            deployment_id=dep.id,
            memory_scope=mm["memory_scope"],
            memory_backend=mm["memory_backend"],
            mount_path=mm["mount_path"],
            is_writable=mm["is_writable"],
        ))
        session.add(SandboxMount(
            sandbox_id=sbx.id,
            mount_type="memory",
            source_name=mm["memory_scope"],
            target=mm.get("vfs_target", mm["mount_path"]),
            is_writable=mm["is_writable"],
        ))

    # ── Persist tool mounts ───────────────────────────────────────────────────
    for tm in result.tool_mounts:
        session.add(DeploymentTool(
            deployment_id=dep.id,
            tool_name=tm["tool_name"],
            permission_level=tm["permission_level"],
            permission_codes=tm.get("permission_codes"),
            mount_path=tm["mount_path"],
        ))
        session.add(SandboxMount(
            sandbox_id=sbx.id,
            mount_type="tool",
            source_id=tm["tool_name"],
            source_name=tm["tool_name"],
            target=tm.get("vfs_target", f"/tools/{tm['tool_name']}"),
            is_writable=False,
        ))

    # ── Deployment events ─────────────────────────────────────────────────────
    for event_type in ["deployment_created", "sandbox_created",
                        "memory_mounted", "tools_mounted", "deployment_started"]:
        session.add(DeploymentEvent(
            deployment_id=dep.id,
            event_type=event_type,
            severity="info",
            message=f"{event_type.replace('_', ' ').title()}",
            payload={"steps": result.steps_completed},
        ))

    # ── Register OS Resource ──────────────────────────────────────────────────
    from src.modules.os.models import OSResource
    session.add(OSResource(
        id=uuid.UUID(result.os_resource_id),
        kind="deployment", name=result.deployment_name,
        namespace="default", status="active",
        owner_id=current_user.id,
        project_id=body.project_id,
        source_id=str(dep.id), source_table="agent_deployments",
        labels={"agent": body.agent_name, "profile": result.sandbox_profile,
                 "type": body.deployment_type},
        spec={"endpoint": result.endpoint_url, "sandbox_profile": result.sandbox_profile,
               "tools": body.tool_names, "memory_scopes": body.memory_scopes},
    ))

    await session.commit()

    logger.info("Agent deployed", dep_id=str(dep.id), agent=body.agent_name,
                sandbox=result.sandbox_id, ms=result.processing_ms)

    return {
        "deployment_id": str(dep.id),
        "deployment_name": result.deployment_name,
        "status": "running",
        "sandbox_id": result.sandbox_id,
        "os_resource_id": result.os_resource_id,
        "endpoint_url": result.endpoint_url,
        "mesh_address": result.mesh_address,
        "sandbox_profile": result.sandbox_profile,
        "memory_mounts": result.memory_mounts,
        "tool_mounts": result.tool_mounts,
        "resource_limits": result.resource_limits,
        "steps_completed": result.steps_completed,
        "processing_ms": result.processing_ms,
        "message": result.message,
    }


@router.get("/deployments")
async def list_deployments(
    project_id: Optional[uuid.UUID] = Query(None),
    status_filter: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(AgentDeployment).order_by(AgentDeployment.created_at.desc()).limit(limit)
    if project_id:
        stmt = stmt.where(AgentDeployment.project_id == project_id)
    if status_filter:
        stmt = stmt.where(AgentDeployment.status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()
    return [_dep_to_dict(d) for d in rows]


@router.get("/deployments/{dep_id}")
async def get_deployment(
    dep_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    dep = await session.get(AgentDeployment, dep_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")

    # Load related data
    memory_mounts = (await session.execute(
        select(DeploymentMemoryMount).where(DeploymentMemoryMount.deployment_id == dep_id)
    )).scalars().all()
    tools = (await session.execute(
        select(DeploymentTool).where(DeploymentTool.deployment_id == dep_id,
                                     DeploymentTool.is_active == True)
    )).scalars().all()
    events = (await session.execute(
        select(DeploymentEvent).where(DeploymentEvent.deployment_id == dep_id)
        .order_by(DeploymentEvent.created_at.desc()).limit(20)
    )).scalars().all()
    sandbox = (await session.execute(
        select(Sandbox).where(Sandbox.deployment_id == dep_id)
    )).scalar_one_or_none()

    return {
        **_dep_to_dict(dep),
        "memory_mounts": [{"scope": m.memory_scope, "backend": m.memory_backend,
                            "path": m.mount_path, "writable": m.is_writable}
                           for m in memory_mounts],
        "tool_mounts": [{"tool": t.tool_name, "level": t.permission_level,
                          "active": t.is_active} for t in tools],
        "sandbox": {
            "id": str(sandbox.id) if sandbox else None,
            "status": sandbox.status if sandbox else "unknown",
            "type": sandbox.sandbox_type if sandbox else "unknown",
            "address": sandbox.sandbox_address if sandbox else None,
            "violations": sandbox.violations if sandbox else 0,
        } if sandbox else None,
        "recent_events": [{"type": e.event_type, "severity": e.severity,
                            "message": e.message, "at": e.created_at.isoformat()}
                           for e in events],
    }


@router.post("/deployments/{dep_id}/stop")
async def stop_deployment(
    dep_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    dep = await session.get(AgentDeployment, dep_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Not found")
    dep.status = "stopped"
    dep.stopped_at = datetime.now(timezone.utc)
    dep.health_status = "offline"
    dep.updated_at = datetime.now(timezone.utc)
    session.add(DeploymentEvent(
        deployment_id=dep_id, event_type="deployment_stopped",
        severity="info", message="Deployment stopped by user",
    ))
    # Destroy sandbox
    if dep.sandbox_id:
        sbx = await session.get(Sandbox, dep.sandbox_id)
        if sbx:
            sbx.status = "destroyed"
            sbx.destroyed_at = datetime.now(timezone.utc)
    await session.commit()
    return {"deployment_id": str(dep_id), "status": "stopped"}


@router.post("/deployments/{dep_id}/restart")
async def restart_deployment(
    dep_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    dep = await session.get(AgentDeployment, dep_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Not found")
    dep.status = "running"
    dep.restart_count += 1
    dep.health_status = "healthy"
    dep.updated_at = datetime.now(timezone.utc)
    session.add(DeploymentEvent(
        deployment_id=dep_id, event_type="deployment_restarted",
        severity="info", message=f"Deployment restarted (count: {dep.restart_count})",
        payload={"restart_count": dep.restart_count},
    ))
    await session.commit()
    return {"deployment_id": str(dep_id), "status": "running",
            "restart_count": dep.restart_count}


@router.post("/deployments/{dep_id}/scale")
async def scale_deployment(
    dep_id: uuid.UUID,
    body: ScaleBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    dep = await session.get(AgentDeployment, dep_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Not found")
    old_replicas = dep.replica_count
    dep.replica_count = body.replica_count
    dep.updated_at = datetime.now(timezone.utc)
    if body.replica_count == 0:
        dep.status = "stopped"
        dep.health_status = "offline"
    session.add(DeploymentEvent(
        deployment_id=dep_id, event_type="deployment_scaled",
        severity="info", message=f"Scaled from {old_replicas} to {body.replica_count} replicas",
        payload={"old": old_replicas, "new": body.replica_count},
    ))
    await session.commit()
    return {"deployment_id": str(dep_id), "replica_count": dep.replica_count,
            "status": dep.status}


@router.post("/deployments/{dep_id}/clone", status_code=status.HTTP_201_CREATED)
async def clone_deployment(
    dep_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    dep = await session.get(AgentDeployment, dep_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Not found")
    clone_name = f"{dep.agent_name}-clone"
    body = CreateDeploymentBody(
        project_id=dep.project_id,
        agent_name=clone_name,
        framework=dep.framework or "custom",
        agent_id=dep.agent_id,
        agent_source=dep.agent_source,
        sandbox_profile=dep.sandbox_profile,
        tool_names=dep.tool_names or [],
        memory_scopes=dep.memory_scopes or ["workspace"],
        env_vars=dep.env_vars or {},
        secrets_required=dep.secrets_required or [],
        description=f"Clone of {dep.deployment_name}",
    )
    return await create_deployment(body, current_user, session)


@router.delete("/deployments/{dep_id}")
async def delete_deployment(
    dep_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    dep = await session.get(AgentDeployment, dep_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Not found")
    dep.status = "stopped"
    dep.stopped_at = datetime.now(timezone.utc)
    await session.commit()
    await session.delete(dep)
    await session.commit()
    return {"deleted": True, "deployment_id": str(dep_id)}


@router.get("/deployments/{dep_id}/events")
async def get_deployment_events(
    dep_id: uuid.UUID,
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = (await session.execute(
        select(DeploymentEvent).where(DeploymentEvent.deployment_id == dep_id)
        .order_by(DeploymentEvent.created_at.desc()).limit(limit)
    )).scalars().all()
    return [{"id": str(r.id), "type": r.event_type, "severity": r.severity,
              "message": r.message, "payload": r.payload,
              "at": r.created_at.isoformat()} for r in rows]


# ════════════════════════════════════════════════════════════════════════════════
# SANDBOX ENDPOINTS
# ════════════════════════════════════════════════════════════════════════════════

@router.post("/sandboxes", status_code=status.HTTP_201_CREATED)
async def create_sandbox(
    body: CreateSandboxBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    result = _sandbox_manager.create(
        deployment_id=str(body.deployment_id),
        agent_name=body.agent_name,
        sandbox_profile=body.sandbox_profile,
        sandbox_type=body.sandbox_type,
        tool_names=body.tool_names,
        memory_scopes=body.memory_scopes,
        secrets_required=body.secrets_required,
        workspace_id=str(body.workspace_id) if body.workspace_id else None,
    )

    sbx = Sandbox(
        id=uuid.UUID(result.sandbox_id),
        workspace_id=body.workspace_id,
        deployment_id=body.deployment_id,
        sandbox_name=f"sbx-{body.agent_name.lower()[:20]}-{result.sandbox_id[:8]}",
        sandbox_type=result.sandbox_type,
        sandbox_profile=result.sandbox_profile,
        status="ready",
        filesystem_root=f"/sandboxes/{result.sandbox_id}",
        allowed_paths=["/agent", "/workspace", "/output", "/tmp", "/memory", "/tools"],
        network_policy=result.network_policy,
        allowed_domains=result.allowed_domains,
        resource_limits=result.resource_limits,
        sandbox_address=result.sandbox_address,
        network_identity=result.network_identity,
        risk_score=result.risk_score, risk_level=result.risk_level,
        last_heartbeat=datetime.now(timezone.utc),
    )
    session.add(sbx)
    await session.flush()

    for mount in result.vfs_mounts + result.memory_mounts + result.tool_mounts:
        session.add(SandboxMount(
            sandbox_id=sbx.id,
            mount_type=mount["mount_type"],
            source_name=mount.get("source_name", mount.get("target", "")),
            target=mount["target"],
            is_writable=mount.get("is_writable", False),
            mount_config=mount.get("mount_config"),
        ))

    session.add(SandboxRtEvent(
        sandbox_id=sbx.id, event_type="sandbox_created",
        severity="info", description=f"Sandbox created: {result.message}",
        payload={"profile": result.sandbox_profile, "mounts": len(result.vfs_mounts)},
    ))
    await session.commit()

    return {
        "sandbox_id": result.sandbox_id,
        "sandbox_address": result.sandbox_address,
        "status": "ready",
        "profile": result.sandbox_profile,
        "type": result.sandbox_type,
        "network_policy": result.network_policy,
        "resource_limits": result.resource_limits,
        "mounts": {
            "filesystem": len(result.vfs_mounts),
            "memory": len(result.memory_mounts),
            "tools": len(result.tool_mounts),
        },
        "network_identity": result.network_identity,
        "risk_score": result.risk_score,
        "processing_ms": result.processing_ms,
        "message": result.message,
    }


@router.get("/sandboxes")
async def list_sandboxes(
    status_filter: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(Sandbox).order_by(Sandbox.created_at.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(Sandbox.status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()
    return [_sbx_to_dict(s) for s in rows]


@router.get("/sandboxes/{sbx_id}")
async def get_sandbox(
    sbx_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    sbx = await session.get(Sandbox, sbx_id)
    if not sbx:
        raise HTTPException(status_code=404, detail="Sandbox not found")
    mounts = (await session.execute(
        select(SandboxMount).where(SandboxMount.sandbox_id == sbx_id,
                                    SandboxMount.is_active == True)
    )).scalars().all()
    events = (await session.execute(
        select(SandboxRtEvent).where(SandboxRtEvent.sandbox_id == sbx_id)
        .order_by(SandboxRtEvent.created_at.desc()).limit(20)
    )).scalars().all()

    return {
        **_sbx_to_dict(sbx),
        "mounts": [{"type": m.mount_type, "target": m.target,
                     "source": m.source_name, "writable": m.is_writable}
                    for m in mounts],
        "recent_events": [{"type": e.event_type, "severity": e.severity,
                             "description": e.description, "blocked": e.was_blocked,
                             "at": e.created_at.isoformat()}
                            for e in events],
        "vfs_structure": list(SANDBOX_VFS.keys()),
    }


@router.post("/sandboxes/{sbx_id}/pause")
async def pause_sandbox(
    sbx_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    sbx = await session.get(Sandbox, sbx_id)
    if not sbx:
        raise HTTPException(status_code=404, detail="Not found")
    sbx.status = "paused"
    sbx.updated_at = datetime.now(timezone.utc)
    session.add(SandboxRtEvent(
        sandbox_id=sbx_id, event_type="sandbox_paused",
        severity="info", description="Sandbox paused by user",
    ))
    await session.commit()
    return {"sandbox_id": str(sbx_id), "status": "paused"}


@router.post("/sandboxes/{sbx_id}/resume")
async def resume_sandbox(
    sbx_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    sbx = await session.get(Sandbox, sbx_id)
    if not sbx:
        raise HTTPException(status_code=404, detail="Not found")
    sbx.status = "running"
    sbx.updated_at = datetime.now(timezone.utc)
    await session.commit()
    return {"sandbox_id": str(sbx_id), "status": "running"}


@router.delete("/sandboxes/{sbx_id}")
async def destroy_sandbox(
    sbx_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    sbx = await session.get(Sandbox, sbx_id)
    if not sbx:
        raise HTTPException(status_code=404, detail="Not found")
    result = _sandbox_manager.destroy(str(sbx_id))
    sbx.status = "destroyed"
    sbx.destroyed_at = datetime.now(timezone.utc)
    await session.commit()
    return {"sandbox_id": str(sbx_id), "status": "destroyed",
            "leases_revoked": result.get("leases_revoked", 0)}


@router.get("/sandboxes/{sbx_id}/events")
async def get_sandbox_events(
    sbx_id: uuid.UUID,
    severity: Optional[str] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(SandboxRtEvent).where(SandboxRtEvent.sandbox_id == sbx_id)
    if severity:
        stmt = stmt.where(SandboxRtEvent.severity == severity)
    rows = (await session.execute(
        stmt.order_by(SandboxRtEvent.created_at.desc()).limit(limit)
    )).scalars().all()
    return [{"id": str(r.id), "type": r.event_type, "severity": r.severity,
              "description": r.description, "blocked": r.was_blocked,
              "at": r.created_at.isoformat()} for r in rows]


@router.post("/sandboxes/{sbx_id}/check-path")
async def check_path(
    sbx_id: uuid.UUID,
    body: PathCheckBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    sbx = await session.get(Sandbox, sbx_id)
    if not sbx:
        raise HTTPException(status_code=404, detail="Not found")
    return _sandbox_manager.check_path(str(sbx_id), body.path, body.operation, sbx.sandbox_profile)


@router.post("/sandboxes/{sbx_id}/check-net")
async def check_network(
    sbx_id: uuid.UUID,
    body: NetworkCheckBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    sbx = await session.get(Sandbox, sbx_id)
    if not sbx:
        raise HTTPException(status_code=404, detail="Not found")
    result = _sandbox_manager.check_network(str(sbx_id), body.target_url, sbx.sandbox_profile)
    # Log security event if SSRF attempt
    if result.get("is_ssrf_attempt"):
        session.add(SandboxRtEvent(
            sandbox_id=sbx_id, event_type="network_request",
            severity="critical", description=f"SSRF attempt blocked: {body.target_url[:100]}",
            payload=result, was_blocked=True,
        ))
        sbx.violations += 1
        await session.commit()
    return result


# ── Helpers ───────────────────────────────────────────────────────────────────

def _dep_to_dict(d: AgentDeployment) -> dict:
    return {
        "id": str(d.id), "agent_name": d.agent_name, "agent_source": d.agent_source,
        "deployment_name": d.deployment_name, "deployment_type": d.deployment_type,
        "status": d.status, "health_status": d.health_status,
        "sandbox_profile": d.sandbox_profile,
        "endpoint_url": d.endpoint_url, "mesh_address": d.mesh_address,
        "replica_count": d.replica_count, "restart_count": d.restart_count,
        "total_tokens": d.total_tokens, "total_tool_calls": d.total_tool_calls,
        "total_requests": d.total_requests, "cost_usd": d.cost_usd,
        "uptime_seconds": d.uptime_seconds,
        "started_at": d.started_at.isoformat() if d.started_at else None,
        "created_at": d.created_at.isoformat(),
    }


def _sbx_to_dict(s: Sandbox) -> dict:
    return {
        "id": str(s.id), "sandbox_name": s.sandbox_name,
        "deployment_id": str(s.deployment_id),
        "sandbox_type": s.sandbox_type, "sandbox_profile": s.sandbox_profile,
        "status": s.status, "network_policy": s.network_policy,
        "sandbox_address": s.sandbox_address,
        "risk_score": s.risk_score, "risk_level": s.risk_level,
        "violations": s.violations, "cpu_pct": s.cpu_pct, "memory_mb": s.memory_mb,
        "last_heartbeat": s.last_heartbeat.isoformat() if s.last_heartbeat else None,
        "created_at": s.created_at.isoformat(),
    }
