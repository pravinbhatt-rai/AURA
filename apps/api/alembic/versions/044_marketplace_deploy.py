"""Marketplace Deployment System — Batch 44

Revision ID: 044
Revises: 043
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "044"
down_revision: Union[str, None] = "043"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── marketplace_deployments ───────────────────────────────────────────────
    op.create_table(
        "marketplace_deployments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_listings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_deployments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("endpoint_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sandbox_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("gateway_route_id", sa.String(64), nullable=True),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("version_installed", sa.String(32), nullable=False, server_default="1.0.0"),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("sandbox_profile", sa.String(32), nullable=False, server_default="tool_user"),
        sa.Column("tool_names_mounted", postgresql.JSONB, nullable=True),
        sa.Column("memory_scopes_mounted", postgresql.JSONB, nullable=True),
        sa.Column("endpoint_url", sa.Text, nullable=True),
        sa.Column("public_url", sa.Text, nullable=True),
        # deployment_status: pending | deploying | running | failed | stopped | upgrading
        sa.Column("deployment_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("health_status", sa.String(16), nullable=False, server_default="unknown"),
        sa.Column("dependency_check_passed", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("dependencies_resolved", postgresql.JSONB, nullable=True),
        sa.Column("deployment_time_seconds", sa.Float, nullable=True),
        sa.Column("installed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deployed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_mktpl_deployments_listing", "marketplace_deployments", ["listing_id"])
    op.create_index("ix_mktpl_deployments_user", "marketplace_deployments", ["user_id"])
    op.create_index("ix_mktpl_deployments_status", "marketplace_deployments", ["deployment_status"])

    # ── marketplace_installations ─────────────────────────────────────────────
    op.create_table(
        "marketplace_installations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("marketplace_listings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("version", sa.String(32), nullable=False, server_default="1.0.0"),
        # install_type: private | workspace | organization
        sa.Column("install_type", sa.String(32), nullable=False, server_default="private"),
        sa.Column("auto_deploy", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("config_overrides", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_mktpl_installs_listing", "marketplace_installations", ["listing_id"])
    op.create_index("ix_mktpl_installs_user", "marketplace_installations", ["user_id"])


def downgrade() -> None:
    op.drop_table("marketplace_installations")
    op.drop_table("marketplace_deployments")
