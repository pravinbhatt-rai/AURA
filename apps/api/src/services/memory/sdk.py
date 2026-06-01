"""
Workspace Memory SDK — the only interface agents should use.

Agents never query the database directly. All memory access goes through here.

Usage:
    mem = WorkspaceMemory(session, workspace_id="...", agent_address="agent://clinic/voice")

    # Create knowledge
    obj = await mem.create(
        type=MemoryType.KNOWLEDGE,
        title="Dr. Smith availability",
        content={"fact": "Dr. Smith is available Mon-Fri 9am-5pm", "category": "schedule"},
    )

    # Create a task
    task = await mem.create(
        type=MemoryType.TASK,
        title="Book appointment for John Doe",
        content={"status": "todo", "assignee": "agent://clinic/scheduler", "priority": 8},
    )

    # Link them
    await mem.link(task.id, obj.id, EdgeType.REFERENCES)

    # Query
    results = await mem.query(search_text="Dr. Smith", memory_type=MemoryType.KNOWLEDGE)

    # Search tasks assigned to me
    my_tasks = await mem.get_tasks(assigned_to_agent="agent://clinic/scheduler")
"""
from __future__ import annotations

import uuid
from typing import Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from .memory_types import EdgeType, MemoryObject, MemoryQueryResult, MemoryStatus, MemoryType
from .writer import MemoryWriter
from .retrieval import MemoryRetrieval

logger = structlog.get_logger(__name__)


