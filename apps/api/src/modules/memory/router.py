"""
Workspace Memory API

Workspace management:
POST   /memory/workspaces              Create workspace
GET    /memory/workspaces/{slug}       Get workspace by slug
GET    /memory/workspaces              List workspaces

Core memory:
POST   /memory/write                   Create memory object
PATCH  /memory/{id}                    Update memory object
DELETE /memory/{id}                    Archive memory object
POST   /memory/link                    Link two memory objects
POST   /memory/query                   Hybrid query

Specialised reads:
GET    /memory/workspace/{id}/tasks    Tasks in workspace
GET    /memory/workspace/{id}/goals    Goals in workspace
GET    /memory/workspace/{id}/decisions Decisions in workspace
GET    /memory/{id}                    Get specific memory object
GET    /memory/{id}/history            Version history
GET    /memory/{id}/graph              Graph neighbours
GET    /memory/entity/{ws}/{type}/{name} Named entity lookup
"""
from __future__ import annotations

import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User
from src.services.memory.memory_types import EdgeType, MemoryStatus, MemoryType
from src.services.memory.sdk import WorkspaceMemory

from .schemas import (
    CreateWorkspaceRequest, DecisionResponse, GoalResponse,
    LinkMemoryRequest, MemoryGraphResponse, MemoryObjectResponse,
    QueryRequest, QueryResponse, RelationshipResponse, TaskResponse,
    UpdateMemoryRequest, VersionResponse, WorkspaceResponse, WriteMemoryRequest,
)

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/memory", tags=["Workspace Memory"])


# ── Workspace CRUD ────────────────────────────────────────────────────────────


