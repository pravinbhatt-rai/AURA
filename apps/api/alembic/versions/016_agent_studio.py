"""Agent Studio — visual workflow builder

Revision ID: 016
Revises: 015
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "016"
down_revision: Union[str, None] = "015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TYPE workflow_status_enum AS ENUM (
            'draft', 'active', 'archived', 'published'
        )
    """)
    op.execute("""
        CREATE TYPE workflow_execution_status_enum AS ENUM (
            'pending', 'running', 'completed', 'failed', 'cancelled', 'simulated'
        )
    """)
    op.execute("""
        CREATE TYPE node_type_enum AS ENUM (
            'agent', 'tool', 'memory', 'condition', 'loop', 'parallel',
            'merge', 'human_approval', 'scheduler', 'webhook', 'http',
            'input', 'output', 'note', 'group'
        )
    """)

    # ── studio_workflows ───────────────────────────────────────────────────────

    op.create_table(
        "studio_workflows",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("slug", sa.String(255), nullable=True),
        sa.Column("status", postgresql.ENUM(name="workflow_status_enum", create_type=False), nullable=False, server_default="draft"),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("icon", sa.String(64), nullable=True),
        sa.Column("color", sa.String(16), nullable=True),

        # Canvas snapshot (denormalised for fast load)
        sa.Column("canvas_state", postgresql.JSONB, nullable=True),  # {nodes, edges, viewport}

        # Stats
        sa.Column("node_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("edge_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("run_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),

        sa.Column("extra_data", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_studio_workflows_project_id", "studio_workflows", ["project_id"])
    op.create_index("ix_studio_workflows_status", "studio_workflows", ["status"])
    op.create_index("ix_studio_workflows_workspace_id", "studio_workflows", ["workspace_id"])

    # ── workflow_versions ──────────────────────────────────────────────────────

    op.create_table(
        "workflow_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("studio_workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("published_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("name", sa.String(255), nullable=True),
        sa.Column("changelog", sa.Text, nullable=True),
        sa.Column("canvas_state", postgresql.JSONB, nullable=False),
        sa.Column("is_published", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("node_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("edge_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("workflow_id", "version", name="uq_workflow_version"),
    )
    op.create_index("ix_workflow_versions_workflow_id", "workflow_versions", ["workflow_id"])

    # ── workflow_nodes ─────────────────────────────────────────────────────────

    op.create_table(
        "workflow_nodes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("studio_workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workflow_versions.id", ondelete="CASCADE"), nullable=True),

        sa.Column("node_id", sa.String(128), nullable=False),
        sa.Column("node_type", postgresql.ENUM(name="node_type_enum", create_type=False), nullable=False),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("position_x", sa.Float, nullable=False, server_default="0"),
        sa.Column("position_y", sa.Float, nullable=False, server_default="0"),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("agent_address", sa.String(512), nullable=True),
        sa.Column("tool_name", sa.String(255), nullable=True),
        sa.Column("capabilities", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("workflow_id", "node_id", name="uq_workflow_node"),
    )
    op.create_index("ix_workflow_nodes_workflow_id", "workflow_nodes", ["workflow_id"])

    # ── workflow_edges ─────────────────────────────────────────────────────────

    op.create_table(
        "workflow_edges",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("studio_workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workflow_versions.id", ondelete="CASCADE"), nullable=True),

        sa.Column("edge_id", sa.String(128), nullable=False),
        sa.Column("source_node_id", sa.String(128), nullable=False),
        sa.Column("target_node_id", sa.String(128), nullable=False),
        sa.Column("edge_type", sa.String(64), nullable=False, server_default="task_flow"),
        sa.Column("label", sa.String(255), nullable=True),
        sa.Column("condition", sa.Text, nullable=True),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("workflow_id", "edge_id", name="uq_workflow_edge"),
    )
    op.create_index("ix_workflow_edges_workflow_id", "workflow_edges", ["workflow_id"])

    # ── workflow_executions ────────────────────────────────────────────────────

    op.create_table(
        "workflow_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("studio_workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workflow_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("triggered_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        sa.Column("status", postgresql.ENUM(name="workflow_execution_status_enum", create_type=False), nullable=False, server_default="pending"),
        sa.Column("input_data", postgresql.JSONB, nullable=True),
        sa.Column("output_data", postgresql.JSONB, nullable=True),
        sa.Column("node_states", postgresql.JSONB, nullable=True),  # {node_id: {status, result, latency_ms, cost_usd}}
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("total_cost_usd", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("total_latency_ms", sa.Float, nullable=True),
        sa.Column("trace_id", sa.String(128), nullable=True),
        sa.Column("is_simulation", sa.Boolean, nullable=False, server_default="false"),

        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workflow_executions_workflow_id", "workflow_executions", ["workflow_id"])
    op.create_index("ix_workflow_executions_status", "workflow_executions", ["status"])
    op.create_index("ix_workflow_executions_project_id", "workflow_executions", ["project_id"])

    # ── workflow_templates ─────────────────────────────────────────────────────

    op.create_table(
        "workflow_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("category", sa.String(64), nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("canvas_state", postgresql.JSONB, nullable=False),
        sa.Column("preview_data", postgresql.JSONB, nullable=True),
        sa.Column("is_featured", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("use_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("node_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── workflow_simulations ───────────────────────────────────────────────────

    op.create_table(
        "workflow_simulations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("studio_workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("estimated_cost_usd", sa.Float, nullable=True),
        sa.Column("estimated_latency_ms", sa.Float, nullable=True),
        sa.Column("execution_path", postgresql.JSONB, nullable=True),
        sa.Column("tool_calls", postgresql.JSONB, nullable=True),
        sa.Column("memory_accesses", postgresql.JSONB, nullable=True),
        sa.Column("model_calls", postgresql.JSONB, nullable=True),
        sa.Column("warnings", postgresql.JSONB, nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="completed"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workflow_simulations_workflow_id", "workflow_simulations", ["workflow_id"])

    # ── workflow_metrics ───────────────────────────────────────────────────────

    op.create_table(
        "workflow_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("studio_workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workflow_executions.id", ondelete="CASCADE"), nullable=True),
        sa.Column("node_id", sa.String(128), nullable=True),
        sa.Column("metric_type", sa.String(64), nullable=False),
        sa.Column("value", sa.Float, nullable=False),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workflow_metrics_workflow_id", "workflow_metrics", ["workflow_id"])


def downgrade() -> None:
    op.drop_table("workflow_metrics")
    op.drop_table("workflow_simulations")
    op.drop_table("workflow_templates")
    op.drop_table("workflow_executions")
    op.drop_table("workflow_edges")
    op.drop_table("workflow_nodes")
    op.drop_table("workflow_versions")
    op.drop_table("studio_workflows")

    op.execute("DROP TYPE IF EXISTS node_type_enum")
    op.execute("DROP TYPE IF EXISTS workflow_execution_status_enum")
    op.execute("DROP TYPE IF EXISTS workflow_status_enum")
