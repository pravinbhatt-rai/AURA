"""Workflow Generation Engine

Revision ID: 021
Revises: 020
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "021"
down_revision: Union[str, None] = "020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── workflow_templates ─────────────────────────────────────────────────────

    op.create_table(
        "wfe_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("domain", sa.String(128), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("capability_pattern", postgresql.JSONB, nullable=False),  # capabilities this matches
        sa.Column("node_definitions", postgresql.JSONB, nullable=False),    # template node list
        sa.Column("edge_definitions", postgresql.JSONB, nullable=False),    # template edge list
        sa.Column("metadata", postgresql.JSONB, nullable=True),
        sa.Column("version", sa.String(16), nullable=False, server_default="1.0"),
        sa.Column("use_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("success_rate", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("avg_quality_score", sa.Float, nullable=True),
        sa.Column("is_featured", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workflow_templates_domain", "wfe_templates", ["domain"])

    # ── workflow_generations ───────────────────────────────────────────────────

    op.create_table(
        "wfe_generations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("template_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("wfe_templates.id", ondelete="SET NULL"), nullable=True),
        sa.Column("architect_blueprint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_blueprints.id", ondelete="SET NULL"), nullable=True),

        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("domain", sa.String(128), nullable=False),
        sa.Column("capabilities_input", postgresql.JSONB, nullable=True),
        sa.Column("tools_input", postgresql.JSONB, nullable=True),
        sa.Column("requirements_input", postgresql.JSONB, nullable=True),

        sa.Column("status", sa.String(32), nullable=False, server_default="generating"),
        sa.Column("generation_strategy", sa.String(64), nullable=True),  # template | generated | hybrid
        sa.Column("processing_ms", sa.Float, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),

        sa.Column("studio_workflow_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("studio_workflows.id", ondelete="SET NULL"), nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workflow_generations_project_id", "wfe_generations", ["project_id"])
    op.create_index("ix_workflow_generations_status", "wfe_generations", ["status"])

    # ── workflow_nodes ─────────────────────────────────────────────────────────

    op.create_table(
        "wfe_nodes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("generation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("wfe_generations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", sa.String(128), nullable=False),
        sa.Column("node_type", sa.String(64), nullable=False),
        # node_type: start | end | agent | tool | memory_read | memory_write | condition |
        #            parallel_split | parallel_merge | human_approval | loop | note
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("capability", sa.String(128), nullable=True),
        sa.Column("tool", sa.String(128), nullable=True),
        sa.Column("model", sa.String(128), nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("position_x", sa.Float, nullable=False, server_default="0"),
        sa.Column("position_y", sa.Float, nullable=False, server_default="0"),
        sa.Column("is_parallel", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_critical", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("estimated_latency_ms", sa.Float, nullable=True),
        sa.Column("estimated_cost_usd", sa.Float, nullable=True),
        sa.Column("evidence", sa.Text, nullable=True),
        sa.Column("step_index", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("generation_id", "node_id", name="uq_gen_node_id"),
    )
    op.create_index("ix_workflow_nodes_generation_id", "wfe_nodes", ["generation_id"])

    # ── workflow_edges ─────────────────────────────────────────────────────────

    op.create_table(
        "wfe_edges",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("generation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("wfe_generations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("edge_id", sa.String(128), nullable=False),
        sa.Column("source_node_id", sa.String(128), nullable=False),
        sa.Column("target_node_id", sa.String(128), nullable=False),
        sa.Column("edge_type", sa.String(64), nullable=False, server_default="task_flow"),
        # edge_type: task_flow | condition_true | condition_false | parallel | merge | loop_back | error
        sa.Column("label", sa.String(255), nullable=True),
        sa.Column("condition", sa.Text, nullable=True),
        sa.Column("evidence", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("generation_id", "edge_id", name="uq_gen_edge_id"),
    )
    op.create_index("ix_workflow_edges_generation_id", "wfe_edges", ["generation_id"])

    # ── workflow_simulations ───────────────────────────────────────────────────

    op.create_table(
        "wfe_simulations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("generation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("wfe_generations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("estimated_total_latency_ms", sa.Float, nullable=True),
        sa.Column("estimated_cost_per_run_usd", sa.Float, nullable=True),
        sa.Column("estimated_monthly_cost_usd", sa.Float, nullable=True),
        sa.Column("estimated_total_tokens", sa.Integer, nullable=True),
        sa.Column("model_calls", postgresql.JSONB, nullable=True),
        sa.Column("tool_calls", postgresql.JSONB, nullable=True),
        sa.Column("memory_operations", postgresql.JSONB, nullable=True),
        sa.Column("parallel_paths", postgresql.JSONB, nullable=True),
        sa.Column("critical_path", postgresql.JSONB, nullable=True),
        sa.Column("bottlenecks", postgresql.JSONB, nullable=True),
        sa.Column("failure_points", postgresql.JSONB, nullable=True),
        sa.Column("warnings", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── workflow_scores ────────────────────────────────────────────────────────

    op.create_table(
        "wfe_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("generation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("wfe_generations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("overall", sa.Float, nullable=False),
        sa.Column("reliability", sa.Float, nullable=False),
        sa.Column("scalability", sa.Float, nullable=False),
        sa.Column("cost_efficiency", sa.Float, nullable=False),
        sa.Column("latency", sa.Float, nullable=False),
        sa.Column("maintainability", sa.Float, nullable=False),
        sa.Column("agent_reuse", sa.Float, nullable=False),
        sa.Column("grade", sa.String(4), nullable=False),
        sa.Column("breakdown", postgresql.JSONB, nullable=True),
        sa.Column("suggestions", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── workflow_compilations ──────────────────────────────────────────────────

    op.create_table(
        "wfe_compilations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("generation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("wfe_generations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_runtime", sa.String(64), nullable=False),
        # target_runtime: langgraph | crewai | openai_agents | pydantic_ai | aura_runtime
        sa.Column("compiled_plan", postgresql.JSONB, nullable=False),
        sa.Column("execution_graph", postgresql.JSONB, nullable=True),
        sa.Column("deployment_metadata", postgresql.JSONB, nullable=True),
        sa.Column("is_valid", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("validation_errors", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("generation_id", "target_runtime", name="uq_compilation"),
    )
    op.create_index("ix_workflow_compilations_generation_id", "wfe_compilations", ["generation_id"])

    # ── workflow_patterns ─────────────────────────────────────────────────────

    op.create_table(
        "wfe_patterns",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("pattern_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("domain", sa.String(128), nullable=False),
        sa.Column("capability_signature", postgresql.JSONB, nullable=False),
        sa.Column("node_sequence", postgresql.JSONB, nullable=False),
        sa.Column("occurrence_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("avg_quality_score", sa.Float, nullable=True),
        sa.Column("avg_latency_ms", sa.Float, nullable=True),
        sa.Column("avg_cost_per_run", sa.Float, nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workflow_patterns_domain", "wfe_patterns", ["domain"])


def downgrade() -> None:
    op.drop_table("wfe_patterns")
    op.drop_table("wfe_compilations")
    op.drop_table("wfe_scores")
    op.drop_table("wfe_simulations")
    op.drop_table("wfe_edges")
    op.drop_table("wfe_nodes")
    op.drop_table("wfe_generations")
    op.drop_table("wfe_templates")
