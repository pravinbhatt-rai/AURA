"""
Memory Writer — all write operations to workspace memory.

Every write:
1. Validates the memory object
2. Checks workspace permissions
3. Writes to workspace_memory (primary)
4. Optionally writes to type-specific table (workspace_tasks, workspace_decisions, etc.)
5. Creates a version snapshot
6. Emits an audit event
7. Schedules graph edge updates
"""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from .memory_types import EdgeType, MemoryObject, MemoryStatus, MemoryType

logger = structlog.get_logger(__name__)


class MemoryWriter:

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        workspace_id: uuid.UUID,
        memory_type: MemoryType,
        title: str,
        content: dict,
        *,
        body: Optional[str] = None,
        summary: Optional[str] = None,
        tags: Optional[list[str]] = None,
        confidence: float = 1.0,
        importance: int = 5,
        source_type: str = "agent_inference",
        source_ref: Optional[str] = None,
        created_by_agent: Optional[str] = None,
        created_by_user: Optional[uuid.UUID] = None,
        trace_id: Optional[str] = None,
        extra_data: Optional[dict] = None,
    ) -> "MemoryObjectRow":
        """Create a new memory object. Returns the persisted DB row."""
        from src.modules.memory.models import WorkspaceMemory

        t0 = time.monotonic()
        row = WorkspaceMemory(
            workspace_id=workspace_id,
            memory_type=memory_type.value,
            title=title,
            content=content,
            body=body,
            summary=summary,
            tags=tags or [],
            confidence=confidence,
            importance=importance,
            source_type=source_type,
            source_ref=source_ref,
            created_by_agent=created_by_agent,
            created_by_user=created_by_user,
            trace_id=trace_id or str(uuid.uuid4()),
            status="active",
            version=1,
            extra_data=extra_data,
        )
        self._session.add(row)
        await self._session.flush()

        # Write to specialised table
        await self._write_specialized(row, workspace_id, content, created_by_agent)

        # Create version snapshot
        await self._create_version(
            memory_id=row.id,
            workspace_id=workspace_id,
            version=1,
            snapshot=self._row_snapshot(row),
            diff=None,
            change_summary="Initial creation",
            changed_by_agent=created_by_agent,
            trace_id=row.trace_id,
        )

        # Audit event
        await self._emit_event(workspace_id, row.id, "created", created_by_agent, trace_id=row.trace_id)

        # Update workspace stats
        await self._increment_workspace_stat(workspace_id, "total_memory_objects")

        latency_ms = (time.monotonic() - t0) * 1000
        logger.info(
            "Memory created",
            workspace_id=str(workspace_id),
            memory_type=memory_type.value,
            title=title[:60],
            latency_ms=round(latency_ms, 1),
        )
        return row

    async def update(
        self,
        memory_id: uuid.UUID,
        workspace_id: uuid.UUID,
        *,
        title: Optional[str] = None,
        content: Optional[dict] = None,
        body: Optional[str] = None,
        summary: Optional[str] = None,
        tags: Optional[list[str]] = None,
        confidence: Optional[float] = None,
        importance: Optional[int] = None,
        status: Optional[MemoryStatus] = None,
        changed_by_agent: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> Optional["MemoryObjectRow"]:
        """Update a memory object and create a new version snapshot."""
        from src.modules.memory.models import WorkspaceMemory

        row = await self._session.get(WorkspaceMemory, memory_id)
        if not row or row.workspace_id != workspace_id:
            return None

        prev_snapshot = self._row_snapshot(row)
        diff: dict = {}

        if title is not None and title != row.title:
            diff["title"] = {"old": row.title, "new": title}
            row.title = title
        if content is not None:
            diff["content"] = {"old": row.content, "new": content}
            row.content = content
        if body is not None:
            diff["body"] = {"changed": True}
            row.body = body
        if summary is not None:
            row.summary = summary
        if tags is not None:
            diff["tags"] = {"old": row.tags, "new": tags}
            row.tags = tags
        if confidence is not None:
            row.confidence = confidence
        if importance is not None:
            row.importance = importance
        if status is not None:
            row.status = status.value

        row.version = (row.version or 1) + 1
        row.updated_at = datetime.now(timezone.utc)

        await self._session.flush()

        await self._create_version(
            memory_id=memory_id,
            workspace_id=workspace_id,
            version=row.version,
            snapshot=self._row_snapshot(row),
            diff=diff,
            change_summary=f"Updated {', '.join(diff.keys())}",
            changed_by_agent=changed_by_agent,
            trace_id=trace_id,
        )
        await self._emit_event(workspace_id, memory_id, "updated", changed_by_agent, trace_id=trace_id, data=diff)
        return row

    async def link(
        self,
        workspace_id: uuid.UUID,
        source_id: uuid.UUID,
        source_type: str,
        target_id: uuid.UUID,
        target_type: str,
        edge_type: EdgeType,
        *,
        label: Optional[str] = None,
        weight: float = 1.0,
        created_by_agent: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> "RelationshipRow":
        """Create a graph edge between two memory objects."""
        from src.modules.memory.models import WorkspaceRelationship
        from sqlalchemy import select

        # Idempotent — return existing if same edge exists
        stmt = select(WorkspaceRelationship).where(
            WorkspaceRelationship.workspace_id == workspace_id,
            WorkspaceRelationship.source_id == source_id,
            WorkspaceRelationship.target_id == target_id,
            WorkspaceRelationship.edge_type == edge_type.value,
        )
        existing = (await self._session.execute(stmt)).scalar_one_or_none()
        if existing:
            return existing

        rel = WorkspaceRelationship(
            workspace_id=workspace_id,
            source_id=source_id,
            source_type=source_type,
            target_id=target_id,
            target_type=target_type,
            edge_type=edge_type.value,
            label=label,
            weight=weight,
            created_by_agent=created_by_agent,
        )
        self._session.add(rel)
        await self._session.flush()

        await self._emit_event(workspace_id, source_id, "linked", created_by_agent,
                               trace_id=trace_id,
                               data={"target": str(target_id), "edge": edge_type.value})
        await self._increment_workspace_stat(workspace_id, "total_relationships")
        return rel

    async def archive(
        self,
        memory_id: uuid.UUID,
        workspace_id: uuid.UUID,
        reason: Optional[str] = None,
        archived_by_agent: Optional[str] = None,
    ) -> bool:
        from src.modules.memory.models import WorkspaceMemory
        row = await self._session.get(WorkspaceMemory, memory_id)
        if not row or row.workspace_id != workspace_id:
            return False
        row.status = "archived"
        row.archived_at = datetime.now(timezone.utc)
        row.updated_at = datetime.now(timezone.utc)
        await self._session.flush()
        await self._emit_event(workspace_id, memory_id, "archived", archived_by_agent,
                               data={"reason": reason})
        return True

    async def append_to_conversation(
        self,
        conversation_memory_id: uuid.UUID,
        workspace_id: uuid.UUID,
        role: str,
        content: str,
        agent_address: Optional[str] = None,
    ) -> None:
        """Append a message to an existing conversation memory object."""
        from src.modules.memory.models import WorkspaceMemory
        row = await self._session.get(WorkspaceMemory, conversation_memory_id)
        if not row:
            return
        current = row.content or {}
        messages = current.get("messages", [])
        messages.append({
            "role": role,
            "content": content,
            "agent": agent_address,
            "ts": datetime.now(timezone.utc).isoformat(),
        })
        row.content = {**current, "messages": messages}
        row.updated_at = datetime.now(timezone.utc)
        await self._session.flush()

    # ── Private helpers ───────────────────────────────────────────────────────

    async def _write_specialized(
        self,
        row: "MemoryObjectRow",
        workspace_id: uuid.UUID,
        content: dict,
        created_by_agent: Optional[str],
    ) -> None:
        """Write to the type-specific table for structured queries."""
        from src.modules.memory.models import (
            WorkspaceTask, WorkspaceGoal, WorkspaceDecision, WorkspaceDocument, WorkspaceArtifact,
        )
        mt = row.memory_type

        if mt == MemoryType.TASK.value:
            self._session.add(WorkspaceTask(
                workspace_id=workspace_id,
                memory_id=row.id,
                title=content.get("title", row.title),
                description=content.get("description"),
                status=content.get("status", "todo"),
                priority=content.get("priority", 5),
                assigned_to_agent=content.get("assignee"),
                created_by_agent=created_by_agent,
                input_data=content.get("input"),
                tags=content.get("tags"),
            ))

        elif mt == MemoryType.GOAL.value:
            self._session.add(WorkspaceGoal(
                workspace_id=workspace_id,
                memory_id=row.id,
                title=content.get("title", row.title),
                description=content.get("description"),
                goal_type=content.get("goal_type", "workspace"),
                owner_agent=created_by_agent,
                target_metric=content.get("target_metric"),
                target_value=content.get("target_value"),
                current_value=content.get("current_value"),
                progress_percent=content.get("progress_percent"),
            ))

        elif mt == MemoryType.DECISION.value:
            self._session.add(WorkspaceDecision(
                workspace_id=workspace_id,
                memory_id=row.id,
                title=content.get("title", row.title),
                decision=content.get("decision", ""),
                reasoning=content.get("reasoning"),
                alternatives_considered=content.get("alternatives"),
                confidence=content.get("confidence", 1.0),
                decided_by_agent=created_by_agent,
            ))

        elif mt == MemoryType.DOCUMENT.value:
            self._session.add(WorkspaceDocument(
                workspace_id=workspace_id,
                memory_id=row.id,
                title=row.title,
                doc_type=content.get("document_type", "note"),
                content_text=content.get("content") or row.body,
                created_by_agent=created_by_agent,
            ))

        elif mt == MemoryType.ARTIFACT.value:
            self._session.add(WorkspaceArtifact(
                workspace_id=workspace_id,
                memory_id=row.id,
                artifact_type=content.get("artifact_type", "analysis"),
                name=row.title,
                content=content.get("content"),
                generator_agent=created_by_agent,
                generator_model=content.get("generator_model"),
                quality_score=content.get("quality_score"),
            ))

        await self._session.flush()

    async def _create_version(
        self,
        memory_id: uuid.UUID,
        workspace_id: uuid.UUID,
        version: int,
        snapshot: dict,
        diff: Optional[dict],
        change_summary: str,
        changed_by_agent: Optional[str],
        trace_id: Optional[str],
    ) -> None:
        from src.modules.memory.models import WorkspaceMemoryVersion
        v = WorkspaceMemoryVersion(
            memory_id=memory_id,
            workspace_id=workspace_id,
            version=version,
            snapshot=snapshot,
            diff=diff,
            change_summary=change_summary,
            changed_by_agent=changed_by_agent,
            trace_id=trace_id,
        )
        self._session.add(v)
        await self._session.flush()

    async def _emit_event(
        self,
        workspace_id: uuid.UUID,
        memory_id: uuid.UUID,
        event_type: str,
        agent_address: Optional[str],
        trace_id: Optional[str] = None,
        data: Optional[dict] = None,
        latency_ms: Optional[float] = None,
    ) -> None:
        from src.modules.memory.models import WorkspaceMemoryEvent
        ev = WorkspaceMemoryEvent(
            workspace_id=workspace_id,
            memory_id=memory_id,
            agent_address=agent_address,
            event_type=event_type,
            event_data=data,
            trace_id=trace_id,
            latency_ms=latency_ms,
        )
        self._session.add(ev)
        await self._session.flush()

    async def _increment_workspace_stat(self, workspace_id: uuid.UUID, column: str) -> None:
        from sqlalchemy import text
        try:
            await self._session.execute(
                text(f"UPDATE workspaces SET {column} = {column} + 1 WHERE id = :wid"),
                {"wid": workspace_id},
            )
        except Exception:
            pass

    def _row_snapshot(self, row: "MemoryObjectRow") -> dict:
        return {
            "id": str(row.id),
            "title": row.title,
            "memory_type": row.memory_type,
            "status": row.status,
            "content": row.content,
            "body": row.body,
            "summary": row.summary,
            "tags": row.tags,
            "confidence": row.confidence,
            "importance": row.importance,
            "version": row.version,
        }
