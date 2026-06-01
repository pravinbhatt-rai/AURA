from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database.base import Base


class GatewayRoute(Base):
    __tablename__ = "gateway_routes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    route_id: Mapped[str] = mapped_column(String(64), nullable=False)
    workspace_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agent_deployments.id", ondelete="CASCADE"), nullable=True)
    endpoint_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    hostname: Mapped[str] = mapped_column(String(255), nullable=False)
    path_prefix: Mapped[str] = mapped_column(String(255), nullable=False, default="/")
    slug: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    endpoint_type: Mapped[str] = mapped_column(String(32), nullable=False, default="chat")
    auth_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="api_key")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    lb_policy: Mapped[str] = mapped_column(String(32), nullable=False, default="latency")
    preferred_region: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    failover_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    cache_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cache_ttl_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ssl_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    total_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_errors: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class GatewayRequest(Base):
    __tablename__ = "gateway_requests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    route_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    region_used: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    method: Mapped[str] = mapped_column(String(8), nullable=False, default="POST")
    path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source_ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    auth_mode: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    auth_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    cache_hit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    failover_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    lb_decision: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    error_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    tokens_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class GatewayRateLimit(Base):
    __tablename__ = "gateway_rate_limits"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    route_id: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(String(32), nullable=False, default="route")
    requests_per_minute: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    requests_per_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    burst_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
