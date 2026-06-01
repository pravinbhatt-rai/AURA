from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class ExtractRequest(BaseModel):
    repository_id: uuid.UUID
    repo_path: str = Field(..., description="Local filesystem path to the cloned repository")
    async_run: bool = Field(True, description="Run in background Celery task")


class SimilarityRequest(BaseModel):
    repository_id: uuid.UUID
    top_k: int = Field(10, ge=1, le=50)
    min_similarity: float = Field(0.3, ge=0.0, le=1.0)


class EvidenceItem(BaseModel):
    signal_type: str
    signal_value: str
    source_file: str
    source_line: int = 0
    source_symbol: str = ""
    weight: float = 0.0


class CapabilityResponse(BaseModel):
    capability_name: str
    category: str
    confidence: float
    evidence_count: int
    evidence: list[dict] = []
    display_name: Optional[str] = None
    parent: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class SkillResponse(BaseModel):
    skill_name: str
    parent_capability: Optional[str]
    confidence: float
    evidence: list[dict] = []

    model_config = ConfigDict(from_attributes=True)


class WorkflowResponse(BaseModel):
    workflow_name: str
    workflow_type: str
    entry_point: Optional[str]
    steps: Optional[list] = []
    agents_involved: Optional[list] = []
    tools_used: Optional[list] = []
    has_cycles: bool
    confidence: float

    model_config = ConfigDict(from_attributes=True)


class RoleResponse(BaseModel):
    role_name: str
    role_type: str
    agent_class: Optional[str]
    source_file: Optional[str]
    confidence: float

    model_config = ConfigDict(from_attributes=True)


class FingerprintResponse(BaseModel):
    repository_id: uuid.UUID
    fingerprint_hash: Optional[str]
    primary_domain: Optional[str]
    secondary_domains: Optional[list] = []
    capability_vector: Optional[dict] = {}
    skill_vector: Optional[dict] = {}
    tool_vector: Optional[dict] = {}
    model_vector: Optional[dict] = {}
    complexity_score: Optional[float]
    coverage_score: Optional[float]
    similarity_group: Optional[str]

    model_config = ConfigDict(from_attributes=True)


class ExtractionRunResponse(BaseModel):
    id: uuid.UUID
    repository_id: uuid.UUID
    status: str
    files_analyzed: int
    signals_found: int
    capabilities_found: int
    skills_found: int
    duration_ms: Optional[float]
    error_message: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FullExtractionResponse(BaseModel):
    run_id: str
    repository_id: str
    primary_domain: Optional[str]
    capabilities: list[dict]
    skills: list[dict]
    workflows: list[dict]
    roles: list[dict]
    tools: list[dict]
    models: list[dict]
    memory_systems: list[dict]
    fingerprint: Optional[dict]
    files_analyzed: int
    signals_found: int
    duration_ms: float
    error: Optional[str] = None


class SimilarRepoResponse(BaseModel):
    repository_id: str
    similarity_score: float
    primary_domain: Optional[str]
    fingerprint_hash: Optional[str]
    shared_capabilities: list[str] = []


class TaxonomyNodeResponse(BaseModel):
    name: str
    display_name: str
    category: str
    parent: Optional[str]
    description: Optional[str]
    occurrence_count: int
    confidence_base: float

    model_config = ConfigDict(from_attributes=True)
