"""Agent Communication Layer — Agent Mesh

Revision ID: 014
Revises: 013
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "014"
down_revision: Union[str, None] = "013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Enums ──────────────────────────────────────────────────────────────────

    op.execute("""
        CREATE TYPE message_type_enum AS ENUM (
            'task', 'event', 'notification', 'result',
            'error', 'heartbeat', 'ack', 'broadcast'
        )
    """)

    op.execute("""
        CREATE TYPE message_status_enum AS ENUM (
            'pending', 'queued', 'delivered', 'processing',
            'completed', 'failed', 'dead_lettered', 'expired', 'cancelled'
        )
    """)

    op.execute("""
        CREATE TYPE task_priority_enum AS ENUM (
            'low', 'normal', 'high', 'critical'
        )
    """)

    op.execute("""
        CREATE TYPE mailbox_status_enum AS ENUM (
            'active', 'paused', 'draining', 'offline', 'suspended'
        )
    """)

    # ── agent_mailboxes ───────────────────────────────────────────────────────
    # One per deployed agent. Address = agent://workspace/name

    op.create_table(
        "agent_mailboxes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("runtime_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        # Address scheme: agent://workspace_slug/agent_name
        sa.Column("agent_address", sa.String(512), nullable=False, unique=True),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("workspace_slug", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("description", sa.Text, nullable=True),

        # Capabilities for discovery routing
        sa.Column("capabilities", postgresql.JSONB, nullable=True),   # ["web_search", "summarization"]
        sa.Column("skills", postgresql.JSONB, nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),

        # Runtime location
        sa.Column("endpoint_url", sa.String(512), nullable=True),
        sa.Column("runtime_type", sa.String(64), nullable=True),      # in_process | container | remote

        # Status
        sa.Column("status", postgresql.ENUM(name="mailbox_status_enum", create_type=False), nullable=False, server_default="offline"),
        sa.Column("is_discoverable", sa.Boolean, nullable=False, server_default="true"),

        # Queue stats
        sa.Column("pending_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("processing_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_received", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("total_sent", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("total_failed", sa.Integer, nullable=False, server_default="0"),

        # Health
        sa.Column("last_heartbeat", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),

        # Security
        sa.Column("public_key", sa.Text, nullable=True),
        sa.Column("allowed_senders", postgresql.JSONB, nullable=True),   # null = allow all
        sa.Column("blocked_senders", postgresql.JSONB, nullable=True),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_agent_mailboxes_project_id", "agent_mailboxes", ["project_id"])
    op.create_index("ix_agent_mailboxes_status", "agent_mailboxes", ["status"])
    op.create_index("ix_agent_mailboxes_workspace_slug", "agent_mailboxes", ["workspace_slug"])
    op.create_index("ix_agent_mailboxes_capabilities", "agent_mailboxes", ["capabilities"], postgresql_using="gin")

    # ── agent_messages ────────────────────────────────────────────────────────

    op.create_table(
        "mesh_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),

        # Addressing
        sa.Column("sender_address", sa.String(512), nullable=False),
        sa.Column("receiver_address", sa.String(512), nullable=False),
        sa.Column("reply_to", sa.String(512), nullable=True),
        sa.Column("correlation_id", sa.String(128), nullable=True),    # links request ↔ response

        # Content
        sa.Column("message_type", postgresql.ENUM(name="message_type_enum", create_type=False), nullable=False),
        sa.Column("payload", postgresql.JSONB, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),

        # Routing
        sa.Column("priority", postgresql.ENUM(name="task_priority_enum", create_type=False), nullable=False, server_default="normal"),
        sa.Column("route_key", sa.String(255), nullable=True),         # capability/skill used for routing

        # Delivery
        sa.Column("status", postgresql.ENUM(name="message_status_enum", create_type=False), nullable=False, server_default="pending"),
        sa.Column("delivery_attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer, nullable=False, server_default="3"),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),

        # Tracing & reliability
        sa.Column("trace_id", sa.String(128), nullable=True, index=True),
        sa.Column("idempotency_key", sa.String(255), nullable=True, unique=True),
        sa.Column("version", sa.String(16), nullable=False, server_default="1.0"),

        # TTL
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),

        # Error info
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("dlq_reason", sa.Text, nullable=True),

        # Latency tracking
        sa.Column("latency_ms", sa.Float, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_mesh_messages_project_id", "mesh_messages", ["project_id"])
    op.create_index("ix_mesh_messages_receiver", "mesh_messages", ["receiver_address"])
    op.create_index("ix_mesh_messages_sender", "mesh_messages", ["sender_address"])
    op.create_index("ix_mesh_messages_status", "mesh_messages", ["status"])
    op.create_index("ix_mesh_messages_correlation_id", "mesh_messages", ["correlation_id"])
    op.create_index("ix_mesh_messages_created_at", "mesh_messages", ["created_at"])

    # ── agent_tasks ────────────────────────────────────────────────────────────

    op.create_table(
        "mesh_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("message_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_messages.id", ondelete="SET NULL"), nullable=True),

        sa.Column("task_name", sa.String(255), nullable=False),
        sa.Column("sender_address", sa.String(512), nullable=False),
        sa.Column("assignee_address", sa.String(512), nullable=False),
        sa.Column("capability_required", sa.String(255), nullable=True),

        sa.Column("priority", postgresql.ENUM(name="task_priority_enum", create_type=False), nullable=False, server_default="normal"),
        sa.Column("status", postgresql.ENUM(name="message_status_enum", create_type=False), nullable=False, server_default="pending"),
        sa.Column("input_data", postgresql.JSONB, nullable=True),
        sa.Column("output_data", postgresql.JSONB, nullable=True),
        sa.Column("context", postgresql.JSONB, nullable=True),
        sa.Column("trace_id", sa.String(128), nullable=True),
        sa.Column("idempotency_key", sa.String(255), nullable=True, unique=True),

        sa.Column("attempt_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer, nullable=False, server_default="3"),
        sa.Column("timeout_seconds", sa.Integer, nullable=False, server_default="300"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("latency_ms", sa.Float, nullable=True),

        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_mesh_tasks_project_id", "mesh_tasks", ["project_id"])
    op.create_index("ix_mesh_tasks_assignee", "mesh_tasks", ["assignee_address"])
    op.create_index("ix_mesh_tasks_status", "mesh_tasks", ["status"])
    op.create_index("ix_mesh_tasks_trace_id", "mesh_tasks", ["trace_id"])

    # ── agent_events ───────────────────────────────────────────────────────────

    op.create_table(
        "agent_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("message_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_messages.id", ondelete="SET NULL"), nullable=True),

        sa.Column("event_name", sa.String(255), nullable=False),
        sa.Column("publisher_address", sa.String(512), nullable=False),
        sa.Column("payload", postgresql.JSONB, nullable=True),
        sa.Column("trace_id", sa.String(128), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_agent_events_project_id", "agent_events", ["project_id"])
    op.create_index("ix_agent_events_publisher", "agent_events", ["publisher_address"])
    op.create_index("ix_agent_events_occurred_at", "agent_events", ["occurred_at"])

    # ── agent_routes ───────────────────────────────────────────────────────────

    op.create_table(
        "agent_routes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("mailbox_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_mailboxes.id", ondelete="CASCADE"), nullable=False),

        sa.Column("route_type", sa.String(64), nullable=False),        # capability | skill | tag | address
        sa.Column("route_key", sa.String(255), nullable=False),        # e.g., "web_search"
        sa.Column("agent_address", sa.String(512), nullable=False),
        sa.Column("priority_score", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("success_rate", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("avg_latency_ms", sa.Float, nullable=True),
        sa.Column("total_routed", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("project_id", "route_type", "route_key", "agent_address", name="uq_agent_route"),
    )
    op.create_index("ix_agent_routes_project_id", "agent_routes", ["project_id"])
    op.create_index("ix_agent_routes_route_key", "agent_routes", ["route_key"])
    op.create_index("ix_agent_routes_agent_address", "agent_routes", ["agent_address"])

    # ── agent_heartbeats ───────────────────────────────────────────────────────

    op.create_table(
        "agent_heartbeats",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("mailbox_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_mailboxes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_address", sa.String(512), nullable=False),
        sa.Column("is_healthy", sa.Boolean, nullable=False),
        sa.Column("latency_ms", sa.Float, nullable=True),
        sa.Column("pending_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),
        sa.Column("beat_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_agent_heartbeats_mailbox_id", "agent_heartbeats", ["mailbox_id"])
    op.create_index("ix_agent_heartbeats_beat_at", "agent_heartbeats", ["beat_at"])

    # ── agent_permissions ─────────────────────────────────────────────────────

    op.create_table(
        "agent_permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("granter_address", sa.String(512), nullable=False),  # agent giving permission
        sa.Column("grantee_address", sa.String(512), nullable=False),  # agent receiving permission
        sa.Column("permission", sa.String(64), nullable=False),        # send | receive | broadcast | admin
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("granter_address", "grantee_address", "permission", name="uq_agent_permission"),
    )
    op.create_index("ix_agent_permissions_project_id", "agent_permissions", ["project_id"])
    op.create_index("ix_agent_permissions_grantee", "agent_permissions", ["grantee_address"])

    # ── agent_collaborations ── learning layer ─────────────────────────────────

    op.create_table(
        "agent_collaborations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_a", sa.String(512), nullable=False),
        sa.Column("agent_b", sa.String(512), nullable=False),
        sa.Column("interaction_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("success_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("failure_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("avg_latency_ms", sa.Float, nullable=True),
        sa.Column("last_interacted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("project_id", "agent_a", "agent_b", name="uq_collaboration"),
    )
    op.create_index("ix_collaborations_project_id", "agent_collaborations", ["project_id"])
    op.create_index("ix_collaborations_agent_a", "agent_collaborations", ["agent_a"])


def downgrade() -> None:
    op.drop_table("agent_collaborations")
    op.drop_table("agent_permissions")
    op.drop_table("agent_heartbeats")
    op.drop_table("agent_routes")
    op.drop_table("agent_events")
    op.drop_table("mesh_tasks")
    op.drop_table("mesh_messages")
    op.drop_table("agent_mailboxes")

    op.execute("DROP TYPE IF EXISTS mailbox_status_enum")
    op.execute("DROP TYPE IF EXISTS task_priority_enum")
    op.execute("DROP TYPE IF EXISTS message_status_enum")
    op.execute("DROP TYPE IF EXISTS message_type_enum")
