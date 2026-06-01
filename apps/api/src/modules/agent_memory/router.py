"""
Batch 41: Persistent Memory Runtime API

POST /memory/store              Store a new memory
POST /memory/search             Search memories
GET  /memory/agent/{agent_id}   Get all memories for an agent
GET  /memory/{memory_id}        Get single memory
PATCH /memory/{memory_id}       Update memory
DELETE /memory/{memory_id}      Delete memory
GET  /memory/{memory_id}/history Version history
POST /memory/{memory_id}/rollback Roll back to version
POST /memory/share              Share memory reference between agents
GET  /memory/agent/{agent_id}/context  Load context for task
POST /memory/session/start      Start memory session
POST /memory/session/{id}/end   End memory session
GET  /memory/metrics            Memory observability
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.agent_memory.models import AgentMemory, MemorySession, MemoryAccessLog
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/memory", tags=["Persistent Memory Runtime"])

from src.services.agent_memory.memory_engine import (
    MemoryManager, MemoryRetrievalEngine, MemoryRuntimeIntegration,
    MemoryMountResolver, MemoryObservability, MEMORY_TYPES,
)

_mgr = MemoryManager()
_retrieval = MemoryRetrievalEngine(_mgr)
_runtime_integration = MemoryRuntimeIntegration(_mgr, _retrieval)
_mount_resolver = MemoryMountResolver()
_obs = MemoryObservability()


class StoreMemoryBody(BaseModel):
    agent_id: str
    deployment_id: Optional[uuid.UUID] = None
    memory_type: str = Field("long_term",
        pattern="^(short_term|long_term|episodic|working|task|knowledge)$")
    memory_scope: str = Field("private",
        pattern="^(private|workspace|swarm|organization)$")
    title: str = Field(..., min_length=2, max_length=255)
    content: str = Field(..., min_length=1)
    workspace_id: Optional[str] = None
    importance_score: float = Field(0.5, ge=0.0, le=1.0)
    source_task_id: Optional[str] = None
    entities: Optional[list] = None


class SearchMemoryBody(BaseModel):
    agent_id: str
    query: str = Field(..., min_length=2)
    memory_types: Optional[list[str]] = None
    workspace_id: Optional[str] = None
    max_results: int = Field(10, ge=1, le=50)


class UpdateMemoryBody(BaseModel):
    content: str
    importance_delta: float = Field(0.0, ge=-0.5, le=0.5)


class ShareMemoryBody(BaseModel):
    memory_id: uuid.UUID
    from_agent: str
    to_agent: str
    scope: str = "workspace"


class StartSessionBody(BaseModel):
    agent_id: str
    deployment_id: Optional[uuid.UUID] = None
    task_id: Optional[str] = None
    initial_context: list[dict] = Field(default_factory=list)


@router.post("/store", status_code=status.HTTP_201_CREATED)
async def store_memory(
    body: StoreMemoryBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    # Store in in-memory manager
    entry = _mgr.store(
        agent_id=body.agent_id, memory_type=body.memory_type,
        title=body.title, content=body.content,
        workspace_id=body.workspace_id, memory_scope=body.memory_scope,
        importance_score=body.importance_score,
        source_task_id=body.source_task_id, entities=body.entities,
    )
    # Persist to DB
    db_mem = AgentMemory(
        id=uuid.UUID(entry.memory_id), agent_id=body.agent_id,
        deployment_id=body.deployment_id, workspace_id=body.workspace_id,
        memory_type=body.memory_type, memory_scope=body.memory_scope,
        title=body.title, content=body.content,
        entities=entry.entities, keywords=entry.keywords,
        importance_score=body.importance_score,
        source_task_id=body.source_task_id, version=1,
    )
    session.add(db_mem)
    session.add(MemoryAccessLog(
        memory_id=uuid.UUID(entry.memory_id), agent_id=body.agent_id, action="write",
        context=f"Stored: {body.title}",
    ))
    await session.commit()
    logger.info("Memory stored", agent=body.agent_id, type=body.memory_type, title=body.title)
    return {
        "memory_id": entry.memory_id, "title": entry.title,
        "memory_type": entry.memory_type, "importance_score": entry.importance_score,
        "keywords": entry.keywords[:5], "entities": len(entry.entities),
        "version": entry.version, "message": "Memory stored and indexed",
    }


@router.post("/search")
async def search_memories(
    body: SearchMemoryBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    # In-memory search (fast)
    in_memory_results = _retrieval.search(
        agent_id=body.agent_id, query=body.query,
        memory_types=body.memory_types,
        workspace_id=body.workspace_id, max_results=body.max_results,
    )

    if in_memory_results:
        return [r.__dict__ for r in in_memory_results]

    # Fallback: PostgreSQL FTS on DB
    ws_filter = "AND workspace_id = :ws_id" if body.workspace_id else ""
    type_filter = "AND memory_type = ANY(:types)" if body.memory_types else ""
    sql = f"""
        SELECT id, title, content, memory_type, importance_score, access_count, created_at,
               ts_rank(search_vector, plainto_tsquery('english', :q)) as rank
        FROM agent_memories
        WHERE agent_id = :agent_id
        AND (search_vector @@ plainto_tsquery('english', :q) OR title ILIKE :q_like)
        AND is_archived = false
        {ws_filter} {type_filter}
        ORDER BY rank DESC, importance_score DESC
        LIMIT :limit
    """
    params: dict = {"agent_id": body.agent_id, "q": body.query,
                    "q_like": f"%{body.query}%", "limit": body.max_results}
    if body.workspace_id: params["ws_id"] = body.workspace_id
    if body.memory_types: params["types"] = body.memory_types

    rows = (await session.execute(text(sql), params)).mappings().all()
    return [{"memory_id": str(r["id"]), "title": r["title"],
              "content_snippet": r["content"][:200], "memory_type": r["memory_type"],
              "relevance_score": float(r["rank"] or 0),
              "importance_score": r["importance_score"],
              "access_count": r["access_count"],
              "created_at": r["created_at"].isoformat()}
             for r in rows]


@router.get("/agent/{agent_id}")
async def get_agent_memories(
    agent_id: str,
    memory_type: Optional[str] = Query(None),
    memory_scope: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(AgentMemory).where(
        AgentMemory.agent_id == agent_id, AgentMemory.is_archived == False
    ).order_by(AgentMemory.importance_score.desc(), AgentMemory.updated_at.desc()).limit(limit)
    if memory_type: stmt = stmt.where(AgentMemory.memory_type == memory_type)
    if memory_scope: stmt = stmt.where(AgentMemory.memory_scope == memory_scope)
    rows = (await session.execute(stmt)).scalars().all()
    return [_mem_to_dict(m) for m in rows]


@router.get("/{memory_id}")
async def get_memory(
    memory_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    mem = await session.get(AgentMemory, memory_id)
    if not mem: raise HTTPException(status_code=404, detail="Memory not found")
    mem.access_count += 1
    mem.last_accessed = datetime.now(timezone.utc)
    session.add(MemoryAccessLog(memory_id=memory_id, agent_id=mem.agent_id, action="read"))
    await session.commit()
    return _mem_to_dict(mem)


@router.patch("/{memory_id}")
async def update_memory(
    memory_id: uuid.UUID,
    body: UpdateMemoryBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    mem = await session.get(AgentMemory, memory_id)
    if not mem: raise HTTPException(status_code=404, detail="Not found")
    mem.content = body.content
    mem.version += 1
    mem.importance_score = max(0.0, min(1.0, mem.importance_score + body.importance_delta))
    mem.updated_at = datetime.now(timezone.utc)
    session.add(MemoryAccessLog(memory_id=memory_id, agent_id=mem.agent_id, action="update"))
    await session.commit()
    return _mem_to_dict(mem)


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    mem = await session.get(AgentMemory, memory_id)
    if not mem: raise HTTPException(status_code=404, detail="Not found")
    mem.is_archived = True
    mem.updated_at = datetime.now(timezone.utc)
    session.add(MemoryAccessLog(memory_id=memory_id, agent_id=mem.agent_id, action="delete"))
    await session.commit()
    return {"deleted": True, "memory_id": str(memory_id)}


@router.get("/{memory_id}/history")
async def get_history(
    memory_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    history = _mgr.get_history(str(memory_id))
    return history or [{"version": 1, "message": "History only available for in-session memories"}]


@router.post("/share")
async def share_memory(
    body: ShareMemoryBody,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    result = _mount_resolver.share_reference(
        str(body.memory_id), body.from_agent, body.to_agent, body.scope
    )
    return result


@router.get("/agent/{agent_id}/context")
async def get_agent_context(
    agent_id: str,
    task_id: Optional[str] = Query(None),
    max_tokens: int = Query(4000, ge=100, le=16000),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    # Load from DB ordered by importance + recency
    rows = (await session.execute(
        select(AgentMemory).where(
            AgentMemory.agent_id == agent_id, AgentMemory.is_archived == False
        ).order_by(AgentMemory.importance_score.desc(), AgentMemory.updated_at.desc()).limit(30)
    )).scalars().all()

    context_items = []
    token_count = 0
    for m in rows:
        entry_tokens = len(m.content.split()) + 10
        if token_count + entry_tokens > max_tokens:
            break
        context_items.append({"type": m.memory_type, "title": m.title,
                                "content": m.content[:500], "importance": m.importance_score})
        token_count += entry_tokens

    return {
        "agent_id": agent_id,
        "memories_loaded": len(context_items),
        "token_count": token_count,
        "context": context_items,
        "message": f"Context loaded. {len(context_items)} memories ({token_count} tokens).",
    }


@router.post("/before-task")
async def before_task(
    agent_id: str = Query(...),
    task_id: str = Query(...),
    task_description: str = Query(...),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return _runtime_integration.before_task(agent_id, task_id, task_description)


@router.post("/after-task")
async def after_task(
    agent_id: str = Query(...),
    task_id: str = Query(...),
    task_name: str = Query(...),
    result: str = Query(...),
    tokens_used: int = Query(0),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    entry = _runtime_integration.after_task(agent_id, task_id, task_name, result, tokens_used)
    return {"memory_id": entry.memory_id, "title": entry.title, "type": entry.memory_type}


@router.post("/restore/{agent_id}")
async def restore_on_restart(
    agent_id: str,
    deployment_id: str = Query(...),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return _runtime_integration.on_restart(agent_id, deployment_id)


@router.get("/metrics")
async def get_metrics(
    agent_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    store = _mgr._store
    if agent_id:
        metrics = _obs.metrics(agent_id, store)
    else:
        all_agents = set(e.agent_id for e in store.values())
        metrics = _obs.metrics(next(iter(all_agents), ""), store) if all_agents else None
    return {
        "total_in_session": len(store),
        "metrics": metrics.__dict__ if metrics else None,
        "memory_types": list(MEMORY_TYPES.keys()),
    }


def _mem_to_dict(m: AgentMemory) -> dict:
    return {
        "id": str(m.id), "agent_id": m.agent_id, "memory_type": m.memory_type,
        "memory_scope": m.memory_scope, "title": m.title,
        "content_preview": m.content[:200], "importance_score": m.importance_score,
        "access_count": m.access_count, "version": m.version,
        "keywords": m.keywords, "entities": m.entities,
        "is_archived": m.is_archived,
        "created_at": m.created_at.isoformat(), "updated_at": m.updated_at.isoformat(),
    }
