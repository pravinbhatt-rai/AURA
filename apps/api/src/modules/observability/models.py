from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base, UUIDMixin

if TYPE_CHECKING:
    pass


# ── Enums ──────────────────────────────────────────────────────────────────────


class SpanKind(str, enum.Enum):
    AGENT = "agent"
    PLANNER = "planner"
    TOOL = "tool"
    MODEL = "model"
    MEMORY = "memory"
    VALIDATOR = "validator"
    OUTPUT = "output"


class SpanStatus(str, enum.Enum):
    running = "running"
    success = "success"
    error = "error"
    timeout = "timeout"


class NodeType(str, enum.Enum):
    user_input = "user_input"
    planner = "planner"
    tool = "tool"
    memory = "memory"
    model = "model"
    validator = "validator"
    output = "output"


# ── Core Tracing ───────────────────────────────────────────────────────────────


class ObsTrace(Base, UUIDMixin):
    """One trace = one complete agent execution."""

    __tablename__ = "obs_traces"

    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployments.id", ondelete="SET NULL"),
        nullable=True,
    )
    repository_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="SET NULL"),
        nullable=True,
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    agent_name: Mapped[str] = mapped_column(String(255), nullable=False)
    framework: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    root_span_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[SpanStatus] = mapped_column(
        String(20),
        nullable=False,
        server_default="running",
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    ended_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    total_output_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    total_cost_usd: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0.0")
    )
    total_tool_calls: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    total_model_calls: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tags: Mapped[dict] = mapped_column(
        JSONB(astext_type=Text()),
        nullable=False,
        server_default=text("'{}'"),
    )
    input_preview: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    output_preview: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    __table_args__ = (
        Index("ix_obs_traces_started_at", "started_at", postgresql_using="brin"),
        Index("ix_obs_traces_trace_id", "trace_id"),
        Index("ix_obs_traces_project_id", "project_id"),
        Index("ix_obs_traces_deployment_id", "deployment_id"),
    )


class ObsSpan(Base, UUIDMixin):
    """One span = one step within a trace. Immutable time-series data."""

    __tablename__ = "obs_spans"

    trace_id_ref: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="CASCADE"),
        nullable=False,
    )
    span_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    parent_span_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    kind: Mapped[SpanKind] = mapped_column(String(20), nullable=False)
    status: Mapped[SpanStatus] = mapped_column(
        String(20), nullable=False, server_default="running"
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    ended_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    output_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    cost_usd: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0.0")
    )
    model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tool_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    attributes: Mapped[dict] = mapped_column(
        JSONB(astext_type=Text()),
        nullable=False,
        server_default=text("'{}'"),
    )
    events: Mapped[list] = mapped_column(
        JSONB(astext_type=Text()),
        nullable=False,
        server_default=text("'[]'"),
    )

    __table_args__ = (
        Index("ix_obs_spans_trace_id_ref", "trace_id_ref"),
        Index("ix_obs_spans_span_id", "span_id"),
        Index("ix_obs_spans_parent_span_id", "parent_span_id"),
        Index("ix_obs_spans_kind", "kind"),
        Index("ix_obs_spans_started_at", "started_at", postgresql_using="brin"),
    )


class ObsExecutionGraphNode(Base, UUIDMixin):
    """Node in the execution graph for a trace."""

    __tablename__ = "obs_execution_graph_nodes"

    trace_id_ref: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="CASCADE"),
        nullable=False,
    )
    span_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    node_type: Mapped[NodeType] = mapped_column(String(50), nullable=False)
    label: Mapped[str] = mapped_column(String(500), nullable=False)
    sequence_order: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[SpanStatus] = mapped_column(
        String(20), nullable=False, server_default="success"
    )
    metadata_: Mapped[dict] = mapped_column(
        "metadata",
        JSONB(astext_type=Text()),
        nullable=False,
        server_default=text("'{}'"),
    )

    __table_args__ = (
        Index("ix_obs_exec_graph_nodes_trace_id_ref", "trace_id_ref"),
        UniqueConstraint(
            "trace_id_ref",
            "span_id",
            name="uq_obs_exec_graph_nodes_trace_span",
        ),
    )