class WorkspaceMemory:
    """
    High-level SDK for workspace memory operations.
    Single entry point for all agent memory access.
    """

    def __init__(
        self,
        session: AsyncSession,
        workspace_id: uuid.UUID,
        *,
        agent_address: Optional[str] = None,
        user_id: Optional[uuid.UUID] = None,
        trace_id: Optional[str] = None,
    ) -> None:
        self._session = session
        self.workspace_id = workspace_id
        self.agent_address = agent_address
        self.user_id = user_id
        self.trace_id = trace_id
        self._writer = MemoryWriter(session)
        self._retrieval = MemoryRetrieval(session)

    # ── Write operations ──────────────────────────────────────────────────────

    async def create(
        self,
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
    ):
        """Create a new memory object in the workspace."""
        return await self._writer.create(
            workspace_id=self.workspace_id,
            memory_type=memory_type,
            title=title,
            content=content,
            body=body,
            summary=summary,
            tags=tags,
            confidence=confidence,
            importance=importance,
            source_type=source_type,
            source_ref=source_ref,
            created_by_agent=self.agent_address,
            created_by_user=self.user_id,
            trace_id=self.trace_id,
        )

    async def update(
        self,
        memory_id: uuid.UUID,
        *,
        title: Optional[str] = None,
        content: Optional[dict] = None,
        body: Optional[str] = None,
        summary: Optional[str] = None,
        tags: Optional[list[str]] = None,
        confidence: Optional[float] = None,
        importance: Optional[int] = None,
        status: Optional[MemoryStatus] = None,
    ):
        """Update an existing memory object."""
        return await self._writer.update(
            memory_id=memory_id,
            workspace_id=self.workspace_id,
            title=title,
            content=content,
            body=body,
            summary=summary,
            tags=tags,
            confidence=confidence,
            importance=importance,
            status=status,
            changed_by_agent=self.agent_address,
            trace_id=self.trace_id,
        )

    async def link(
        self,
        source_id: uuid.UUID,
        target_id: uuid.UUID,
        edge_type: EdgeType,
        *,
        source_type: str = "memory",
        target_type: str = "memory",
        label: Optional[str] = None,
        weight: float = 1.0,
    ):
        """Create a relationship between two memory objects."""
        return await self._writer.link(
            workspace_id=self.workspace_id,
            source_id=source_id,
            source_type=source_type,
            target_id=target_id,
            target_type=target_type,
            edge_type=edge_type,
            label=label,
            weight=weight,
            created_by_agent=self.agent_address,
            trace_id=self.trace_id,
        )

    async def archive(self, memory_id: uuid.UUID, reason: Optional[str] = None) -> bool:
        """Archive (soft-delete) a memory object."""
        return await self._writer.archive(
            memory_id=memory_id,
            workspace_id=self.workspace_id,
            reason=reason,
            archived_by_agent=self.agent_address,
        )

    async def append_message(
        self,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
    ) -> None:
        """Append a message to a conversation memory object."""
        await self._writer.append_to_conversation(
            conversation_memory_id=conversation_id,
            workspace_id=self.workspace_id,
            role=role,
            content=content,
            agent_address=self.agent_address,
        )

    # ── Read operations ───────────────────────────────────────────────────────

    async def query(
        self,
        *,
        memory_type: Optional[MemoryType] = None,
        search_text: Optional[str] = None,
        tags: Optional[list[str]] = None,
        min_confidence: float = 0.0,
        min_importance: int = 0,
        limit: int = 20,
        use_graph: bool = False,
        seed_memory_id: Optional[uuid.UUID] = None,
    ) -> MemoryQueryResult:
        """
        Query workspace memory using hybrid retrieval.
        Automatically selects the best retrieval strategy.
        """
        return await self._retrieval.query(
            workspace_id=self.workspace_id,
            memory_type=memory_type,
            search_text=search_text,
            tags=tags,
            min_confidence=min_confidence,
            min_importance=min_importance,
            limit=limit,
            use_graph=use_graph,
            seed_memory_id=seed_memory_id,
            requesting_agent=self.agent_address,
            trace_id=self.trace_id,
        )

    async def search(self, query: str, memory_type: Optional[MemoryType] = None, limit: int = 10) -> MemoryQueryResult:
        """Text search across workspace memory."""
        return await self.query(search_text=query, memory_type=memory_type, limit=limit)

    async def get(self, memory_id: uuid.UUID):
        """Get a specific memory object by ID."""
        return await self._retrieval.get_by_id(memory_id, self.workspace_id)

    async def get_tasks(
        self,
        status: Optional[str] = None,
        assigned_to_agent: Optional[str] = None,
        limit: int = 50,
    ) -> list:
        """Get tasks, optionally filtered by status or assignee."""
        return await self._retrieval.get_tasks(
            workspace_id=self.workspace_id,
            status=status,
            assigned_to_agent=assigned_to_agent,
            limit=limit,
        )

    async def get_goals(self, status: str = "active") -> list:
        """Get workspace goals."""
        return await self._retrieval.get_goals(self.workspace_id, status)

    async def get_decisions(self, limit: int = 20) -> list:
        """Get recent decisions."""
        return await self._retrieval.get_decisions(self.workspace_id, limit)

    async def get_graph(
        self,
        seed_memory_id: uuid.UUID,
        edge_types: Optional[list[str]] = None,
        max_depth: int = 2,
    ) -> list:
        """Explore the memory graph from a seed node."""
        return await self._retrieval.get_graph_neighbours(
            workspace_id=self.workspace_id,
            memory_id=seed_memory_id,
            edge_types=edge_types,
        )

    async def get_history(self, memory_id: uuid.UUID) -> list:
        """Get version history for a memory object."""
        return await self._retrieval.get_versions(memory_id)

    async def find_entity(self, entity_type: str, name: str):
        """Find a named entity in the workspace."""
        return await self._retrieval.get_entity(self.workspace_id, entity_type, name)

    # ── Convenience builders ──────────────────────────────────────────────────

    async def remember_fact(
        self,
        fact: str,
        category: str = "general",
        subject: Optional[str] = None,
        confidence: float = 1.0,
        tags: Optional[list[str]] = None,
    ):
        """Shortcut: create a KNOWLEDGE/FACT memory."""
        return await self.create(
            memory_type=MemoryType.KNOWLEDGE,
            title=fact[:80],
            content={"fact": fact, "category": category, "subject": subject, "verified": True},
            tags=tags or [],
            confidence=confidence,
            importance=6,
        )

    async def create_task(
        self,
        title: str,
        assignee_agent: Optional[str] = None,
        priority: int = 5,
        description: Optional[str] = None,
        input_data: Optional[dict] = None,
        tags: Optional[list[str]] = None,
    ):
        """Shortcut: create a TASK memory."""
        return await self.create(
            memory_type=MemoryType.TASK,
            title=title,
            content={
                "title": title,
                "description": description,
                "status": "todo",
                "priority": priority,
                "assignee": assignee_agent,
                "input": input_data,
                "tags": tags,
            },
            importance=priority,
            tags=tags or [],
        )

    async def record_decision(
        self,
        title: str,
        decision: str,
        reasoning: Optional[str] = None,
        confidence: float = 1.0,
        alternatives: Optional[list[str]] = None,
    ):
        """Shortcut: record a DECISION memory."""
        return await self.create(
            memory_type=MemoryType.DECISION,
            title=title,
            content={
                "title": title,
                "decision": decision,
                "reasoning": reasoning,
                "alternatives": alternatives,
                "confidence": confidence,
            },
            confidence=confidence,
            importance=7,
        )

    async def observe(
        self,
        observation: str,
        context: Optional[dict] = None,
        confidence: float = 0.8,
        actionable: bool = False,
        recommended_action: Optional[str] = None,
    ):
        """Shortcut: store an AGENT_OBSERVATION memory."""
        return await self.create(
            memory_type=MemoryType.AGENT_OBSERVATION,
            title=observation[:80],
            content={
                "observation": observation,
                "context": context,
                "confidence": confidence,
                "actionable": actionable,
                "recommended_action": recommended_action,
            },
            confidence=confidence,
            importance=5 if not actionable else 8,
        )
