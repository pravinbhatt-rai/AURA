"""Evaluation Engine — 14 evaluation tables

Revision ID: 004
Revises: 003
Create Date: 2026-05-30 00:04:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ─────────────────────────────────────────────────────────────────

    op.execute("CREATE TYPE evaluation_status_enum AS ENUM ('pending','generating','running','evaluating','completed','failed')")

    op.execute("CREATE TYPE test_type_enum AS ENUM ('happy_path','edge_case','failure','tool_failure','injection','security','load','memory')")

    op.execute("CREATE TYPE certification_level_enum AS ENUM ('none','bronze','silver','gold','platinum','elite')")

    # ── evaluation_runs ────────────────────────────────────────────────────────

    op.create_table(
        "evaluation_runs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "triggered_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "status",
            postgresql.ENUM(name="evaluation_status_enum", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "config",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column(
            "certification_level",
            postgresql.ENUM(name="certification_level_enum", create_type=False),
            nullable=False,
            server_default="none",
        ),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "total_tests",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "tests_passed",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "tests_failed",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("total_cost_usd", sa.Float(), nullable=True),
        sa.Column(
            "total_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_eval_runs_repository_id", "evaluation_runs", ["repository_id"])
    op.create_index("ix_eval_runs_project_id", "evaluation_runs", ["project_id"])
    op.create_index("ix_eval_runs_status", "evaluation_runs", ["status"])
    op.create_index("ix_eval_runs_created_at", "evaluation_runs", ["created_at"])
    op.execute("""
        CREATE TRIGGER update_evaluation_runs_updated_at
        BEFORE UPDATE ON evaluation_runs
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_scenarios ──────────────────────────────────────────────────
    # Create before test_cases because test_cases FK references it

    op.create_table(
        "evaluation_scenarios",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("agent_name", sa.String(255), nullable=True),
        sa.Column("agent_framework", sa.String(100), nullable=True),
        sa.Column(
            "test_inputs",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "reference_outputs",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "difficulty",
            sa.String(20),
            nullable=False,
            server_default="medium",
        ),
        sa.Column(
            "is_adversarial",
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_scenarios_repository_id", "evaluation_scenarios", ["repository_id"]
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_scenarios_updated_at
        BEFORE UPDATE ON evaluation_scenarios
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_test_cases ─────────────────────────────────────────────────

    op.create_table(
        "evaluation_test_cases",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "scenario_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_scenarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "test_type",
            postgresql.ENUM(name="test_type_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "input_data",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("expected_output", sa.Text(), nullable=True),
        sa.Column(
            "expected_tool_calls",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "expected_behaviors",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("agent_name", sa.String(255), nullable=True),
        sa.Column("framework", sa.String(100), nullable=True),
        sa.Column(
            "tags",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_test_cases_run_id", "evaluation_test_cases", ["evaluation_run_id"]
    )
    op.create_index(
        "ix_eval_test_cases_repository_id", "evaluation_test_cases", ["repository_id"]
    )
    op.create_index(
        "ix_eval_test_cases_test_type", "evaluation_test_cases", ["test_type"]
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_test_cases_updated_at
        BEFORE UPDATE ON evaluation_test_cases
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_traces ─────────────────────────────────────────────────────

    op.create_table(
        "evaluation_traces",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_case_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_test_cases.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("agent_name", sa.String(255), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column(
            "input_data",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "output_data",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "tool_calls",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "model_calls",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "memory_retrievals",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "routing_decisions",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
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
        sa.Column("total_latency_ms", sa.Float(), nullable=True),
        sa.Column("model_latency_ms", sa.Float(), nullable=True),
        sa.Column("tool_latency_ms", sa.Float(), nullable=True),
        sa.Column("memory_latency_ms", sa.Float(), nullable=True),
        sa.Column("total_cost_usd", sa.Float(), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("error_type", sa.String(100), nullable=True),
        sa.Column(
            "retry_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_traces_run_id", "evaluation_traces", ["evaluation_run_id"]
    )
    op.create_index(
        "ix_eval_traces_test_case_id", "evaluation_traces", ["test_case_id"]
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_traces_updated_at
        BEFORE UPDATE ON evaluation_traces
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_results ────────────────────────────────────────────────────

    op.create_table(
        "evaluation_results",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_case_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_test_cases.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "trace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_traces.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "passed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("hallucination_score", sa.Float(), nullable=True),
        sa.Column("faithfulness_score", sa.Float(), nullable=True),
        sa.Column("groundedness_score", sa.Float(), nullable=True),
        sa.Column("answer_correctness", sa.Float(), nullable=True),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column("total_cost_usd", sa.Float(), nullable=True),
        sa.Column(
            "total_tokens",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("failure_type", sa.String(100), nullable=True),
        sa.Column("failure_details", sa.Text(), nullable=True),
        sa.Column("evaluator_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_results_run_id", "evaluation_results", ["evaluation_run_id"]
    )
    op.create_index("ix_eval_results_passed", "evaluation_results", ["passed"])
    op.execute("""
        CREATE TRIGGER update_evaluation_results_updated_at
        BEFORE UPDATE ON evaluation_results
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_scores ─────────────────────────────────────────────────────

    op.create_table(
        "evaluation_scores",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dimension", sa.String(50), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column(
            "num_tests",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "num_passed",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "num_failed",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "weight",
            sa.Float(),
            nullable=False,
            server_default=sa.text("1.0"),
        ),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint(
            "evaluation_run_id",
            "dimension",
            name="uq_eval_scores_run_dimension",
        ),
    )
    op.create_index(
        "ix_eval_scores_run_id", "evaluation_scores", ["evaluation_run_id"]
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_scores_updated_at
        BEFORE UPDATE ON evaluation_scores
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_benchmarks ─────────────────────────────────────────────────

    op.create_table(
        "evaluation_benchmarks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dimension", sa.String(50), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("percentile_rank", sa.Float(), nullable=True),
        sa.Column(
            "comparison_group_size",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column(
            "snapshot_date",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_benchmarks_run_id", "evaluation_benchmarks", ["evaluation_run_id"]
    )
    op.create_index(
        "ix_eval_benchmarks_repository_id",
        "evaluation_benchmarks",
        ["repository_id"],
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_benchmarks_updated_at
        BEFORE UPDATE ON evaluation_benchmarks
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_certifications ─────────────────────────────────────────────

    op.create_table(
        "evaluation_certifications",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "level",
            postgresql.ENUM(name="certification_level_enum", create_type=False),
            nullable=False,
            server_default="none",
        ),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column(
            "criteria_met",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "criteria_failed",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("certificate_id", sa.String(100), nullable=False, unique=True),
        sa.Column(
            "issued_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_current",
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_certifications_repository_id",
        "evaluation_certifications",
        ["repository_id"],
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_certifications_updated_at
        BEFORE UPDATE ON evaluation_certifications
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_failures ───────────────────────────────────────────────────

    op.create_table(
        "evaluation_failures",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "trace_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_traces.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "test_case_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_test_cases.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("failure_type", sa.String(100), nullable=False),
        sa.Column(
            "severity",
            sa.String(20),
            nullable=False,
            server_default="medium",
        ),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=True),
        sa.Column("suggested_fix", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_failures_run_id", "evaluation_failures", ["evaluation_run_id"]
    )
    op.create_index(
        "ix_eval_failures_failure_type", "evaluation_failures", ["failure_type"]
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_failures_updated_at
        BEFORE UPDATE ON evaluation_failures
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_datasets ───────────────────────────────────────────────────

    op.create_table(
        "evaluation_datasets",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_case_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_test_cases.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "input_data",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("expected_output", sa.Text(), nullable=True),
        sa.Column("actual_output", sa.Text(), nullable=True),
        sa.Column(
            "passed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "scores",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "metadata",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "is_labeled",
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_datasets_run_id", "evaluation_datasets", ["evaluation_run_id"]
    )
    op.create_index(
        "ix_eval_datasets_repository_id", "evaluation_datasets", ["repository_id"]
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_datasets_updated_at
        BEFORE UPDATE ON evaluation_datasets
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_tool_metrics ───────────────────────────────────────────────

    op.create_table(
        "evaluation_tool_metrics",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("tool_name", sa.String(255), nullable=False),
        sa.Column(
            "success_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "failure_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("avg_latency_ms", sa.Float(), nullable=True),
        sa.Column("max_latency_ms", sa.Float(), nullable=True),
        sa.Column("p95_latency_ms", sa.Float(), nullable=True),
        sa.Column(
            "error_types",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("tool_score", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint(
            "evaluation_run_id",
            "tool_name",
            name="uq_eval_tool_metrics_run_tool",
        ),
    )
    op.create_index(
        "ix_eval_tool_metrics_run_id",
        "evaluation_tool_metrics",
        ["evaluation_run_id"],
    )
    op.create_index(
        "ix_eval_tool_metrics_tool_name", "evaluation_tool_metrics", ["tool_name"]
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_tool_metrics_updated_at
        BEFORE UPDATE ON evaluation_tool_metrics
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_memory_metrics ─────────────────────────────────────────────

    op.create_table(
        "evaluation_memory_metrics",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "total_retrievals",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("retrieval_precision", sa.Float(), nullable=True),
        sa.Column("retrieval_recall", sa.Float(), nullable=True),
        sa.Column("context_relevance", sa.Float(), nullable=True),
        sa.Column("avg_retrieval_latency_ms", sa.Float(), nullable=True),
        sa.Column("chunk_hit_rate", sa.Float(), nullable=True),
        sa.Column("memory_score", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_memory_metrics_run_id",
        "evaluation_memory_metrics",
        ["evaluation_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_memory_metrics_updated_at
        BEFORE UPDATE ON evaluation_memory_metrics
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_latency_metrics ────────────────────────────────────────────

    op.create_table(
        "evaluation_latency_metrics",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("p50_ms", sa.Float(), nullable=True),
        sa.Column("p95_ms", sa.Float(), nullable=True),
        sa.Column("p99_ms", sa.Float(), nullable=True),
        sa.Column("avg_ms", sa.Float(), nullable=True),
        sa.Column("min_ms", sa.Float(), nullable=True),
        sa.Column("max_ms", sa.Float(), nullable=True),
        sa.Column(
            "model_breakdown",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "tool_breakdown",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("latency_score", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_latency_metrics_run_id",
        "evaluation_latency_metrics",
        ["evaluation_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_latency_metrics_updated_at
        BEFORE UPDATE ON evaluation_latency_metrics
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── evaluation_cost_metrics ───────────────────────────────────────────────

    op.create_table(
        "evaluation_cost_metrics",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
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
            "avg_cost_per_test_usd",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "cost_per_million_requests_usd",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "model_breakdown",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("cost_score", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_eval_cost_metrics_run_id",
        "evaluation_cost_metrics",
        ["evaluation_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_evaluation_cost_metrics_updated_at
        BEFORE UPDATE ON evaluation_cost_metrics
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)


def downgrade() -> None:
    # Drop tables in reverse dependency order (leaves first, then parents)

    # Metric tables (one-to-one with evaluation_runs, no further dependents)
    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_cost_metrics_updated_at "
        "ON evaluation_cost_metrics"
    )
    op.drop_index("ix_eval_cost_metrics_run_id", table_name="evaluation_cost_metrics")
    op.drop_table("evaluation_cost_metrics")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_latency_metrics_updated_at "
        "ON evaluation_latency_metrics"
    )
    op.drop_index(
        "ix_eval_latency_metrics_run_id", table_name="evaluation_latency_metrics"
    )
    op.drop_table("evaluation_latency_metrics")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_memory_metrics_updated_at "
        "ON evaluation_memory_metrics"
    )
    op.drop_index(
        "ix_eval_memory_metrics_run_id", table_name="evaluation_memory_metrics"
    )
    op.drop_table("evaluation_memory_metrics")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_tool_metrics_updated_at "
        "ON evaluation_tool_metrics"
    )
    op.drop_index(
        "ix_eval_tool_metrics_tool_name", table_name="evaluation_tool_metrics"
    )
    op.drop_index("ix_eval_tool_metrics_run_id", table_name="evaluation_tool_metrics")
    op.drop_table("evaluation_tool_metrics")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_datasets_updated_at "
        "ON evaluation_datasets"
    )
    op.drop_index("ix_eval_datasets_repository_id", table_name="evaluation_datasets")
    op.drop_index("ix_eval_datasets_run_id", table_name="evaluation_datasets")
    op.drop_table("evaluation_datasets")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_failures_updated_at "
        "ON evaluation_failures"
    )
    op.drop_index("ix_eval_failures_failure_type", table_name="evaluation_failures")
    op.drop_index("ix_eval_failures_run_id", table_name="evaluation_failures")
    op.drop_table("evaluation_failures")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_certifications_updated_at "
        "ON evaluation_certifications"
    )
    op.drop_index(
        "ix_eval_certifications_repository_id",
        table_name="evaluation_certifications",
    )
    op.drop_table("evaluation_certifications")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_benchmarks_updated_at "
        "ON evaluation_benchmarks"
    )
    op.drop_index(
        "ix_eval_benchmarks_repository_id", table_name="evaluation_benchmarks"
    )
    op.drop_index("ix_eval_benchmarks_run_id", table_name="evaluation_benchmarks")
    op.drop_table("evaluation_benchmarks")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_scores_updated_at "
        "ON evaluation_scores"
    )
    op.drop_index("ix_eval_scores_run_id", table_name="evaluation_scores")
    op.drop_table("evaluation_scores")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_results_updated_at "
        "ON evaluation_results"
    )
    op.drop_index("ix_eval_results_passed", table_name="evaluation_results")
    op.drop_index("ix_eval_results_run_id", table_name="evaluation_results")
    op.drop_table("evaluation_results")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_traces_updated_at "
        "ON evaluation_traces"
    )
    op.drop_index("ix_eval_traces_test_case_id", table_name="evaluation_traces")
    op.drop_index("ix_eval_traces_run_id", table_name="evaluation_traces")
    op.drop_table("evaluation_traces")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_test_cases_updated_at "
        "ON evaluation_test_cases"
    )
    op.drop_index("ix_eval_test_cases_test_type", table_name="evaluation_test_cases")
    op.drop_index(
        "ix_eval_test_cases_repository_id", table_name="evaluation_test_cases"
    )
    op.drop_index("ix_eval_test_cases_run_id", table_name="evaluation_test_cases")
    op.drop_table("evaluation_test_cases")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_scenarios_updated_at "
        "ON evaluation_scenarios"
    )
    op.drop_index(
        "ix_eval_scenarios_repository_id", table_name="evaluation_scenarios"
    )
    op.drop_table("evaluation_scenarios")

    op.execute(
        "DROP TRIGGER IF EXISTS update_evaluation_runs_updated_at "
        "ON evaluation_runs"
    )
    op.drop_index("ix_eval_runs_created_at", table_name="evaluation_runs")
    op.drop_index("ix_eval_runs_status", table_name="evaluation_runs")
    op.drop_index("ix_eval_runs_project_id", table_name="evaluation_runs")
    op.drop_index("ix_eval_runs_repository_id", table_name="evaluation_runs")
    op.drop_table("evaluation_runs")

    # Drop enum types in reverse creation order
    sa.Enum(name="certification_level_enum").drop(op.get_bind())
    sa.Enum(name="test_type_enum").drop(op.get_bind())
    sa.Enum(name="evaluation_status_enum").drop(op.get_bind())
