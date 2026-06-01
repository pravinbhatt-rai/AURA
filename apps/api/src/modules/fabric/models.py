from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class FabricRegion(Base):
    __tablename__ = "fabric_regions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    geography: Mapped[str] = mapped_column(String(64), nullable=False)
    cloud_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="cloud_agnostic")
    endpoint: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    supports_gpu: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    supports_edge: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    compliance_zones: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    latency_baseline_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost_multiplier: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    max_clusters: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    clusters: Mapped[list[FabricCluster]] = relationship("FabricCluster", back_populates="region",
                                                          cascade="all, delete-orphan")


class FabricCluster(Base):
    __tablename__ = "fabric_clusters"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    region_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                   ForeignKey("fabric_regions.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    cluster_type: Mapped[str] = mapped_column(String(32), nullable=False, default="kubernetes")
    k8s_version: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    api_endpoint: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="provisioning")
    node_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_cpu: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_memory_gb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_gpu: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    used_cpu: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    used_memory_gb: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    active_deployments: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_pods: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_edge: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    labels: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    config: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    last_heartbeat: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    region: Mapped[FabricRegion] = relationship("FabricRegion", back_populates="clusters")
    nodes: Mapped[list[FabricNode]] = relationship("FabricNode", back_populates="cluster",
                                                    cascade="all, delete-orphan")
    deployments: Mapped[list[FabricDeployment]] = relationship("FabricDeployment", back_populates="cluster",
                                                                 cascade="all, delete-orphan")


class FabricNode(Base):
    __tablename__ = "fabric_nodes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cluster_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("fabric_clusters.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    node_type: Mapped[str] = mapped_column(String(32), nullable=False, default="worker")
    instance_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ready")
    cpu_cores: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_gb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gpu_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gpu_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    used_cpu: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    used_memory_gb: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    pod_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_spot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    taints: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    labels: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    last_heartbeat: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    cluster: Mapped[FabricCluster] = relationship("FabricCluster", back_populates="nodes")


class FabricDeployment(Base):
    __tablename__ = "fabric_deployments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cluster_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("fabric_clusters.id", ondelete="CASCADE"), nullable=False)
    org_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    agent_name: Mapped[str] = mapped_column(String(255), nullable=False)
    namespace: Mapped[str] = mapped_column(String(128), nullable=False, default="default")
    workload_type: Mapped[str] = mapped_column(String(32), nullable=False, default="deployment")
    strategy: Mapped[str] = mapped_column(String(32), nullable=False, default="rolling")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    desired_replicas: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ready_replicas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    image: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    image_tag: Mapped[str] = mapped_column(String(128), nullable=False, default="latest")
    resources: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    env_vars: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    secrets: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    labels: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    annotations: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    endpoint: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    canary_weight: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    previous_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    cost_per_hour_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    cluster: Mapped[FabricCluster] = relationship("FabricCluster", back_populates="deployments")
    scaling: Mapped[Optional[FabricScaling]] = relationship("FabricScaling", back_populates="deployment",
                                                              uselist=False, cascade="all, delete-orphan")


class FabricRoute(Base):
    __tablename__ = "fabric_routes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_name: Mapped[str] = mapped_column(String(255), nullable=False)
    org_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    primary_cluster_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    failover_cluster_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    routing_policy: Mapped[str] = mapped_column(String(32), nullable=False, default="latency")
    traffic_splits: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    health_check_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class FabricScaling(Base):
    __tablename__ = "fabric_scaling"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                       ForeignKey("fabric_deployments.id", ondelete="CASCADE"),
                                                       nullable=False)
    min_replicas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_replicas: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    current_replicas: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    target_cpu_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=70)
    target_memory_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=80)
    target_rps: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    target_queue_depth: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    target_token_throughput: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    scale_down_delay_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    scale_up_cooldown_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    use_spot_for_burst: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    scale_to_zero: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_scale_event: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_scale_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    deployment: Mapped[FabricDeployment] = relationship("FabricDeployment", back_populates="scaling")


class FabricHealth(Base):
    __tablename__ = "fabric_health"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(255), nullable=False)
    entity_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    cpu_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    disk_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    request_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_rate_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    p99_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    availability_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    details: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class FabricFailover(Base):
    __tablename__ = "fabric_failovers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trigger_entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    trigger_entity_id: Mapped[str] = mapped_column(String(255), nullable=False)
    trigger_entity_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    trigger_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_cluster_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    target_cluster_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    source_region: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    target_region: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    deployments_migrated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="initiated")
    rto_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rpo_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    initiated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class FabricCapacity(Base):
    __tablename__ = "fabric_capacity"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cluster_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("fabric_clusters.id", ondelete="CASCADE"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    total_cpu: Mapped[float] = mapped_column(Float, nullable=False)
    used_cpu: Mapped[float] = mapped_column(Float, nullable=False)
    total_memory_gb: Mapped[float] = mapped_column(Float, nullable=False)
    used_memory_gb: Mapped[float] = mapped_column(Float, nullable=False)
    total_gpu: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    used_gpu: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    node_count: Mapped[int] = mapped_column(Integer, nullable=False)
    pod_count: Mapped[int] = mapped_column(Integer, nullable=False)
    deployment_count: Mapped[int] = mapped_column(Integer, nullable=False)
    cpu_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False)
    memory_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False)
    cost_per_hour_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)


class FabricRegistry(Base):
    __tablename__ = "fabric_registry"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    artifact_type: Mapped[str] = mapped_column(String(32), nullable=False)
    tag: Mapped[str] = mapped_column(String(128), nullable=False, default="latest")
    digest: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    size_mb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    registry_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    scan_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    scan_results: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    vulnerabilities_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
