"""Agent Networking Layer — Batch 38

Revision ID: 038
Revises: 037
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "038"
down_revision: Union[str, None] = "037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── agent_network_nodes ───────────────────────────────────────────────────
    op.create_table(
        "agent_network_nodes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_deployments.id", ondelete="CASCADE"), nullable=True),
        sa.Column("sandbox_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_address", sa.String(255), nullable=False, unique=True),
        # e.g. agent://ws-abc/research-agent
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("node_type", sa.String(32), nullable=False, server_default="agent"),
        # agent | swarm | system | gateway
        sa.Column("status", sa.String(16), nullable=False, server_default="online"),
        # online | offline | degraded
        sa.Column("capabilities", postgresql.JSONB, nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("health_score", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("avg_latency_ms", sa.Float, nullable=True),
        sa.Column("messages_sent", sa.Integer, nullable=False, server_default="0"),
        sa.Column("messages_received", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_seen", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_network_nodes_address", "agent_network_nodes", ["agent_address"])
    op.create_index("ix_network_nodes_workspace", "agent_network_nodes", ["workspace_id"])
    op.create_index("ix_network_nodes_status", "agent_network_nodes", ["status"])
    op.execute(
        "CREATE INDEX ix_network_nodes_online ON agent_network_nodes(workspace_id, health_score DESC) "
        "WHERE status = 'online'"
    )

    # ── agent_network_messages ────────────────────────────────────────────────
    op.create_table(
        "agent_network_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("message_id", sa.String(64), nullable=False, unique=True),
        sa.Column("source_address", sa.String(255), nullable=False),
        sa.Column("destination_address", sa.String(255), nullable=False),
        sa.Column("message_type", sa.String(32), nullable=False, server_default="direct"),
        # direct | broadcast | capability | request | response | event
        sa.Column("payload", postgresql.JSONB, nullable=True),
        sa.Column("correlation_id", sa.String(64), nullable=True),
        sa.Column("reply_to", sa.String(255), nullable=True),
        sa.Column("delivery_status", sa.String(16), nullable=False, server_default="queued"),
        # queued | sent | delivered | failed | dead_letter
        sa.Column("retry_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_retries", sa.Integer, nullable=False, server_default="3"),
        sa.Column("latency_ms", sa.Integer, nullable=True),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_network_messages_source", "agent_network_messages", ["source_address"])
    op.create_index("ix_network_messages_dest", "agent_network_messages", ["destination_address"])
    op.create_index("ix_network_messages_status", "agent_network_messages", ["delivery_status"])
    op.create_index("ix_network_messages_workspace", "agent_network_messages", ["workspace_id"])

    # ── agent_network_presence ────────────────────────────────────────────────
    op.create_table(
        "agent_network_presence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("node_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_network_nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_address", sa.String(255), nullable=False),
        sa.Column("heartbeat_time", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("latency_ms", sa.Float, nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="online"),
        sa.Column("memory_mb", sa.Float, nullable=True),
        sa.Column("cpu_pct", sa.Float, nullable=True),
        sa.Column("tokens_used", sa.Integer, nullable=False, server_default="0"),
    )
    op.create_index("ix_network_presence_node", "agent_network_presence", ["node_id"])
    op.create_index("ix_network_presence_time", "agent_network_presence", ["heartbeat_time"])


def downgrade() -> None:
    op.drop_table("agent_network_presence")
    op.drop_table("agent_network_messages")
    op.drop_table("agent_network_nodes")
