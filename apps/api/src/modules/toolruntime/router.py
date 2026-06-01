"""
Batch 42: Tool Runtime API

POST /tool-runtime/execute          Execute a tool (permission-gated)
POST /tool-runtime/chain            Execute tool chain
GET  /tool-runtime/executions       Execution history
GET  /tool-runtime/tools            Available tools with health
GET  /tool-runtime/metrics          Tool usage metrics
GET  /tool-runtime/health           Tool health dashboard
GET  /tool-runtime/discover         Discover tools by capability/category
POST /tool-runtime/sessions         Create tool session
GET  /tool-runtime/sessions/{id}    Get session details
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
from src.modules.toolruntime.models import (
    ToolRuntimeSession, ToolRuntimeExecution, ToolRuntimeMetrics
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/tool-runtime", tags=["Tool Runtime Engine"])

from src.services.toolruntime.tool_engine import (
    ToolExecutionEngine, ToolDiscoveryService, ToolChainEngine,
)

_engine = ToolExecutionEngine()
_discovery = ToolDiscoveryService()
_chain_engine = ToolChainEngine()


class ExecuteBody(BaseModel):
    tool_name: str = Field(..., min_length=2)
    capability: str = Field("", description="e.g. repository.read")
    payload: dict = Field(default_factory=dict)
    agent_id: str
    sandbox_profile: str = "tool_user"
    workspace_id: Optional[str] = None
    session_id: Optional[str] = None


class ChainBody(BaseModel):
    agent_id: str
    sandbox_profile: str = "tool_user"
    steps: list[dict] = Field(..., min_length=1, description="[{tool_name, capability, payload, input_map}]")


class CreateSessionBody(BaseModel):
    agent_id: str
    deployment_id: Optional[uuid.UUID] = None
    sandbox_id: Optional[uuid.UUID] = None
    workspace_id: Optional[str] = None
    sandbox_profile: str = "tool_user"
    granted_tools: list[str] = Field(default_factory=list)


@router.post("/execute", status_code=status.HTTP_201_CREATED)
async def execute_tool(
    body: ExecuteBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    result = _engine.execute(
        tool_name=body.tool_name, capability=body.capability,
        payload=body.payload, agent_id=body.agent_id,
        sandbox_profile=body.sandbox_profile, workspace_id=body.workspace_id,
    )

    # Persist execution record
    session.add(ToolRuntimeExecution(
        execution_id=result.execution_id, session_id=body.session_id,
        tool_id=body.tool_name, tool_name=body.tool_name,
        capability_code=f"{body.tool_name}.{body.capability}" if body.capability else body.tool_name,
        agent_id=body.agent_id, workspace_id=body.workspace_id,
        request_payload={k: "***" if "key" in k.lower() or "secret" in k.lower() else v
                          for k, v in body.payload.items()},
        response_payload=result.response,
        execution_status=result.status, permission_decision=result.permission_decision,
        error_message=result.error, retry_count=result.retry_count,
        tokens_used=result.tokens_used, cost_usd=result.cost_usd,
        latency_ms=result.latency_ms,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    ))

    # Update metrics table
    existing_metrics = (await session.execute(
        select(ToolRuntimeMetrics).where(ToolRuntimeMetrics.tool_id == body.tool_name)
    )).scalar_one_or_none()

    if existing_metrics:
        existing_metrics.execution_count += 1
        if result.status == "completed":
            existing_metrics.success_count += 1
        elif result.status == "failed":
            existing_metrics.failure_count += 1
        elif result.status == "blocked":
            existing_metrics.blocked_count += 1
        existing_metrics.total_tokens += result.tokens_used
        existing_metrics.total_cost_usd += result.cost_usd
        existing_metrics.last_execution = datetime.now(timezone.utc)
        existing_metrics.updated_at = datetime.now(timezone.utc)
        if result.latency_ms:
            existing_metrics.average_latency_ms = (
                ((existing_metrics.average_latency_ms or 0) * (existing_metrics.execution_count - 1) + result.latency_ms)
                / existing_metrics.execution_count
            )
    else:
        from src.services.permissions.permission_engine import _TOOL_MAP
        tool_def = _TOOL_MAP.get(body.tool_name)
        session.add(ToolRuntimeMetrics(
            tool_id=body.tool_name, tool_name=body.tool_name,
            category=tool_def.category if tool_def else "custom",
            execution_count=1,
            success_count=1 if result.status == "completed" else 0,
            failure_count=1 if result.status == "failed" else 0,
            blocked_count=1 if result.status == "blocked" else 0,
            average_latency_ms=result.latency_ms, total_tokens=result.tokens_used,
            total_cost_usd=result.cost_usd, health_score=0.9,
            last_execution=datetime.now(timezone.utc),
        ))

    await session.commit()
    logger.info("Tool executed", tool=body.tool_name, status=result.status,
                ms=result.latency_ms, agent=body.agent_id)

    return {
        "execution_id": result.execution_id, "tool_name": result.tool_name,
        "status": result.status, "response": result.response,
        "permission_decision": result.permission_decision,
        "error": result.error, "latency_ms": result.latency_ms,
        "tokens_used": result.tokens_used, "cost_usd": result.cost_usd,
    }


@router.post("/chain")
async def execute_chain(
    body: ChainBody,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    result = _chain_engine.execute_chain(body.steps, body.agent_id, _engine)
    return {
        "chain_id": result.chain_id, "success": result.success,
        "steps_completed": result.steps_completed, "total_steps": result.total_steps,
        "final_output": result.final_output, "total_latency_ms": result.total_latency_ms,
        "total_tokens": result.total_tokens,
    }


@router.get("/executions")
async def list_executions(
    agent_id: Optional[str] = Query(None),
    tool_name: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(ToolRuntimeExecution).order_by(ToolRuntimeExecution.created_at.desc()).limit(limit)
    if agent_id: stmt = stmt.where(ToolRuntimeExecution.agent_id == agent_id)
    if tool_name: stmt = stmt.where(ToolRuntimeExecution.tool_name == tool_name)
    if status_filter: stmt = stmt.where(ToolRuntimeExecution.execution_status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()
    return [{"id": str(r.id), "execution_id": r.execution_id, "tool": r.tool_name,
              "capability": r.capability_code, "agent": r.agent_id,
              "status": r.execution_status, "permission": r.permission_decision,
              "latency_ms": r.latency_ms, "tokens": r.tokens_used, "cost": r.cost_usd,
              "at": r.created_at.isoformat()} for r in rows]


@router.get("/tools")
async def list_tools(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.permissions.permission_engine import TOOL_REGISTRY
    tools = TOOL_REGISTRY
    if category: tools = [t for t in tools if t.category == category]
    result = []
    for t in tools:
        health = _engine.health_check(t.name)
        metrics = _engine._metrics.get(t.name, {})
        result.append({
            "name": t.name, "display_name": t.display_name,
            "category": t.category, "risk_level": t.risk_level,
            "requires_secret": t.requires_secret,
            "capabilities": [c.code for c in t.capabilities[:4]],
            "health_status": health.status, "health_score": health.health_score,
            "execution_count": metrics.get("execution_count", 0),
            "success_rate": round(
                metrics.get("success_count", 0) / max(metrics.get("execution_count", 1), 1) * 100, 1
            ),
        })
    return result


@router.get("/metrics")
async def get_metrics(
    tool_name: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(ToolRuntimeMetrics)
    if tool_name: stmt = stmt.where(ToolRuntimeMetrics.tool_name == tool_name)
    rows = (await session.execute(stmt.order_by(ToolRuntimeMetrics.execution_count.desc()))).scalars().all()
    if rows:
        return [{"tool_id": r.tool_id, "name": r.tool_name, "category": r.category,
                  "calls": r.execution_count, "success": r.success_count,
                  "failures": r.failure_count, "blocked": r.blocked_count,
                  "avg_latency_ms": r.average_latency_ms, "total_tokens": r.total_tokens,
                  "total_cost": r.total_cost_usd, "health": r.health_score}
                 for r in rows]
    return _engine.get_metrics(tool_name)


@router.get("/discover")
async def discover_tools(
    capability: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    sandbox_profile: str = Query("tool_user"),
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    if capability:
        return _discovery.find_by_capability(capability)
    if category:
        return _discovery.find_by_category(category)
    return _discovery.find_available(sandbox_profile)


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
async def create_session(
    body: CreateSessionBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    session_id = str(uuid.uuid4())[:16]
    db_session = ToolRuntimeSession(
        agent_id=body.agent_id, deployment_id=body.deployment_id,
        sandbox_id=body.sandbox_id, session_id=session_id,
        workspace_id=body.workspace_id, sandbox_profile=body.sandbox_profile,
        tool_count=len(body.granted_tools), granted_tools=body.granted_tools,
        last_activity=datetime.now(timezone.utc),
    )
    session.add(db_session)
    await session.commit()
    return {"session_id": session_id, "agent_id": body.agent_id,
            "granted_tools": body.granted_tools, "profile": body.sandbox_profile}
