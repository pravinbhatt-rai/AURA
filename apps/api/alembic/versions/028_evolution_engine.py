"""Aura Evolution Engine — Platform Intelligence Layer — 10 tables

Revision ID: 028
Revises: 027
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "028"
down_revision: Union[str, None] = "027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── evolution_patterns ────────────────────────────────────────────────────
    # Mined patterns from observed executions — evidence-backed, tenant-scoped
    op.create_table(
        "evolution_patterns",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        # null org_id = global platform pattern (anonymised/aggregated)
        sa.Column("pattern_type", sa.String(64), nullable=False),
        # agent | workflow | swarm | routing | tool | model | memory | failure | optimization
        sa.Column("pattern_key", sa.String(255), nullable=False),
        sa.Column("pattern_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("evidence", postgresql.JSONB, nullable=False),   # [{source, metric, value}]
        sa.Column("observations_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("success_rate", sa.Float, nullable=False, server_default="0"),
        sa.Column("avg_latency_ms", sa.Float, nullable=True),
        sa.Column("avg_cost_usd", sa.Float, nullable=True),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("domain", sa.String(128), nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("is_global", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_evolution_patterns_type", "evolution_patterns", ["pattern_type"])
    op.create_index("ix_evolution_patterns_org", "evolution_patterns", ["org_id"])
    op.create_index("ix_evolution_patterns_key", "evolution_patterns", ["pattern_key"])

    # ── evolution_recommendations ─────────────────────────────────────────────
    op.create_table(
        "evolution_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pattern_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        # rec_type: model_switch | tool_switch | workflow_change | agent_config | swarm_structure | memory_config
        sa.Column("rec_type", sa.String(64), nullable=False),
        # priority: critical | high | medium | low
        sa.Column("priority", sa.String(32), nullable=False, server_default="medium"),
        sa.Column("expected_improvement", postgresql.JSONB, nullable=True),
        # {metric, before, after, unit, pct_change}
        sa.Column("evidence", postgresql.JSONB, nullable=False),
        sa.Column("simulation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_resource_type", sa.String(64), nullable=True),
        sa.Column("target_resource_id", sa.String(255), nullable=True),
        sa.Column("proposed_change", postgresql.JSONB, nullable=True),
        # status: pending | approved | rejected | applied | expired
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("approval_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_safe", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_evolution_recs_org", "evolution_recommendations", ["org_id"])
    op.create_index("ix_evolution_recs_status", "evolution_recommendations", ["status"])
    op.create_index("ix_evolution_recs_type", "evolution_recommendations", ["rec_type"])

    # ── evolution_benchmarks ──────────────────────────────────────────────────
    op.create_table(
        "evolution_benchmarks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("benchmark_name", sa.String(255), nullable=False),
        sa.Column("agent_type", sa.String(128), nullable=False),
        # research | coding | trading | seo | customer_support | general
        sa.Column("domain", sa.String(128), nullable=True),
        sa.Column("framework", sa.String(64), nullable=True),
        sa.Column("model_used", sa.String(128), nullable=True),
        sa.Column("p50_latency_ms", sa.Float, nullable=True),
        sa.Column("p95_latency_ms", sa.Float, nullable=True),
        sa.Column("p99_latency_ms", sa.Float, nullable=True),
        sa.Column("avg_tokens_per_task", sa.Float, nullable=True),
        sa.Column("avg_cost_per_task_usd", sa.Float, nullable=True),
        sa.Column("task_success_rate", sa.Float, nullable=True),
        sa.Column("avg_tool_calls", sa.Float, nullable=True),
        sa.Column("sample_size", sa.Integer, nullable=False, server_default="0"),
        sa.Column("benchmark_version", sa.String(32), nullable=False, server_default="1.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_evolution_benchmarks_type", "evolution_benchmarks", ["agent_type"])
    op.create_index("ix_evolution_benchmarks_domain", "evolution_benchmarks", ["domain"])

    # ── evolution_predictions ─────────────────────────────────────────────────
    op.create_table(
        "evolution_predictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_resource_type", sa.String(64), nullable=False),
        sa.Column("target_resource_id", sa.String(255), nullable=True),
        # prediction_type: failure | cost_growth | scaling_need | deployment_risk | latency_spike
        sa.Column("prediction_type", sa.String(64), nullable=False),
        sa.Column("probability", sa.Float, nullable=False),
        sa.Column("confidence", sa.Float, nullable=False),
        sa.Column("time_horizon", sa.String(32), nullable=False, server_default="7d"),
        sa.Column("predicted_value", sa.Float, nullable=True),
        sa.Column("current_value", sa.Float, nullable=True),
        sa.Column("evidence", postgresql.JSONB, nullable=True),
        sa.Column("model_used", sa.String(64), nullable=False, server_default="statistical"),
        # outcome_status: pending | confirmed | refuted | expired
        sa.Column("outcome_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("actual_value", sa.Float, nullable=True),
        sa.Column("accuracy_score", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_evolution_predictions_org", "evolution_predictions", ["org_id"])
    op.create_index("ix_evolution_predictions_type", "evolution_predictions", ["prediction_type"])

    # ── evolution_simulations ─────────────────────────────────────────────────
    op.create_table(
        "evolution_simulations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("simulation_type", sa.String(64), nullable=False),
        # model_change | tool_change | workflow_change | swarm_change | routing_change
        sa.Column("proposed_change", postgresql.JSONB, nullable=False),
        sa.Column("baseline_metrics", postgresql.JSONB, nullable=False),
        sa.Column("simulated_metrics", postgresql.JSONB, nullable=False),
        sa.Column("improvement_pct", sa.Float, nullable=True),
        sa.Column("risk_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("confidence", sa.Float, nullable=False),
        sa.Column("is_safe_to_apply", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("blocking_risks", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── evolution_failures ────────────────────────────────────────────────────
    op.create_table(
        "evolution_failures",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(255), nullable=True),
        sa.Column("resource_name", sa.String(255), nullable=True),
        # failure_type: timeout | hallucination | tool_error | oom | permission | network | policy_violation | unknown
        sa.Column("failure_type", sa.String(64), nullable=False),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("error_fingerprint", sa.String(64), nullable=True),  # hash for dedup
        sa.Column("occurrence_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("affected_tasks", sa.Integer, nullable=False, server_default="1"),
        sa.Column("root_cause", sa.Text, nullable=True),
        sa.Column("remediation", sa.Text, nullable=True),
        sa.Column("is_resolved", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("domain", sa.String(128), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_evolution_failures_org", "evolution_failures", ["org_id"])
    op.create_index("ix_evolution_failures_type", "evolution_failures", ["failure_type"])
    op.create_index("ix_evolution_failures_fingerprint", "evolution_failures", ["error_fingerprint"])

    # ── evolution_reputation ──────────────────────────────────────────────────
    op.create_table(
        "evolution_reputation",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("entity_type", sa.String(64), nullable=False),  # agent | tool | model | workflow | swarm
        sa.Column("entity_id", sa.String(255), nullable=False),
        sa.Column("entity_name", sa.String(255), nullable=False),
        sa.Column("overall_score", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("reliability_score", sa.Float, nullable=True),
        sa.Column("latency_score", sa.Float, nullable=True),
        sa.Column("accuracy_score", sa.Float, nullable=True),
        sa.Column("cost_efficiency_score", sa.Float, nullable=True),
        sa.Column("collaboration_score", sa.Float, nullable=True),
        sa.Column("total_executions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("successful_executions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("failed_executions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("avg_latency_ms", sa.Float, nullable=True),
        sa.Column("avg_cost_usd", sa.Float, nullable=True),
        sa.Column("trend", sa.String(16), nullable=True),  # improving | stable | declining
        sa.Column("last_updated", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_evolution_reputation_entity", "evolution_reputation", ["entity_type", "entity_id"])
    op.create_index("ix_evolution_reputation_org", "evolution_reputation", ["org_id"])

    # ── evolution_rankings ────────────────────────────────────────────────────
    op.create_table(
        "evolution_rankings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("ranking_type", sa.String(64), nullable=False),
        # model_for_task | tool_for_task | agent_for_domain | workflow_for_goal
        sa.Column("context", sa.String(255), nullable=False),   # task type / domain
        sa.Column("ranked_entities", postgresql.JSONB, nullable=False),
        # [{rank, entity_id, entity_name, score, rationale}]
        sa.Column("ranking_criteria", postgresql.JSONB, nullable=True),
        sa.Column("sample_size", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_evolution_rankings_type", "evolution_rankings", ["ranking_type", "context"])

    # ── evolution_approvals ───────────────────────────────────────────────────
    op.create_table(
        "evolution_approvals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("recommendation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approver_id", postgresql.UUID(as_uuid=True), nullable=True),
        # status: pending | approved | rejected | applied | rolled_back
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("comment", sa.Text, nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rollback_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result_metrics", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_evolution_approvals_rec", "evolution_approvals", ["recommendation_id"])
    op.create_index("ix_evolution_approvals_status", "evolution_approvals", ["status"])

    # ── evolution_graph ───────────────────────────────────────────────────────
    op.create_table(
        "evolution_graph",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("from_entity_type", sa.String(64), nullable=False),
        sa.Column("from_entity_id", sa.String(255), nullable=False),
        sa.Column("from_entity_name", sa.String(255), nullable=True),
        sa.Column("to_entity_type", sa.String(64), nullable=False),
        sa.Column("to_entity_id", sa.String(255), nullable=False),
        sa.Column("to_entity_name", sa.String(255), nullable=True),
        # edge_type: causes_failure | improves | replaces | complements | correlates | uses | produces
        sa.Column("edge_type", sa.String(64), nullable=False),
        sa.Column("weight", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("evidence_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("properties", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_evolution_graph_from", "evolution_graph", ["from_entity_type", "from_entity_id"])
    op.create_index("ix_evolution_graph_to", "evolution_graph", ["to_entity_type", "to_entity_id"])
    op.create_index("ix_evolution_graph_org", "evolution_graph", ["org_id"])


def downgrade() -> None:
    op.drop_table("evolution_graph")
    op.drop_table("evolution_approvals")
    op.drop_table("evolution_rankings")
    op.drop_table("evolution_reputation")
    op.drop_table("evolution_failures")
    op.drop_table("evolution_simulations")
    op.drop_table("evolution_predictions")
    op.drop_table("evolution_benchmarks")
    op.drop_table("evolution_recommendations")
    op.drop_table("evolution_patterns")
