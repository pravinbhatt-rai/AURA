from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base


class AgentDeployment(Base):
    __tablename__ = "agent_deployments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True),
                                                           ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    org_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    agent_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    agent_name: Mapped[str] = mapped_column(String(255), nullable=False)
    agent_source: Mapped[str] = mapped_column(String(32), nullable=False, default="custom")
    agent_source_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    framework: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    image: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    image_tag: Mapped[str] = mapped_column(String(128), nullable=False, default="latest")
    deployment_name: Mapped[str] = mapped_column(String(255), nullable=False)
    deployment_slug: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    deployment_type: Mapped[str] = mapped_column(String(32), nullable=False, default="service")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    status_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    os_resource_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    runtime_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    runtime_session_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    sandbox_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    sandbox_profile: Mapped[str] = mapped_column(String(32), nullable=False, default="tool_user")
    endpoint_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    internal_address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    mesh_address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    cpu_limit: Mapped[str] = mapped_column(String(16), nullable=False, default="500m")
    memory_limit: Mapped[str] = mapped_column(String(16), nullable=False, default="512Mi")
    replica_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    env_vars: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    secrets_required: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    tool_names: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    memory_scopes: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    health_status: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    last_heartbeat: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    restart_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_tool_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    uptime_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    stopped_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    events: Mapped[list[DeploymentEvent]] = relationship("DeploymentEvent", back_populates="deployment",
                                                           cascade="all, delete-orphan")
    memory_mounts: Mapped[list[DeploymentMemoryMount]] = relationship("DeploymentMemoryMount",
                                                                        back_populates="deployment",
                                                                        cascade="all, delete-orphan")
    tool_mounts: Mapped[list[DeploymentTool]] = relationship("DeploymentTool", back_populates="deployment",
                                                               cascade="all, delete-orphan")
    sandbox: Mapped[Optional[Sandbox]] = relationship("Sandbox", back_populates="deployment",
                                                        uselist=False, cascade="all, delete-orphan")


class DeploymentEvent(Base):
    __tablename__ = "deployment_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                       ForeignKey("agent_deployments.id", ondelete="CASCADE"),
                                                       nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    payload: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    deployment: Mapped[AgentDeployment] = relationship("AgentDeployment", back_populates="events")


class DeploymentMemoryMount(Base):
    __tablename__ = "deployment_memory_mounts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                       ForeignKey("agent_deployments.id", ondelete="CASCADE"),
                                                       nullable=False)
    memory_scope: Mapped[str] = mapped_column(String(32), nullable=False)
    memory_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    memory_backend: Mapped[str] = mapped_column(String(32), nullable=False, default="postgres")
    mount_path: Mapped[str] = mapped_column(String(128), nullable=False, default="/memory")
    is_writable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    mounted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    deployment: Mapped[AgentDeployment] = relationship("AgentDeployment", back_populates="memory_mounts")


class DeploymentTool(Base):
    __tablename__ = "deployment_tools"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                       ForeignKey("agent_deployments.id", ondelete="CASCADE"),
                                                       nullable=False)
    tool_name: Mapped[str] = mapped_column(String(128), nullable=False)
    permission_level: Mapped[str] = mapped_column(String(16), nullable=False, default="read")
    permission_codes: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    mount_path: Mapped[str] = mapped_column(String(128), nullable=False, default="/tools")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    mounted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    deployment: Mapped[AgentDeployment] = relationship("AgentDeployment", back_populates="tool_mounts")


class Sandbox(Base):
    __tablename__ = "sandboxes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    deployment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                       ForeignKey("agent_deployments.id", ondelete="CASCADE"),
                                                       nullable=False)
    sandbox_name: Mapped[str] = mapped_column(String(255), nullable=False)
    sandbox_type: Mapped[str] = mapped_column(String(32), nullable=False, default="standard")
    sandbox_profile: Mapped[str] = mapped_column(String(32), nullable=False, default="tool_user")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="creating")
    filesystem_root: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    allowed_paths: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    disk_used_mb: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    network_policy: Mapped[str] = mapped_column(String(32), nullable=False, default="deny_all")
    allowed_domains: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    resource_limits: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    resource_used: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    sandbox_address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    network_identity: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    violations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_heartbeat: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cpu_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_mb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    destroyed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    deployment: Mapped[AgentDeployment] = relationship("AgentDeployment", back_populates="sandbox")
    mounts: Mapped[list[SandboxMount]] = relationship("SandboxMount", back_populates="sandbox",
                                                        cascade="all, delete-orphan")
    rt_events: Mapped[list[SandboxRtEvent]] = relationship("SandboxRtEvent", back_populates="sandbox",
                                                             cascade="all, delete-orphan")


class SandboxMount(Base):
    __tablename__ = "sandbox_mounts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sandbox_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("sandboxes.id", ondelete="CASCADE"), nullable=False)
    mount_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    target: Mapped[str] = mapped_column(String(255), nullable=False)
    is_writable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    mount_config: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    mounted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    sandbox: Mapped[Sandbox] = relationship("Sandbox", back_populates="mounts")


class SandboxRtEvent(Base):
    __tablename__ = "sandbox_rt_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sandbox_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("sandboxes.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    payload: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    was_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    sandbox: Mapped[Sandbox] = relationship("Sandbox", back_populates="rt_events")
