"""Requirement Collection Engine — interview sessions, requirements, questions, answers

Revision ID: 020
Revises: 019
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "020"
down_revision: Union[str, None] = "019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── architect_interview_states ─────────────────────────────────────────────
    # One per architect session — tracks interview progress

    op.create_table(
        "architect_interview_states",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_sessions.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        # State machine
        sa.Column("state", sa.String(32), nullable=False, server_default="collecting"),
        # States: collecting | question_pending | validating | complete | finalized

        # Domain context
        sa.Column("domain", sa.String(128), nullable=True),
        sa.Column("initial_requirement", sa.Text, nullable=False),
        sa.Column("extracted_facts", postgresql.JSONB, nullable=True),  # facts from initial text

        # Progress
        sa.Column("total_questions_planned", sa.Integer, nullable=False, server_default="0"),
        sa.Column("questions_asked", sa.Integer, nullable=False, server_default="0"),
        sa.Column("questions_skipped", sa.Integer, nullable=False, server_default="0"),
        sa.Column("current_question_index", sa.Integer, nullable=False, server_default="0"),

        # Completeness
        sa.Column("completeness_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("critical_missing_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("optional_missing_count", sa.Integer, nullable=False, server_default="0"),

        # Final blueprint reference
        sa.Column("blueprint_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_blueprints.id", ondelete="SET NULL"), nullable=True),

        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_architect_interview_session_id", "architect_interview_states", ["session_id"])
    op.create_index("ix_architect_interview_project_id", "architect_interview_states", ["project_id"])
    op.create_index("ix_architect_interview_state", "architect_interview_states", ["state"])

    # ── architect_requirements ────────────────────────────────────────────────
    # Collected requirement key-value pairs for a session

    op.create_table(
        "architect_requirements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("interview_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_interview_states.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),

        sa.Column("req_key", sa.String(255), nullable=False),       # e.g., "calendar_provider"
        sa.Column("req_category", sa.String(64), nullable=False),   # e.g., "integrations"
        sa.Column("req_value", sa.Text, nullable=False),            # e.g., "google"
        sa.Column("raw_value", sa.Text, nullable=True),             # original user text
        sa.Column("source", sa.String(32), nullable=False, server_default="answer"),
        # source: initial_text | answer | inferred | default

        sa.Column("confidence", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("is_critical", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("interview_id", "req_key", name="uq_interview_req_key"),
    )
    op.create_index("ix_architect_reqs_interview_id", "architect_requirements", ["interview_id"])
    op.create_index("ix_architect_reqs_key", "architect_requirements", ["req_key"])

    # ── architect_questions ────────────────────────────────────────────────────
    # Generated questions for a session

    op.create_table(
        "architect_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("interview_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_interview_states.id", ondelete="CASCADE"), nullable=False),

        sa.Column("question_index", sa.Integer, nullable=False),
        sa.Column("req_key", sa.String(255), nullable=False),        # which requirement this fills
        sa.Column("req_category", sa.String(64), nullable=False),
        sa.Column("question_text", sa.Text, nullable=False),
        sa.Column("question_type", sa.String(32), nullable=False, server_default="single_choice"),
        # question_type: single_choice | multi_choice | free_text | yes_no | number

        sa.Column("options", postgresql.JSONB, nullable=True),       # for choice questions
        sa.Column("placeholder", sa.String(255), nullable=True),
        sa.Column("why_asking", sa.Text, nullable=True),             # explains WHY this matters
        sa.Column("example_answer", sa.String(255), nullable=True),

        sa.Column("priority_score", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("is_critical", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("blocks", postgresql.JSONB, nullable=True),        # what this unblocks

        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        # status: pending | asked | answered | skipped

        sa.Column("skipped_reason", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_architect_questions_interview_id", "architect_questions", ["interview_id"])
    op.create_index("ix_architect_questions_status", "architect_questions", ["status"])

    # ── architect_answers ─────────────────────────────────────────────────────

    op.create_table(
        "architect_answers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("question_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_questions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("interview_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_interview_states.id", ondelete="CASCADE"), nullable=False),

        sa.Column("raw_answer", sa.Text, nullable=False),
        sa.Column("parsed_value", sa.Text, nullable=True),            # normalised value
        sa.Column("parsed_values", postgresql.JSONB, nullable=True),  # for multi-select
        sa.Column("confidence", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_architect_answers_interview_id", "architect_answers", ["interview_id"])

    # ── architect_requirement_graph ────────────────────────────────────────────

    op.create_table(
        "architect_requirement_graph",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("interview_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architect_interview_states.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_req", sa.String(255), nullable=False),
        sa.Column("to_req", sa.String(255), nullable=False),
        sa.Column("edge_type", sa.String(64), nullable=False),
        # edge_type: requires | conflicts_with | implies | unlocks | default_for
        sa.Column("reason", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_architect_req_graph_interview_id", "architect_requirement_graph", ["interview_id"])


def downgrade() -> None:
    op.drop_table("architect_requirement_graph")
    op.drop_table("architect_answers")
    op.drop_table("architect_questions")
    op.drop_table("architect_requirements")
    op.drop_table("architect_interview_states")
