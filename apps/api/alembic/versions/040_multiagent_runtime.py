"""Multi-Agent Runtime System — Batch 40

Revision ID: 040
Revises: 039
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "040"
down_revision: Union[str, None] = "039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── runtime_agents ────────────────────────────────────────────────────────
    op.create_table(
        "runtime_agents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("agent_deployments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sandbox_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("network_node_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("agent_address", sa.String(255), nullable=True),
        sa.Column("agent_type", sa.String(64), nullable=False, server_default="general"),
        # general | researcher | writer | reviewer | coordinator | executor | specialist
        sa.Column("framework", sa.String(64), nullable=True),
        sa.Column("capabilities", postgresql.JSONB, nullable=True),
        sa.Column("sandbox_profile", sa.String(32), nullable=False, server_default="tool_user"),
        # status: starting | idle | running | waiting | paused | failed | stopped
        sa.Column("status", sa.String(32), nullable=False, server_default="starting"),
        sa.Column("current_task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("tasks_completed", sa.Integer, nullable=False, server_default="0"),
        sa.Column("tasks_failed", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("avg_task_latency_ms", sa.Float, nullable=True),
        sa.Column("utilization_pct", sa.Float, nullable=False, server_default="0"),
        sa.Column("last_heartbeat", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_runtime_agents_deployment", "runtime_agents", ["deployment_id"])
    op.create_index("ix_runtime_agents_status", "runtime_agents", ["status"])
    op.execute(
        "CREATE INDEX ix_runtime_agents_idle ON runtime_agents(deployment_id, capabilities) "
        "WHERE status = 'idle'"
    )

    # ── runtime_tasks ─────────────────────────────────────────────────────────
    op.create_table(
        "runtime_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("parent_task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("task_name", sa.String(255), nullable=False),
        sa.Column("task_type", sa.String(64), nullable=False, server_default="single"),
        # single | pipeline | parallel | fan_out
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("input_payload", postgresql.JSONB, nullable=True),
        sa.Column("output_payload", postgresql.JSONB, nullable=True),
        sa.Column("required_capabilities", postgresql.JSONB, nullable=True),
        sa.Column("pipeline_steps", postgresql.JSONB, nullable=True),
        # [{step, agent_type, description, depends_on}]
        # status: queued | assigned | running | completed | failed | cancelled
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("priority", sa.Integer, nullable=False, server_default="5"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("routing_reason", sa.Text, nullable=True),
        sa.Column("latency_ms", sa.Integer, nullable=True),
        sa.Column("tokens_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_by", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_runtime_tasks_workspace", "runtime_tasks", ["workspace_id"])
    op.create_index("ix_runtime_tasks_status", "runtime_tasks", ["status"])
    op.create_index("ix_runtime_tasks_priority", "runtime_tasks", ["priority"])
    op.execute(
        "CREATE INDEX ix_runtime_tasks_queue ON runtime_tasks(priority DESC, created_at ASC) "
        "WHERE status IN ('queued', 'assigned')"
    )

    # ── runtime_task_assignments ──────────────────────────────────────────────
    op.create_table(
        "runtime_task_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("task_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("runtime_tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("runtime_agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_number", sa.Integer, nullable=False, server_default="1"),
        sa.Column("assignment_reason", sa.Text, nullable=True),
        sa.Column("role", sa.String(64), nullable=False, server_default="executor"),
        # executor | coordinator | reviewer | specialist
        sa.Column("status", sa.String(32), nullable=False, server_default="assigned"),
        # assigned | running | completed | failed | skipped
        sa.Column("input_from_step", sa.Integer, nullable=True),
        sa.Column("output", postgresql.JSONB, nullable=True),
        sa.Column("tokens_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Integer, nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_task_assignments_task", "runtime_task_assignments", ["task_id"])
    op.create_index("ix_task_assignments_agent", "runtime_task_assignments", ["agent_id"])


def downgrade() -> None:
    op.drop_table("runtime_task_assignments")
    op.drop_table("runtime_tasks")
    op.drop_table("runtime_agents")
