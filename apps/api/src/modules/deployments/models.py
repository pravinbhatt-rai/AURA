from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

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


class DeploymentStatus(str, enum.Enum):
    pending = "pending"
    building = "building"
    deploying = "deploying"
    running = "running"
    failed = "failed"
    stopped = "stopped"
    archived = "archived"


class BuildStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"


class DeploymentTier(str, enum.Enum):
    free = "free"
    standard = "standard"
    pro = "pro"


# ─── Models ───────────────────────────────────────────────────────────────────


class Deployment(Base, UUIDMixin, TimestampMixin):
    """A deployed AI agent endpoint."""

    __tablename__ = "deployments"

    __table_args__ = (
        Index("ix_deployments_project_id", "project_id"),
        Index("ix_deployments_repository_id", "repository_id"),
        Index("ix_deployments_status", "status"),
        Index("ix_deployments_slug", "slug", unique=True),
        Index("ix_deployments_created_at", "created_at"),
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
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[DeploymentStatus] = mapped_column(
        Enum(
            "pending",
            "building",
            "deploying",
            "running",
            "failed",
            "stopped",
            "archived",
            name="deployment_status_enum",
            create_type=False,
        ),
        nullable=False,
        server_default="pending",
        index=True,
    )
    tier: Mapped[DeploymentTier] = mapped_column(
        Enum(
            "free",
            "standard",
            "pro",
            name="deployment_tier_enum",
            create_type=False,
        ),
        nullable=False,
        server_default="free",
    )
    current_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    current_build_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployment_builds.id", ondelete="SET NULL"),
        nullable=True,
    )
    endpoint_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    internal_port: Mapped[int] = mapped_column(Integer, nullable=False, server_default="8080")
    replicas: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    max_replicas: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    env_vars: Mapped[dict] = mapped_column(
        JSON(astext_type=Text()),
        nullable=False,
        server_default="{}",
    )
    framework: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    python_version: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="3.12"
    )
    last_deployed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_healthy_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    agent_manifest: Mapped[dict] = mapped_column(
        JSON(astext_type=Text()),
        nullable=False,
        server_default="{}",
    )

    # Relationships
    builds: Mapped[list["DeploymentBuild"]] = relationship(
        "DeploymentBuild",
        back_populates="deployment",
        foreign_keys="DeploymentBuild.deployment_id",
        cascade="all, delete-orphan",
    )
    versions: Mapped[list["DeploymentVersion"]] = relationship(
        "DeploymentVersion",
        back_populates="deployment",
        cascade="all, delete-orphan",
    )
    logs: Mapped[list["DeploymentLog"]] = relationship(
        "DeploymentLog",
        back_populates="deployment",
        cascade="all, delete-orphan",
    )
    metrics: Mapped[list["RuntimeMetric"]] = relationship(
        "RuntimeMetric",
        back_populates="deployment",
        cascade="all, delete-orphan",
    )
    secrets: Mapped[list["RuntimeSecret"]] = relationship(
        "RuntimeSecret",
        back_populates="deployment",
        cascade="all, delete-orphan",
    )
    scaling_events: Mapped[list["ScalingEvent"]] = relationship(
        "ScalingEvent",
        back_populates="deployment",
        cascade="all, delete-orphan",
    )
    runtime_requests: Mapped[list["RuntimeRequest"]] = relationship(
        "RuntimeRequest",
        back_populates="deployment",
        cascade="all, delete-orphan",
    )
    runtime_instances: Mapped[list["RuntimeInstance"]] = relationship(
        "RuntimeInstance",
        back_populates="deployment",
        cascade="all, delete-orphan",
    )


class DeploymentBuild(Base, UUIDMixin, TimestampMixin):
    """A single Docker build for a deployment."""

    __tablename__ = "deployment_builds"

    __table_args__ = (
        Index("ix_deployment_builds_deployment_id", "deployment_id"),
        Index("ix_deployment_builds_status", "status"),
    )

    deployment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[BuildStatus] = mapped_column(
        Enum(
            "pending",
            "running",
            "succeeded",
            "failed",
            name="build_status_enum",
            create_type=False,
        ),
        nullable=False,
        server_default="pending",
        index=True,
    )
    commit_sha: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    commit_message: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    dockerfile_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    build_args: Mapped[dict] = mapped_column(
        JSON(astext_type=Text()),
        nullable=False,
        server_default="{}",
    )
    image_tag: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    image_size_mb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    build_duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    build_log: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    triggered_by: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="manual"
    )

    # Relationships
    deployment: Mapped["Deployment"] = relationship(
        "Deployment",
        back_populates="builds",
        foreign_keys=[deployment_id],
    )
    versions: Mapped[list["DeploymentVersion"]] = relationship(
        "DeploymentVersion",
        back_populates="build",
    )
    logs: Mapped[list["DeploymentLog"]] = relationship(
        "DeploymentLog",
        back_populates="build",
    )


