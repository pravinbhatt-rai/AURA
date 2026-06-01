"""
Batch 40: Multi-Agent Runtime API

POST /runtime/agents              Register agent as runtime worker
GET  /runtime/agents              List all runtime agents
GET  /runtime/agents/{id}         Get agent detail
POST /runtime/agents/{id}/pause   Pause agent
POST /runtime/agents/{id}/resume  Resume agent
POST /runtime/agents/{id}/stop    Stop agent

POST /runtime/tasks               Submit task (auto-routes to best agent)
GET  /runtime/tasks               List tasks
GET  /runtime/tasks/{id}          Get task + assignments
POST /runtime/assign              Manual assignment

GET  /runtime/metrics             Runtime observability
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.multiagent.models import RuntimeAgent, RuntimeTask, RuntimeTaskAssignment
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/runtime", tags=["Multi-Agent Runtime"])

from src.services.multiagent.runtime_engine import (
    AgentExecutionEngine, AgentWorker, TaskSpec, RuntimeObservability,
    AgentStateManager, AGENT_TYPE_CAPABILITIES,
)

_exec_engine = AgentExecutionEngine()
_state_mgr = AgentStateManager()
_obs = RuntimeObservability()
_agent_workers: dict[str, AgentWorker] = {}  # agent_id → worker (session cache)


class RegisterAgentBody(BaseModel):
    deployment_id: uuid.UUID
    agent_name: str = Field(..., min_length=2)
    agent_type: str = Field("general",
        pattern="^(general|researcher|writer|reviewer|coordinator|executor|specialist)$")
    sandbox_profile: str = "tool_user"
    capabilities: list[str] = Field(default_factory=list)
    network_node_id: Optional[uuid.UUID] = None
    sandbox_id: Optional[uuid.UUID] = None


class SubmitTaskBody(BaseModel):
    task_name: str = Field(..., min_length=3)
    description: str = Field(..., min_length=5)
    task_type: str = Field("single", pattern="^(single|pipeline|parallel|fan_out)$")
    input_payload: dict = Field(default_factory=dict)
    required_capabilities: list[str] = Field(default_factory=list)
    priority: int = Field(5, ge=1, le=10)
    workspace_id: Optional[str] = None


class ManualAssignBody(BaseModel):
    task_id: uuid.UUID
    agent_id: uuid.UUID
    role: str = "executor"


@router.post("/agents", status_code=status.HTTP_201_CREATED)
async def register_agent(
    body: RegisterAgentBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    caps = body.capabilities or AGENT_TYPE_CAPABILITIES.get(body.agent_type, ["reasoning"])
    agent = _exec_engine.spawn_agent(
        deployment_id=str(body.deployment_id),
        agent_name=body.agent_name,
        agent_type=body.agent_type,
        capabilities=caps,
        sandbox_profile=body.sandbox_profile,
    )
    # Persist
    db_agent = RuntimeAgent(
        id=uuid.UUID(agent.agent_id),
        deployment_id=body.deployment_id,
        sandbox_id=body.sandbox_id,
        network_node_id=body.network_node_id,
        agent_name=body.agent_name,
        agent_type=body.agent_type,
        capabilities=caps,
        sandbox_profile=body.sandbox_profile,
        status="idle",
        started_at=datetime.now(timezone.utc),
    )
    session.add(db_agent)
    await session.commit()
    _agent_workers[agent.agent_id] = agent
    logger.info("Runtime agent registered", agent=body.agent_name, type=body.agent_type)
    return {"agent_id": agent.agent_id, "status": "idle", "agent_name": body.agent_name,
            "capabilities": caps, "agent_type": body.agent_type}


@router.get("/agents")
async def list_agents(
    status_filter: Optional[str] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(RuntimeAgent).order_by(RuntimeAgent.created_at.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(RuntimeAgent.status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()
    return [_agent_to_dict(r) for r in rows]


@router.post("/agents/{agent_id}/pause")
async def pause_agent(
    agent_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    db = await session.get(RuntimeAgent, agent_id)
    if not db: raise HTTPException(status_code=404, detail="Not found")
    db.status = "paused"; db.updated_at = datetime.now(timezone.utc)
    await session.commit()
    return {"agent_id": str(agent_id), "status": "paused"}


@router.post("/agents/{agent_id}/resume")
async def resume_agent(
    agent_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    db = await session.get(RuntimeAgent, agent_id)
    if not db: raise HTTPException(status_code=404, detail="Not found")
    db.status = "idle"; db.updated_at = datetime.now(timezone.utc)
    await session.commit()
    return {"agent_id": str(agent_id), "status": "idle"}


@router.post("/agents/{agent_id}/stop")
async def stop_agent(
    agent_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    db = await session.get(RuntimeAgent, agent_id)
    if not db: raise HTTPException(status_code=404, detail="Not found")
    db.status = "stopped"; db.updated_at = datetime.now(timezone.utc)
    await session.commit()
    _agent_workers.pop(str(agent_id), None)
    return {"agent_id": str(agent_id), "status": "stopped"}


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
async def submit_task(
    body: SubmitTaskBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    spec = TaskSpec(
        task_name=body.task_name, description=body.description,
        task_type=body.task_type, input_payload=body.input_payload,
        required_capabilities=body.required_capabilities,
        priority=body.priority, workspace_id=body.workspace_id,
        created_by=str(current_user.id),
    )

    # Get available agents from DB
    db_agents = (await session.execute(
        select(RuntimeAgent).where(RuntimeAgent.status == "idle").limit(20)
    )).scalars().all()

    # Build worker objects from DB records (cached or fresh)
    workers: list[AgentWorker] = []
    for db_a in db_agents:
        existing = _agent_workers.get(str(db_a.id))
        if existing:
            workers.append(existing)
        else:
            w = AgentWorker(
                agent_id=str(db_a.id), deployment_id=str(db_a.deployment_id),
                agent_name=db_a.agent_name, agent_type=db_a.agent_type,
                capabilities=db_a.capabilities or [], sandbox_profile=db_a.sandbox_profile,
                status="idle", tasks_completed=db_a.tasks_completed,
            )
            _agent_workers[str(db_a.id)] = w
            workers.append(w)

    # Execute task
    result = _exec_engine.execute_task(spec, workers)

    # Persist task
    task = RuntimeTask(
        workspace_id=body.workspace_id, task_name=body.task_name,
        task_type=body.task_type, description=body.description,
        input_payload=body.input_payload, output_payload=result.output,
        required_capabilities=body.required_capabilities,
        pipeline_steps=result.pipeline_steps,
        status=result.status, priority=body.priority,
        latency_ms=int(result.latency_ms), tokens_used=result.total_tokens,
        routing_reason=result.routing_reason,
        created_by=str(current_user.id),
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc) if result.status == "completed" else None,
    )
    session.add(task)
    await session.flush()

    # Persist assignments + update DB agent stats
    for i, step in enumerate(result.pipeline_steps):
        agent_name = step["agent"]
        db_agent = next((a for a in db_agents if a.agent_name == agent_name), None)
        if db_agent:
            db_agent.tasks_completed += 1
            db_agent.total_tokens += step.get("tokens", 0)
            db_agent.updated_at = datetime.now(timezone.utc)
            session.add(RuntimeTaskAssignment(
                task_id=task.id, agent_id=db_agent.id,
                step_number=step["step"], role=step.get("role", "executor"),
                status="completed", tokens_used=step.get("tokens", 0),
                assignment_reason=result.routing_reason,
                completed_at=datetime.now(timezone.utc),
            ))

    await session.commit()
    logger.info("Task completed", name=body.task_name, agents=result.agents_used,
                ms=result.latency_ms)

    return {
        "task_id": str(task.id), "status": result.status,
        "task_name": result.task_name,
        "output": result.output,
        "pipeline_steps": result.pipeline_steps,
        "agents_used": result.agents_used,
        "total_tokens": result.total_tokens,
        "latency_ms": result.latency_ms,
        "routing_reason": result.routing_reason,
    }


@router.get("/tasks")
async def list_tasks(
    status_filter: Optional[str] = Query(None),
    workspace_id: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(RuntimeTask).order_by(RuntimeTask.created_at.desc()).limit(limit)
    if status_filter: stmt = stmt.where(RuntimeTask.status == status_filter)
    if workspace_id: stmt = stmt.where(RuntimeTask.workspace_id == workspace_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [{"id": str(t.id), "name": t.task_name, "type": t.task_type,
              "status": t.status, "priority": t.priority, "tokens": t.tokens_used,
              "latency_ms": t.latency_ms, "created_at": t.created_at.isoformat()}
             for t in rows]


@router.get("/tasks/{task_id}")
async def get_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    task = await session.get(RuntimeTask, task_id)
    if not task: raise HTTPException(status_code=404, detail="Not found")
    assignments = (await session.execute(
        select(RuntimeTaskAssignment).where(RuntimeTaskAssignment.task_id == task_id)
        .order_by(RuntimeTaskAssignment.step_number)
    )).scalars().all()
    return {
        "id": str(task.id), "name": task.task_name, "type": task.task_type,
        "description": task.description, "status": task.status,
        "output": task.output_payload, "routing_reason": task.routing_reason,
        "latency_ms": task.latency_ms, "tokens_used": task.tokens_used,
        "assignments": [{"step": a.step_number, "agent_id": str(a.agent_id),
                          "role": a.role, "status": a.status, "tokens": a.tokens_used}
                         for a in assignments],
        "created_at": task.created_at.isoformat(),
    }


@router.get("/metrics")
async def get_metrics(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import func
    agents = (await session.execute(select(RuntimeAgent))).scalars().all()
    task_counts = (await session.execute(
        select(RuntimeTask.status, func.count(RuntimeTask.id)).group_by(RuntimeTask.status)
    )).all()
    workers = list(_agent_workers.values())
    metrics = _obs.compute(workers, {s: c for s, c in task_counts})
    return {
        "agents": {"total": len(agents),
                   "by_status": {s: sum(1 for a in agents if a.status == s)
                                  for s in ["idle","running","paused","stopped","failed"]}},
        "tasks": {s: c for s, c in task_counts},
        "runtime_metrics": metrics.__dict__,
    }


def _agent_to_dict(a: RuntimeAgent) -> dict:
    return {
        "id": str(a.id), "agent_name": a.agent_name, "agent_type": a.agent_type,
        "status": a.status, "capabilities": a.capabilities,
        "tasks_completed": a.tasks_completed, "tasks_failed": a.tasks_failed,
        "total_tokens": a.total_tokens, "utilization_pct": a.utilization_pct,
        "last_heartbeat": a.last_heartbeat.isoformat() if a.last_heartbeat else None,
        "created_at": a.created_at.isoformat(),
    }
