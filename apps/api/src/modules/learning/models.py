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
    from src.modules.projects.models import Project
    from src.modules.repositories.models import Repository


# ─── Enums ────────────────────────────────────────────────────────────────────


class AgentType(str, enum.Enum):
    research = "research"
    coding = "coding"
    customer_support = "customer_support"
    rag = "rag"
    workflow = "workflow"
    multi_agent = "multi_agent"
    voice = "voice"
    seo = "seo"
    data_analysis = "data_analysis"
    general = "general"


class PatternCategory(str, enum.Enum):
    prompt = "prompt"
    routing = "routing"
    architecture = "architecture"
    memory = "memory"
    tool = "tool"
    model_selection = "model_selection"


# ─── Models ───────────────────────────────────────────────────────────────────


class LearnAgentDNA(Base, UUIDMixin, TimestampMixin):
    """Structured fingerprint for a repository's agent architecture."""

    __tablename__ = "learn_agent_dna"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        unique=True,
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    )
    agent_type: Mapped[AgentType] = mapped_column(
        Enum(AgentType, name="agenttype"),
        nullable=False,
        index=True,
    )
    framework: Mapped[str] = mapped_column(String(100), nullable=False)
    architecture_pattern: Mapped[str] = mapped_column(String(100), nullable=False)
    memory_strategy: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tool_strategy: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    routing_strategy: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    models: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    tools: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    complexity_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    risk_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    analysis_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evaluation_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    agent_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="1",
    )
    tool_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
    )
    prompt_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
    )
    features: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="{}",
    )
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )

    # Relationships
    repository: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )
    project: Mapped[Optional[Project]] = relationship(
        "Project",
        foreign_keys=[project_id],
        lazy="raise",
    )


class LearnPattern(Base, UUIDMixin, TimestampMixin):
    """A discovered pattern extracted from one or more repositories."""

    __tablename__ = "learn_patterns"
    __table_args__ = (
        UniqueConstraint("category", "pattern_hash", name="uq_learn_patterns_category_hash"),
    )

    category: Mapped[PatternCategory] = mapped_column(
        Enum(PatternCategory, name="patterncategory"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    pattern_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    canonical_form: Mapped[str] = mapped_column(Text, nullable=False)
    occurrence_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="1",
    )
    success_rate: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    avg_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_hallucination_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.5",
    )
    frameworks: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    agent_types: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="1",
    )
    is_antipattern: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )


class LearnModelIntelligence(Base, UUIDMixin, TimestampMixin):
    """Accumulated performance intelligence per model."""

    __tablename__ = "learn_model_intelligence"

    model_identifier: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        unique=True,
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    sample_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
    )
    avg_latency_ms: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    p95_latency_ms: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    avg_cost_per_1k_tokens_usd: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    observed_cost_input_per_1m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    observed_cost_output_per_1m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hallucination_rate: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    success_rate: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="1.0",
    )
    retry_rate: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    timeout_rate: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    best_for_tasks: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    worst_for_tasks: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )


class LearnRoutingRule(Base, UUIDMixin, TimestampMixin):
    """Learned routing: task_type → best_model recommendation."""

    __tablename__ = "learn_routing_rules"
    __table_args__ = (
        UniqueConstraint(
            "task_type", "recommended_model", name="uq_learn_routing_rules_task_model"
        ),
    )

    task_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    recommended_model: Mapped[str] = mapped_column(String(100), nullable=False)
    alternative_models: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.5",
    )
    sample_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
    )
    avg_cost_savings_vs_gpt4o: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )


class LearnPromptPattern(Base, UUIDMixin, TimestampMixin):
    """Fingerprint and statistics for a prompt template."""

    __tablename__ = "learn_prompt_patterns"

    prompt_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        unique=True,
    )
    prompt_type: Mapped[str] = mapped_column(String(50), nullable=False)
    token_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
    )
    template_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    occurrence_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="1",
    )
    avg_hallucination_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    avg_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    success_rate: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="1.0",
    )
    quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    risk_flags: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    cluster_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_optimized: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )


class LearnArchitecturePattern(Base, UUIDMixin, TimestampMixin):
    """Architecture patterns with performance data."""

    __tablename__ = "learn_architecture_patterns"

    pattern_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
        unique=True,
    )
    pattern_type: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    occurrence_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="1",
    )
    avg_complexity_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
    )
    avg_performance_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    scalability_rating: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    common_frameworks: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    typical_use_cases: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    known_bottlenecks: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    recommended_improvements: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    is_antipattern: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )


class LearnRepositorySimilarity(Base, UUIDMixin, TimestampMixin):
    """Cross-repository similarity scores (knowledge network edges)."""

    __tablename__ = "learn_repository_similarity"
    __table_args__ = (
        UniqueConstraint(
            "repo_a_id", "repo_b_id", name="uq_learn_repo_similarity_pair"
        ),
    )

    repo_a_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    repo_b_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    shared_patterns: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    shared_frameworks: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    shared_tools: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )

    # Relationships
    repo_a: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repo_a_id],
        lazy="raise",
    )
    repo_b: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repo_b_id],
        lazy="raise",
    )


class LearnRecommendation(Base, UUIDMixin, TimestampMixin):
    """Learning-powered recommendations with outcome tracking."""

    __tablename__ = "learn_recommendations"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    )
    category: Mapped[PatternCategory] = mapped_column(
        Enum(PatternCategory, name="patterncategory"),
        nullable=False,
        index=True,
    )
    priority: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="5",
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        server_default="[]",
    )
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    expected_improvement: Mapped[str] = mapped_column(String(500), nullable=False)
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.5",
    )
    estimated_cost_savings_percent: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    estimated_latency_reduction_percent: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    was_applied: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )
    outcome_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # Override TimestampMixin created_at with explicit server_default for clarity
    # TimestampMixin already provides created_at with server_default=func.now()

    # Relationships
    repository: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )
    project: Mapped[Optional[Project]] = relationship(
        "Project",
        foreign_keys=[project_id],
        lazy="raise",
    )


class LearnTrainingDataset(Base, UUIDMixin, TimestampMixin):
    """Collected data points for future model fine-tuning."""

    __tablename__ = "learn_training_datasets"

    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    source_id: Mapped[str] = mapped_column(String(255), nullable=False)
    repository_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="SET NULL"),
        nullable=True,
    )
    input_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    output_data: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    quality_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.5",
    )
    task_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    model_used: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    dataset_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="1",
    )
    is_validated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
    )
    # created_at from TimestampMixin — BRIN index added in migration

    # Relationships
    repository: Mapped[Optional[Repository]] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )
