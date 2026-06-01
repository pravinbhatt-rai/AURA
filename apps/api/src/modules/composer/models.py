from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class CompositeAgent(Base):
    __tablename__ = "composite_agents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    intent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # status: draft | validating | ready | deployed | published | archived
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    source_agent_ids: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    source_agent_names: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    merged_capabilities: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    merged_tools: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    merged_memory: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    workflow_dag: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    runtime_config: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    deployment_config: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    aura_package_yaml: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    compatibility_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    deployment_readiness: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tags: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_monetized: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    composition: Mapped[Optional[AgentComposition]] = relationship(
        "AgentComposition", back_populates="composite_agent",
        uselist=False, cascade="all, delete-orphan",
    )
    score: Mapped[Optional[CompositionScore]] = relationship(
        "CompositionScore", back_populates="composite_agent",
        uselist=False, cascade="all, delete-orphan",
    )
    versions: Mapped[list[CompositionVersion]] = relationship(
        "CompositionVersion", back_populates="composite_agent",
        cascade="all, delete-orphan",
    )
    revenue_rules: Mapped[Optional[CompositionRevenueRule]] = relationship(
        "CompositionRevenueRule", back_populates="composite_agent",
        uselist=False, cascade="all, delete-orphan",
    )


class AgentComposition(Base):
    __tablename__ = "agent_compositions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    composite_agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False
    )
    nodes: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    edges: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    execution_order: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    parallel_groups: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    entry_point: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    exit_points: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    composite_agent: Mapped[CompositeAgent] = relationship("CompositeAgent", back_populates="composition")


class CompositionScore(Base):
    __tablename__ = "composition_scores"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    composite_agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    capability_coverage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tool_efficiency: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_coherence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    workflow_quality: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    security_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    deployment_readiness: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    grade: Mapped[Optional[str]] = mapped_column(String(4), nullable=True)
    breakdown: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    risks: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    recommendations: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    composite_agent: Mapped[CompositeAgent] = relationship("CompositeAgent", back_populates="score")


class CompositionVersion(Base):
    __tablename__ = "composition_versions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    composite_agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    changelog: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    snapshot: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    composite_agent: Mapped[CompositeAgent] = relationship("CompositeAgent", back_populates="versions")


class CompositionRevenueRule(Base):
    __tablename__ = "composition_revenue_rules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    composite_agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False
    )
    creator_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    pricing_model: Mapped[str] = mapped_column(String(32), nullable=False, default="free")
    price_per_call_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    subscription_price_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    revenue_share_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    contributor_splits: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    platform_fee_pct: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    license: Mapped[str] = mapped_column(String(64), nullable=False, default="proprietary")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    composite_agent: Mapped[CompositeAgent] = relationship("CompositeAgent", back_populates="revenue_rules")
