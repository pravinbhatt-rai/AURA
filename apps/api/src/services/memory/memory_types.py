"""
Memory type definitions, enums, and the MemoryObject dataclass.

Every object in the workspace memory system is a MemoryObject,
discriminated by memory_type. Content is type-specific JSONB.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


class MemoryType(str, Enum):
    KNOWLEDGE = "knowledge"
    TASK = "task"
    DECISION = "decision"
    GOAL = "goal"
    DOCUMENT = "document"
    CONVERSATION = "conversation"
    ARTIFACT = "artifact"
    AGENT_OBSERVATION = "agent_observation"
    ENTITY = "entity"
    FACT = "fact"


class MemoryStatus(str, Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    DRAFT = "draft"
    SUPERSEDED = "superseded"
    DELETED = "deleted"


class EdgeType(str, Enum):
    REFERENCES = "references"
    DEPENDS_ON = "depends_on"
    CREATED_BY = "created_by"
    RELATED_TO = "related_to"
    MENTIONS = "mentions"
    DERIVED_FROM = "derived_from"
    ASSIGNED_TO = "assigned_to"
    PART_OF = "part_of"
    CONTRADICTS = "contradicts"
    SUPPORTS = "supports"
    PRECEDES = "precedes"
    FOLLOWS = "follows"
    OWNS = "owns"
    TAGGED_WITH = "tagged_with"


class SourceType(str, Enum):
    AGENT_INFERENCE = "agent_inference"
    USER_INPUT = "user_input"
    IMPORT = "import"
    DERIVED = "derived"
    SYSTEM = "system"


# ── Content schemas per memory type ──────────────────────────────────────────
# These describe what goes in workspace_memory.content JSONB field.

CONTENT_SCHEMAS: dict[MemoryType, dict] = {
    MemoryType.KNOWLEDGE: {
        "fact": "string — the knowledge statement",
        "category": "string — domain category",
        "subject": "string — what this is about",
        "verified": "bool — has this been confirmed",
        "source": "string — where this came from",
    },
    MemoryType.TASK: {
        "title": "string",
        "description": "string",
        "status": "todo|in_progress|done|cancelled",
        "priority": "1-10",
        "assignee": "agent address or user id",
        "due_at": "ISO datetime",
        "input": "dict — task input data",
        "output": "dict — task result data",
    },
    MemoryType.DECISION: {
        "decision": "string — what was decided",
        "reasoning": "string — why",
        "alternatives": "list — other options considered",
        "outcome": "string — what happened as a result",
        "confidence": "0.0-1.0",
    },
    MemoryType.GOAL: {
        "goal": "string — the goal statement",
        "target_metric": "string — measurable target",
        "target_value": "number",
        "current_value": "number",
        "deadline": "ISO datetime",
        "progress_percent": "0.0-100.0",
    },
    MemoryType.DOCUMENT: {
        "document_type": "note|report|contract|policy|template",
        "content": "string — document content",
        "version": "int",
        "file_url": "string — if stored externally",
    },
    MemoryType.CONVERSATION: {
        "participants": "list of {type, address}",
        "messages": "list of {role, content, timestamp}",
        "summary": "string",
        "key_points": "list of strings",
    },
    MemoryType.ARTIFACT: {
        "artifact_type": "code|report|image|prediction|analysis",
        "content": "string — the artifact",
        "generator_agent": "string",
        "generator_model": "string",
        "quality_score": "0.0-1.0",
    },
    MemoryType.AGENT_OBSERVATION: {
        "observation": "string — what the agent observed",
        "context": "dict — situational context",
        "confidence": "0.0-1.0",
        "actionable": "bool",
        "recommended_action": "string",
    },
    MemoryType.ENTITY: {
        "entity_type": "person|place|org|event|product|concept",
        "name": "string",
        "attributes": "dict",
        "aliases": "list",
    },
    MemoryType.FACT: {
        "statement": "string",
        "subject": "string",
        "predicate": "string",
        "object": "string",
        "confidence": "0.0-1.0",
        "source": "string",
    },
}


# ── In-memory MemoryObject dataclass ─────────────────────────────────────────

@dataclass
class MemoryObject:
    """Runtime representation of a workspace memory object."""
    id: str
    workspace_id: str
    memory_type: MemoryType
    title: str
    content: dict
    status: MemoryStatus = MemoryStatus.ACTIVE
    body: Optional[str] = None
    summary: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    confidence: float = 1.0
    importance: int = 5
    source_type: Optional[str] = None
    source_ref: Optional[str] = None
    trace_id: Optional[str] = None
    created_by_agent: Optional[str] = None
    created_by_user: Optional[str] = None
    version: int = 1
    parent_id: Optional[str] = None
    extra_data: Optional[dict] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def build(
        cls,
        workspace_id: str,
        memory_type: MemoryType,
        title: str,
        content: dict,
        **kwargs: Any,
    ) -> "MemoryObject":
        return cls(
            id=str(uuid.uuid4()),
            workspace_id=workspace_id,
            memory_type=memory_type,
            title=title,
            content=content,
            created_at=datetime.now(timezone.utc).isoformat(),
            updated_at=datetime.now(timezone.utc).isoformat(),
            **kwargs,
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "memory_type": self.memory_type.value,
            "title": self.title,
            "content": self.content,
            "status": self.status.value,
            "body": self.body,
            "summary": self.summary,
            "tags": self.tags,
            "confidence": self.confidence,
            "importance": self.importance,
            "source_type": self.source_type,
            "source_ref": self.source_ref,
            "trace_id": self.trace_id,
            "created_by_agent": self.created_by_agent,
            "version": self.version,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class MemoryEdge:
    """Runtime representation of a relationship in the memory graph."""
    id: Optional[str]
    workspace_id: str
    source_id: str
    source_type: str
    target_id: str
    target_type: str
    edge_type: EdgeType
    label: Optional[str] = None
    weight: float = 1.0
    created_by_agent: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "edge_type": self.edge_type.value,
            "label": self.label,
            "weight": self.weight,
        }


@dataclass
class MemoryQueryResult:
    """Result from a memory query."""
    objects: list[MemoryObject] = field(default_factory=list)
    total: int = 0
    retrieval_method: str = "structured"   # structured | graph | fts | semantic
    latency_ms: float = 0.0
    query_explanation: Optional[str] = None