@router.post("/workspaces", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    body: CreateWorkspaceRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> WorkspaceResponse:
    from src.modules.memory.models import Workspace
    ws = Workspace(
        project_id=body.project_id,
        owner_id=current_user.id,
        name=body.name,
        slug=body.slug,
        description=body.description,
        workspace_type=body.workspace_type,
        industry=body.industry,
    )
    session.add(ws)
    await session.commit()
    await session.refresh(ws)
    return WorkspaceResponse.model_validate(ws)


@router.get("/workspaces", response_model=list[WorkspaceResponse])
async def list_workspaces(
    project_id: Optional[uuid.UUID] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[WorkspaceResponse]:
    from sqlalchemy import select
    from src.modules.memory.models import Workspace
    stmt = select(Workspace).where(Workspace.is_active == True)
    if project_id:
        stmt = stmt.where(Workspace.project_id == project_id)
    stmt = stmt.limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return [WorkspaceResponse.model_validate(r) for r in rows]


@router.get("/workspaces/{slug}", response_model=WorkspaceResponse)
async def get_workspace(
    slug: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> WorkspaceResponse:
    from sqlalchemy import select
    from src.modules.memory.models import Workspace
    stmt = select(Workspace).where(Workspace.slug == slug)
    ws = (await session.execute(stmt)).scalar_one_or_none()
    if not ws:
        raise HTTPException(status_code=404, detail=f"Workspace '{slug}' not found")
    return WorkspaceResponse.model_validate(ws)


# ── Core memory operations ────────────────────────────────────────────────────


@router.post("/write", response_model=MemoryObjectResponse, status_code=status.HTTP_201_CREATED)
async def write_memory(
    body: WriteMemoryRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> MemoryObjectResponse:
    """Create a new memory object in the workspace."""
    try:
        mem_type = MemoryType(body.memory_type)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Unknown memory_type: {body.memory_type}")

    mem = WorkspaceMemory(
        session,
        workspace_id=body.workspace_id,
        agent_address=body.agent_address,
        user_id=current_user.id,
        trace_id=body.trace_id,
    )
    try:
        row = await mem.create(
            memory_type=mem_type,
            title=body.title,
            content=body.content,
            body=body.body,
            summary=body.summary,
            tags=body.tags,
            confidence=body.confidence,
            importance=body.importance,
            source_type=body.source_type,
            source_ref=body.source_ref,
        )
        await session.commit()
        return MemoryObjectResponse.model_validate(row)
    except Exception as exc:
        await session.rollback()
        logger.error("Memory write failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


@router.patch("/{memory_id}", response_model=MemoryObjectResponse)
async def update_memory(
    memory_id: uuid.UUID,
    workspace_id: uuid.UUID = Query(...),
    body: UpdateMemoryRequest = ...,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> MemoryObjectResponse:
    mem = WorkspaceMemory(session, workspace_id=workspace_id,
                          agent_address=body.agent_address, user_id=current_user.id,
                          trace_id=body.trace_id)
    status_val = MemoryStatus(body.status) if body.status else None
    row = await mem.update(
        memory_id=memory_id,
        title=body.title, content=body.content, body=body.body,
        summary=body.summary, tags=body.tags, confidence=body.confidence,
        importance=body.importance, status=status_val,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Memory object not found")
    await session.commit()
    return MemoryObjectResponse.model_validate(row)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def archive_memory(
    memory_id: uuid.UUID,
    workspace_id: uuid.UUID = Query(...),
    agent_address: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    mem = WorkspaceMemory(session, workspace_id=workspace_id, agent_address=agent_address, user_id=current_user.id)
    ok = await mem.archive(memory_id, reason="archived via API")
    if not ok:
        raise HTTPException(status_code=404, detail="Memory object not found")
    await session.commit()


@router.post("/link", response_model=RelationshipResponse, status_code=status.HTTP_201_CREATED)
async def link_memory(
    body: LinkMemoryRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RelationshipResponse:
    try:
        edge = EdgeType(body.edge_type)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Unknown edge_type: {body.edge_type}")
    mem = WorkspaceMemory(session, workspace_id=body.workspace_id, agent_address=body.agent_address)
    rel = await mem.link(
        source_id=body.source_id, target_id=body.target_id, edge_type=edge,
        source_type=body.source_type, target_type=body.target_type,
        label=body.label, weight=body.weight,
    )
    await session.commit()
    return RelationshipResponse.model_validate(rel)


@router.post("/query", response_model=QueryResponse)
async def query_memory(
    body: QueryRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> QueryResponse:
    """Hybrid query: structured → graph → FTS. Automatically picks best strategy."""
    mem_type = MemoryType(body.memory_type) if body.memory_type else None
    mem = WorkspaceMemory(session, workspace_id=body.workspace_id, agent_address=body.requesting_agent)
    result = await mem.query(
        memory_type=mem_type,
        search_text=body.search_text,
        tags=body.tags,
        min_confidence=body.min_confidence,
        min_importance=body.min_importance,
        limit=body.limit,
        use_graph=body.use_graph,
        seed_memory_id=body.seed_memory_id,
    )
    return QueryResponse(
        objects=[MemoryObjectResponse.model_validate(o) for o in result.objects],
        total=result.total,
        retrieval_method=result.retrieval_method,
        latency_ms=result.latency_ms,
    )


# ── Reads ─────────────────────────────────────────────────────────────────────


@router.get("/{memory_id}", response_model=MemoryObjectResponse)
async def get_memory(
    memory_id: uuid.UUID,
    workspace_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> MemoryObjectResponse:
    from src.services.memory.retrieval import MemoryRetrieval
    r = MemoryRetrieval(session)
    obj = await r.get_by_id(memory_id, workspace_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Memory object not found")
    return MemoryObjectResponse.model_validate(obj)


@router.get("/{memory_id}/history", response_model=list[VersionResponse])
async def get_history(
    memory_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[VersionResponse]:
    from src.services.memory.retrieval import MemoryRetrieval
    versions = await MemoryRetrieval(session).get_versions(memory_id)
    return [VersionResponse.model_validate(v) for v in versions]


@router.get("/{memory_id}/graph", response_model=MemoryGraphResponse)
async def get_graph(
    memory_id: uuid.UUID,
    workspace_id: uuid.UUID = Query(...),
    edge_types: Optional[str] = Query(None, description="Comma-separated edge types"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> MemoryGraphResponse:
    from src.services.memory.retrieval import MemoryRetrieval
    et = edge_types.split(",") if edge_types else None
    edges = await MemoryRetrieval(session).get_graph_neighbours(workspace_id, memory_id, et)
    return MemoryGraphResponse(
        seed_id=memory_id,
        edges=[RelationshipResponse.model_validate(e) for e in edges],
        neighbour_count=len(edges),
    )


# ── Workspace-level reads ─────────────────────────────────────────────────────


@router.get("/workspace/{workspace_id}/tasks", response_model=list[TaskResponse])
async def get_tasks(
    workspace_id: uuid.UUID,
    task_status: Optional[str] = Query(None),
    assigned_to_agent: Optional[str] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[TaskResponse]:
    from src.services.memory.retrieval import MemoryRetrieval
    tasks = await MemoryRetrieval(session).get_tasks(workspace_id, task_status, assigned_to_agent, limit)
    return [TaskResponse.model_validate(t) for t in tasks]


@router.get("/workspace/{workspace_id}/goals", response_model=list[GoalResponse])
async def get_goals(
    workspace_id: uuid.UUID,
    goal_status: Optional[str] = Query("active"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[GoalResponse]:
    from src.services.memory.retrieval import MemoryRetrieval
    goals = await MemoryRetrieval(session).get_goals(workspace_id, goal_status)
    return [GoalResponse.model_validate(g) for g in goals]


@router.get("/workspace/{workspace_id}/decisions", response_model=list[DecisionResponse])
async def get_decisions(
    workspace_id: uuid.UUID,
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[DecisionResponse]:
    from src.services.memory.retrieval import MemoryRetrieval
    decisions = await MemoryRetrieval(session).get_decisions(workspace_id, limit)
    return [DecisionResponse.model_validate(d) for d in decisions]


@router.get("/entity/{workspace_id}/{entity_type}/{name}")
async def get_entity(
    workspace_id: uuid.UUID,
    entity_type: str,
    name: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.memory.retrieval import MemoryRetrieval
    entity = await MemoryRetrieval(session).get_entity(workspace_id, entity_type, name)
    if not entity:
        raise HTTPException(status_code=404, detail=f"Entity '{name}' ({entity_type}) not found")
    return {
        "id": str(entity.id),
        "entity_type": entity.entity_type,
        "name": entity.name,
        "canonical_name": entity.canonical_name,
        "attributes": entity.attributes,
        "aliases": entity.aliases,
        "occurrence_count": entity.occurrence_count,
    }
