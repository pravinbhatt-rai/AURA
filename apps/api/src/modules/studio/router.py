"""
Agent Studio API

POST   /studio/workflows              Create workflow
GET    /studio/workflows              List workflows
GET    /studio/workflows/{id}         Get workflow (with canvas state)
PATCH  /studio/workflows/{id}         Update workflow (auto-save canvas)
DELETE /studio/workflows/{id}         Delete workflow

POST   /studio/workflows/{id}/publish  Publish version
GET    /studio/workflows/{id}/versions Version history
GET    /studio/workflows/{id}/versions/{vid} Specific version canvas

POST   /studio/simulate               Simulate workflow (cost/latency estimate)
POST   /studio/deploy                 Deploy workflow (start execution)
GET    /studio/executions             List executions
GET    /studio/executions/{id}        Execution detail + node states

GET    /studio/templates              Template gallery
POST   /studio/templates/{id}/use     Create workflow from template

GET    /studio/library/agents         Agent library (from registry + capabilities)
GET    /studio/library/tools          Available tools
GET    /studio/library/memory         Memory node types
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/studio", tags=["Agent Studio"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class CreateWorkflowRequest(BaseModel):
    project_id: uuid.UUID
    workspace_id: Optional[uuid.UUID] = None
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    tags: Optional[list[str]] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    canvas_state: Optional[dict] = None
    from_template_id: Optional[uuid.UUID] = None


class UpdateWorkflowRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list[str]] = None
    canvas_state: Optional[dict] = None
    status: Optional[str] = None


class PublishVersionRequest(BaseModel):
    changelog: Optional[str] = None
    version_name: Optional[str] = None


class SimulateRequest(BaseModel):
    workflow_id: uuid.UUID
    canvas_state: Optional[dict] = None  # if None, uses saved canvas


class DeployRequest(BaseModel):
    workflow_id: uuid.UUID
    project_id: uuid.UUID
    version_id: Optional[uuid.UUID] = None
    input_data: Optional[dict] = None


class WorkflowResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    description: Optional[str]
    status: str
    tags: Optional[list]
    icon: Optional[str]
    color: Optional[str]
    canvas_state: Optional[dict]
    node_count: int
    edge_count: int
    run_count: int
    last_run_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class VersionResponse(BaseModel):
    id: uuid.UUID
    workflow_id: uuid.UUID
    version: int
    name: Optional[str]
    changelog: Optional[str]
    is_published: bool
    node_count: int
    edge_count: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ExecutionResponse(BaseModel):
    id: uuid.UUID
    workflow_id: uuid.UUID
    status: str
    input_data: Optional[dict]
    output_data: Optional[dict]
    node_states: Optional[dict]
    total_cost_usd: float
    total_latency_ms: Optional[float]
    is_simulation: bool
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TemplateResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str]
    category: Optional[str]
    tags: Optional[list]
    is_featured: bool
    use_count: int
    node_count: int
    preview_data: Optional[dict]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Workflows ─────────────────────────────────────────────────────────────────


@router.post("/workflows", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    body: CreateWorkflowRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> WorkflowResponse:
    from src.modules.studio.models import StudioWorkflow, WorkflowTemplate

    canvas = body.canvas_state or {"nodes": [], "edges": [], "viewport": {"x": 0, "y": 0, "zoom": 1}}

    # Load from template if specified
    if body.from_template_id:
        tmpl = await session.get(WorkflowTemplate, body.from_template_id)
        if tmpl:
            canvas = tmpl.canvas_state
            await session.execute(
                select(WorkflowTemplate).where(WorkflowTemplate.id == body.from_template_id)
            )
            # Increment use_count
            tmpl.use_count = (tmpl.use_count or 0) + 1

    nodes = canvas.get("nodes", [])
    edges = canvas.get("edges", [])

    wf = StudioWorkflow(
        project_id=body.project_id,
        workspace_id=body.workspace_id,
        created_by=current_user.id,
        name=body.name,
        description=body.description,
        tags=body.tags or [],
        icon=body.icon or "workflow",
        color=body.color or "#8b5cf6",
        canvas_state=canvas,
        node_count=len(nodes),
        edge_count=len(edges),
        status="draft",
    )
    session.add(wf)
    await session.commit()
    await session.refresh(wf)
    return WorkflowResponse.model_validate(wf)


@router.get("/workflows", response_model=list[WorkflowResponse])
async def list_workflows(
    project_id: uuid.UUID = Query(...),
    workflow_status: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[WorkflowResponse]:
    from src.modules.studio.models import StudioWorkflow
    stmt = select(StudioWorkflow).where(
        StudioWorkflow.project_id == project_id,
        sa.text("studio_workflows.status::text != 'archived'"),
    )
    if workflow_status:
        stmt = stmt.where(StudioWorkflow.status == workflow_status)
    stmt = stmt.order_by(StudioWorkflow.updated_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return [WorkflowResponse.model_validate(r) for r in rows]


@router.get("/workflows/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> WorkflowResponse:
    from src.modules.studio.models import StudioWorkflow
    wf = await session.get(StudioWorkflow, workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return WorkflowResponse.model_validate(wf)


@router.patch("/workflows/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: uuid.UUID,
    body: UpdateWorkflowRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> WorkflowResponse:
    from src.modules.studio.models import StudioWorkflow
    wf = await session.get(StudioWorkflow, workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")

    if body.name is not None:
        wf.name = body.name
    if body.description is not None:
        wf.description = body.description
    if body.tags is not None:
        wf.tags = body.tags
    if body.status is not None:
        wf.status = body.status
    if body.canvas_state is not None:
        wf.canvas_state = body.canvas_state
        nodes = body.canvas_state.get("nodes", [])
        edges = body.canvas_state.get("edges", [])
        wf.node_count = len(nodes)
        wf.edge_count = len(edges)

    wf.updated_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(wf)
    return WorkflowResponse.model_validate(wf)


@router.delete("/workflows/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_workflow(
    workflow_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    from src.modules.studio.models import StudioWorkflow
    wf = await session.get(StudioWorkflow, workflow_id)
    if wf:
        wf.status = "archived"
        await session.commit()


# ── Versions ──────────────────────────────────────────────────────────────────


@router.post("/workflows/{workflow_id}/publish", response_model=VersionResponse)
async def publish_version(
    workflow_id: uuid.UUID,
    body: PublishVersionRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> VersionResponse:
    from src.modules.studio.models import StudioWorkflow, WorkflowVersion
    from sqlalchemy import func

    wf = await session.get(StudioWorkflow, workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Get next version number
    stmt = select(func.max(WorkflowVersion.version)).where(WorkflowVersion.workflow_id == workflow_id)
    max_ver = (await session.execute(stmt)).scalar() or 0

    nodes = (wf.canvas_state or {}).get("nodes", [])
    edges = (wf.canvas_state or {}).get("edges", [])

    ver = WorkflowVersion(
        workflow_id=workflow_id,
        published_by=current_user.id,
        version=max_ver + 1,
        name=body.version_name,
        changelog=body.changelog,
        canvas_state=wf.canvas_state or {},
        is_published=True,
        node_count=len(nodes),
        edge_count=len(edges),
    )
    session.add(ver)
    wf.status = "published"
    wf.updated_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(ver)
    return VersionResponse.model_validate(ver)


@router.get("/workflows/{workflow_id}/versions", response_model=list[VersionResponse])
async def list_versions(
    workflow_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[VersionResponse]:
    from src.modules.studio.models import WorkflowVersion
    stmt = select(WorkflowVersion).where(
        WorkflowVersion.workflow_id == workflow_id
    ).order_by(WorkflowVersion.version.desc())
    rows = (await session.execute(stmt)).scalars().all()
    return [VersionResponse.model_validate(r) for r in rows]


# ── Simulate ──────────────────────────────────────────────────────────────────


@router.post("/simulate")
async def simulate_workflow(
    body: SimulateRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Estimate cost, latency, and execution path without running agents."""
    from src.modules.studio.models import StudioWorkflow, WorkflowSimulation
    from src.services.studio.simulation_service import SimulationService

    canvas = body.canvas_state
    if not canvas:
        wf = await session.get(StudioWorkflow, body.workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow not found")
        canvas = wf.canvas_state or {"nodes": [], "edges": []}

    result = SimulationService().simulate(canvas)

    sim_row = WorkflowSimulation(
        workflow_id=body.workflow_id,
        **result.to_dict(),
    )
    session.add(sim_row)
    await session.commit()
    await session.refresh(sim_row)

    return {"simulation_id": str(sim_row.id), **result.to_dict()}


# ── Deploy / Execute ──────────────────────────────────────────────────────────


@router.post("/deploy")
async def deploy_workflow(
    body: DeployRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """
    Create a workflow execution record and kick off via Celery.
    Returns execution_id for polling.
    """
    from src.modules.studio.models import StudioWorkflow, WorkflowExecution

    wf = await session.get(StudioWorkflow, body.workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")

    execution = WorkflowExecution(
        workflow_id=body.workflow_id,
        project_id=body.project_id,
        triggered_by=current_user.id,
        input_data=body.input_data,
        status="pending",
        is_simulation=False,
        trace_id=str(uuid.uuid4()),
    )
    session.add(execution)
    wf.run_count = (wf.run_count or 0) + 1
    wf.last_run_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(execution)

    # Enqueue async execution (Celery)
    try:
        from src.workers.studio_tasks import execute_workflow_task
        execute_workflow_task.delay(str(execution.id), str(body.workflow_id))
    except Exception:
        logger.warning("Could not enqueue workflow execution task")

    return {
        "execution_id": str(execution.id),
        "status": "pending",
        "trace_id": execution.trace_id,
    }


# ── Executions ────────────────────────────────────────────────────────────────


@router.get("/executions", response_model=list[ExecutionResponse])
async def list_executions(
    project_id: uuid.UUID = Query(...),
    workflow_id: Optional[uuid.UUID] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[ExecutionResponse]:
    from src.modules.studio.models import WorkflowExecution
    stmt = select(WorkflowExecution).where(WorkflowExecution.project_id == project_id)
    if workflow_id:
        stmt = stmt.where(WorkflowExecution.workflow_id == workflow_id)
    stmt = stmt.order_by(WorkflowExecution.created_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return [ExecutionResponse.model_validate(r) for r in rows]


@router.get("/executions/{execution_id}", response_model=ExecutionResponse)
async def get_execution(
    execution_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ExecutionResponse:
    from src.modules.studio.models import WorkflowExecution
    ex = await session.get(WorkflowExecution, execution_id)
    if not ex:
        raise HTTPException(status_code=404, detail="Execution not found")
    return ExecutionResponse.model_validate(ex)


# ── Templates ─────────────────────────────────────────────────────────────────


@router.get("/templates", response_model=list[TemplateResponse])
async def list_templates(
    category: Optional[str] = Query(None),
    featured_only: bool = Query(False),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[TemplateResponse]:
    from src.modules.studio.models import WorkflowTemplate
    stmt = select(WorkflowTemplate)
    if category:
        stmt = stmt.where(WorkflowTemplate.category == category)
    if featured_only:
        stmt = stmt.where(WorkflowTemplate.is_featured == True)
    stmt = stmt.order_by(WorkflowTemplate.use_count.desc())
    rows = (await session.execute(stmt)).scalars().all()
    return [TemplateResponse.model_validate(r) for r in rows]


@router.post("/templates/{template_id}/use", response_model=WorkflowResponse)
async def use_template(
    template_id: uuid.UUID,
    project_id: uuid.UUID = Query(...),
    name: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> WorkflowResponse:
    from src.modules.studio.models import WorkflowTemplate, StudioWorkflow
    tmpl = await session.get(WorkflowTemplate, template_id)
    if not tmpl:
        raise HTTPException(status_code=404, detail="Template not found")

    nodes = tmpl.canvas_state.get("nodes", [])
    edges = tmpl.canvas_state.get("edges", [])
    wf = StudioWorkflow(
        project_id=project_id,
        created_by=current_user.id,
        name=name or f"Copy of {tmpl.name}",
        description=tmpl.description,
        tags=tmpl.tags,
        canvas_state=tmpl.canvas_state,
        node_count=len(nodes),
        edge_count=len(edges),
        status="draft",
    )
    session.add(wf)
    tmpl.use_count = (tmpl.use_count or 0) + 1
    await session.commit()
    await session.refresh(wf)
    return WorkflowResponse.model_validate(wf)


# ── Node Library ──────────────────────────────────────────────────────────────


@router.get("/library/agents")
async def list_agent_library(
    project_id: uuid.UUID = Query(...),
    capability: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Return available agents from the agent mesh registry."""
    from src.modules.mesh.models import AgentMailbox
    stmt = select(AgentMailbox).where(
        AgentMailbox.project_id == project_id,
        AgentMailbox.status == "active",
    )
    if capability:
        stmt = stmt.where(AgentMailbox.capabilities.cast(str).ilike(f'%"{capability}"%'))
    stmt = stmt.limit(100)
    agents = (await session.execute(stmt)).scalars().all()
    return {
        "agents": [
            {
                "id": str(a.id),
                "address": a.agent_address,
                "name": a.display_name or a.agent_name,
                "capabilities": a.capabilities or [],
                "skills": a.skills or [],
                "tags": a.tags or [],
                "status": a.status,
            }
            for a in agents
        ]
    }


@router.get("/library/tools")
async def list_tool_library(
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Return available tool node types."""
    return {
        "tools": [
            {"id": "tavily-search", "name": "Web Search (Tavily)", "icon": "search", "category": "search",
             "description": "Search the web for information", "capability": "web_search"},
            {"id": "github", "name": "GitHub", "icon": "github", "category": "code",
             "description": "Read/write code repositories", "capability": "code_generation"},
            {"id": "browser", "name": "Browser", "icon": "globe", "category": "web",
             "description": "Navigate and scrape web pages", "capability": "information_retrieval"},
            {"id": "email", "name": "Email", "icon": "mail", "category": "communication",
             "description": "Send and read emails", "capability": "email_processing"},
            {"id": "slack", "name": "Slack", "icon": "message-square", "category": "communication",
             "description": "Send messages to Slack", "capability": "customer_support"},
            {"id": "calendar", "name": "Google Calendar", "icon": "calendar", "category": "productivity",
             "description": "Manage calendar events", "capability": "scheduling"},
            {"id": "stripe", "name": "Stripe", "icon": "credit-card", "category": "payments",
             "description": "Payment processing", "capability": "data_analysis"},
            {"id": "database", "name": "Database", "icon": "database", "category": "data",
             "description": "Query SQL databases", "capability": "data_analysis"},
            {"id": "http", "name": "HTTP Request", "icon": "zap", "category": "utility",
             "description": "Make HTTP API calls", "capability": "information_retrieval"},
            {"id": "custom-api", "name": "Custom API", "icon": "plug", "category": "utility",
             "description": "Connect to any REST API", "capability": "information_retrieval"},
        ]
    }


@router.get("/library/memory")
async def list_memory_library(
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return {
        "memory_types": [
            {"id": "workspace", "name": "Workspace Memory", "icon": "brain", "description": "Shared workspace knowledge, tasks, decisions"},
            {"id": "knowledge", "name": "Knowledge Base", "icon": "book-open", "description": "Facts, entities, relationships"},
            {"id": "documents", "name": "Document Store", "icon": "file-text", "description": "Files, reports, notes"},
            {"id": "conversation", "name": "Conversation Memory", "icon": "message-circle", "description": "Past conversations"},
            {"id": "graph", "name": "Knowledge Graph", "icon": "network", "description": "Graph-based knowledge"},
        ]
    }
