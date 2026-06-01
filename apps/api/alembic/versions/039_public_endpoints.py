"""Public Agent Endpoint System — Batch 39

Revision ID: 039
Revises: 038
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "039"
down_revision: Union[str, None] = "038"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── agent_endpoints ───────────────────────────────────────────────────────
    op.create_table(
        "agent_endpoints",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_deployments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sandbox_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("network_node_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("endpoint_name", sa.String(255), nullable=False),
        sa.Column("endpoint_slug", sa.String(255), nullable=False, unique=True),
        sa.Column("full_url", sa.Text, nullable=False),
        # e.g. https://agent.aura.ai/research-agent
        sa.Column("internal_url", sa.Text, nullable=True),
        sa.Column("endpoint_type", sa.String(32), nullable=False, server_default="chat"),
        # chat | api | webhook | stream
        sa.Column("auth_mode", sa.String(32), nullable=False, server_default="api_key"),
        # public | api_key | workspace | private
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        # active | disabled | suspended
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("supported_methods", postgresql.JSONB, nullable=True),
        # ["POST", "GET"]
        sa.Column("rate_limit_mode", sa.String(16), nullable=False, server_default="basic"),
        # none | basic | strict
        sa.Column("rate_limit_per_hour", sa.Integer, nullable=False, server_default="100"),
        sa.Column("request_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("avg_latency_ms", sa.Float, nullable=True),
        sa.Column("last_accessed", sa.DateTime(timezone=True), nullable=True),
        # future: custom domain
        sa.Column("custom_domain", sa.String(255), nullable=True),
        sa.Column("domain_verified", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("ssl_enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_agent_endpoints_slug", "agent_endpoints", ["endpoint_slug"])
    op.create_index("ix_agent_endpoints_deployment", "agent_endpoints", ["deployment_id"])
    op.create_index("ix_agent_endpoints_workspace", "agent_endpoints", ["workspace_id"])
    op.execute(
        "CREATE INDEX ix_agent_endpoints_active ON agent_endpoints(endpoint_slug) "
        "WHERE status = 'active'"
    )

    # ── endpoint_requests ─────────────────────────────────────────────────────
    op.create_table(
        "endpoint_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("endpoint_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_endpoints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("source_ip", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.Text, nullable=True),
        sa.Column("method", sa.String(8), nullable=False, server_default="POST"),
        sa.Column("path", sa.Text, nullable=True),
        sa.Column("status_code", sa.Integer, nullable=True),
        sa.Column("latency_ms", sa.Float, nullable=True),
        sa.Column("tokens_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_endpoint_requests_endpoint", "endpoint_requests", ["endpoint_id"])
    op.create_index("ix_endpoint_requests_created", "endpoint_requests", ["created_at"])

    # ── endpoint_api_keys ─────────────────────────────────────────────────────
    op.create_table(
        "endpoint_api_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("endpoint_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_endpoints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("key_name", sa.String(128), nullable=False),
        sa.Column("key_hash", sa.String(128), nullable=False),
        # Store only SHA-256 hash — never plaintext
        sa.Column("key_prefix", sa.String(12), nullable=False),
        # First 8 chars for display: aura_xxxx...
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        # active | revoked | expired
        sa.Column("last_used", sa.DateTime(timezone=True), nullable=True),
        sa.Column("use_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_endpoint_api_keys_endpoint", "endpoint_api_keys", ["endpoint_id"])
    op.create_index("ix_endpoint_api_keys_hash", "endpoint_api_keys", ["key_hash"])


def downgrade() -> None:
    op.drop_table("endpoint_api_keys")
    op.drop_table("endpoint_requests")
    op.drop_table("agent_endpoints")
