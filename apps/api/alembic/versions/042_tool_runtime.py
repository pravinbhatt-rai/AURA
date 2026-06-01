"""Tool Runtime Engine — Batch 42

Revision ID: 042
Revises: 041
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "042"
down_revision: Union[str, None] = "041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── tool_runtime_sessions ─────────────────────────────────────────────────
    op.create_table(
        "tool_runtime_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_id", sa.String(255), nullable=False),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sandbox_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("session_id", sa.String(64), nullable=False, unique=True),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("sandbox_profile", sa.String(32), nullable=False, server_default="tool_user"),
        sa.Column("tool_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("granted_tools", postgresql.JSONB, nullable=True),
        sa.Column("total_calls", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_cost_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("last_activity", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_tool_rt_sessions_agent", "tool_runtime_sessions", ["agent_id"])

    # ── tool_runtime_executions ───────────────────────────────────────────────
    op.create_table(
        "tool_runtime_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("execution_id", sa.String(64), nullable=False, unique=True),
        sa.Column("session_id", sa.String(64), nullable=True),
        sa.Column("tool_id", sa.String(128), nullable=False),
        sa.Column("tool_name", sa.String(128), nullable=False),
        sa.Column("capability_code", sa.String(255), nullable=False),
        sa.Column("agent_id", sa.String(255), nullable=False),
        sa.Column("sandbox_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("request_payload", postgresql.JSONB, nullable=True),
        sa.Column("response_payload", postgresql.JSONB, nullable=True),
        # execution_status: queued | running | completed | failed | blocked
        sa.Column("execution_status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("permission_decision", sa.String(16), nullable=True),
        # allow | deny | require_approval
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("retry_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("tokens_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Float, nullable=True),
        sa.Column("is_chained", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("chain_id", sa.String(64), nullable=True),
        sa.Column("chain_step", sa.Integer, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_tool_rt_exec_agent", "tool_runtime_executions", ["agent_id"])
    op.create_index("ix_tool_rt_exec_tool", "tool_runtime_executions", ["tool_name"])
    op.create_index("ix_tool_rt_exec_status", "tool_runtime_executions", ["execution_status"])
    op.create_index("ix_tool_rt_exec_created", "tool_runtime_executions", ["created_at"])

    # ── tool_runtime_metrics ──────────────────────────────────────────────────
    op.create_table(
        "tool_runtime_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("tool_id", sa.String(128), nullable=False, unique=True),
        sa.Column("tool_name", sa.String(128), nullable=False),
        sa.Column("category", sa.String(64), nullable=True),
        sa.Column("execution_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("success_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("failure_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("blocked_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("average_latency_ms", sa.Float, nullable=True),
        sa.Column("total_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_cost_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("health_score", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("last_execution", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_failure", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_tool_rt_metrics_tool", "tool_runtime_metrics", ["tool_id"])


def downgrade() -> None:
    op.drop_table("tool_runtime_metrics")
    op.drop_table("tool_runtime_executions")
    op.drop_table("tool_runtime_sessions")