class DeploymentVersion(Base, UUIDMixin, TimestampMixin):
    """A snapshot of a deployed version."""

    __tablename__ = "deployment_versions"

    __table_args__ = (
        Index("ix_deployment_versions_deployment_id", "deployment_id"),
        Index("ix_deployment_versions_version", "version"),
        Index("ix_deployment_versions_is_current", "is_current"),
        UniqueConstraint("deployment_id", "version", name="uq_deployment_versions_dep_ver"),
    )

    deployment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    build_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployment_builds.id", ondelete="SET NULL"),
        nullable=True,
    )
    version: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    is_current: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false", index=True
    )
    is_rollback_target: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    deployed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
    )
    deployed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    agent_manifest_snapshot: Mapped[dict] = mapped_column(
        JSON(astext_type=Text()),
        nullable=False,
        server_default="{}",
    )

    # Relationships
    deployment: Mapped["Deployment"] = relationship(
        "Deployment",
        back_populates="versions",
    )
    build: Mapped[Optional["DeploymentBuild"]] = relationship(
        "DeploymentBuild",
        back_populates="versions",
    )


class DeploymentLog(Base, UUIDMixin):
    """Immutable log entry for a deployment."""

    __tablename__ = "deployment_logs"

    __table_args__ = (
        Index("ix_deployment_logs_dep_created", "deployment_id", "created_at"),
        Index("ix_deployment_logs_dep_level", "deployment_id", "level"),
    )

    deployment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    build_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployment_builds.id", ondelete="SET NULL"),
        nullable=True,
    )
    level: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="info"
    )
    source: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="runtime"
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
        index=True,
    )
    metadata_: Mapped[dict] = mapped_column(
        "metadata",
        JSON(astext_type=Text()),
        nullable=False,
        server_default="{}",
    )

    # Relationships
    deployment: Mapped["Deployment"] = relationship(
        "Deployment",
        back_populates="logs",
    )
    build: Mapped[Optional["DeploymentBuild"]] = relationship(
        "DeploymentBuild",
        back_populates="logs",
    )


class RuntimeInstance(Base, UUIDMixin, TimestampMixin):
    """A running container/pod instance for a deployment."""

    __tablename__ = "runtime_instances"

    __table_args__ = (
        Index("ix_runtime_instances_deployment_id", "deployment_id"),
    )

    deployment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    instance_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="starting"
    )
    host: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    port: Mapped[int] = mapped_column(Integer, nullable=False, server_default="8080")
    replica_index: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    stopped_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    health_check_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    last_health_check: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_healthy: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )

    # Relationships
    deployment: Mapped["Deployment"] = relationship(
        "Deployment",
        back_populates="runtime_instances",
    )


class RuntimeMetric(Base, UUIDMixin):
    """Immutable time-series metric snapshot for a deployment."""

    __tablename__ = "runtime_metrics"

    __table_args__ = (
        Index("ix_runtime_metrics_deployment_id", "deployment_id"),
        Index("ix_runtime_metrics_timestamp", "timestamp"),
    )

    deployment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
        index=True,
    )
    request_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    avg_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, server_default="0")
    p95_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, server_default="0")
    total_tokens_used: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, server_default="0")
    cpu_usage_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_usage_mb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    active_replicas: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")

    # Relationships
    deployment: Mapped["Deployment"] = relationship(
        "Deployment",
        back_populates="metrics",
    )


class RuntimeRequest(Base, UUIDMixin):
    """Immutable record of a single inbound request to a deployment."""

    __tablename__ = "runtime_requests"

    __table_args__ = (
        Index("ix_runtime_requests_dep_created", "deployment_id", "created_at"),
        Index("ix_runtime_requests_deployment_id", "deployment_id"),
    )

    deployment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    request_id: Mapped[str] = mapped_column(String(100), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(255), nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False, server_default="0.0")
    user_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
        index=True,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    deployment: Mapped["Deployment"] = relationship(
        "Deployment",
        back_populates="runtime_requests",
    )


class RuntimeSecret(Base, UUIDMixin, TimestampMixin):
    """Encrypted secret/env-var for a deployment."""

    __tablename__ = "runtime_secrets"

    __table_args__ = (
        Index("ix_runtime_secrets_deployment_id", "deployment_id"),
        UniqueConstraint("deployment_id", "key_name", name="uq_runtime_secrets_dep_key"),
    )

    deployment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    key_name: Mapped[str] = mapped_column(String(255), nullable=False)
    encrypted_value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    last_rotated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    deployment: Mapped["Deployment"] = relationship(
        "Deployment",
        back_populates="secrets",
    )


class UsageRecord(Base, UUIDMixin, TimestampMixin):
    """Aggregated billing usage for a deployment within a time period."""

    __tablename__ = "usage_records"

    __table_args__ = (
        Index("ix_usage_records_deployment_id", "deployment_id"),
        Index("ix_usage_records_project_id", "project_id"),
        Index("ix_usage_records_period_start", "period_start"),
    )

    deployment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    total_requests: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, server_default="0.0")
    runtime_hours: Mapped[float] = mapped_column(Float, nullable=False, server_default="0.0")
    is_billed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")


class ScalingEvent(Base, UUIDMixin):
    """Immutable record of a replica scaling action."""

    __tablename__ = "runtime_scaling_events"

    __table_args__ = (
        Index("ix_runtime_scaling_events_deployment_id", "deployment_id"),
        Index("ix_runtime_scaling_events_created_at", "created_at"),
    )

    deployment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("deployments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_replicas: Mapped[int] = mapped_column(Integer, nullable=False)
    to_replicas: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    triggered_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default="now()",
        index=True,
    )

    # Relationships
    deployment: Mapped["Deployment"] = relationship(
        "Deployment",
        back_populates="scaling_events",
    )
