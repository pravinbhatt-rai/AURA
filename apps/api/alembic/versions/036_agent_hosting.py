"""Persistent Agent Hosting Platform — Batch 36

Revision ID: 036
Revises: 032
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "036"
down_revision: Union[str, None] = "032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── agent_deployments ─────────────────────────────────────────────────────
    op.create_table(
        "agent_deployments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        # agent identity
        sa.Column("agent_id", sa.String(255), nullable=True),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("agent_source", sa.String(32), nullable=False, server_default="custom"),
        # e.g. imported | marketplace | composed | generated | custom
        sa.Column("agent_source_id", sa.String(255), nullable=True),
        # framework
        sa.Column("framework", sa.String(64), nullable=True),
        sa.Column("image", sa.Text, nullable=True),
        sa.Column("image_tag", sa.String(128), nullable=False, server_default="latest"),
        # deployment identity
        sa.Column("deployment_name", sa.String(255), nullable=False),
        sa.Column("deployment_slug", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        # deployment_type: sandbox | service | api | worker
        sa.Column("deployment_type", sa.String(32), nullable=False, server_default="service"),
        # status: pending | starting | running | stopping | stopped | failed | restarting
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("status_reason", sa.Text, nullable=True),
        # OS integration
        sa.Column("os_resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("runtime_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("runtime_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sandbox_id", postgresql.UUID(as_uuid=True), nullable=True),
        # sandbox profile
        sa.Column("sandbox_profile", sa.String(32), nullable=False, server_default="tool_user"),
        # endpoint
        sa.Column("endpoint_url", sa.Text, nullable=True),
        sa.Column("internal_address", sa.String(255), nullable=True),
        # mesh
        sa.Column("mesh_address", sa.String(255), nullable=True),
        # resources
        sa.Column("cpu_limit", sa.String(16), nullable=False, server_default="500m"),
        sa.Column("memory_limit", sa.String(16), nullable=False, server_default="512Mi"),
        sa.Column("replica_count", sa.Integer, nullable=False, server_default="1"),
        # config
        sa.Column("env_vars", postgresql.JSONB, nullable=True),
        sa.Column("secrets_required", postgresql.JSONB, nullable=True),
        sa.Column("tool_names", postgresql.JSONB, nullable=True),
        sa.Column("memory_scopes", postgresql.JSONB, nullable=True),
        # health
        sa.Column("health_status", sa.String(16), nullable=False, server_default="unknown"),
        # healthy | degraded | critical | offline | unknown
        sa.Column("last_heartbeat", sa.DateTime(timezone=True), nullable=True),
        sa.Column("restart_count", sa.Integer, nullable=False, server_default="0"),
        # metrics
        sa.Column("total_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_tool_calls", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_requests", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("uptime_seconds", sa.Integer, nullable=False, server_default="0"),
        # timing
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_agent_deployments_project", "agent_deployments", ["project_id"])
    op.create_index("ix_agent_deployments_status", "agent_deployments", ["status"])
    op.create_index("ix_agent_deployments_agent_id", "agent_deployments", ["agent_id"])
    op.create_index("ix_agent_deployments_org", "agent_deployments", ["org_id"])
    op.create_index("ix_agent_deployments_slug", "agent_deployments", ["deployment_slug"])
    op.execute(
        "CREATE INDEX ix_agent_deployments_running ON agent_deployments(project_id, created_at DESC) "
        "WHERE status = 'running'"
    )

    # ── deployment_events ─────────────────────────────────────────────────────
    op.create_table(
        "deployment_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_deployments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        # deployment_created | deployment_started | deployment_stopped | deployment_failed
        # deployment_scaled | deployment_restarted | deployment_heartbeat | deployment_error
        # tool_mounted | memory_mounted | sandbox_created | runtime_started
        sa.Column("severity", sa.String(16), nullable=False, server_default="info"),
        sa.Column("message", sa.Text, nullable=True),
        sa.Column("payload", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_deployment_events_deployment", "deployment_events", ["deployment_id"])
    op.create_index("ix_deployment_events_type", "deployment_events", ["event_type"])
    op.create_index("ix_deployment_events_created", "deployment_events", ["created_at"])

    # ── deployment_memory_mounts ──────────────────────────────────────────────
    op.create_table(
        "deployment_memory_mounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_deployments.id", ondelete="CASCADE"), nullable=False),
        # memory_scope: private | workspace | swarm | organization
        sa.Column("memory_scope", sa.String(32), nullable=False),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("memory_backend", sa.String(32), nullable=False, server_default="postgres"),
        sa.Column("mount_path", sa.String(128), nullable=False, server_default="/memory"),
        sa.Column("is_writable", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("mounted_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_deployment_memory_mounts_dep", "deployment_memory_mounts", ["deployment_id"])

    # ── deployment_tools ──────────────────────────────────────────────────────
    op.create_table(
        "deployment_tools",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_deployments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tool_name", sa.String(128), nullable=False),
        sa.Column("permission_level", sa.String(16), nullable=False, server_default="read"),
        sa.Column("permission_codes", postgresql.JSONB, nullable=True),
        sa.Column("mount_path", sa.String(128), nullable=False, server_default="/tools"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("mounted_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_deployment_tools_dep", "deployment_tools", ["deployment_id"])


def downgrade() -> None:
    op.drop_table("deployment_tools")
    op.drop_table("deployment_memory_mounts")
    op.drop_table("deployment_events")
    op.drop_table("agent_deployments")
