"""Observability Platform — 15 obs_ tables

Revision ID: 007
Revises: 006
Create Date: 2026-05-31 00:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "007"
down_revision: Union[str, None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── 1. obs_traces ─────────────────────────────────────────────────────────

    op.create_table(
        "obs_traces",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "deployment_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("deployments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("framework", sa.String(100), nullable=True),
        sa.Column("trace_id", sa.String(64), nullable=False, unique=True),
        sa.Column("root_span_id", sa.String(64), nullable=True),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="running",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column(
            "total_input_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "total_output_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "total_cost_usd",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "total_tool_calls",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "total_model_calls",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "tags",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("input_preview", sa.String(1000), nullable=True),
        sa.Column("output_preview", sa.String(1000), nullable=True),
    )
    op.execute(
        "CREATE INDEX ix_obs_traces_started_at ON obs_traces USING BRIN (started_at)"
    )
    op.create_index("ix_obs_traces_trace_id", "obs_traces", ["trace_id"])
    op.create_index("ix_obs_traces_project_id", "obs_traces", ["project_id"])
    op.create_index("ix_obs_traces_deployment_id", "obs_traces", ["deployment_id"])
    op.create_index("ix_obs_traces_id", "obs_traces", ["id"])

    # ── 2. obs_spans (immutable) ──────────────────────────────────────────────

    op.create_table(
        "obs_spans",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("span_id", sa.String(64), nullable=False, unique=True),
        sa.Column("parent_span_id", sa.String(64), nullable=True),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="running",
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column(
            "input_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "output_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "cost_usd",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column("model", sa.String(100), nullable=True),
        sa.Column("tool_name", sa.String(255), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "attributes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "events",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        # No updated_at — spans are immutable
    )
    op.create_index("ix_obs_spans_id", "obs_spans", ["id"])
    op.create_index("ix_obs_spans_trace_id_ref", "obs_spans", ["trace_id_ref"])
    op.create_index("ix_obs_spans_span_id", "obs_spans", ["span_id"])
    op.create_index("ix_obs_spans_parent_span_id", "obs_spans", ["parent_span_id"])
    op.create_index("ix_obs_spans_kind", "obs_spans", ["kind"])
    op.execute(
        "CREATE INDEX ix_obs_spans_started_at ON obs_spans USING BRIN (started_at)"
    )

    # ── 3. obs_execution_graph_nodes ─────────────────────────────────────────

    op.create_table(
        "obs_execution_graph_nodes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("span_id", sa.String(64), nullable=True),
        sa.Column("node_type", sa.String(50), nullable=False),
        sa.Column("label", sa.String(500), nullable=False),
        sa.Column("sequence_order", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="success",
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.UniqueConstraint(
            "trace_id_ref",
            "span_id",
            name="uq_obs_exec_graph_nodes_trace_span",
        ),
    )
    op.create_index("ix_obs_exec_graph_nodes_id", "obs_execution_graph_nodes", ["id"])
    op.create_index(
        "ix_obs_exec_graph_nodes_trace_id_ref",
        "obs_execution_graph_nodes",
        ["trace_id_ref"],
    )

    # ── 4. obs_execution_graph_edges ─────────────────────────────────────────

    op.create_table(
        "obs_execution_graph_edges",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_span_id", sa.String(64), nullable=False),
        sa.Column("target_span_id", sa.String(64), nullable=False),
        sa.Column("edge_type", sa.String(50), nullable=False),
        sa.Column("latency_contribution_ms", sa.Float(), nullable=True),
    )
    op.create_index("ix_obs_exec_graph_edges_id", "obs_execution_graph_edges", ["id"])
    op.create_index(
        "ix_obs_exec_graph_edges_trace_id_ref",
        "obs_execution_graph_edges",
        ["trace_id_ref"],
    )

    # ── 5. obs_prompt_records (immutable) ─────────────────────────────────────

    op.create_table(
        "obs_prompt_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("span_id", sa.String(64), nullable=True),
        sa.Column("prompt_hash", sa.String(64), nullable=False),
        sa.Column("prompt_template_id", sa.String(255), nullable=True),
        sa.Column("prompt_version", sa.String(50), nullable=True),
        sa.Column("system_prompt", sa.Text(), nullable=True),
        sa.Column("user_message", sa.Text(), nullable=True),
        sa.Column("response", sa.Text(), nullable=True),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column(
            "input_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "output_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "cost_usd",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column(
            "success",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("hallucination_score", sa.Float(), nullable=True),
        sa.Column(
            "template_variables",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_obs_prompt_records_id", "obs_prompt_records", ["id"])
    op.create_index(
        "ix_obs_prompt_records_trace_id_ref", "obs_prompt_records", ["trace_id_ref"]
    )
    op.create_index(
        "ix_obs_prompt_records_span_id", "obs_prompt_records", ["span_id"]
    )
    op.create_index(
        "ix_obs_prompt_records_prompt_hash", "obs_prompt_records", ["prompt_hash"]
    )
    op.create_index("ix_obs_prompt_records_model", "obs_prompt_records", ["model"])
    op.execute(
        "CREATE INDEX ix_obs_prompt_records_created_at "
        "ON obs_prompt_records USING BRIN (created_at)"
    )

    # ── 6. obs_model_invocations (immutable) ──────────────────────────────────

    op.create_table(
        "obs_model_invocations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("span_id", sa.String(64), nullable=True),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column(
            "input_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "output_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "cached_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "cost_usd",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column(
            "success",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("error_type", sa.String(100), nullable=True),
        sa.Column(
            "retry_attempt",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "is_fallback",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("temperature", sa.Float(), nullable=True),
        sa.Column("max_tokens", sa.Integer(), nullable=True),
        sa.Column("finish_reason", sa.String(50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_obs_model_invocations_id", "obs_model_invocations", ["id"]
    )
    op.create_index(
        "ix_obs_model_invocations_trace_id_ref",
        "obs_model_invocations",
        ["trace_id_ref"],
    )
    op.create_index(
        "ix_obs_model_invocations_span_id", "obs_model_invocations", ["span_id"]
    )
    op.create_index(
        "ix_obs_model_invocations_model", "obs_model_invocations", ["model"]
    )
    op.create_index(
        "ix_obs_model_invocations_provider", "obs_model_invocations", ["provider"]
    )
    op.create_index(
        "ix_obs_model_invocations_success", "obs_model_invocations", ["success"]
    )
    op.execute(
        "CREATE INDEX ix_obs_model_invocations_created_at "
        "ON obs_model_invocations USING BRIN (created_at)"
    )

    # ── 7. obs_tool_executions (immutable) ────────────────────────────────────

    op.create_table(
        "obs_tool_executions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("span_id", sa.String(64), nullable=True),
        sa.Column("tool_name", sa.String(255), nullable=False),
        sa.Column("tool_type", sa.String(50), nullable=False),
        sa.Column(
            "arguments",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("result_preview", sa.String(500), nullable=True),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column(
            "success",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("error_type", sa.String(100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "retry_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "timed_out",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_obs_tool_executions_id", "obs_tool_executions", ["id"])
    op.create_index(
        "ix_obs_tool_executions_trace_id_ref",
        "obs_tool_executions",
        ["trace_id_ref"],
    )
    op.create_index(
        "ix_obs_tool_executions_tool_name", "obs_tool_executions", ["tool_name"]
    )
    op.create_index(
        "ix_obs_tool_executions_success", "obs_tool_executions", ["success"]
    )
    op.execute(
        "CREATE INDEX ix_obs_tool_executions_created_at "
        "ON obs_tool_executions USING BRIN (created_at)"
    )

    # ── 8. obs_memory_retrievals (immutable) ──────────────────────────────────

    op.create_table(
        "obs_memory_retrievals",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("span_id", sa.String(64), nullable=True),
        sa.Column("query_text", sa.String(1000), nullable=True),
        sa.Column(
            "query_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "results_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("top_score", sa.Float(), nullable=True),
        sa.Column("avg_score", sa.Float(), nullable=True),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column(
            "success",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "cache_hit",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("collection_name", sa.String(255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_obs_memory_retrievals_id", "obs_memory_retrievals", ["id"])
    op.create_index(
        "ix_obs_memory_retrievals_trace_id_ref",
        "obs_memory_retrievals",
        ["trace_id_ref"],
    )
    op.execute(
        "CREATE INDEX ix_obs_memory_retrievals_created_at "
        "ON obs_memory_retrievals USING BRIN (created_at)"
    )

    # ── 9. obs_token_records ──────────────────────────────────────────────────

    op.create_table(
        "obs_token_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("date", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "input_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "output_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "cached_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "tool_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "reasoning_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "total_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "total_cost_usd",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "model_breakdown",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_obs_token_records_id", "obs_token_records", ["id"])
    op.create_index(
        "ix_obs_token_records_project_id", "obs_token_records", ["project_id"]
    )
    op.create_index(
        "ix_obs_token_records_deployment_id", "obs_token_records", ["deployment_id"]
    )
    op.create_index(
        "ix_obs_token_records_user_id", "obs_token_records", ["user_id"]
    )
    op.create_index("ix_obs_token_records_date", "obs_token_records", ["date"])
    op.execute(
        "CREATE INDEX ix_obs_token_records_created_at "
        "ON obs_token_records USING BRIN (created_at)"
    )

    # ── 10. obs_hallucination_events (immutable) ──────────────────────────────

    op.create_table(
        "obs_hallucination_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "prompt_record_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_prompt_records.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("hallucination_type", sa.String(100), nullable=False),
        sa.Column("affected_model", sa.String(100), nullable=True),
        sa.Column("affected_prompt_hash", sa.String(64), nullable=True),
        sa.Column("evidence", sa.Text(), nullable=True),
        sa.Column("root_cause", sa.String(500), nullable=True),
        sa.Column(
            "auto_detected",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_obs_hallucination_events_id", "obs_hallucination_events", ["id"]
    )
    op.create_index(
        "ix_obs_hallucination_events_trace_id_ref",
        "obs_hallucination_events",
        ["trace_id_ref"],
    )
    op.execute(
        "CREATE INDEX ix_obs_hallucination_events_created_at "
        "ON obs_hallucination_events USING BRIN (created_at)"
    )

    # ── 11. obs_error_events (immutable) ──────────────────────────────────────

    op.create_table(
        "obs_error_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("span_id", sa.String(64), nullable=True),
        sa.Column("error_type", sa.String(100), nullable=False),
        sa.Column("error_code", sa.String(50), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("stack_trace", sa.Text(), nullable=True),
        sa.Column("component", sa.String(255), nullable=False),
        sa.Column(
            "is_recovered",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("recovery_strategy", sa.String(100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_obs_error_events_id", "obs_error_events", ["id"])
    op.create_index(
        "ix_obs_error_events_trace_id_ref", "obs_error_events", ["trace_id_ref"]
    )
    op.create_index(
        "ix_obs_error_events_error_type", "obs_error_events", ["error_type"]
    )
    op.execute(
        "CREATE INDEX ix_obs_error_events_created_at "
        "ON obs_error_events USING BRIN (created_at)"
    )

    # ── 12. obs_optimization_signals ─────────────────────────────────────────

    op.create_table(
        "obs_optimization_signals",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "trace_id_ref",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("obs_traces.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("signal_type", sa.String(100), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("affected_component", sa.String(255), nullable=False),
        sa.Column("current_value", sa.String(500), nullable=True),
        sa.Column("recommended_value", sa.String(500), nullable=True),
        sa.Column("estimated_savings_percent", sa.Float(), nullable=True),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.7"),
        ),
        sa.Column(
            "is_actioned",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_obs_optimization_signals_id", "obs_optimization_signals", ["id"]
    )
    op.create_index(
        "ix_obs_optimization_signals_deployment_id",
        "obs_optimization_signals",
        ["deployment_id"],
    )
    op.create_index(
        "ix_obs_optimization_signals_project_id",
        "obs_optimization_signals",
        ["project_id"],
    )
    op.create_index(
        "ix_obs_optimization_signals_signal_type",
        "obs_optimization_signals",
        ["signal_type"],
    )
    op.execute(
        "CREATE INDEX ix_obs_optimization_signals_created_at "
        "ON obs_optimization_signals USING BRIN (created_at)"
    )

    # ── 13. obs_metrics_hourly ────────────────────────────────────────────────

    op.create_table(
        "obs_metrics_hourly",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("hour", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dimension", sa.String(50), nullable=False),
        sa.Column("metric_name", sa.String(100), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column(
            "count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.UniqueConstraint(
            "project_id",
            "deployment_id",
            "hour",
            "dimension",
            "metric_name",
            name="uq_obs_metrics_hourly",
        ),
    )
    op.create_index("ix_obs_metrics_hourly_id", "obs_metrics_hourly", ["id"])
    op.create_index(
        "ix_obs_metrics_hourly_project_id", "obs_metrics_hourly", ["project_id"]
    )
    op.create_index(
        "ix_obs_metrics_hourly_deployment_id",
        "obs_metrics_hourly",
        ["deployment_id"],
    )
    op.create_index("ix_obs_metrics_hourly_hour", "obs_metrics_hourly", ["hour"])
    op.create_index(
        "ix_obs_metrics_hourly_dimension", "obs_metrics_hourly", ["dimension"]
    )

    # ── 14. obs_metrics_daily ─────────────────────────────────────────────────

    op.create_table(
        "obs_metrics_daily",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dimension", sa.String(50), nullable=False),
        sa.Column("metric_name", sa.String(100), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column(
            "count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("p50_ms", sa.Float(), nullable=True),
        sa.Column("p95_ms", sa.Float(), nullable=True),
        sa.Column("p99_ms", sa.Float(), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.UniqueConstraint(
            "project_id",
            "deployment_id",
            "date",
            "dimension",
            "metric_name",
            name="uq_obs_metrics_daily",
        ),
    )
    op.create_index("ix_obs_metrics_daily_id", "obs_metrics_daily", ["id"])
    op.create_index(
        "ix_obs_metrics_daily_project_id", "obs_metrics_daily", ["project_id"]
    )
    op.create_index(
        "ix_obs_metrics_daily_deployment_id", "obs_metrics_daily", ["deployment_id"]
    )
    op.create_index("ix_obs_metrics_daily_date", "obs_metrics_daily", ["date"])


def downgrade() -> None:
    # Drop in reverse creation order

    # 14. obs_metrics_daily
    op.drop_index("ix_obs_metrics_daily_date", table_name="obs_metrics_daily")
    op.drop_index(
        "ix_obs_metrics_daily_deployment_id", table_name="obs_metrics_daily"
    )
    op.drop_index(
        "ix_obs_metrics_daily_project_id", table_name="obs_metrics_daily"
    )
    op.drop_index("ix_obs_metrics_daily_id", table_name="obs_metrics_daily")
    op.drop_table("obs_metrics_daily")

    # 13. obs_metrics_hourly
    op.drop_index(
        "ix_obs_metrics_hourly_dimension", table_name="obs_metrics_hourly"
    )
    op.drop_index("ix_obs_metrics_hourly_hour", table_name="obs_metrics_hourly")
    op.drop_index(
        "ix_obs_metrics_hourly_deployment_id", table_name="obs_metrics_hourly"
    )
    op.drop_index(
        "ix_obs_metrics_hourly_project_id", table_name="obs_metrics_hourly"
    )
    op.drop_index("ix_obs_metrics_hourly_id", table_name="obs_metrics_hourly")
    op.drop_table("obs_metrics_hourly")

    # 12. obs_optimization_signals
    op.execute(
        "DROP INDEX IF EXISTS ix_obs_optimization_signals_created_at"
    )
    op.drop_index(
        "ix_obs_optimization_signals_signal_type",
        table_name="obs_optimization_signals",
    )
    op.drop_index(
        "ix_obs_optimization_signals_project_id",
        table_name="obs_optimization_signals",
    )
    op.drop_index(
        "ix_obs_optimization_signals_deployment_id",
        table_name="obs_optimization_signals",
    )
    op.drop_index(
        "ix_obs_optimization_signals_id", table_name="obs_optimization_signals"
    )
    op.drop_table("obs_optimization_signals")

    # 11. obs_error_events
    op.execute("DROP INDEX IF EXISTS ix_obs_error_events_created_at")
    op.drop_index(
        "ix_obs_error_events_error_type", table_name="obs_error_events"
    )
    op.drop_index(
        "ix_obs_error_events_trace_id_ref", table_name="obs_error_events"
    )
    op.drop_index("ix_obs_error_events_id", table_name="obs_error_events")
    op.drop_table("obs_error_events")

    # 10. obs_hallucination_events
    op.execute("DROP INDEX IF EXISTS ix_obs_hallucination_events_created_at")
    op.drop_index(
        "ix_obs_hallucination_events_trace_id_ref",
        table_name="obs_hallucination_events",
    )
    op.drop_index(
        "ix_obs_hallucination_events_id", table_name="obs_hallucination_events"
    )
    op.drop_table("obs_hallucination_events")

    # 9. obs_token_records
    op.execute("DROP INDEX IF EXISTS ix_obs_token_records_created_at")
    op.drop_index("ix_obs_token_records_date", table_name="obs_token_records")
    op.drop_index(
        "ix_obs_token_records_user_id", table_name="obs_token_records"
    )
    op.drop_index(
        "ix_obs_token_records_deployment_id", table_name="obs_token_records"
    )
    op.drop_index(
        "ix_obs_token_records_project_id", table_name="obs_token_records"
    )
    op.drop_index("ix_obs_token_records_id", table_name="obs_token_records")
    op.drop_table("obs_token_records")

    # 8. obs_memory_retrievals
    op.execute("DROP INDEX IF EXISTS ix_obs_memory_retrievals_created_at")
    op.drop_index(
        "ix_obs_memory_retrievals_trace_id_ref",
        table_name="obs_memory_retrievals",
    )
    op.drop_index(
        "ix_obs_memory_retrievals_id", table_name="obs_memory_retrievals"
    )
    op.drop_table("obs_memory_retrievals")

    # 7. obs_tool_executions
    op.execute("DROP INDEX IF EXISTS ix_obs_tool_executions_created_at")
    op.drop_index(
        "ix_obs_tool_executions_success", table_name="obs_tool_executions"
    )
    op.drop_index(
        "ix_obs_tool_executions_tool_name", table_name="obs_tool_executions"
    )
    op.drop_index(
        "ix_obs_tool_executions_trace_id_ref", table_name="obs_tool_executions"
    )
    op.drop_index("ix_obs_tool_executions_id", table_name="obs_tool_executions")
    op.drop_table("obs_tool_executions")

    # 6. obs_model_invocations
    op.execute("DROP INDEX IF EXISTS ix_obs_model_invocations_created_at")
    op.drop_index(
        "ix_obs_model_invocations_success", table_name="obs_model_invocations"
    )
    op.drop_index(
        "ix_obs_model_invocations_provider", table_name="obs_model_invocations"
    )
    op.drop_index(
        "ix_obs_model_invocations_model", table_name="obs_model_invocations"
    )
    op.drop_index(
        "ix_obs_model_invocations_span_id", table_name="obs_model_invocations"
    )
    op.drop_index(
        "ix_obs_model_invocations_trace_id_ref",
        table_name="obs_model_invocations",
    )
    op.drop_index(
        "ix_obs_model_invocations_id", table_name="obs_model_invocations"
    )
    op.drop_table("obs_model_invocations")

    # 5. obs_prompt_records
    op.execute("DROP INDEX IF EXISTS ix_obs_prompt_records_created_at")
    op.drop_index(
        "ix_obs_prompt_records_model", table_name="obs_prompt_records"
    )
    op.drop_index(
        "ix_obs_prompt_records_prompt_hash", table_name="obs_prompt_records"
    )
    op.drop_index(
        "ix_obs_prompt_records_span_id", table_name="obs_prompt_records"
    )
    op.drop_index(
        "ix_obs_prompt_records_trace_id_ref", table_name="obs_prompt_records"
    )
    op.drop_index("ix_obs_prompt_records_id", table_name="obs_prompt_records")
    op.drop_table("obs_prompt_records")

    # 4. obs_execution_graph_edges
    op.drop_index(
        "ix_obs_exec_graph_edges_trace_id_ref",
        table_name="obs_execution_graph_edges",
    )
    op.drop_index(
        "ix_obs_exec_graph_edges_id", table_name="obs_execution_graph_edges"
    )
    op.drop_table("obs_execution_graph_edges")

    # 3. obs_execution_graph_nodes
    op.drop_index(
        "ix_obs_exec_graph_nodes_trace_id_ref",
        table_name="obs_execution_graph_nodes",
    )
    op.drop_index(
        "ix_obs_exec_graph_nodes_id", table_name="obs_execution_graph_nodes"
    )
    op.drop_table("obs_execution_graph_nodes")

    # 2. obs_spans
    op.execute("DROP INDEX IF EXISTS ix_obs_spans_started_at")
    op.drop_index("ix_obs_spans_kind", table_name="obs_spans")
    op.drop_index("ix_obs_spans_parent_span_id", table_name="obs_spans")
    op.drop_index("ix_obs_spans_span_id", table_name="obs_spans")
    op.drop_index("ix_obs_spans_trace_id_ref", table_name="obs_spans")
    op.drop_index("ix_obs_spans_id", table_name="obs_spans")
    op.drop_table("obs_spans")

    # 1. obs_traces
    op.execute("DROP INDEX IF EXISTS ix_obs_traces_started_at")
    op.drop_index("ix_obs_traces_deployment_id", table_name="obs_traces")
    op.drop_index("ix_obs_traces_project_id", table_name="obs_traces")
    op.drop_index("ix_obs_traces_trace_id", table_name="obs_traces")
    op.drop_index("ix_obs_traces_id", table_name="obs_traces")
    op.drop_table("obs_traces")
