from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID, ENUM as pgENUM
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class CapabilityTaxonomy(Base):
    __tablename__ = "capability_taxonomy"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("capability_taxonomy.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    keyword_signals: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tool_signals: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    import_signals: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    function_signals: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    class_signals: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    prompt_signals: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    dir_signals: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    model_signals: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    confidence_base: Mapped[float] = mapped_column(Float, nullable=False, default=0.7)
    is_seeded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class CapabilityExtractionRun(Base):
    __tablename__ = "capability_extraction_runs"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False)
    triggered_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    repo_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    files_analyzed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    signals_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    capabilities_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skills_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    capabilities: Mapped[list[RepositoryCapability]] = relationship("RepositoryCapability", back_populates="run", cascade="all, delete-orphan")
    skills: Mapped[list[RepositorySkill]] = relationship("RepositorySkill", back_populates="run", cascade="all, delete-orphan")
    workflows: Mapped[list[RepositoryWorkflow]] = relationship("RepositoryWorkflow", back_populates="run", cascade="all, delete-orphan")
    roles: Mapped[list[RepositoryRole]] = relationship("RepositoryRole", back_populates="run", cascade="all, delete-orphan")


class RepositoryCapability(Base):
    __tablename__ = "repository_capabilities"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False)
    extraction_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("capability_extraction_runs.id", ondelete="CASCADE"), nullable=True)
    taxonomy_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("capability_taxonomy.id", ondelete="SET NULL"), nullable=True)
    capability_name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="capability")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    evidence: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    run: Mapped[Optional[CapabilityExtractionRun]] = relationship("CapabilityExtractionRun", back_populates="capabilities")


class RepositorySkill(Base):
    __tablename__ = "repository_skills"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False)
    extraction_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("capability_extraction_runs.id", ondelete="CASCADE"), nullable=True)
    taxonomy_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("capability_taxonomy.id", ondelete="SET NULL"), nullable=True)
    skill_name: Mapped[str] = mapped_column(String(255), nullable=False)
    parent_capability: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    evidence: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    run: Mapped[Optional[CapabilityExtractionRun]] = relationship("CapabilityExtractionRun", back_populates="skills")


class RepositoryWorkflow(Base):
    __tablename__ = "repository_workflows"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False)
    extraction_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("capability_extraction_runs.id", ondelete="CASCADE"), nullable=True)
    workflow_name: Mapped[str] = mapped_column(String(255), nullable=False)
    workflow_type: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    entry_point: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    steps: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tools_used: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    models_used: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    agents_involved: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    has_cycles: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.7)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    run: Mapped[Optional[CapabilityExtractionRun]] = relationship("CapabilityExtractionRun", back_populates="workflows")


class RepositoryRole(Base):
    __tablename__ = "repository_roles"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False)
    extraction_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("capability_extraction_runs.id", ondelete="CASCADE"), nullable=True)
    role_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role_type: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    agent_class: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_file: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    capabilities_assigned: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tools_assigned: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    evidence: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.7)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    run: Mapped[Optional[CapabilityExtractionRun]] = relationship("CapabilityExtractionRun", back_populates="roles")


class RepositoryFingerprint(Base):
    __tablename__ = "repository_fingerprints"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, unique=True)
    extraction_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("capability_extraction_runs.id", ondelete="SET NULL"), nullable=True)
    capability_vector: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    skill_vector: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    tool_vector: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    model_vector: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    role_vector: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    fingerprint_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    similarity_group: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    primary_domain: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    secondary_domains: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    complexity_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    coverage_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class CapabilityCoOccurrence(Base):
    __tablename__ = "capability_co_occurrences"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    capability_a: Mapped[str] = mapped_column(String(255), nullable=False)
    capability_b: Mapped[str] = mapped_column(String(255), nullable=False)
    co_occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
