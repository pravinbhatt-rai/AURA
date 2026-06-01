from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from src.modules.users.models import User
    from src.modules.projects.models import Project
    from src.modules.repositories.models import Repository


# ─── Enums ────────────────────────────────────────────────────────────────────


class AnalysisStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class FindingSeverity(str, enum.Enum):
    info = "info"
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class FindingCategory(str, enum.Enum):
    architecture = "architecture"
    cost = "cost"
    performance = "performance"
    security = "security"
    reliability = "reliability"
    prompt = "prompt"
    model = "model"
    tool = "tool"
    memory = "memory"
    routing = "routing"


# ─── Models ───────────────────────────────────────────────────────────────────


class AnalysisRun(Base, UUIDMixin, TimestampMixin):
    """Represents a single analysis run against a repository."""

    __tablename__ = "analysis_runs"

    __table_args__ = (
        Index("ix_analysis_runs_repository_id", "repository_id"),
        Index("ix_analysis_runs_project_id", "project_id"),
        Index("ix_analysis_runs_status", "status"),
        Index("ix_analysis_runs_created_at", "created_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    triggered_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[AnalysisStatus] = mapped_column(
        Enum(
            "pending",
            "running",
            "completed",
            "failed",
            name="analysis_status_enum",
            create_type=False,
        ),
        nullable=False,
        default=AnalysisStatus.pending,
        server_default="pending",
        index=True,
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    error: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    analysis_version: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="1.0",
        server_default="1.0",
    )
    settings: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    overall_score: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    summary: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    findings: Mapped[list["AnalysisFinding"]] = relationship(
        "AnalysisFinding",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    scores: Mapped[list["AnalysisScore"]] = relationship(
        "AnalysisScore",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    recommendations: Mapped[list["AnalysisRecommendation"]] = relationship(
        "AnalysisRecommendation",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    cost_report: Mapped[Optional["AnalysisCostReport"]] = relationship(
        "AnalysisCostReport",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    latency_report: Mapped[Optional["AnalysisLatencyReport"]] = relationship(
        "AnalysisLatencyReport",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    prompt_report: Mapped[Optional["AnalysisPromptReport"]] = relationship(
        "AnalysisPromptReport",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    model_report: Mapped[Optional["AnalysisModelReport"]] = relationship(
        "AnalysisModelReport",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    tool_report: Mapped[Optional["AnalysisToolReport"]] = relationship(
        "AnalysisToolReport",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    memory_report: Mapped[Optional["AnalysisMemoryReport"]] = relationship(
        "AnalysisMemoryReport",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    security_report: Mapped[Optional["AnalysisSecurityReport"]] = relationship(
        "AnalysisSecurityReport",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    reliability_report: Mapped[Optional["AnalysisReliabilityReport"]] = relationship(
        "AnalysisReliabilityReport",
        back_populates="analysis_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )


class AnalysisFinding(Base, UUIDMixin, TimestampMixin):
    """A single finding produced by an analysis run."""

    __tablename__ = "analysis_findings"

    __table_args__ = (
        Index("ix_analysis_findings_run_id", "analysis_run_id"),
        Index("ix_analysis_findings_repository_id", "repository_id"),
        Index("ix_analysis_findings_category", "category"),
        Index("ix_analysis_findings_severity", "severity"),
        Index("ix_analysis_findings_run_severity", "analysis_run_id", "severity"),
        Index("ix_analysis_findings_run_category", "analysis_run_id", "category"),
    )

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category: Mapped[FindingCategory] = mapped_column(
        Enum(
            "architecture",
            "cost",
            "performance",
            "security",
            "reliability",
            "prompt",
            "model",
            "tool",
            "memory",
            "routing",
            name="finding_category_enum",
            create_type=False,
        ),
        nullable=False,
        index=True,
    )
    severity: Mapped[FindingSeverity] = mapped_column(
        Enum(
            "info",
            "low",
            "medium",
            "high",
            "critical",
            name="finding_severity_enum",
            create_type=False,
        ),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    evidence: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default="",
    )
    file_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    line_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    recommendation: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default="",
    )
    expected_improvement: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    extra_data: Mapped[Any] = mapped_column(
        "metadata",
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    is_resolved: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="findings",
        lazy="select",
    )
    recommendations: Mapped[list["AnalysisRecommendation"]] = relationship(
        "AnalysisRecommendation",
        back_populates="finding",
        lazy="select",
    )


class AnalysisScore(Base, UUIDMixin, TimestampMixin):
    """Dimensional score produced by an analysis run."""

    __tablename__ = "analysis_scores"

    __table_args__ = (
        UniqueConstraint("analysis_run_id", "dimension", name="uq_analysis_scores_run_dimension"),
    )

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dimension: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    max_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=100.0,
        server_default="100.0",
    )
    weight: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=1.0,
        server_default="1.0",
    )
    rationale: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="scores",
        lazy="select",
    )


class AnalysisRecommendation(Base, UUIDMixin, TimestampMixin):
    """An actionable recommendation derived from an analysis run."""

    __tablename__ = "analysis_recommendations"

    __table_args__ = (
        Index("ix_analysis_recommendations_run_id", "analysis_run_id"),
        Index("ix_analysis_recommendations_priority", "priority"),
    )

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    finding_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_findings.id", ondelete="SET NULL"),
        nullable=True,
    )
    priority: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )
    category: Mapped[FindingCategory] = mapped_column(
        Enum(
            "architecture",
            "cost",
            "performance",
            "security",
            "reliability",
            "prompt",
            "model",
            "tool",
            "memory",
            "routing",
            name="finding_category_enum",
            create_type=False,
        ),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    action_steps: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    expected_improvement: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default="",
    )
    effort_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="medium",
        server_default="medium",
    )
    impact_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="medium",
        server_default="medium",
    )
    estimated_cost_savings_percent: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    estimated_latency_reduction_ms: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="recommendations",
        lazy="select",
    )
    finding: Mapped[Optional["AnalysisFinding"]] = relationship(
        "AnalysisFinding",
        back_populates="recommendations",
        lazy="select",
    )


class AnalysisCostReport(Base, UUIDMixin, TimestampMixin):
    """Aggregated cost analysis report for an analysis run."""

    __tablename__ = "analysis_cost_reports"

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    estimated_cost_per_request_usd: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    estimated_cost_per_day_usd: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    estimated_cost_per_month_usd: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    estimated_cost_per_million_requests_usd: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    input_tokens_per_request: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )
    output_tokens_per_request: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )
    total_tokens_per_request: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )
    token_breakdown: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    model_breakdown: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    optimized_cost_per_request_usd: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    potential_savings_percent: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    raw_data: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="cost_report",
        lazy="select",
    )


