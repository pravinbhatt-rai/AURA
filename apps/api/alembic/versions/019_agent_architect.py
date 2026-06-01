"""Agent Architect Engine — design sessions, blueprints, scores, validations

Revision ID: 019
Revises: 018
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "019"
down_revision: Union[str, None] = "018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── architect_sessions ─────────────────────────────────────────────────────
    # One per user design request

    op.create_table(
        "architect_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        sa.Column("user_requirement", sa.Text, nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="processing"),
        sa.Column("processing_ms", sa.Float, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_architect_sessions_project_id", "architect_sessions", ["project_id"])
    op.create_index("ix_architect_sessions_status", "architect_sessions", ["status"])

    # ── architect_blueprints ───────────────────────────────────────────────────

    op.create_table(
        "architect_blueprints",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),

        # Classification
        sa.Column("domain", sa.String(128), nullable=True),
        sa.Column("sub_domains", postgresql.JSONB, nullable=True),
        sa.Column("domain_confidence", sa.Float, nullable=True),

        # Capabilities
        sa.Column("capabilities", postgresql.JSONB, nullable=True),      # [{name, confidence, evidence}]
        sa.Column("capability_graph", postgresql.JSONB, nullable=True),  # dependency edges

        # Tools
        sa.Column("tools", postgresql.JSONB, nullable=True),             # [{tool_id, name, reason, cost_tier}]
        sa.Column("tool_alternatives", postgresql.JSONB, nullable=True),

        # Memory
        sa.Column("memory_architecture", postgresql.JSONB, nullable=True),
        sa.Column("memory_sizing", postgresql.JSONB, nullable=True),

        # Models
        sa.Column("model_assignments", postgresql.JSONB, nullable=True), # [{role, model, reasoning}]
        sa.Column("estimated_cost_per_1k_requests", sa.Float, nullable=True),

        # Workflows
        sa.Column("workflows", postgresql.JSONB, nullable=True),         # [{name, dag, steps}]

        # Agents
        sa.Column("agents", postgresql.JSONB, nullable=True),            # [{name, role, capabilities}]

        # Cost / Scale
        sa.Column("cost_estimate", postgresql.JSONB, nullable=True),
        sa.Column("scale_estimate", postgresql.JSONB, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_architect_blueprints_session_id", "architect_blueprints", ["session_id"])
    op.create_index("ix_architect_blueprints_domain", "architect_blueprints", ["domain"])

    # ── architect_scores ───────────────────────────────────────────────────────

    op.create_table(
        "architect_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("blueprint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_blueprints.id", ondelete="CASCADE"), nullable=False, unique=True),

        sa.Column("overall_score", sa.Float, nullable=False),
        sa.Column("cost_score", sa.Float, nullable=False),
        sa.Column("scalability_score", sa.Float, nullable=False),
        sa.Column("reliability_score", sa.Float, nullable=False),
        sa.Column("security_score", sa.Float, nullable=False),
        sa.Column("maintainability_score", sa.Float, nullable=False),
        sa.Column("simplicity_score", sa.Float, nullable=False),
        sa.Column("score_breakdown", postgresql.JSONB, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── architect_validations ──────────────────────────────────────────────────

    op.create_table(
        "architect_validations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("blueprint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_blueprints.id", ondelete="CASCADE"), nullable=False),

        sa.Column("rule_id", sa.String(128), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),   # error | warning | info
        sa.Column("category", sa.String(64), nullable=False),   # cost | security | reliability | performance
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("suggestion", sa.Text, nullable=True),
        sa.Column("affected_component", sa.String(255), nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_architect_validations_blueprint_id", "architect_validations", ["blueprint_id"])

    # ── architect_requirements_history — for learning ──────────────────────────

    op.create_table(
        "architect_requirements_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requirement_text", sa.Text, nullable=False),
        sa.Column("detected_domain", sa.String(128), nullable=True),
        sa.Column("detected_keywords", postgresql.JSONB, nullable=True),
        sa.Column("user_accepted", sa.Boolean, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )


def downgrade() -> None:
    op.drop_table("architect_requirements_history")
    op.drop_table("architect_validations")
    op.drop_table("architect_scores")
    op.drop_table("architect_blueprints")
    op.drop_table("architect_sessions")
