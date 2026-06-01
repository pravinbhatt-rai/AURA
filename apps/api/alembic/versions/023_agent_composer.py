"""Agent Composer & Agent Factory

Revision ID: 023
Revises: 022
Create Date: 2026-06-01
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "023"
down_revision: Union[str, None] = "022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── composite_agents ───────────────────────────────────────────────────────
    op.create_table(
        "composite_agents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("intent", sa.Text, nullable=True),           # original user intent
        # status: draft | validating | ready | deployed | published | archived
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("version", sa.String(32), nullable=False, server_default="1.0.0"),
        sa.Column("source_agent_ids", postgresql.JSONB, nullable=True),   # [uuid, ...]
        sa.Column("source_agent_names", postgresql.JSONB, nullable=True), # display names
        sa.Column("merged_capabilities", postgresql.JSONB, nullable=True),
        sa.Column("merged_tools", postgresql.JSONB, nullable=True),
        sa.Column("merged_memory", postgresql.JSONB, nullable=True),
        sa.Column("workflow_dag", postgresql.JSONB, nullable=True),
        sa.Column("runtime_config", postgresql.JSONB, nullable=True),
        sa.Column("deployment_config", postgresql.JSONB, nullable=True),
        sa.Column("aura_package_yaml", sa.Text, nullable=True),
        sa.Column("compatibility_score", sa.Float, nullable=True),
        sa.Column("deployment_readiness", sa.Float, nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("category", sa.String(128), nullable=True),
        sa.Column("is_published", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_monetized", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_composite_agents_project_id", "composite_agents", ["project_id"])
    op.create_index("ix_composite_agents_status", "composite_agents", ["status"])
    op.create_index("ix_composite_agents_slug", "composite_agents", ["slug"])

    # ── agent_compositions ─────────────────────────────────────────────────────
    # The raw composition graph: nodes (agents/tools/memories) + edges (connectors)
    op.create_table(
        "agent_compositions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("composite_agent_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("nodes", postgresql.JSONB, nullable=False),  # [{id, type, name, config}]
        sa.Column("edges", postgresql.JSONB, nullable=False),  # [{source, target, label}]
        sa.Column("execution_order", postgresql.JSONB, nullable=True),  # [node_id, ...]
        sa.Column("parallel_groups", postgresql.JSONB, nullable=True),  # [[node_id, ...], ...]
        sa.Column("entry_point", sa.String(255), nullable=True),
        sa.Column("exit_points", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_agent_compositions_composite_id",
                    "agent_compositions", ["composite_agent_id"])

    # ── composition_capabilities ───────────────────────────────────────────────
    op.create_table(
        "composition_capabilities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("composite_agent_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("confidence", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("source_agents", postgresql.JSONB, nullable=True),  # which agents contribute
        sa.Column("is_composite", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("conflict_resolved", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("resolution_strategy", sa.String(64), nullable=True),
        sa.Column("metadata", postgresql.JSONB, nullable=True),
    )
    op.create_index("ix_composition_capabilities_composite_id",
                    "composition_capabilities", ["composite_agent_id"])

    # ── composition_tools ──────────────────────────────────────────────────────
    op.create_table(
        "composition_tools",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("composite_agent_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(128), nullable=True),
        sa.Column("provider", sa.String(128), nullable=True),
        sa.Column("is_deduplicated", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("source_agents", postgresql.JSONB, nullable=True),
        sa.Column("permissions", postgresql.JSONB, nullable=True),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("requires_api_key", sa.Boolean, nullable=False, server_default="false"),
    )
    op.create_index("ix_composition_tools_composite_id",
                    "composition_tools", ["composite_agent_id"])

    # ── composition_memories ───────────────────────────────────────────────────
    op.create_table(
        "composition_memories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("composite_agent_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_system", sa.String(128), nullable=False),
        sa.Column("memory_type", sa.String(64), nullable=True),
        sa.Column("scope", sa.String(64), nullable=False, server_default="shared"),
        sa.Column("source_agents", postgresql.JSONB, nullable=True),
        sa.Column("read_agents", postgresql.JSONB, nullable=True),
        sa.Column("write_agents", postgresql.JSONB, nullable=True),
        sa.Column("adapter_config", postgresql.JSONB, nullable=True),
        sa.Column("conflict_strategy", sa.String(64), nullable=True),
    )

    # ── composition_workflows ──────────────────────────────────────────────────
    op.create_table(
        "composition_workflows",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("composite_agent_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("dag", postgresql.JSONB, nullable=False),       # [{step, agent, inputs, outputs}]
        sa.Column("trigger", sa.String(64), nullable=False, server_default="manual"),
        sa.Column("estimated_latency_ms", sa.Integer, nullable=True),
        sa.Column("has_parallelism", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("has_human_in_loop", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("retry_config", postgresql.JSONB, nullable=True),
        sa.Column("timeout_seconds", sa.Integer, nullable=True),
    )

    # ── composition_scores ─────────────────────────────────────────────────────
    op.create_table(
        "composition_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("composite_agent_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False,
                  unique=True),
        sa.Column("overall_score", sa.Float, nullable=False),
        sa.Column("capability_coverage", sa.Float, nullable=True),
        sa.Column("tool_efficiency", sa.Float, nullable=True),
        sa.Column("memory_coherence", sa.Float, nullable=True),
        sa.Column("workflow_quality", sa.Float, nullable=True),
        sa.Column("security_score", sa.Float, nullable=True),
        sa.Column("deployment_readiness", sa.Float, nullable=True),
        sa.Column("grade", sa.String(4), nullable=True),
        sa.Column("breakdown", postgresql.JSONB, nullable=True),
        sa.Column("risks", postgresql.JSONB, nullable=True),
        sa.Column("recommendations", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )

    # ── composition_versions ───────────────────────────────────────────────────
    op.create_table(
        "composition_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("composite_agent_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("changelog", sa.Text, nullable=True),
        sa.Column("snapshot", postgresql.JSONB, nullable=True),  # full state snapshot
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_composition_versions_composite_id",
                    "composition_versions", ["composite_agent_id"])

    # ── composition_revenue_rules ──────────────────────────────────────────────
    op.create_table(
        "composition_revenue_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("composite_agent_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("composite_agents.id", ondelete="CASCADE"), nullable=False,
                  unique=True),
        sa.Column("creator_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pricing_model", sa.String(32), nullable=False, server_default="free"),
        # free | per_call | subscription | revenue_share
        sa.Column("price_per_call_usd", sa.Float, nullable=True),
        sa.Column("subscription_price_usd", sa.Float, nullable=True),
        sa.Column("revenue_share_pct", sa.Float, nullable=True),
        sa.Column("contributor_splits", postgresql.JSONB, nullable=True),
        # [{agent_name, creator_id, share_pct}]
        sa.Column("platform_fee_pct", sa.Float, nullable=False, server_default="20"),
        sa.Column("license", sa.String(64), nullable=False, server_default="proprietary"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )


def downgrade() -> None:
    op.drop_table("composition_revenue_rules")
    op.drop_table("composition_versions")
    op.drop_table("composition_scores")
    op.drop_table("composition_workflows")
    op.drop_table("composition_memories")
    op.drop_table("composition_tools")
    op.drop_table("composition_capabilities")
    op.drop_table("agent_compositions")
    op.drop_table("composite_agents")
