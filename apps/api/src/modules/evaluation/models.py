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
    func,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from src.modules.users.models import User
    from src.modules.projects.models import Project
    from src.modules.repositories.models import Repository


# ─── Enums ────────────────────────────────────────────────────────────────────


class EvaluationStatus(str, enum.Enum):
    pending = "pending"
    generating = "generating"
    running = "running"
    evaluating = "evaluating"
    completed = "completed"
    failed = "failed"


class TestType(str, enum.Enum):
    happy_path = "happy_path"
    edge_case = "edge_case"
    failure = "failure"
    tool_failure = "tool_failure"
    injection = "injection"
    security = "security"
    load = "load"
    memory = "memory"


class CertificationLevel(str, enum.Enum):
    none = "none"
    bronze = "bronze"
    silver = "silver"
    gold = "gold"
    platinum = "platinum"
    elite = "elite"


# ─── Models ───────────────────────────────────────────────────────────────────


class EvaluationRun(Base, UUIDMixin, TimestampMixin):
    """A single end-to-end evaluation run against a repository."""

    __tablename__ = "evaluation_runs"

    __table_args__ = (
        Index("ix_eval_runs_repository_id", "repository_id"),
        Index("ix_eval_runs_project_id", "project_id"),
        Index("ix_eval_runs_status", "status"),
        Index("ix_eval_runs_created_at", "created_at"),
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
    status: Mapped[EvaluationStatus] = mapped_column(
        Enum(
            "pending",
            "generating",
            "running",
            "evaluating",
            "completed",
            "failed",
            name="evaluation_status_enum",
            create_type=False,
        ),
        nullable=False,
        default=EvaluationStatus.pending,
        server_default="pending",
        index=True,
    )
    config: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    overall_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    certification_level: Mapped[CertificationLevel] = mapped_column(
        Enum(
            "none",
            "bronze",
            "silver",
            "gold",
            "platinum",
            "elite",
            name="certification_level_enum",
            create_type=False,
        ),
        nullable=False,
        default=CertificationLevel.none,
        server_default="none",
    )
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    total_tests: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    tests_passed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    tests_failed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    total_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    test_cases: Mapped[list["EvaluationTestCase"]] = relationship(
        "EvaluationTestCase",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    traces: Mapped[list["EvaluationTrace"]] = relationship(
        "EvaluationTrace",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    results: Mapped[list["EvaluationResult"]] = relationship(
        "EvaluationResult",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    scores: Mapped[list["EvaluationScore"]] = relationship(
        "EvaluationScore",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    benchmarks: Mapped[list["EvaluationBenchmark"]] = relationship(
        "EvaluationBenchmark",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    certification: Mapped[Optional["EvaluationCertification"]] = relationship(
        "EvaluationCertification",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    failures: Mapped[list["EvaluationFailure"]] = relationship(
        "EvaluationFailure",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    dataset_entries: Mapped[list["EvaluationDataset"]] = relationship(
        "EvaluationDataset",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    tool_metrics: Mapped[list["EvaluationToolMetric"]] = relationship(
        "EvaluationToolMetric",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        lazy="select",
    )
    memory_metrics: Mapped[Optional["EvaluationMemoryMetric"]] = relationship(
        "EvaluationMemoryMetric",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    latency_metrics: Mapped[Optional["EvaluationLatencyMetric"]] = relationship(
        "EvaluationLatencyMetric",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    cost_metrics: Mapped[Optional["EvaluationCostMetric"]] = relationship(
        "EvaluationCostMetric",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationRun id={self.id} status={self.status.value}>"


class EvaluationTestCase(Base, UUIDMixin, TimestampMixin):
    """A single test case generated for or used in an evaluation run."""

    __tablename__ = "evaluation_test_cases"

    __table_args__ = (
        Index("ix_eval_test_cases_run_id", "evaluation_run_id"),
        Index("ix_eval_test_cases_repository_id", "repository_id"),
        Index("ix_eval_test_cases_test_type", "test_type"),
    )

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scenario_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_scenarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    test_type: Mapped[TestType] = mapped_column(
        Enum(
            "happy_path",
            "edge_case",
            "failure",
            "tool_failure",
            "injection",
            "security",
            "load",
            "memory",
            name="test_type_enum",
            create_type=False,
        ),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    input_data: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=dict, server_default="{}"
    )
    expected_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expected_tool_calls: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    expected_behaviors: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    agent_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    framework: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tags: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="test_cases",
        lazy="select",
    )
    scenario: Mapped[Optional["EvaluationScenario"]] = relationship(
        "EvaluationScenario",
        back_populates="test_cases",
        lazy="select",
    )
    traces: Mapped[list["EvaluationTrace"]] = relationship(
        "EvaluationTrace",
        back_populates="test_case",
        cascade="all, delete-orphan",
        lazy="select",
    )
    results: Mapped[list["EvaluationResult"]] = relationship(
        "EvaluationResult",
        back_populates="test_case",
        cascade="all, delete-orphan",
        lazy="select",
    )
    failures: Mapped[list["EvaluationFailure"]] = relationship(
        "EvaluationFailure",
        back_populates="test_case",
        lazy="select",
    )
    dataset_entries: Mapped[list["EvaluationDataset"]] = relationship(
        "EvaluationDataset",
        back_populates="test_case",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationTestCase id={self.id} type={self.test_type.value} name={self.name!r}>"


class EvaluationScenario(Base, UUIDMixin, TimestampMixin):
    """A reusable scenario definition that can seed test cases."""

    __tablename__ = "evaluation_scenarios"

    __table_args__ = (
        Index("ix_eval_scenarios_repository_id", "repository_id"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    agent_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    agent_framework: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    test_inputs: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    reference_outputs: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    difficulty: Mapped[str] = mapped_column(
        String(20), nullable=False, default="medium", server_default="medium"
    )
    is_adversarial: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    test_cases: Mapped[list["EvaluationTestCase"]] = relationship(
        "EvaluationTestCase",
        back_populates="scenario",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationScenario id={self.id} name={self.name!r}>"


class EvaluationTrace(Base, UUIDMixin, TimestampMixin):
    """The full execution trace of an agent run for a single test case."""

    __tablename__ = "evaluation_traces"

    __table_args__ = (
        Index("ix_eval_traces_run_id", "evaluation_run_id"),
        Index("ix_eval_traces_test_case_id", "test_case_id"),
    )

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    test_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_test_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )
    input_data: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=dict, server_default="{}"
    )
    output_data: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    tool_calls: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    model_calls: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    memory_retrievals: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    routing_decisions: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    total_input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    total_output_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    total_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    model_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tool_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    retry_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="traces",
        lazy="select",
    )
    test_case: Mapped["EvaluationTestCase"] = relationship(
        "EvaluationTestCase",
        back_populates="traces",
        lazy="select",
    )
    result: Mapped[Optional["EvaluationResult"]] = relationship(
        "EvaluationResult",
        back_populates="trace",
        lazy="select",
    )
    failures: Mapped[list["EvaluationFailure"]] = relationship(
        "EvaluationFailure",
        back_populates="trace",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationTrace id={self.id} status={self.status!r}>"


class EvaluationResult(Base, UUIDMixin, TimestampMixin):
    """The scored result for a single test-case execution."""

    __tablename__ = "evaluation_results"

    __table_args__ = (
        Index("ix_eval_results_run_id", "evaluation_run_id"),
        Index("ix_eval_results_passed", "passed"),
    )

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    test_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_test_cases.id", ondelete="CASCADE"),
        nullable=False,
    )
    trace_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_traces.id", ondelete="SET NULL"),
        nullable=True,
    )
    passed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false", index=True
    )
    hallucination_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    faithfulness_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    groundedness_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    answer_correctness: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    failure_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    failure_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evaluator_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="results",
        lazy="select",
    )
    test_case: Mapped["EvaluationTestCase"] = relationship(
        "EvaluationTestCase",
        back_populates="results",
        lazy="select",
    )
    trace: Mapped[Optional["EvaluationTrace"]] = relationship(
        "EvaluationTrace",
        back_populates="result",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationResult id={self.id} passed={self.passed}>"


class EvaluationScore(Base, UUIDMixin, TimestampMixin):
    """Aggregated dimensional score for an evaluation run."""

    __tablename__ = "evaluation_scores"

    __table_args__ = (
        UniqueConstraint(
            "evaluation_run_id", "dimension", name="uq_eval_scores_run_dimension"
        ),
    )

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dimension: Mapped[str] = mapped_column(String(50), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    num_tests: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    num_passed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    num_failed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=1.0, server_default="1.0"
    )
    rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="scores",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationScore id={self.id} dimension={self.dimension!r} score={self.score}>"


class EvaluationBenchmark(Base, UUIDMixin, TimestampMixin):
    """Percentile benchmark for a run dimension against similar repositories."""

    __tablename__ = "evaluation_benchmarks"

    __table_args__ = (
        Index("ix_eval_benchmarks_run_id", "evaluation_run_id"),
        Index("ix_eval_benchmarks_repository_id", "repository_id"),
    )

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dimension: Mapped[str] = mapped_column(String(50), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    percentile_rank: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    comparison_group_size: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    snapshot_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="benchmarks",
        lazy="select",
    )

    def __repr__(self) -> str:
        return (
            f"<EvaluationBenchmark id={self.id} "
            f"dimension={self.dimension!r} percentile={self.percentile_rank}>"
        )


class EvaluationCertification(Base, UUIDMixin, TimestampMixin):
    """Production-readiness certificate issued after a successful evaluation."""

    __tablename__ = "evaluation_certifications"

    __table_args__ = (
        Index("ix_eval_certifications_repository_id", "repository_id"),
    )

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    level: Mapped[CertificationLevel] = mapped_column(
        Enum(
            "none",
            "bronze",
            "silver",
            "gold",
            "platinum",
            "elite",
            name="certification_level_enum",
            create_type=False,
        ),
        nullable=False,
        default=CertificationLevel.none,
        server_default="none",
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    criteria_met: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    criteria_failed: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    certificate_id: Mapped[str] = mapped_column(
        String(100), nullable=False, unique=True
    )
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="certification",
        lazy="select",
    )

    def __repr__(self) -> str:
        return (
            f"<EvaluationCertification id={self.id} "
            f"level={self.level.value} cert_id={self.certificate_id!r}>"
        )


class EvaluationFailure(Base, UUIDMixin, TimestampMixin):
    """A recorded failure event captured during an evaluation run."""

    __tablename__ = "evaluation_failures"

    __table_args__ = (
        Index("ix_eval_failures_run_id", "evaluation_run_id"),
        Index("ix_eval_failures_failure_type", "failure_type"),
    )

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    trace_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_traces.id", ondelete="SET NULL"),
        nullable=True,
    )
    test_case_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_test_cases.id", ondelete="SET NULL"),
        nullable=True,
    )
    failure_type: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )
    severity: Mapped[str] = mapped_column(
        String(20), nullable=False, default="medium", server_default="medium"
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    suggested_fix: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="failures",
        lazy="select",
    )
    trace: Mapped[Optional["EvaluationTrace"]] = relationship(
        "EvaluationTrace",
        back_populates="failures",
        lazy="select",
    )
    test_case: Mapped[Optional["EvaluationTestCase"]] = relationship(
        "EvaluationTestCase",
        back_populates="failures",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationFailure id={self.id} type={self.failure_type!r} severity={self.severity!r}>"


class EvaluationDataset(Base, UUIDMixin, TimestampMixin):
    """A single labeled dataset entry produced by an evaluation run."""

    __tablename__ = "evaluation_datasets"

    __table_args__ = (
        Index("ix_eval_datasets_run_id", "evaluation_run_id"),
        Index("ix_eval_datasets_repository_id", "repository_id"),
    )

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    test_case_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_test_cases.id", ondelete="SET NULL"),
        nullable=True,
    )
    input_data: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=dict, server_default="{}"
    )
    expected_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actual_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    passed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    scores: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=dict, server_default="{}"
    )
    extra_data: Mapped[Any] = mapped_column(
        "metadata",
        JSON, nullable=False, default=dict, server_default="{}"
    )
    is_labeled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="dataset_entries",
        lazy="select",
    )
    test_case: Mapped[Optional["EvaluationTestCase"]] = relationship(
        "EvaluationTestCase",
        back_populates="dataset_entries",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationDataset id={self.id} passed={self.passed}>"


class EvaluationToolMetric(Base, UUIDMixin, TimestampMixin):
    """Per-tool performance metrics aggregated across an evaluation run."""

    __tablename__ = "evaluation_tool_metrics"

    __table_args__ = (
        UniqueConstraint(
            "evaluation_run_id", "tool_name", name="uq_eval_tool_metrics_run_tool"
        ),
    )

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tool_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    success_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    failure_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    avg_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    p95_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_types: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=dict, server_default="{}"
    )
    tool_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="tool_metrics",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationToolMetric id={self.id} tool={self.tool_name!r}>"


class EvaluationMemoryMetric(Base, UUIDMixin, TimestampMixin):
    """Memory/RAG system metrics for an evaluation run (one per run)."""

    __tablename__ = "evaluation_memory_metrics"

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    total_retrievals: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    retrieval_precision: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    retrieval_recall: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    context_relevance: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_retrieval_latency_ms: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    chunk_hit_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="memory_metrics",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationMemoryMetric id={self.id} score={self.memory_score}>"


class EvaluationLatencyMetric(Base, UUIDMixin, TimestampMixin):
    """Aggregated latency percentile metrics for an evaluation run (one per run)."""

    __tablename__ = "evaluation_latency_metrics"

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    p50_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    p95_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    p99_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    min_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    model_breakdown: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=dict, server_default="{}"
    )
    tool_breakdown: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=dict, server_default="{}"
    )
    latency_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="latency_metrics",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationLatencyMetric id={self.id} p95={self.p95_ms}ms>"


class EvaluationCostMetric(Base, UUIDMixin, TimestampMixin):
    """Aggregated cost metrics for an evaluation run (one per run)."""

    __tablename__ = "evaluation_cost_metrics"

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    total_input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    total_output_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    total_cost_usd: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, server_default="0.0"
    )
    avg_cost_per_test_usd: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, server_default="0.0"
    )
    cost_per_million_requests_usd: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, server_default="0.0"
    )
    model_breakdown: Mapped[Any] = mapped_column(
        JSON, nullable=False, default=dict, server_default="{}"
    )
    cost_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="cost_metrics",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EvaluationCostMetric id={self.id} total_cost=${self.total_cost_usd:.4f}>"