class ObsExecutionGraphEdge(Base, UUIDMixin):
    """Edge connecting two graph nodes."""

    __tablename__ = "obs_execution_graph_edges"

    trace_id_ref: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_span_id: Mapped[str] = mapped_column(String(64), nullable=False)
    target_span_id: Mapped[str] = mapped_column(String(64), nullable=False)
    edge_type: Mapped[str] = mapped_column(String(50), nullable=False)
    latency_contribution_ms: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )

    __table_args__ = (
        Index("ix_obs_exec_graph_edges_trace_id_ref", "trace_id_ref"),
    )


class ObsPromptRecord(Base, UUIDMixin):
    """Every prompt sent to a model, with response."""

    __tablename__ = "obs_prompt_records"

    trace_id_ref: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="CASCADE"),
        nullable=False,
    )
    span_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_template_id: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True
    )
    prompt_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    system_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    output_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    cost_usd: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0.0")
    )
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    success: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    hallucination_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    template_variables: Mapped[dict] = mapped_column(
        JSONB(astext_type=Text()),
        nullable=False,
        server_default=text("'{}'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_obs_prompt_records_trace_id_ref", "trace_id_ref"),
        Index("ix_obs_prompt_records_span_id", "span_id"),
        Index("ix_obs_prompt_records_prompt_hash", "prompt_hash"),
        Index("ix_obs_prompt_records_model", "model"),
        Index(
            "ix_obs_prompt_records_created_at",
            "created_at",
            postgresql_using="brin",
        ),
    )


class ObsModelInvocation(Base, UUIDMixin):
    """Every individual LLM API call."""

    __tablename__ = "obs_model_invocations"

    trace_id_ref: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="CASCADE"),
        nullable=False,
    )
    span_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    output_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    cached_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    cost_usd: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0.0")
    )
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    success: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    error_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    retry_attempt: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    is_fallback: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    finish_reason: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_obs_model_invocations_trace_id_ref", "trace_id_ref"),
        Index("ix_obs_model_invocations_span_id", "span_id"),
        Index("ix_obs_model_invocations_model", "model"),
        Index("ix_obs_model_invocations_provider", "provider"),
        Index("ix_obs_model_invocations_success", "success"),
        Index(
            "ix_obs_model_invocations_created_at",
            "created_at",
            postgresql_using="brin",
        ),
    )


class ObsToolExecution(Base, UUIDMixin):
    """Every tool call made by an agent."""

    __tablename__ = "obs_tool_executions"

    trace_id_ref: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="CASCADE"),
        nullable=False,
    )
    span_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tool_name: Mapped[str] = mapped_column(String(255), nullable=False)
    tool_type: Mapped[str] = mapped_column(String(50), nullable=False)
    arguments: Mapped[dict] = mapped_column(
        JSONB(astext_type=Text()),
        nullable=False,
        server_default=text("'{}'"),
    )
    result_preview: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    success: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    error_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    timed_out: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_obs_tool_executions_trace_id_ref", "trace_id_ref"),
        Index("ix_obs_tool_executions_tool_name", "tool_name"),
        Index("ix_obs_tool_executions_success", "success"),
        Index(
            "ix_obs_tool_executions_created_at",
            "created_at",
            postgresql_using="brin",
        ),
    )


class ObsMemoryRetrieval(Base, UUIDMixin):
    """Every RAG/memory retrieval."""

    __tablename__ = "obs_memory_retrievals"

    trace_id_ref: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="CASCADE"),
        nullable=False,
    )
    span_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    query_text: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    query_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    results_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    top_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    success: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    cache_hit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    collection_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_obs_memory_retrievals_trace_id_ref", "trace_id_ref"),
        Index(
            "ix_obs_memory_retrievals_created_at",
            "created_at",
            postgresql_using="brin",
        ),
    )


class ObsTokenRecord(Base, UUIDMixin):
    """Token accounting — aggregated per trace for fast queries."""

    __tablename__ = "obs_token_records"

    trace_id_ref: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    output_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    cached_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    tool_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    reasoning_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    total_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    total_cost_usd: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0.0")
    )
    model_breakdown: Mapped[dict] = mapped_column(
        JSONB(astext_type=Text()),
        nullable=False,
        server_default=text("'{}'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_obs_token_records_project_id", "project_id"),
        Index("ix_obs_token_records_deployment_id", "deployment_id"),
        Index("ix_obs_token_records_user_id", "user_id"),
        Index("ix_obs_token_records_date", "date"),
        Index(
            "ix_obs_token_records_created_at",
            "created_at",
            postgresql_using="brin",
        ),
    )


