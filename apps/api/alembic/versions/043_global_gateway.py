"""Global Agent Gateway — Batch 43

Revision ID: 043
Revises: 042
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "043"
down_revision: Union[str, None] = "042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── gateway_routes ────────────────────────────────────────────────────────
    op.create_table(
        "gateway_routes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("route_id", sa.String(64), nullable=False, unique=True),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_deployments.id", ondelete="CASCADE"), nullable=True),
        sa.Column("endpoint_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("hostname", sa.String(255), nullable=False),
        # e.g. agent.aura.ai or custom domain
        sa.Column("path_prefix", sa.String(255), nullable=False, server_default="/"),
        sa.Column("slug", sa.String(255), nullable=True),
        sa.Column("endpoint_type", sa.String(32), nullable=False, server_default="chat"),
        sa.Column("auth_mode", sa.String(32), nullable=False, server_default="api_key"),
        # status: active | disabled | maintenance | suspended
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("lb_policy", sa.String(32), nullable=False, server_default="latency"),
        # round_robin | latency | least_load | region_affinity | compliance
        sa.Column("preferred_region", sa.String(64), nullable=True),
        sa.Column("failover_enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("cache_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("cache_ttl_seconds", sa.Integer, nullable=False, server_default="0"),
        sa.Column("ssl_enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("total_requests", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_errors", sa.Integer, nullable=False, server_default="0"),
        sa.Column("avg_latency_ms", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_gateway_routes_slug", "gateway_routes", ["slug"])
    op.create_index("ix_gateway_routes_hostname", "gateway_routes", ["hostname"])
    op.create_index("ix_gateway_routes_workspace", "gateway_routes", ["workspace_id"])
    op.execute(
        "CREATE INDEX ix_gateway_routes_active ON gateway_routes(slug, hostname) "
        "WHERE status = 'active'"
    )

    # ── gateway_requests ──────────────────────────────────────────────────────
    op.create_table(
        "gateway_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("route_id", sa.String(64), nullable=True),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("region_used", sa.String(64), nullable=True),
        sa.Column("method", sa.String(8), nullable=False, server_default="POST"),
        sa.Column("path", sa.Text, nullable=True),
        sa.Column("status_code", sa.Integer, nullable=True),
        sa.Column("latency_ms", sa.Float, nullable=True),
        sa.Column("source_ip", sa.String(64), nullable=True),
        sa.Column("auth_mode", sa.String(32), nullable=True),
        sa.Column("auth_passed", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("cache_hit", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("failover_used", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("lb_decision", sa.String(32), nullable=True),
        sa.Column("error_type", sa.String(64), nullable=True),
        sa.Column("tokens_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_gateway_requests_route", "gateway_requests", ["route_id"])
    op.create_index("ix_gateway_requests_created", "gateway_requests", ["created_at"])
    op.create_index("ix_gateway_requests_status", "gateway_requests", ["status_code"])

    # ── gateway_rate_limits ───────────────────────────────────────────────────
    op.create_table(
        "gateway_rate_limits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("route_id", sa.String(64), nullable=False),
        sa.Column("scope", sa.String(32), nullable=False, server_default="route"),
        # route | workspace | api_key | ip
        sa.Column("requests_per_minute", sa.Integer, nullable=False, server_default="60"),
        sa.Column("requests_per_hour", sa.Integer, nullable=False, server_default="1000"),
        sa.Column("burst_limit", sa.Integer, nullable=False, server_default="20"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_gateway_rate_limits_route", "gateway_rate_limits", ["route_id"])


def downgrade() -> None:
    op.drop_table("gateway_rate_limits")
    op.drop_table("gateway_requests")
    op.drop_table("gateway_routes")
