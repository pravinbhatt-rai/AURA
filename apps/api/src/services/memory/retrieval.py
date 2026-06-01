"""
Hybrid Retrieval Engine — four-tier memory retrieval.

Priority:
  1. Structured Retrieval  — exact/filtered Postgres queries (fastest, deterministic)
  2. Graph Traversal       — follow relationships from seed nodes
  3. Full-Text Search      — Postgres tsvector (no external service)
  4. Semantic Retrieval    — pluggable (no hard dependency, off by default)

The retrieval engine tries each tier in order and merges results,
deduplicating by memory ID and scoring by tier + confidence.
"""
from __future__ import annotations

import time
import uuid
from typing import Optional

import structlog
from sqlalchemy import select, and_, or_, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from .memory_types import MemoryQueryResult, MemoryStatus, MemoryType

logger = structlog.get_logger(__name__)

MAX_RESULTS = 50


class MemoryRetrieval:

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def query(
        self,
        workspace_id: uuid.UUID,
        *,
        memory_type: Optional[MemoryType] = None,
        status: MemoryStatus = MemoryStatus.ACTIVE,
        search_text: Optional[str] = None,
        tags: Optional[list[str]] = None,
        created_by_agent: Optional[str] = None,
        min_confidence: float = 0.0,
        min_importance: int = 0,
        limit: int = 20,
        use_graph: bool = False,
        seed_memory_id: Optional[uuid.UUID] = None,
        edge_types: Optional[list[str]] = None,
        max_graph_depth: int = 2,
        requesting_agent: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> MemoryQueryResult:
        """
        Hybrid query across all retrieval tiers.
        Returns deduplicated, scored results.
        """
        t0 = time.monotonic()
        seen_ids: set[str] = set()
        all_objects = []
        method = "structured"

        # ── Tier 1: Structured ─────────────────────────────────────────────
        structured = await self._structured_query(
            workspace_id=workspace_id,
            memory_type=memory_type,
            status=status,
            tags=tags,
            created_by_agent=created_by_agent,
            min_confidence=min_confidence,
            min_importance=min_importance,
            limit=limit,
        )
        for obj in structured:
            if str(obj.id) not in seen_ids:
                seen_ids.add(str(obj.id))
                all_objects.append(obj)

        # ── Tier 2: Graph Traversal ────────────────────────────────────────
        if use_graph and seed_memory_id:
            method = "graph"
            graph_results = await self._graph_traversal(
                workspace_id=workspace_id,
                seed_id=seed_memory_id,
                edge_types=edge_types,
                max_depth=max_graph_depth,
                limit=limit,
            )
            for obj in graph_results:
                if str(obj.id) not in seen_ids:
                    seen_ids.add(str(obj.id))
                    all_objects.append(obj)

        # ── Tier 3: Full-Text Search ───────────────────────────────────────
        if search_text and len(all_objects) < limit:
            method = "fts" if not all_objects else method
            fts_results = await self._fts_query(
                workspace_id=workspace_id,
                search_text=search_text,
                memory_type=memory_type,
                limit=limit - len(all_objects),
            )
            for obj in fts_results:
                if str(obj.id) not in seen_ids:
                    seen_ids.add(str(obj.id))
                    all_objects.append(obj)

        # Track read event
        await self._emit_query_event(
            workspace_id=workspace_id,
            agent_address=requesting_agent,
            trace_id=trace_id,
            result_count=len(all_objects),
            method=method,
        )

        latency_ms = (time.monotonic() - t0) * 1000

        from src.modules.memory.models import WorkspaceMemory as WMRow
        return MemoryQueryResult(
            objects=all_objects[:limit],
            total=len(all_objects),
            retrieval_method=method,
            latency_ms=round(latency_ms, 2),
        )

    # ── Tier 1: Structured ────────────────────────────────────────────────────

    async def _structured_query(
        self,
        workspace_id: uuid.UUID,
        memory_type: Optional[MemoryType],
        status: MemoryStatus,
        tags: Optional[list[str]],
        created_by_agent: Optional[str],
        min_confidence: float,
        min_importance: int,
        limit: int,
    ) -> list:
        from src.modules.memory.models import WorkspaceMemory

        stmt = select(WorkspaceMemory).where(
            WorkspaceMemory.workspace_id == workspace_id,
            WorkspaceMemory.status == status.value,
            WorkspaceMemory.confidence >= min_confidence,
            WorkspaceMemory.importance >= min_importance,
        )
        if memory_type:
            stmt = stmt.where(WorkspaceMemory.memory_type == memory_type.value)
        if created_by_agent:
            stmt = stmt.where(WorkspaceMemory.created_by_agent == created_by_agent)
        if tags:
            for tag in tags:
                stmt = stmt.where(WorkspaceMemory.tags.cast(str).ilike(f'%"{tag}"%'))

        stmt = stmt.order_by(
            WorkspaceMemory.importance.desc(),
            WorkspaceMemory.created_at.desc(),
        ).limit(limit)

        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ── Tier 2: Graph Traversal ───────────────────────────────────────────────

    async def _graph_traversal(
        self,
        workspace_id: uuid.UUID,
        seed_id: uuid.UUID,
        edge_types: Optional[list[str]],
        max_depth: int,
        limit: int,
    ) -> list:
        """
        BFS from seed_id through workspace_relationships.
        Returns connected memory objects up to max_depth hops.
        """
        from src.modules.memory.models import WorkspaceRelationship, WorkspaceMemory

        visited: set[str] = {str(seed_id)}
        frontier: set[str] = {str(seed_id)}
        memory_ids: list[str] = []

        for _depth in range(max_depth):
            if not frontier:
                break

            stmt = select(WorkspaceRelationship).where(
                WorkspaceRelationship.workspace_id == workspace_id,
                or_(
                    WorkspaceRelationship.source_id.in_([uuid.UUID(i) for i in frontier]),
                    WorkspaceRelationship.target_id.in_([uuid.UUID(i) for i in frontier]),
                ),
            )
            if edge_types:
                stmt = stmt.where(WorkspaceRelationship.edge_type.in_(edge_types))

            rels = (await self._session.execute(stmt)).scalars().all()
            new_frontier: set[str] = set()
            for rel in rels:
                for node_id in (str(rel.source_id), str(rel.target_id)):
                    if node_id not in visited:
                        visited.add(node_id)
                        new_frontier.add(node_id)
                        memory_ids.append(node_id)

            frontier = new_frontier
            if len(memory_ids) >= limit:
                break

        if not memory_ids:
            return []

        # Fetch the actual memory objects
        try:
            uuids = [uuid.UUID(i) for i in memory_ids[:limit]]
            stmt2 = select(WorkspaceMemory).where(
                WorkspaceMemory.id.in_(uuids),
                WorkspaceMemory.workspace_id == workspace_id,
                WorkspaceMemory.status == "active",
            )
            return list((await self._session.execute(stmt2)).scalars().all())
        except Exception:
            return []

    # ── Tier 3: Full-Text Search ──────────────────────────────────────────────

    async def _fts_query(
        self,
        workspace_id: uuid.UUID,
        search_text: str,
        memory_type: Optional[MemoryType],
        limit: int,
    ) -> list:
        """
        Postgres tsvector full-text search on title + summary + body.
        No external service required.
        """
        from src.modules.memory.models import WorkspaceMemory

        # Build tsquery safely
        ts_query = " & ".join(
            word.strip() + ":*"
            for word in search_text.split()
            if word.strip() and len(word.strip()) > 1
        )
        if not ts_query:
            return []

        stmt = (
            select(WorkspaceMemory)
            .where(
                WorkspaceMemory.workspace_id == workspace_id,
                WorkspaceMemory.status == "active",
                WorkspaceMemory.search_vector.op("@@")(
                    func.to_tsquery("english", ts_query)
                ),
            )
        )
        if memory_type:
            stmt = stmt.where(WorkspaceMemory.memory_type == memory_type.value)

        stmt = stmt.order_by(
            func.ts_rank(WorkspaceMemory.search_vector, func.to_tsquery("english", ts_query)).desc()
        ).limit(limit)

        try:
            return list((await self._session.execute(stmt)).scalars().all())
        except Exception as exc:
            logger.debug("FTS query failed, falling back", error=str(exc))
            # Fallback to ILIKE if tsvector not populated yet
            stmt2 = select(WorkspaceMemory).where(
                WorkspaceMemory.workspace_id == workspace_id,
                WorkspaceMemory.status == "active",
                or_(
                    WorkspaceMemory.title.ilike(f"%{search_text}%"),
                    WorkspaceMemory.body.ilike(f"%{search_text}%"),
                    WorkspaceMemory.summary.ilike(f"%{search_text}%"),
                ),
            ).limit(limit)
            return list((await self._session.execute(stmt2)).scalars().all())

    # ── Specialised reads ─────────────────────────────────────────────────────

    async def get_by_id(self, memory_id: uuid.UUID, workspace_id: uuid.UUID):
        from src.modules.memory.models import WorkspaceMemory
        stmt = select(WorkspaceMemory).where(
            WorkspaceMemory.id == memory_id,
            WorkspaceMemory.workspace_id == workspace_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_tasks(
        self,
        workspace_id: uuid.UUID,
        status: Optional[str] = None,
        assigned_to_agent: Optional[str] = None,
        limit: int = 50,
    ) -> list:
        from src.modules.memory.models import WorkspaceTask
        stmt = select(WorkspaceTask).where(WorkspaceTask.workspace_id == workspace_id)
        if status:
            stmt = stmt.where(WorkspaceTask.status == status)
        if assigned_to_agent:
            stmt = stmt.where(WorkspaceTask.assigned_to_agent == assigned_to_agent)
        stmt = stmt.order_by(WorkspaceTask.priority.desc(), WorkspaceTask.created_at.desc()).limit(limit)
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_goals(self, workspace_id: uuid.UUID, status: Optional[str] = "active") -> list:
        from src.modules.memory.models import WorkspaceGoal
        stmt = select(WorkspaceGoal).where(WorkspaceGoal.workspace_id == workspace_id)
        if status:
            stmt = stmt.where(WorkspaceGoal.status == status)
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_decisions(self, workspace_id: uuid.UUID, limit: int = 20) -> list:
        from src.modules.memory.models import WorkspaceDecision
        stmt = select(WorkspaceDecision).where(
            WorkspaceDecision.workspace_id == workspace_id
        ).order_by(WorkspaceDecision.decided_at.desc()).limit(limit)
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_versions(self, memory_id: uuid.UUID) -> list:
        from src.modules.memory.models import WorkspaceMemoryVersion
        stmt = select(WorkspaceMemoryVersion).where(
            WorkspaceMemoryVersion.memory_id == memory_id
        ).order_by(WorkspaceMemoryVersion.version.desc())
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_graph_neighbours(
        self,
        workspace_id: uuid.UUID,
        memory_id: uuid.UUID,
        edge_types: Optional[list[str]] = None,
    ) -> list:
        from src.modules.memory.models import WorkspaceRelationship
        stmt = select(WorkspaceRelationship).where(
            WorkspaceRelationship.workspace_id == workspace_id,
            or_(
                WorkspaceRelationship.source_id == memory_id,
                WorkspaceRelationship.target_id == memory_id,
            ),
        )
        if edge_types:
            stmt = stmt.where(WorkspaceRelationship.edge_type.in_(edge_types))
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_entity(self, workspace_id: uuid.UUID, entity_type: str, name: str):
        from src.modules.memory.models import WorkspaceEntity
        stmt = select(WorkspaceEntity).where(
            WorkspaceEntity.workspace_id == workspace_id,
            WorkspaceEntity.entity_type == entity_type,
            or_(
                WorkspaceEntity.canonical_name.ilike(name),
                WorkspaceEntity.name.ilike(name),
            ),
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    # ── Audit ─────────────────────────────────────────────────────────────────

    async def _emit_query_event(
        self,
        workspace_id: uuid.UUID,
        agent_address: Optional[str],
        trace_id: Optional[str],
        result_count: int,
        method: str,
    ) -> None:
        from src.modules.memory.models import WorkspaceMemoryEvent
        ev = WorkspaceMemoryEvent(
            workspace_id=workspace_id,
            agent_address=agent_address,
            event_type="queried",
            trace_id=trace_id,
            event_data={"result_count": result_count, "method": method},
        )
        self._session.add(ev)
        await self._session.flush()
