from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class ImportJob(Base):
    __tablename__ = "import_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    github_url: Mapped[str] = mapped_column(Text, nullable=False)
    repo_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    repo_owner: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    branch: Mapped[str] = mapped_column(String(128), nullable=False, default="main")
    commit_sha: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    # status: pending | cloning | parsing | detecting_framework | extracting_capabilities
    #         | discovering_tools | discovering_models | discovering_memory | analyzing_runtime
    #         | detecting_secrets | building_package | validating | computing_compatibility
    #         | generating_adapters | registering | completing | complete | failed
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    current_stage: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    progress_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    processing_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    report: Mapped[Optional[ImportReport]] = relationship(
        "ImportReport", back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    versions: Mapped[list[ImportVersion]] = relationship(
        "ImportVersion", back_populates="job", cascade="all, delete-orphan"
    )


class ImportReport(Base):
    __tablename__ = "import_reports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("import_jobs.id", ondelete="CASCADE"), nullable=False
    )
    primary_framework: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    framework_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    all_frameworks: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    capabilities: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tools: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    models: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    memory_systems: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    runtime_profile: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    secrets_required: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    compatibility_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    deployment_readiness: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    risk_factors: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    recommendations: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    validation_passed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    validation_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    validation_issues: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    adapter_code: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    adapter_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    aura_package_yaml: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    files_analyzed: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    lines_analyzed: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    evidence_summary: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    quality_report: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    job: Mapped[ImportJob] = relationship("ImportJob", back_populates="report")


class ImportVersion(Base):
    __tablename__ = "import_versions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("import_jobs.id", ondelete="CASCADE"), nullable=False
    )
    commit_sha: Mapped[str] = mapped_column(String(40), nullable=False)
    branch: Mapped[str] = mapped_column(String(128), nullable=False)
    tag: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    # change_summary: what changed from the previous version
    change_summary: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    framework_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    capabilities_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tools_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    job: Mapped[ImportJob] = relationship("ImportJob", back_populates="versions")
