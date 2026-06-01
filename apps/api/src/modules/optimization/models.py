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
    from src.modules.analysis.models import AnalysisRun
    from src.modules.evaluation.models import EvaluationRun


# ─── Enums ────────────────────────────────────────────────────────────────────


class OptimizationStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class OptimizationCategory(str, enum.Enum):
    model = "model"
    prompt = "prompt"
    routing = "routing"
    memory = "memory"
    tool = "tool"
    architecture = "architecture"
    security = "security"
    reliability = "reliability"


class EffortLevel(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"


# ─── Models ───────────────────────────────────────────────────────────────────


class OptimizationRun(Base, UUIDMixin, TimestampMixin):
    """Represents a single optimization run against a repository."""

    __tablename__ = "optimization_runs"

    __table_args__ = (
        Index("ix_opt_runs_repository_id", "repository_id"),
        Index("ix_opt_runs_project_id", "project_id"),
        Index("ix_opt_runs_status", "status"),
        Index("ix_opt_runs_created_at", "created_at"),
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
    analysis_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    evaluation_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[OptimizationStatus] = mapped_column(
        Enum(
            "pending",
            "running",
            "completed",
            "failed",
            name="optimization_status_enum",
            create_type=False,
        ),
        nullable=False,
        default=OptimizationStatus.pending,
        server_default="pending",
        index=True,
    )
    overall_opportunity_score: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    projected_cost_savings_percent: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    projected_latency_reduction_percent: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    projected_reliability_gain_percent: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    projected_hallucination_reduction_percent: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    confidence_score: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    total_recommendations: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    high_impact_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    estimated_monthly_savings_usd: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    summary: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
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

    # ── Relationships ──────────────────────────────────────────────────────────
    findings: Mapped[list["OptimizationFinding"]] = relationship(
        "OptimizationFinding",
        back_populates="optimization_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    recommendations: Mapped[list["OptimizationRecommendation"]] = relationship(
        "OptimizationRecommendation",
        back_populates="optimization_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    simulation: Mapped[Optional["OptimizationSimulation"]] = relationship(
        "OptimizationSimulation",
        back_populates="optimization_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    scores: Mapped[list["OptimizationScore"]] = relationship(
        "OptimizationScore",
        back_populates="optimization_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    patches: Mapped[list["OptimizationPatch"]] = relationship(
        "OptimizationPatch",
        back_populates="optimization_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    before_after: Mapped[Optional["OptimizationBeforeAfter"]] = relationship(
        "OptimizationBeforeAfter",
        back_populates="optimization_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )


class OptimizationFinding(Base, UUIDMixin, TimestampMixin):
    """A single finding produced by an optimization run."""

    __tablename__ = "optimization_findings"

    __table_args__ = (
        Index("ix_opt_findings_run_id", "optimization_run_id"),
        Index("ix_opt_findings_repository_id", "repository_id"),
        Index("ix_opt_findings_category", "category"),
        Index("ix_opt_findings_severity", "severity"),
    )

    optimization_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category: Mapped[OptimizationCategory] = mapped_column(
        Enum(
            "model",
            "prompt",
            "routing",
            "memory",
            "tool",
            "architecture",
            "security",
            "reliability",
            name="optimization_category_enum",
            create_type=False,
        ),
        nullable=False,
        index=True,
    )
    severity: Mapped[str] = mapped_column(
        String(20),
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
    current_value: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="analysis",
        server_default="analysis",
    )
    extra_data: Mapped[Any] = mapped_column(
        "metadata",
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    optimization_run: Mapped["OptimizationRun"] = relationship(
        "OptimizationRun",
        back_populates="findings",
        lazy="select",
    )
    recommendations: Mapped[list["OptimizationRecommendation"]] = relationship(
        "OptimizationRecommendation",
        back_populates="finding",
        lazy="select",
    )


class OptimizationRecommendation(Base, UUIDMixin, TimestampMixin):
    """An actionable recommendation from an optimization run (single unified table)."""

    __tablename__ = "optimization_recommendations"

    __table_args__ = (
        Index("ix_opt_recs_run_id", "optimization_run_id"),
        Index("ix_opt_recs_category", "category"),
        Index("ix_opt_recs_priority", "priority"),
    )

    optimization_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    finding_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_findings.id", ondelete="SET NULL"),
        nullable=True,
    )
    category: Mapped[OptimizationCategory] = mapped_column(
        Enum(
            "model",
            "prompt",
            "routing",
            "memory",
            "tool",
            "architecture",
            "security",
            "reliability",
            name="optimization_category_enum",
            create_type=False,
        ),
        nullable=False,
        index=True,
    )
    priority: Mapped[int] = mapped_column(
        Integer,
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
    rationale: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default="",
    )
    current_state: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default="",
    )
    recommended_change: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default="",
    )
    expected_impact: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default="",
    )
    effort_level: Mapped[EffortLevel] = mapped_column(
        Enum(
            "low",
            "medium",
            "high",
            name="effort_level_enum",
            create_type=False,
        ),
        nullable=False,
        default=EffortLevel.medium,
        server_default="medium",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.8,
        server_default="0.8",
    )
    projected_cost_savings_percent: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    projected_latency_reduction_ms: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    projected_reliability_gain_percent: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    file_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    code_hint: Mapped[Optional[str]] = mapped_column(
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

    # ── Relationships ──────────────────────────────────────────────────────────
    optimization_run: Mapped["OptimizationRun"] = relationship(
        "OptimizationRun",
        back_populates="recommendations",
        lazy="select",
    )
    finding: Mapped[Optional["OptimizationFinding"]] = relationship(
        "OptimizationFinding",
        back_populates="recommendations",
        lazy="select",
    )
    patches: Mapped[list["OptimizationPatch"]] = relationship(
        "OptimizationPatch",
        back_populates="recommendation",
        lazy="select",
    )


class OptimizationSimulation(Base, UUIDMixin, TimestampMixin):
    """Before/after simulation metrics for an optimization run (one-to-one)."""

    __tablename__ = "optimization_simulations"

    optimization_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    current_cost_per_request_usd: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    optimized_cost_per_request_usd: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    current_latency_ms: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    optimized_latency_ms: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    current_reliability_percent: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    optimized_reliability_percent: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    current_hallucination_percent: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    optimized_hallucination_percent: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    current_overall_score: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    optimized_overall_score: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    simulation_details: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    confidence_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.7,
        server_default="0.7",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    optimization_run: Mapped["OptimizationRun"] = relationship(
        "OptimizationRun",
        back_populates="simulation",
        lazy="select",
    )


class OptimizationScore(Base, UUIDMixin, TimestampMixin):
    """Per-dimension opportunity score for an optimization run."""

    __tablename__ = "optimization_scores"

    __table_args__ = (
        UniqueConstraint(
            "optimization_run_id",
            "dimension",
            name="uq_opt_scores_run_dimension",
        ),
    )

    optimization_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dimension: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    opportunity_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    current_score: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    projected_score: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    num_recommendations: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    rationale: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    optimization_run: Mapped["OptimizationRun"] = relationship(
        "OptimizationRun",
        back_populates="scores",
        lazy="select",
    )


class OptimizationPatch(Base, UUIDMixin, TimestampMixin):
    """A non-executable suggested code change for an optimization run."""

    __tablename__ = "optimization_patches"

    __table_args__ = (
        Index("ix_opt_patches_run_id", "optimization_run_id"),
    )

    optimization_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recommendation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_recommendations.id", ondelete="SET NULL"),
        nullable=True,
    )
    patch_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    before_code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default="",
    )
    after_code: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default="",
    )
    is_applicable: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    estimated_lines_changed: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    optimization_run: Mapped["OptimizationRun"] = relationship(
        "OptimizationRun",
        back_populates="patches",
        lazy="select",
    )
    recommendation: Mapped[Optional["OptimizationRecommendation"]] = relationship(
        "OptimizationRecommendation",
        back_populates="patches",
        lazy="select",
    )


class OptimizationBeforeAfter(Base, UUIDMixin, TimestampMixin):
    """Human-readable before/after summary for an optimization run (one-to-one)."""

    __tablename__ = "optimization_before_after"

    optimization_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    metrics: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    narrative: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        server_default="",
    )
    top_wins: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    optimization_run: Mapped["OptimizationRun"] = relationship(
        "OptimizationRun",
        back_populates="before_after",
        lazy="select",
    )


class OptimizationKnowledge(Base, UUIDMixin, TimestampMixin):
    """Accumulated optimization patterns and recommendations for a repository."""

    __tablename__ = "optimization_knowledge"

    __table_args__ = (
        Index("ix_opt_knowledge_repository_id", "repository_id"),
        Index("ix_opt_knowledge_category", "category"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    optimization_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    pattern: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    recommendation: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    projected_savings_percent: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.7,
        server_default="0.7",
    )
    framework: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    extra_data: Mapped[Any] = mapped_column(
        "metadata",
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
