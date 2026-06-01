from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


# ── Workspace ─────────────────────────────────────────────────────────────────

class CreateWorkspaceRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=100, pattern=r'^[a-z0-9_-]+$')
    description: Optional[str] = None
    workspace_type: Optional[str] = None
    industry: Optional[str] = None
    project_id: Optional[uuid.UUID] = None


class WorkspaceResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str]
    workspace_type: Optional[str]
    industry: Optional[str]
    is_active: bool
    total_memory_objects: int
    total_entities: int
    total_relationships: int
    total_agents: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Write requests ────────────────────────────────────────────────────────────

class WriteMemoryRequest(BaseModel):
    workspace_id: uuid.UUID
    memory_type: str
    title: str = Field(..., min_length=1, max_length=512)
    content: dict = Field(default_factory=dict)
    body: Optional[str] = None
    summary: Optional[str] = None
    tags: Optional[list[str]] = None
    confidence: float = Field(1.0, ge=0.0, le=1.0)
    importance: int = Field(5, ge=1, le=10)
    source_type: str = "agent_inference"
    source_ref: Optional[str] = None
    agent_address: Optional[str] = None
    trace_id: Optional[str] = None


class UpdateMemoryRequest(BaseModel):
    title: Optional[str] = None
    content: Optional[dict] = None
    body: Optional[str] = None
    summary: Optional[str] = None
    tags: Optional[list[str]] = None
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    importance: Optional[int] = Field(None, ge=1, le=10)
    status: Optional[str] = None
    agent_address: Optional[str] = None
    trace_id: Optional[str] = None


class LinkMemoryRequest(BaseModel):
    workspace_id: uuid.UUID
    source_id: uuid.UUID
    target_id: uuid.UUID
    edge_type: str
    source_type: str = "memory"
    target_type: str = "memory"
    label: Optional[str] = None
    weight: float = 1.0
    agent_address: Optional[str] = None


class QueryRequest(BaseModel):
    workspace_id: uuid.UUID
    memory_type: Optional[str] = None
    search_text: Optional[str] = None
    tags: Optional[list[str]] = None
    min_confidence: float = 0.0
    min_importance: int = 0
    limit: int = Field(20, ge=1, le=100)
    use_graph: bool = False
    seed_memory_id: Optional[uuid.UUID] = None
    requesting_agent: Optional[str] = None


# ── Read responses ────────────────────────────────────────────────────────────

class MemoryObjectResponse(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    memory_type: str
    title: str
    status: str
    content: dict
    body: Optional[str]
    summary: Optional[str]
    tags: Optional[list]
    confidence: float
    importance: int
    version: int
    created_by_agent: Optional[str]
    source_type: Optional[str]
    trace_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class QueryResponse(BaseModel):
    objects: list[MemoryObjectResponse]
    total: int
    retrieval_method: str
    latency_ms: float


class TaskResponse(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    priority: int
    assigned_to_agent: Optional[str]
    created_by_agent: Optional[str]
    input_data: Optional[dict]
    output_data: Optional[dict]
    due_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class GoalResponse(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    goal_type: str
    target_metric: Optional[str]
    target_value: Optional[float]
    current_value: Optional[float]
    progress_percent: Optional[float]
    deadline_at: Optional[datetime]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class DecisionResponse(BaseModel):
    id: uuid.UUID
    title: str
    decision: str
    reasoning: Optional[str]
    confidence: float
    decided_by_agent: Optional[str]
    decided_at: datetime
    model_config = ConfigDict(from_attributes=True)


class RelationshipResponse(BaseModel):
    id: uuid.UUID
    source_id: uuid.UUID
    source_type: str
    target_id: uuid.UUID
    target_type: str
    edge_type: str
    label: Optional[str]
    weight: float
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class VersionResponse(BaseModel):
    id: uuid.UUID
    version: int
    change_summary: Optional[str]
    changed_by_agent: Optional[str]
    diff: Optional[dict]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class MemoryGraphResponse(BaseModel):
    seed_id: uuid.UUID
    edges: list[RelationshipResponse]
    neighbour_count: int
