"""
Aura OS API — Part 20: Unified OS API

POST   /os/tasks                   Submit a task
GET    /os/tasks                   List tasks
POST   /os/agents                  Register an agent as OS resource
POST   /os/workflows               Create/run a workflow
POST   /os/swarms                  Form a swarm via OS
POST   /os/deployments             Deploy an agent
GET    /os/resources               List all OS resources
GET    /os/resources/{id}          Get a specific resource
DELETE /os/resources/{id}          Delete resource
GET    /os/events                  Get OS event log
GET    /os/metrics                 Get OS metrics
GET    /os/processes               Get process table
GET    /os/vfs/{path}              Virtual filesystem navigation
POST   /os/shell                   Copilot OS shell (NL → actions)
POST   /os/orchestrate             Full lifecycle orchestration (Part 25)
GET    /os/scheduler/modes         List scheduling modes
POST   /os/memory/routes           Get memory routes for agent
GET    /os/cli/help                CLI reference
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.os.models import (
    OSResource, OSTask, OSProcess, OSEvent as OSEventModel,
    OSSchedulerRecord, OSRuntime, OSMemoryRoute,
    OSResourceGraph, OSStateSnapshot, OSWorkflowRun,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/os", tags=["Aura OS"])

# ── Singleton OS services ────────────────────────────────────────────────────
from src.services.os.aura_kernel import (
    ResourceRegistry, ProcessManager, TaskQueue,
    AgentScheduler, UnifiedExecutionEngine, MemoryOS,
    EventBus, OS_EVENTS,
)
from src.services.os.os_services import (
    ObservabilityKernel, PolicyOS, AgentFilesystem,
    AuraCLI, AuraSDK, OrchestratorKernel, CopilotShell,
    DeploymentOS, SwarmOS, WorkflowOS, SelfDiscovery, ResourceGraph,
)

_registry = ResourceRegistry()
_proc_mgr = ProcessManager()
_task_queue = TaskQueue()
_scheduler = AgentScheduler()
_exec_engine = UnifiedExecutionEngine()
_memory_os = MemoryOS()
_event_bus = EventBus()
_obs_kernel = ObservabilityKernel()
_policy_os = PolicyOS()
_vfs = AgentFilesystem()
_cli = AuraCLI()
_orchestrator = OrchestratorKernel()
_shell = CopilotShell()
_deployment_os = DeploymentOS()


# ── Schemas ───────────────────────────────────────────────────────────────────

class TaskCreateRequest(BaseModel):
    name: str = Field(..., min_length=2)
    task_type: str = "custom"
    input: dict = Field(default_factory=dict)
    priority: int = Field(5, ge=1, le=10)
    namespace: str = "default"
    scheduling_mode: str = "priority"
    timeout_seconds: Optional[int] = None
    labels: dict = Field(default_factory=dict)


class AgentRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2)
    framework: str = "custom"
    capabilities: list[str] = Field(default_factory=list)
    namespace: str = "default"
    labels: dict = Field(default_factory=dict)
    spec: dict = Field(default_factory=dict)
    project_id: Optional[uuid.UUID] = None


class WorkflowRequest(BaseModel):
    name: str = Field(..., min_length=2)
    namespace: str = "default"
    trigger: str = "manual"
    input: dict = Field(default_factory=dict)


class SwarmRequest(BaseModel):
    goal: str = Field(..., min_length=5)
    name: str = ""
    namespace: str = "default"


class DeployRequest(BaseModel):
    agent_name: str = Field(..., min_length=2)
    runtime_type: str = Field("kubernetes",
                               pattern="^(docker|kubernetes|serverless|local|wasm|custom)$")
    environment: str = Field("development",
                              pattern="^(development|staging|production)$")
    replicas: int = Field(1, ge=1, le=100)
    namespace: str = "default"


class ShellRequest(BaseModel):
    input: str = Field(..., min_length=3, max_length=500)
    namespace: str = "default"
    execute: bool = False  # if True, actually run the actions


class OrchestrationRequest(BaseModel):
    intent: str = Field(..., min_length=5, max_length=500)
    namespace: str = "default"
    org_id: Optional[str] = None


class MemoryRoutesRequest(BaseModel):
    agent_id: str
    namespace: str = "default"


# ── Tasks ─────────────────────────────────────────────────────────────────────

@router.post("/tasks", status_code=status.HTTP_201_CREATED)
async def submit_task(
    body: TaskCreateRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.os.aura_kernel import TaskSpec
    spec = TaskSpec(
        name=body.name, task_type=body.task_type,
        input=body.input, priority=body.priority,
        namespace=body.namespace, scheduling_mode=body.scheduling_mode,
        timeout_seconds=body.timeout_seconds, labels=body.labels,
    )
    task_status = _task_queue.submit(spec)

    # Persist to DB
    task = OSTask(
        name=body.name, namespace=body.namespace,
        task_type=body.task_type, status="queued",
        priority=body.priority, input=body.input,
        labels=body.labels, scheduling_mode=body.scheduling_mode,
        timeout_seconds=body.timeout_seconds,
    )
    session.add(task)

    # Emit event
    _event_bus.emit("task.created", "task", task_status.task_id, body.name, body.namespace)
    await session.commit()

    logger.info("OS task submitted", name=body.name, type=body.task_type)
    return {"task_id": task_status.task_id, "status": "queued",
            "name": body.name, "priority": body.priority}


@router.get("/tasks")
async def list_tasks(
    status_filter: Optional[str] = Query(None),
    namespace: str = Query("default"),
    limit: int = Query(50, ge=1, le=500),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(OSTask).where(OSTask.namespace == namespace).limit(limit)
    if status_filter:
        stmt = stmt.where(OSTask.status == status_filter)
    rows = (await session.execute(stmt.order_by(OSTask.priority.desc(), OSTask.created_at))).scalars().all()
    return [{"id": str(t.id), "name": t.name, "type": t.task_type,
             "status": t.status, "priority": t.priority,
             "created_at": t.created_at.isoformat()} for t in rows]


# ── Agents ────────────────────────────────────────────────────────────────────

@router.post("/agents", status_code=status.HTTP_201_CREATED)
async def register_agent(
    body: AgentRegisterRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.os.aura_kernel import Resource, ResourceMeta
    resource = Resource(
        metadata=ResourceMeta(
            kind="agent", name=body.name, namespace=body.namespace,
            labels=body.labels, owner_id=str(current_user.id),
        ),
        spec={**body.spec, "framework": body.framework, "capabilities": body.capabilities},
        status="active",
    )
    _registry.apply(resource)

    db_resource = OSResource(
        kind="agent", name=body.name, namespace=body.namespace,
        status="active", owner_id=current_user.id,
        project_id=body.project_id,
        labels=body.labels, spec=resource.spec,
        resource_version=resource.resource_version,
    )
    session.add(db_resource)
    await session.flush()

    _event_bus.emit("resource.created", "agent", resource.id, body.name, body.namespace)
    await session.commit()

    return {"resource_id": str(db_resource.id), "kind": "agent", "name": body.name,
            "status": "active", "resource_version": resource.resource_version}


# ── Workflows ─────────────────────────────────────────────────────────────────

@router.post("/workflows", status_code=status.HTTP_201_CREATED)
async def run_workflow(
    body: WorkflowRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    run_id = str(uuid.uuid4())
    wf_run = OSWorkflowRun(
        workflow_name=body.name, namespace=body.namespace,
        status="running", trigger=body.trigger,
        input=body.input, started_at=datetime.now(timezone.utc),
    )
    session.add(wf_run)
    await session.flush()

    _event_bus.emit("workflow.started", "workflow", str(wf_run.id), body.name, body.namespace)
    await session.commit()

    return {"run_id": str(wf_run.id), "workflow_name": body.name,
            "status": "running", "trigger": body.trigger}


# ── Swarms ────────────────────────────────────────────────────────────────────

@router.post("/swarms")
async def form_swarm_os(
    body: SwarmRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    swarm_os = SwarmOS()
    result = swarm_os.form(goal=body.goal, name=body.name)

    resource = OSResource(
        kind="swarm", name=result["swarm_name"], namespace=body.namespace,
        status="active", owner_id=current_user.id,
        spec=result,
    )
    session.add(resource)
    await session.flush()
    _event_bus.emit("resource.created", "swarm", str(resource.id),
                    result["swarm_name"], body.namespace)
    await session.commit()

    return {"resource_id": str(resource.id), **result}


# ── Deployments ───────────────────────────────────────────────────────────────

@router.post("/deployments", status_code=status.HTTP_201_CREATED)
async def deploy_agent_os(
    body: DeployRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.os.os_services import DeploymentSpec
    spec = DeploymentSpec(
        agent_name=body.agent_name, runtime_type=body.runtime_type,
        environment=body.environment, replicas=body.replicas,
    )
    result = _deployment_os.deploy(spec)

    resource = OSResource(
        kind="deployment", name=body.agent_name, namespace=body.namespace,
        status="deploying", owner_id=current_user.id,
        spec={"endpoint": result.endpoint, "runtime": body.runtime_type,
               "environment": body.environment, "replicas": body.replicas},
    )
    session.add(resource)
    await session.flush()
    _event_bus.emit("deployment.created", "deployment", str(resource.id),
                    body.agent_name, body.namespace)
    await session.commit()

    return {"resource_id": str(resource.id), "deployment_id": result.deployment_id,
            "endpoint": result.endpoint, "status": result.status,
            "runtime_type": body.runtime_type, "environment": body.environment,
            "estimated_monthly_cost_usd": result.estimated_monthly_cost_usd}


# ── Resources ─────────────────────────────────────────────────────────────────

@router.get("/resources")
async def list_resources(
    kind: Optional[str] = Query(None),
    namespace: str = Query("default"),
    label: Optional[str] = Query(None, description="key=value label selector"),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(OSResource).where(
        OSResource.namespace == namespace,
        OSResource.deleted_at == None,
    ).order_by(OSResource.created_at.desc()).limit(limit)
    if kind:
        stmt = stmt.where(OSResource.kind == kind)

    rows = (await session.execute(stmt)).scalars().all()
    return [{"id": str(r.id), "kind": r.kind, "name": r.name,
             "namespace": r.namespace, "status": r.status,
             "version": r.version, "labels": r.labels,
             "created_at": r.created_at.isoformat()} for r in rows]


@router.get("/resources/{resource_id}")
async def get_resource(
    resource_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    r = await session.get(OSResource, resource_id)
    if not r or r.deleted_at:
        raise HTTPException(status_code=404, detail="Resource not found")
    return {"id": str(r.id), "kind": r.kind, "name": r.name,
            "namespace": r.namespace, "status": r.status, "spec": r.spec,
            "labels": r.labels, "annotations": r.annotations,
            "generation": r.generation, "resource_version": r.resource_version,
            "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat()}


@router.delete("/resources/{resource_id}")
async def delete_resource(
    resource_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    r = await session.get(OSResource, resource_id)
    if not r:
        raise HTTPException(status_code=404, detail="Resource not found")
    r.deleted_at = datetime.now(timezone.utc)
    r.status = "terminated"
    _event_bus.emit("resource.deleted", r.kind, str(r.id), r.name, r.namespace)
    await session.commit()
    return {"deleted": True, "id": str(resource_id)}


# ── Events ────────────────────────────────────────────────────────────────────

@router.get("/events")
async def get_events(
    event_type: Optional[str] = Query(None),
    namespace: str = Query("default"),
    limit: int = Query(50, ge=1, le=500),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    # Recent in-memory events (fast)
    mem_events = _event_bus.recent(limit, event_type)
    return [e.to_dict() for e in mem_events]


# ── Metrics ───────────────────────────────────────────────────────────────────

@router.get("/metrics")
async def get_metrics(
    namespace: str = Query("default"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import func
    # DB metrics
    task_counts = (await session.execute(
        select(OSTask.status, func.count(OSTask.id))
        .where(OSTask.namespace == namespace)
        .group_by(OSTask.status)
    )).all()

    resource_counts = (await session.execute(
        select(OSResource.kind, func.count(OSResource.id))
        .where(OSResource.namespace == namespace, OSResource.deleted_at == None)
        .group_by(OSResource.kind)
    )).all()

    metrics = _obs_kernel.get_metrics(namespace)
    return {
        "namespace": namespace,
        "uptime_seconds": metrics.uptime_seconds,
        "tasks_by_status": {status: count for status, count in task_counts},
        "resources_by_kind": {kind: count for kind, count in resource_counts},
        "total_tokens": metrics.total_tokens,
        "total_cost_usd": metrics.total_cost_usd,
        "avg_task_latency_ms": metrics.avg_task_latency_ms,
        "error_rate_pct": metrics.error_rate_pct,
    }


# ── Process table ─────────────────────────────────────────────────────────────

@router.get("/processes")
async def get_process_table(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    # DB processes
    rows = (await session.execute(
        select(OSProcess).where(OSProcess.state.in_(["running", "waiting", "paused"]))
        .order_by(OSProcess.created_at.desc()).limit(100)
    )).scalars().all()

    if rows:
        return [{"pid": p.pid, "state": p.state, "agent": p.agent_name,
                 "framework": p.framework, "tokens": p.tokens_used or 0,
                 "tools": p.tool_calls, "started": p.started_at.isoformat() if p.started_at else None}
                for p in rows]

    return _proc_mgr.process_table()


# ── VFS ───────────────────────────────────────────────────────────────────────

@router.get("/vfs/{path:path}")
async def vfs_navigate(
    path: str = Path(...),
    namespace: str = Query("default"),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    full_path = f"/{path.lstrip('/')}"
    resolved = _vfs.resolve(full_path, namespace)
    return {"path": full_path, "namespace": namespace, **resolved}


@router.get("/vfs")
async def vfs_root(current_user: User = Depends(get_current_active_user)) -> dict:
    return {
        "path": "/",
        "type": "root",
        "mounts": _vfs.ls("/"),
        "description": "Aura OS Virtual Filesystem root",
    }


# ── Shell (Copilot as OS shell) ───────────────────────────────────────────────

@router.post("/shell")
async def shell_command(
    body: ShellRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Part 21: Copilot OS shell — NL → OS actions."""
    cmd = _shell.parse(body.input)
    return {
        "intent": cmd.intent,
        "raw_input": cmd.raw_input,
        "actions": cmd.actions,
        "explanation": cmd.explanation,
        "estimated_resources": cmd.estimated_resources,
        "confidence": cmd.confidence,
        "executed": False,  # dry-run by default
        "message": "Review the actions above and set execute=true to run them",
    }


