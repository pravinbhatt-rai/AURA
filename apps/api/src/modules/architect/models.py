from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class ArchitectSession(Base):
    __tablename__ = "architect_sessions"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_requirement: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="processing")
    processing_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    blueprints: Mapped[list[ArchitectBlueprint]] = relationship("ArchitectBlueprint", back_populates="session", cascade="all, delete-orphan")


class ArchitectBlueprint(Base):
    __tablename__ = "architect_blueprints"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("architect_sessions.id", ondelete="CASCADE"), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    domain: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    sub_domains: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    domain_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    capabilities: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    capability_graph: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tools: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tool_alternatives: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    memory_architecture: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    memory_sizing: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    model_assignments: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    estimated_cost_per_1k_requests: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    workflows: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    agents: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    cost_estimate: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    scale_estimate: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    session: Mapped[ArchitectSession] = relationship("ArchitectSession", back_populates="blueprints")
    score: Mapped[Optional[ArchitectScore]] = relationship("ArchitectScore", back_populates="blueprint", uselist=False, cascade="all, delete-orphan")
    validations: Mapped[list[ArchitectValidation]] = relationship("ArchitectValidation", back_populates="blueprint", cascade="all, delete-orphan")


class ArchitectScore(Base):
    __tablename__ = "architect_scores"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    blueprint_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("architect_blueprints.id", ondelete="CASCADE"), nullable=False, unique=True)
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    cost_score: Mapped[float] = mapped_column(Float, nullable=False)
    scalability_score: Mapped[float] = mapped_column(Float, nullable=False)
    reliability_score: Mapped[float] = mapped_column(Float, nullable=False)
    security_score: Mapped[float] = mapped_column(Float, nullable=False)
    maintainability_score: Mapped[float] = mapped_column(Float, nullable=False)
    simplicity_score: Mapped[float] = mapped_column(Float, nullable=False)
    score_breakdown: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    blueprint: Mapped[ArchitectBlueprint] = relationship("ArchitectBlueprint", back_populates="score")


class ArchitectValidation(Base):
    __tablename__ = "architect_validations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    blueprint_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("architect_blueprints.id", ondelete="CASCADE"), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    suggestion: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    affected_component: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    blueprint: Mapped[ArchitectBlueprint] = relationship("ArchitectBlueprint", back_populates="validations")
