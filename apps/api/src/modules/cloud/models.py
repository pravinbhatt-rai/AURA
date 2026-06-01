from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID, ENUM as pgENUM
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class CloudCluster(Base):
    __tablename__ = "cloud_clusters"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    cluster_type: Mapped[str] = mapped_column(String(64), nullable=False, default="docker")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    endpoint: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    region: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    phase: Mapped[str] = mapped_column(String(16), nullable=False, default="A")
    total_cpu_cores: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_memory_gb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    used_cpu_cores: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    used_memory_gb: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    config: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class CloudImage(Base):
    __tablename__ = "cloud_images"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    repository_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    tag: Mapped[str] = mapped_column(String(128), nullable=False, default="latest")
    full_name: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    digest: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    framework: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    build_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    build_log: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    build_duration_s: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dockerfile_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    build_args: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    scan_passed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    vulnerabilities: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    labels: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    built_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class CloudDeployment(Base):
    __tablename__ = "cloud_deployments"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    cluster_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_clusters.id", ondelete="SET NULL"), nullable=True)
    image_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_images.id", ondelete="SET NULL"), nullable=True)
    repository_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, unique=True)
    framework: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")

    cpu_request: Mapped[float] = mapped_column(Float, nullable=False, default=0.25)
    cpu_limit: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    memory_request_mb: Mapped[int] = mapped_column(Integer, nullable=False, default=256)
    memory_limit_mb: Mapped[int] = mapped_column(Integer, nullable=False, default=512)
    port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    replicas_desired: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    replicas_ready: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    min_replicas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_replicas: Mapped[int] = mapped_column(Integer, nullable=False, default=10)

    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    rollout_strategy: Mapped[str] = mapped_column(String(32), nullable=False, default="rolling")

    env_vars: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    entrypoint: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_deployed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_healthy_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    replicas: Mapped[list[CloudReplica]] = relationship("CloudReplica", back_populates="deployment", cascade="all, delete-orphan")
    networking: Mapped[Optional[CloudNetworking]] = relationship("CloudNetworking", back_populates="deployment", uselist=False, cascade="all, delete-orphan")
    autoscaling: Mapped[Optional[CloudAutoscaling]] = relationship("CloudAutoscaling", back_populates="deployment", uselist=False, cascade="all, delete-orphan")
    events: Mapped[list[CloudEvent]] = relationship("CloudEvent", back_populates="deployment", cascade="all, delete-orphan")


class CloudReplica(Base):
    __tablename__ = "cloud_replicas"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False)
    cluster_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_clusters.id", ondelete="SET NULL"), nullable=True)
    replica_index: Mapped[int] = mapped_column(Integer, nullable=False)
    container_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    container_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    host_ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    container_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    host_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cpu_usage_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_usage_mb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    restart_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_health_check: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_healthy: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    deployment: Mapped[CloudDeployment] = relationship("CloudDeployment", back_populates="replicas")


class CloudNetworking(Base):
    __tablename__ = "cloud_networking"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False, unique=True)
    public_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    internal_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    custom_domain: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tls_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tls_cert_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    port: Mapped[int] = mapped_column(Integer, nullable=False, default=8080)
    protocol: Mapped[str] = mapped_column(String(16), nullable=False, default="http")
    rate_limit_rpm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    allowed_origins: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    deployment: Mapped[CloudDeployment] = relationship("CloudDeployment", back_populates="networking")


class CloudSecret(Base):
    __tablename__ = "cloud_secrets"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    secret_type: Mapped[str] = mapped_column(String(32), nullable=False, default="api_key")
    encrypted_value: Mapped[str] = mapped_column(Text, nullable=False)
    value_hint: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rotate_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_rotated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    accessed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class CloudAutoscaling(Base):
    __tablename__ = "cloud_autoscaling"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False, unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    scale_to_zero: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    cpu_target_pct: Mapped[float] = mapped_column(Float, nullable=False, default=70.0)
    memory_target_pct: Mapped[float] = mapped_column(Float, nullable=False, default=80.0)
    queue_depth_threshold: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    latency_threshold_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    idle_timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=1800)
    last_scale_event_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_direction: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    deployment: Mapped[CloudDeployment] = relationship("CloudDeployment", back_populates="autoscaling")


class CloudEvent(Base):
    __tablename__ = "cloud_events"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    replica_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    deployment: Mapped[CloudDeployment] = relationship("CloudDeployment", back_populates="events")


class CloudMetric(Base):
    __tablename__ = "cloud_metrics"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False)
    replica_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    metric_name: Mapped[str] = mapped_column(String(128), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    labels: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class CloudLog(Base):
    __tablename__ = "cloud_logs"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False)
    replica_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    level: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    stream: Mapped[str] = mapped_column(String(8), nullable=False, default="stdout")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class CloudResourceAllocation(Base):
    __tablename__ = "cloud_resource_allocations"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False, unique=True)
    cluster_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("cloud_clusters.id", ondelete="SET NULL"), nullable=True)
    allocated_cpu_cores: Mapped[float] = mapped_column(Float, nullable=False)
    allocated_memory_mb: Mapped[int] = mapped_column(Integer, nullable=False)
    allocated_storage_gb: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    gpu_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    network_bandwidth_mbps: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    allocated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
