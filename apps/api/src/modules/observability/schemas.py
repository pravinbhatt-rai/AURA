from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.modules.observability.models import SpanKind, SpanStatus


# ── Ingestion ──────────────────────────────────────────────────────────────────


class SpanIngestRequest(BaseModel):
    trace_id: str
    span_id: str
    parent_span_id: Optional[str] = None
    name: str
    kind: SpanKind
    started_at: datetime
    ended_at: Optional[datetime] = None
    status: SpanStatus = SpanStatus.running
    attributes: dict = {}
    events: list[dict] = []
    # Convenience fields (derive from attributes if present)
    model: Optional[str] = None
    tool_name: Optional[str] = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    error_message: Optional[str] = None


class TraceIngestRequest(BaseModel):
    agent_name: str
    framework: Optional[str] = None
    deployment_id: Optional[UUID] = None
    repository_id: Optional[UUID] = None
    project_id: Optional[UUID] = None
    user_id: Optional[UUID] = None
    tags: dict = {}
    input_preview: Optional[str] = None


class OTLPSpanBatch(BaseModel):
    resource_spans: list[dict]  # raw OTLP JSON — parsed server-side


# ── Query responses ────────────────────────────────────────────────────────────


class TraceListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    trace_id: str
    agent_name: str
    framework: Optional[str]
    status: SpanStatus
    started_at: datetime
    duration_ms: Optional[float]
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    total_tool_calls: int
    total_model_calls: int
    error_message: Optional[str]
    tags: dict


class SpanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    span_id: str
    parent_span_id: Optional[str]
    name: str
    kind: SpanKind
    status: SpanStatus
    started_at: datetime
    duration_ms: Optional[float]
    input_tokens: int
    output_tokens: int
    cost_usd: float
    model: Optional[str]
    tool_name: Optional[str]
    error_message: Optional[str]
    attributes: dict


class ExecutionGraphResponse(BaseModel):
    trace_id: str
    nodes: list[dict]
    edges: list[dict]
    total_duration_ms: Optional[float]
    bottleneck_span_id: Optional[str]


# ── Dashboard aggregates ───────────────────────────────────────────────────────


class CostSummaryResponse(BaseModel):
    period: str
    total_cost_usd: float
    cost_by_model: dict[str, float]
    cost_by_deployment: dict[str, float]
    avg_cost_per_request: float
    trend_percent: float


class TokenSummaryResponse(BaseModel):
    period: str
    total_tokens: int
    input_tokens: int
    output_tokens: int
    cached_tokens: int
    token_by_model: dict[str, int]
    avg_tokens_per_request: float


class HallucinationSummaryResponse(BaseModel):
    period: str
    total_incidents: int
    by_severity: dict[str, int]
    by_model: dict[str, int]
    overall_rate: float
    trend_percent: float
