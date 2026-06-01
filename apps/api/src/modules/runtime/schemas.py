from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


# ── Request schemas ───────────────────────────────────────────────────────────

class CreateRuntimeRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    github_url: Optional[str] = Field(None, description="GitHub repository URL to clone and run")
    repository_id: Optional[uuid.UUID] = Field(None, description="Existing Aura repository ID")
    project_id: uuid.UUID
    entrypoint: Optional[str] = Field(None, description="Override detected entrypoint")
    agent_class: Optional[str] = None
    environment_vars: Optional[dict[str, str]] = None
    runtime_config: Optional[dict] = None


class UpdateRuntimeRequest(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    environment_vars: Optional[dict[str, str]] = None
    runtime_config: Optional[dict] = None


class ExecuteRequest(BaseModel):
    input: dict = Field(default_factory=dict, description="Input data for the agent")
    timeout: float = Field(300.0, ge=1.0, le=3600.0, description="Max execution seconds")
    session_id: Optional[uuid.UUID] = None


class StreamExecuteRequest(BaseModel):
    input: dict = Field(default_factory=dict)
    session_id: Optional[uuid.UUID] = None


# ── Response schemas ──────────────────────────────────────────────────────────

class CapabilityResponse(BaseModel):
    capability: str
    confidence: float

    model_config = ConfigDict(from_attributes=True)


class RuntimeResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str]
    github_url: Optional[str]
    framework: Optional[str]
    status: str
    entrypoint: Optional[str]
    agent_class: Optional[str]
    detected_agents: Optional[list]
    detected_tools: Optional[list]
    detected_models: Optional[list]
    container_image: Optional[str]
    endpoint_url: Optional[str]
    is_healthy: Optional[bool]
    total_executions: int
    total_cost_usd: float
    started_at: Optional[datetime]
    created_at: datetime
    capabilities: list[CapabilityResponse] = []

    model_config = ConfigDict(from_attributes=True)


class SessionResponse(BaseModel):
    id: uuid.UUID
    runtime_id: uuid.UUID
    status: str
    input_data: Optional[dict]
    output_data: Optional[dict]
    duration_ms: Optional[float]
    total_cost_usd: float
    total_tokens: int
    error_message: Optional[str]
    started_at: Optional[datetime]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ExecutionResponse(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    trace_id: Optional[str]
    status: str
    step_name: Optional[str]
    tool_calls: Optional[list]
    model_calls: Optional[list]
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: Optional[float]
    error_message: Optional[str]
    started_at: Optional[datetime]
    ended_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)


class EventResponse(BaseModel):
    id: uuid.UUID
    event_type: str
    event_name: Optional[str]
    model_name: Optional[str]
    tool_name: Optional[str]
    input_tokens: Optional[int]
    output_tokens: Optional[int]
    cost_usd: Optional[float]
    latency_ms: Optional[float]
    is_error: bool
    occurred_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HealthResponse(BaseModel):
    runtime_id: uuid.UUID
    is_healthy: bool
    response_time_ms: float
    message: str
    checked_at: Optional[datetime] = None


class ExecuteResponse(BaseModel):
    session_id: str
    output: str
    tool_calls: int
    model_calls: int
    total_tokens: int
    cost_usd: float
    latency_ms: float
    error: Optional[str]
    trace_id: str


class AnalyzeResponse(BaseModel):
    runtime_id: uuid.UUID
    framework: str
    confidence: float
    entrypoint: Optional[str]
    detected_agents: list[str]
    detected_tools: list[str]
    detected_models: list[str]
    capabilities: list[str]
    signals: list[str]


class ArtifactResponse(BaseModel):
    artifact_type: str
    filename: str
    content: Optional[str]
    size_bytes: Optional[int]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