class AnalysisLatencyReport(Base, UUIDMixin, TimestampMixin):
    """Latency analysis report for an analysis run."""

    __tablename__ = "analysis_latency_reports"

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    estimated_total_latency_ms: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    model_latency_ms: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    tool_latency_ms: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    agent_communication_latency_ms: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    parallel_execution_opportunities: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    execution_stages: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    optimized_latency_ms: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    latency_reduction_percent: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    bottlenecks: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="latency_report",
        lazy="select",
    )


class AnalysisPromptReport(Base, UUIDMixin, TimestampMixin):
    """Prompt health report for an analysis run."""

    __tablename__ = "analysis_prompt_reports"

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    total_prompts_found: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    avg_prompt_length_tokens: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    max_prompt_length_tokens: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )
    duplicate_prompts_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    conflicting_instructions_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    injection_risk_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    missing_constraints_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    health_score: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    findings_json: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="prompt_report",
        lazy="select",
    )


class AnalysisModelReport(Base, UUIDMixin, TimestampMixin):
    """Model usage analysis report for an analysis run."""

    __tablename__ = "analysis_model_reports"

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    models_detected: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    overpowered_usages: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    underpowered_usages: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    duplicate_usages: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    total_estimated_monthly_cost_usd: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    optimized_estimated_monthly_cost_usd: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="model_report",
        lazy="select",
    )


class AnalysisToolReport(Base, UUIDMixin, TimestampMixin):
    """Tool analysis report for an analysis run."""

    __tablename__ = "analysis_tool_reports"

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    total_tools_found: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    unused_tools: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    duplicate_tools: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    missing_retry_logic: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    missing_timeout: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    missing_error_handling: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    external_api_calls: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="tool_report",
        lazy="select",
    )


class AnalysisMemoryReport(Base, UUIDMixin, TimestampMixin):
    """Memory system analysis report for an analysis run."""

    __tablename__ = "analysis_memory_reports"

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    rag_systems_found: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    vector_dbs_detected: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    chunk_size_issues: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    context_waste_findings: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    memory_system_types: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="memory_report",
        lazy="select",
    )


class AnalysisSecurityReport(Base, UUIDMixin, TimestampMixin):
    """Security analysis report for an analysis run."""

    __tablename__ = "analysis_security_reports"

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    injection_risks: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    api_key_exposure_risks: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    unsafe_tool_access: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    sensitive_data_in_prompts: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    privilege_escalation_risks: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    overall_risk_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="unknown",
        server_default="unknown",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="security_report",
        lazy="select",
    )


class AnalysisReliabilityReport(Base, UUIDMixin, TimestampMixin):
    """Reliability analysis report for an analysis run."""

    __tablename__ = "analysis_reliability_reports"

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    missing_retries: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    missing_timeouts: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    missing_fallbacks: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    single_points_of_failure: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    unprotected_tool_calls: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    missing_input_validation: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    reliability_score: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    analysis_run: Mapped["AnalysisRun"] = relationship(
        "AnalysisRun",
        back_populates="reliability_report",
        lazy="select",
    )
