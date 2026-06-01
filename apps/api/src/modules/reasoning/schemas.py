from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


# ─── Tree ─────────────────────────────────────────────────────────────────────


class TreeNodeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    node_type: str
    name: str
    qualified_name: str
    file_path: Optional[str]
    depth: int
    architecture_role: Optional[str]
    attributes: dict[str, Any]


class NodeIndexSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    summary: str
    purpose: Optional[str]
    key_concepts: list[Any]
    complexity_score: float
    confidence_score: float


class TreeNodeDetail(TreeNodeResponse):
    children: list[TreeNodeResponse] = []
    node_index: Optional[NodeIndexSummary] = None


# ─── Reasoning ────────────────────────────────────────────────────────────────


class ReasonRequest(BaseModel):
    question: str
    repository_id: uuid.UUID
    max_depth: int = 3


class ReasonResponse(BaseModel):
    question: str
    intent: str
    answer: str
    evidence: list[dict]
    confidence: float
    latency_ms: float


# ─── Memory ───────────────────────────────────────────────────────────────────


class MemoryEntry(BaseModel):
    key: str
    content: str
    layer: str
    source: str
    importance: int = 5


class MemoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: uuid.UUID
    layer: str
    key: str
    content: str
    source: str
    confidence: float
    importance: int
    expires_at: Optional[datetime]
    tags: list[Any]
    created_at: datetime
    updated_at: datetime


# ─── Skill ────────────────────────────────────────────────────────────────────


class SkillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    category: str
    description: str
    canonical_implementation: str
    frameworks: list[Any]
    required_tools: list[Any]
    required_models: list[Any]
    success_rate: float
    avg_complexity: float
    occurrence_count: int
    confidence: float
    is_composable: bool
    tags: list[Any]
    created_at: datetime
    updated_at: datetime
    version_count: int = 0


# ─── Graph ────────────────────────────────────────────────────────────────────


class GraphViewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    view_type: str
    nodes: list[dict]
    edges: list[dict]
    node_count: int
    edge_count: int


# ─── Architecture ─────────────────────────────────────────────────────────────


class ArchitectureMetricsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: uuid.UUID
    total_nodes: int
    total_edges: int
    max_depth: int
    avg_fan_out: float
    circular_deps_count: int
    dead_code_count: int
    god_class_count: int
    complexity_score: float
    maintainability_score: float
    architecture_smells: list[Any]
    bottlenecks: list[Any]
    computed_at: datetime


# ─── Agent Package ────────────────────────────────────────────────────────────


class AgentPackageSchema(BaseModel):
    name: str
    version: str
    runtime: dict  # {python: "3.12"}
    permissions: list[str]
    memory: Optional[dict] = None
    required_env_vars: list[str] = []


class AgentPackageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: Optional[uuid.UUID]
    project_id: Optional[uuid.UUID]
    name: str
    version: str
    runtime_python: str
    permissions: list[Any]
    memory_type: Optional[str]
    required_env_vars: list[Any]
    skill_refs: list[Any]
    manifest: dict[str, Any]
    is_valid: bool
    validation_errors: list[Any]
    created_at: datetime
    updated_at: datetime


# ─── Snapshot ─────────────────────────────────────────────────────────────────


class SnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: uuid.UUID
    snapshot_type: str
    analysis_score: Optional[float]
    evaluation_score: Optional[float]
    optimization_score: Optional[float]
    commit_sha: Optional[str]
    taken_at: datetime
    notes: Optional[str]
