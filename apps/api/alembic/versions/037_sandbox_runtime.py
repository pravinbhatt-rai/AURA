"""Real Sandbox Runtime — Batch 37

Revision ID: 037
Revises: 036
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "037"
down_revision: Union[str, None] = "036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── sandboxes ─────────────────────────────────────────────────────────────
    op.create_table(
        "sandboxes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_deployments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sandbox_name", sa.String(255), nullable=False),
        # sandbox_type: tiny | standard | performance
        sa.Column("sandbox_type", sa.String(32), nullable=False, server_default="standard"),
        sa.Column("sandbox_profile", sa.String(32), nullable=False, server_default="tool_user"),
        # status: creating | ready | running | paused | destroyed | failed
        sa.Column("status", sa.String(32), nullable=False, server_default="creating"),
        # filesystem
        sa.Column("filesystem_root", sa.String(255), nullable=True),
        sa.Column("allowed_paths", postgresql.JSONB, nullable=True),
        sa.Column("disk_used_mb", sa.Float, nullable=False, server_default="0"),
        # network
        sa.Column("network_policy", sa.String(32), nullable=False, server_default="deny_all"),
        sa.Column("allowed_domains", postgresql.JSONB, nullable=True),
        # resources
        sa.Column("resource_limits", postgresql.JSONB, nullable=True),
        # {cpu_seconds, memory_mb, tokens, tool_calls, runtime_seconds}
        sa.Column("resource_used", postgresql.JSONB, nullable=True),
        # identity
        sa.Column("sandbox_address", sa.String(255), nullable=True),
        # sandbox://sandbox-id
        sa.Column("network_identity", postgresql.JSONB, nullable=True),
        # security
        sa.Column("risk_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="low"),
        sa.Column("violations", sa.Integer, nullable=False, server_default="0"),
        # health
        sa.Column("last_heartbeat", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cpu_pct", sa.Float, nullable=True),
        sa.Column("memory_mb", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("destroyed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_sandboxes_deployment", "sandboxes", ["deployment_id"])
    op.create_index("ix_sandboxes_status", "sandboxes", ["status"])

    # ── sandbox_mounts ────────────────────────────────────────────────────────
    op.create_table(
        "sandbox_mounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("sandbox_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("sandboxes.id", ondelete="CASCADE"), nullable=False),
        # mount_type: memory | tool | filesystem | secret
        sa.Column("mount_type", sa.String(32), nullable=False),
        sa.Column("source_id", sa.String(255), nullable=True),
        sa.Column("source_name", sa.String(255), nullable=True),
        sa.Column("target", sa.String(255), nullable=False),
        # target = path in VFS, e.g. /memory/workspace, /tools/github
        sa.Column("is_writable", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("mount_config", postgresql.JSONB, nullable=True),
        sa.Column("mounted_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_sandbox_mounts_sandbox", "sandbox_mounts", ["sandbox_id"])
    op.create_index("ix_sandbox_mounts_type", "sandbox_mounts", ["mount_type"])

    # ── sandbox_events ────────────────────────────────────────────────────────
    op.create_table(
        "sandbox_rt_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("sandbox_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("sandboxes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        # sandbox_created | sandbox_ready | sandbox_destroyed | tool_call | memory_read
        # memory_write | network_request | security_violation | resource_limit
        sa.Column("severity", sa.String(16), nullable=False, server_default="info"),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("payload", postgresql.JSONB, nullable=True),
        sa.Column("was_blocked", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_sandbox_rt_events_sandbox", "sandbox_rt_events", ["sandbox_id"])
    op.create_index("ix_sandbox_rt_events_type", "sandbox_rt_events", ["event_type"])
    op.execute(
        "CREATE INDEX ix_sandbox_rt_events_violations ON sandbox_rt_events(sandbox_id, created_at DESC) "
        "WHERE severity IN ('violation', 'critical')"
    )


def downgrade() -> None:
    op.drop_table("sandbox_rt_events")
    op.drop_table("sandbox_mounts")
    op.drop_table("sandboxes")