class ObsHallucinationEvent(Base, UUIDMixin):
    """Detected hallucination incidents."""

    __tablename__ = "obs_hallucination_events"

    trace_id_ref: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="CASCADE"),
        nullable=False,
    )
    prompt_record_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_prompt_records.id", ondelete="SET NULL"),
        nullable=True,
    )
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    hallucination_type: Mapped[str] = mapped_column(String(100), nullable=False)
    affected_model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    affected_prompt_hash: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True
    )
    evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    root_cause: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    auto_detected: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_obs_hallucination_events_trace_id_ref", "trace_id_ref"),
        Index(
            "ix_obs_hallucination_events_created_at",
            "created_at",
            postgresql_using="brin",
        ),
    )


class ObsErrorEvent(Base, UUIDMixin):
    """All errors across the execution."""

    __tablename__ = "obs_error_events"

    trace_id_ref: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="CASCADE"),
        nullable=False,
    )
    span_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_type: Mapped[str] = mapped_column(String(100), nullable=False)
    error_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    stack_trace: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    component: Mapped[str] = mapped_column(String(255), nullable=False)
    is_recovered: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    recovery_strategy: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_obs_error_events_trace_id_ref", "trace_id_ref"),
        Index("ix_obs_error_events_error_type", "error_type"),
        Index(
            "ix_obs_error_events_created_at",
            "created_at",
            postgresql_using="brin",
        ),
    )


class ObsOptimizationSignal(Base, UUIDMixin):
    """Auto-detected optimization opportunities from execution data."""

    __tablename__ = "obs_optimization_signals"

    trace_id_ref: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("obs_traces.id", ondelete="SET NULL"),
        nullable=True,
    )
    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    signal_type: Mapped[str] = mapped_column(String(100), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    affected_component: Mapped[str] = mapped_column(String(255), nullable=False)
    current_value: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    recommended_value: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    estimated_savings_percent: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    confidence: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0.7")
    )
    is_actioned: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_obs_optimization_signals_deployment_id", "deployment_id"),
        Index("ix_obs_optimization_signals_project_id", "project_id"),
        Index("ix_obs_optimization_signals_signal_type", "signal_type"),
        Index(
            "ix_obs_optimization_signals_created_at",
            "created_at",
            postgresql_using="brin",
        ),
    )


class ObsMetricsHourly(Base, UUIDMixin):
    """Pre-aggregated hourly metrics for fast dashboard queries."""

    __tablename__ = "obs_metrics_hourly"

    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    hour: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    dimension: Mapped[str] = mapped_column(String(50), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    metadata_: Mapped[dict] = mapped_column(
        "metadata",
        JSONB(astext_type=Text()),
        nullable=False,
        server_default=text("'{}'"),
    )

    __table_args__ = (
        Index("ix_obs_metrics_hourly_project_id", "project_id"),
        Index("ix_obs_metrics_hourly_deployment_id", "deployment_id"),
        Index("ix_obs_metrics_hourly_hour", "hour"),
        Index("ix_obs_metrics_hourly_dimension", "dimension"),
        UniqueConstraint(
            "project_id",
            "deployment_id",
            "hour",
            "dimension",
            "metric_name",
            name="uq_obs_metrics_hourly",
        ),
    )


class ObsMetricsDaily(Base, UUIDMixin):
    """Pre-aggregated daily metrics."""

    __tablename__ = "obs_metrics_daily"

    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    dimension: Mapped[str] = mapped_column(String(50), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    p50_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    p95_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    p99_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    metadata_: Mapped[dict] = mapped_column(
        "metadata",
        JSONB(astext_type=Text()),
        nullable=False,
        server_default=text("'{}'"),
    )

    __table_args__ = (
        Index("ix_obs_metrics_daily_project_id", "project_id"),
        Index("ix_obs_metrics_daily_deployment_id", "deployment_id"),
        Index("ix_obs_metrics_daily_date", "date"),
        UniqueConstraint(
            "project_id",
            "deployment_id",
            "date",
            "dimension",
            "metric_name",
            name="uq_obs_metrics_daily",
        ),
    )
