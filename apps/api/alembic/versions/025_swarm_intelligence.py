"""Swarm Intelligence Engine — 14 tables

Revision ID: 025
Revises: 024
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "025"
down_revision: Union[str, None] = "024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── swarms ────────────────────────────────────────────────────────────────
    op.create_table(
        "swarms",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("goal", sa.Text, nullable=False),
        sa.Column("domain", sa.String(128), nullable=True),
        # status: forming | active | paused | dissolved | archived
        sa.Column("status", sa.String(32), nullable=False, server_default="forming"),
        sa.Column("member_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("consensus_threshold", sa.Float, nullable=False, server_default="0.67"),
        sa.Column("voting_strategy", sa.String(32), nullable=False, server_default="weighted"),
        sa.Column("is_enterprise", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("department", sa.String(128), nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("collective_memory_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("total_decisions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_predictions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("accuracy_score", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_swarms_project_id", "swarms", ["project_id"])
    op.create_index("ix_swarms_status", "swarms", ["status"])

    # ── swarm_members ─────────────────────────────────────────────────────────
    op.create_table(
        "swarm_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("swarms.id", ondelete="CASCADE"), nullable=False),
        # role: researcher | predictor | risk_analyst | executor | qa | planner
        #       | communicator | domain_expert | coordinator | observer | leader
        sa.Column("role", sa.String(64), nullable=False),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("capabilities", postgresql.JSONB, nullable=True),
        sa.Column("framework", sa.String(64), nullable=True),
        sa.Column("is_leader", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("voting_weight", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("reputation_score", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("tasks_completed", sa.Integer, nullable=False, server_default="0"),
        sa.Column("predictions_made", sa.Integer, nullable=False, server_default="0"),
        sa.Column("prediction_accuracy", sa.Float, nullable=True),
        # status: active | idle | executing | offline
        sa.Column("status", sa.String(32), nullable=False, server_default="idle"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_swarm_members_swarm_id", "swarm_members", ["swarm_id"])

    # ── swarm_sessions ────────────────────────────────────────────────────────
    op.create_table(
        "swarm_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("swarms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("trigger", sa.Text, nullable=False),
        # phase: observing | debating | voting | consensus_reached | executing | complete | failed
        sa.Column("phase", sa.String(32), nullable=False, server_default="observing"),
        sa.Column("observation_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("debate_round", sa.Integer, nullable=False, server_default="0"),
        sa.Column("votes_cast", sa.Integer, nullable=False, server_default="0"),
        sa.Column("consensus_reached", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("final_decision", sa.Text, nullable=True),
        sa.Column("confidence", sa.Float, nullable=True),
        sa.Column("leader_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("processing_ms", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_swarm_sessions_swarm_id", "swarm_sessions", ["swarm_id"])

    # ── swarm_tasks ───────────────────────────────────────────────────────────
    op.create_table(
        "swarm_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("swarms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("parent_task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("assigned_member_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("depth", sa.Integer, nullable=False, server_default="0"),
        sa.Column("order_index", sa.Integer, nullable=False, server_default="0"),
        # status: pending | assigned | executing | complete | failed | blocked
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("priority", sa.Integer, nullable=False, server_default="5"),
        sa.Column("depends_on", postgresql.JSONB, nullable=True),  # [task_id, ...]
        sa.Column("result", sa.Text, nullable=True),
        sa.Column("estimated_ms", sa.Integer, nullable=True),
        sa.Column("actual_ms", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_swarm_tasks_swarm_id", "swarm_tasks", ["swarm_id"])

    # ── swarm_observations ────────────────────────────────────────────────────
    op.create_table(
        "swarm_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("swarms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("member_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        # obs_type: fact | signal | risk | opportunity | anomaly | confirmation | refutation
        sa.Column("obs_type", sa.String(32), nullable=False, server_default="fact"),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("evidence", postgresql.JSONB, nullable=True),  # [{source, snippet, url}]
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("is_validated", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("validation_votes", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_swarm_observations_swarm_id", "swarm_observations", ["swarm_id"])
    op.create_index("ix_swarm_observations_session_id", "swarm_observations", ["session_id"])

    # ── swarm_debates ─────────────────────────────────────────────────────────
    op.create_table(
        "swarm_debates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("swarms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("member_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.String(255), nullable=False),
        # arg_type: proposal | support | counter | question | evidence | concession | alternative
        sa.Column("arg_type", sa.String(32), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("targets_argument_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("evidence_score", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("support_votes", sa.Integer, nullable=False, server_default="0"),
        sa.Column("round_number", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_swarm_debates_session_id", "swarm_debates", ["session_id"])

    # ── swarm_votes ───────────────────────────────────────────────────────────
    op.create_table(
        "swarm_votes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("swarms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("member_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.String(255), nullable=False),
        # vote: approve | reject | abstain | need_more_evidence
        sa.Column("vote", sa.String(32), nullable=False),
        sa.Column("weight", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("rationale", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_swarm_votes_session_id", "swarm_votes", ["session_id"])

    # ── swarm_consensus ───────────────────────────────────────────────────────
    op.create_table(
        "swarm_consensus",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("swarms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        # outcome: approved | rejected | need_more_evidence | deadlock
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("final_decision", sa.Text, nullable=False),
        sa.Column("confidence", sa.Float, nullable=False),
        sa.Column("approve_pct", sa.Float, nullable=False),
        sa.Column("reject_pct", sa.Float, nullable=False),
        sa.Column("abstain_pct", sa.Float, nullable=False),
        sa.Column("votes_cast", sa.Integer, nullable=False),
        sa.Column("weighted_approve", sa.Float, nullable=False),
        sa.Column("algorithm", sa.String(64), nullable=False, server_default="weighted_majority"),
        sa.Column("dissenting_views", postgresql.JSONB, nullable=True),
        sa.Column("rationale", sa.Text, nullable=True),
        sa.Column("is_binding", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_swarm_consensus_swarm_id", "swarm_consensus", ["swarm_id"])

    # ── swarm_predictions ─────────────────────────────────────────────────────
    op.create_table(
        "swarm_predictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("swarms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("member_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("claim", sa.Text, nullable=False),
        sa.Column("probability", sa.Float, nullable=False),   # 0-1
        sa.Column("confidence", sa.Float, nullable=False),
        sa.Column("time_horizon", sa.String(64), nullable=True),  # "1h", "1d", "1w"
        sa.Column("domain", sa.String(128), nullable=True),
        sa.Column("evidence", postgresql.JSONB, nullable=True),
        # outcome_status: pending | confirmed_true | confirmed_false | expired | invalidated
        sa.Column("outcome_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("actual_outcome", sa.Boolean, nullable=True),
        sa.Column("accuracy_score", sa.Float, nullable=True),   # brier score
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_swarm_predictions_swarm_id", "swarm_predictions", ["swarm_id"])
    op.create_index("ix_swarm_predictions_member_id", "swarm_predictions", ["member_id"])

    # ── swarm_prediction_results ──────────────────────────────────────────────
    op.create_table(
        "swarm_prediction_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("prediction_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("swarm_predictions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("member_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actual_outcome", sa.Boolean, nullable=False),
        sa.Column("brier_score", sa.Float, nullable=False),   # (probability - outcome)^2
        sa.Column("calibration_delta", sa.Float, nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── swarm_reputation ─────────────────────────────────────────────────────
    op.create_table(
        "swarm_reputation",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("member_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("overall_score", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("prediction_accuracy", sa.Float, nullable=True),
        sa.Column("decision_quality", sa.Float, nullable=True),
        sa.Column("task_completion_rate", sa.Float, nullable=True),
        sa.Column("argument_quality", sa.Float, nullable=True),
        sa.Column("calibration_score", sa.Float, nullable=True),
        sa.Column("total_predictions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("correct_predictions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_votes_cast", sa.Integer, nullable=False, server_default="0"),
        sa.Column("votes_aligned_with_consensus", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_updated", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── swarm_learning ────────────────────────────────────────────────────────
    op.create_table(
        "swarm_learning",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pattern_type", sa.String(64), nullable=False),
        # pattern_type: team_combo | decision_path | workflow | prediction_model | failure_mode
        sa.Column("pattern_key", sa.String(255), nullable=False),
        sa.Column("pattern_data", postgresql.JSONB, nullable=False),
        sa.Column("success_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("failure_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("success_rate", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("avg_latency_ms", sa.Float, nullable=True),
        sa.Column("domain", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_swarm_learning_pattern_type", "swarm_learning", ["pattern_type"])
    op.create_index("ix_swarm_learning_domain", "swarm_learning", ["domain"])

    # ── swarm_leadership ─────────────────────────────────────────────────────
    op.create_table(
        "swarm_leadership",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("swarms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("leader_member_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("leader_name", sa.String(255), nullable=False),
        sa.Column("reason", sa.Text, nullable=True),
        sa.Column("task_domain", sa.String(128), nullable=True),
        sa.Column("selection_score", sa.Float, nullable=False),
        sa.Column("tenure_start", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("tenure_end", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_swarm_leadership_swarm_id", "swarm_leadership", ["swarm_id"])


def downgrade() -> None:
    op.drop_table("swarm_leadership")
    op.drop_table("swarm_learning")
    op.drop_table("swarm_reputation")
    op.drop_table("swarm_prediction_results")
    op.drop_table("swarm_predictions")
    op.drop_table("swarm_consensus")
    op.drop_table("swarm_votes")
    op.drop_table("swarm_debates")
    op.drop_table("swarm_observations")
    op.drop_table("swarm_tasks")
    op.drop_table("swarm_sessions")
    op.drop_table("swarm_members")
    op.drop_table("swarms")