# ── Full orchestration (Part 25) ──────────────────────────────────────────────

@router.post("/orchestrate")
async def orchestrate(
    body: OrchestrationRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Part 25: Full lifecycle orchestration — 'Build me X' → production endpoint."""
    result = _orchestrator.orchestrate(
        user_intent=body.intent,
        namespace=body.namespace,
        org_id=body.org_id,
    )

    # Persist key resources to DB
    for r in result.resources_created[:5]:
        session.add(OSResource(
            kind=r["kind"], name=r["name"],
            namespace=body.namespace, status="active",
            owner_id=current_user.id, spec=r,
        ))

    # Persist events
    for e in result.events[-5:]:
        session.add(OSEventModel(
            event_type=e["event_type"],
            source_kind=e.get("source", "kernel"),
            source_id=result.correlation_id,
            namespace=body.namespace,
            payload=e.get("payload", {}),
            severity="info",
            correlation_id=result.correlation_id,
        ))

    await session.commit()

    logger.info("OS orchestration complete", correlation=result.correlation_id,
                intent=body.intent[:50], ms=result.total_ms)

    return {
        "correlation_id": result.correlation_id,
        "summary": result.summary,
        "resources_created": result.resources_created,
        "workflow_run_id": result.workflow_run_id,
        "deployment_endpoint": result.deployment_endpoint,
        "monitoring_url": result.monitoring_url,
        "governance_applied": result.governance_applied,
        "total_ms": result.total_ms,
        "event_count": len(result.events),
    }


# ── Scheduler modes ───────────────────────────────────────────────────────────

@router.get("/scheduler/modes")
async def get_scheduler_modes(
    current_user: User = Depends(get_current_active_user)
) -> list[dict]:
    return [
        {"mode": "fifo", "description": "First-in, first-out — no priority weighting"},
        {"mode": "priority", "description": "Higher priority tasks run first (default)"},
        {"mode": "cost_optimized", "description": "Minimize token/compute cost"},
        {"mode": "latency_optimized", "description": "Minimize end-to-end latency"},
        {"mode": "capability_optimized", "description": "Best-matching agent capabilities"},
    ]


# ── Memory routes ─────────────────────────────────────────────────────────────

@router.post("/memory/routes")
async def get_memory_routes(
    body: MemoryRoutesRequest,
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    """Part 7: Get Memory OS routing plan for an agent."""
    routes = _memory_os.build_routes_for_agent(body.agent_id, body.namespace)
    return routes


# ── CLI help ──────────────────────────────────────────────────────────────────

@router.get("/cli/help")
async def get_cli_help(
    command: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    if command:
        result = _cli.parse(f"aura {command}")
        return {"command": command, "usage": result.help_text, "valid": result.is_valid}
    return {"help": _cli.help(), "commands": list(_cli.parse("aura").help_text.split("\n")[:20])}


# ── Supported frameworks ──────────────────────────────────────────────────────

@router.get("/frameworks")
async def get_supported_frameworks(
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return {
        "frameworks": _exec_engine.supported_frameworks(),
        "runtimes": _deployment_os.supported_runtimes(),
        "scheduling_modes": ["fifo", "priority", "cost_optimized", "latency_optimized", "capability_optimized"],
        "memory_types": list(_memory_os.MEMORY_TYPES.keys()) if hasattr(_memory_os, "MEMORY_TYPES") else [],
    }
