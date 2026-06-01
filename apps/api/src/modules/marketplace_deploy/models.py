from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database.base import Base


class MarketplaceDeployment(Base):
    __tablename__ = "marketplace_deployments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("marketplace_listings.id", ondelete="CASCADE"),
                                                    nullable=False)
    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True),
                                                                ForeignKey("agent_deployments.id", ondelete="SET NULL"),
                                                                nullable=True)
    endpoint_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    sandbox_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    gateway_route_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    workspace_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True),
                                                          ForeignKey("users.id", ondelete="SET NULL"),
                                                          nullable=True)
    version_installed: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    agent_name: Mapped[str] = mapped_column(String(255), nullable=False)
    sandbox_profile: Mapped[str] = mapped_column(String(32), nullable=False, default="tool_user")
    tool_names_mounted: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    memory_scopes_mounted: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    endpoint_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    public_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    deployment_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    health_status: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    dependency_check_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    dependencies_resolved: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    deployment_time_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    installed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deployed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class MarketplaceInstallation(Base):
    __tablename__ = "marketplace_installations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),
                                                    ForeignKey("marketplace_listings.id", ondelete="CASCADE"),
                                                    nullable=False)
    workspace_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True),
                                                          ForeignKey("users.id", ondelete="SET NULL"),
                                                          nullable=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    install_type: Mapped[str] = mapped_column(String(32), nullable=False, default="private")
    auto_deploy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    config_overrides: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
