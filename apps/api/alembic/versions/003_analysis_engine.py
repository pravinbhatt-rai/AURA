"""Analysis Engine — 12 analysis tables

Revision ID: 003
Revises: 002
Create Date: 2026-05-30 00:02:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ─────────────────────────────────────────────────────────────────

    op.execute("CREATE TYPE analysis_status_enum AS ENUM ('pending','running','completed','failed')")

    op.execute("CREATE TYPE finding_severity_enum AS ENUM ('info','low','medium','high','critical')")

    op.execute("CREATE TYPE finding_category_enum AS ENUM ('architecture','cost','performance','security','reliability','prompt','model','tool','memory','routing')")

    # ── analysis_runs ─────────────────────────────────────────────────────────

    op.create_table(
        "analysis_runs",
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
            postgresql.ENUM(name="analysis_status_enum", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "analysis_version",
            sa.String(20),
            nullable=False,
            server_default="1.0",
        ),
        sa.Column(
            "settings",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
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
    op.create_index("ix_analysis_runs_repository_id", "analysis_runs", ["repository_id"])
    op.create_index("ix_analysis_runs_project_id", "analysis_runs", ["project_id"])
    op.create_index("ix_analysis_runs_status", "analysis_runs", ["status"])
    op.create_index("ix_analysis_runs_created_at", "analysis_runs", ["created_at"])
    op.execute("""
        CREATE TRIGGER update_analysis_runs_updated_at
        BEFORE UPDATE ON analysis_runs
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_findings ─────────────────────────────────────────────────────

    op.create_table(
        "analysis_findings",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "category",
            postgresql.ENUM(name="finding_category_enum", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "severity",
            postgresql.ENUM(name="finding_severity_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "evidence",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
        sa.Column("file_path", sa.String(500), nullable=True),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column(
            "recommendation",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
        sa.Column("expected_improvement", sa.Text(), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "is_resolved",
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
        "ix_analysis_findings_run_id", "analysis_findings", ["analysis_run_id"]
    )
    op.create_index(
        "ix_analysis_findings_repository_id", "analysis_findings", ["repository_id"]
    )
    op.create_index("ix_analysis_findings_category", "analysis_findings", ["category"])
    op.create_index("ix_analysis_findings_severity", "analysis_findings", ["severity"])
    op.create_index(
        "ix_analysis_findings_run_severity",
        "analysis_findings",
        ["analysis_run_id", "severity"],
    )
    op.create_index(
        "ix_analysis_findings_run_category",
        "analysis_findings",
        ["analysis_run_id", "category"],
    )
    op.execute("""
        CREATE TRIGGER update_analysis_findings_updated_at
        BEFORE UPDATE ON analysis_findings
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_scores ───────────────────────────────────────────────────────

    op.create_table(
        "analysis_scores",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dimension", sa.String(50), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column(
            "max_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("100.0"),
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
            "analysis_run_id",
            "dimension",
            name="uq_analysis_scores_run_dimension",
        ),
    )
    op.create_index(
        "ix_analysis_scores_run_id", "analysis_scores", ["analysis_run_id"]
    )
    op.execute("""
        CREATE TRIGGER update_analysis_scores_updated_at
        BEFORE UPDATE ON analysis_scores
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_recommendations ──────────────────────────────────────────────

    op.create_table(
        "analysis_recommendations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "finding_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_findings.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column(
            "category",
            postgresql.ENUM(name="finding_category_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "action_steps",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "expected_improvement",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
        sa.Column(
            "effort_level",
            sa.String(20),
            nullable=False,
            server_default="medium",
        ),
        sa.Column(
            "impact_level",
            sa.String(20),
            nullable=False,
            server_default="medium",
        ),
        sa.Column("estimated_cost_savings_percent", sa.Float(), nullable=True),
        sa.Column("estimated_latency_reduction_ms", sa.Float(), nullable=True),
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
        "ix_analysis_recommendations_run_id",
        "analysis_recommendations",
        ["analysis_run_id"],
    )
    op.create_index(
        "ix_analysis_recommendations_priority",
        "analysis_recommendations",
        ["priority"],
    )
    op.execute("""
        CREATE TRIGGER update_analysis_recommendations_updated_at
        BEFORE UPDATE ON analysis_recommendations
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_cost_reports ─────────────────────────────────────────────────

    op.create_table(
        "analysis_cost_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("estimated_cost_per_request_usd", sa.Float(), nullable=True),
        sa.Column("estimated_cost_per_day_usd", sa.Float(), nullable=True),
        sa.Column("estimated_cost_per_month_usd", sa.Float(), nullable=True),
        sa.Column("estimated_cost_per_million_requests_usd", sa.Float(), nullable=True),
        sa.Column("input_tokens_per_request", sa.Integer(), nullable=True),
        sa.Column("output_tokens_per_request", sa.Integer(), nullable=True),
        sa.Column("total_tokens_per_request", sa.Integer(), nullable=True),
        sa.Column(
            "token_breakdown",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "model_breakdown",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("optimized_cost_per_request_usd", sa.Float(), nullable=True),
        sa.Column("potential_savings_percent", sa.Float(), nullable=True),
        sa.Column(
            "raw_data",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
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
        "ix_analysis_cost_reports_run_id",
        "analysis_cost_reports",
        ["analysis_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_analysis_cost_reports_updated_at
        BEFORE UPDATE ON analysis_cost_reports
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_latency_reports ──────────────────────────────────────────────

    op.create_table(
        "analysis_latency_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("estimated_total_latency_ms", sa.Float(), nullable=True),
        sa.Column("model_latency_ms", sa.Float(), nullable=True),
        sa.Column("tool_latency_ms", sa.Float(), nullable=True),
        sa.Column("agent_communication_latency_ms", sa.Float(), nullable=True),
        sa.Column(
            "parallel_execution_opportunities",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "execution_stages",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("optimized_latency_ms", sa.Float(), nullable=True),
        sa.Column("latency_reduction_percent", sa.Float(), nullable=True),
        sa.Column(
            "bottlenecks",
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
        "ix_analysis_latency_reports_run_id",
        "analysis_latency_reports",
        ["analysis_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_analysis_latency_reports_updated_at
        BEFORE UPDATE ON analysis_latency_reports
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_prompt_reports ───────────────────────────────────────────────

    op.create_table(
        "analysis_prompt_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "total_prompts_found",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("avg_prompt_length_tokens", sa.Float(), nullable=True),
        sa.Column("max_prompt_length_tokens", sa.Integer(), nullable=True),
        sa.Column(
            "duplicate_prompts_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "conflicting_instructions_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "injection_risk_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "missing_constraints_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("health_score", sa.Float(), nullable=True),
        sa.Column(
            "findings_json",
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
        "ix_analysis_prompt_reports_run_id",
        "analysis_prompt_reports",
        ["analysis_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_analysis_prompt_reports_updated_at
        BEFORE UPDATE ON analysis_prompt_reports
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_model_reports ────────────────────────────────────────────────

    op.create_table(
        "analysis_model_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "models_detected",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "overpowered_usages",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "underpowered_usages",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "duplicate_usages",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("total_estimated_monthly_cost_usd", sa.Float(), nullable=True),
        sa.Column("optimized_estimated_monthly_cost_usd", sa.Float(), nullable=True),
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
        "ix_analysis_model_reports_run_id",
        "analysis_model_reports",
        ["analysis_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_analysis_model_reports_updated_at
        BEFORE UPDATE ON analysis_model_reports
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_tool_reports ─────────────────────────────────────────────────

    op.create_table(
        "analysis_tool_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "total_tools_found",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "unused_tools",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "duplicate_tools",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "missing_retry_logic",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "missing_timeout",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "missing_error_handling",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "external_api_calls",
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
        "ix_analysis_tool_reports_run_id",
        "analysis_tool_reports",
        ["analysis_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_analysis_tool_reports_updated_at
        BEFORE UPDATE ON analysis_tool_reports
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_memory_reports ───────────────────────────────────────────────

    op.create_table(
        "analysis_memory_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "rag_systems_found",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "vector_dbs_detected",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "chunk_size_issues",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "context_waste_findings",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "memory_system_types",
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
        "ix_analysis_memory_reports_run_id",
        "analysis_memory_reports",
        ["analysis_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_analysis_memory_reports_updated_at
        BEFORE UPDATE ON analysis_memory_reports
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_security_reports ─────────────────────────────────────────────

    op.create_table(
        "analysis_security_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "injection_risks",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "api_key_exposure_risks",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "unsafe_tool_access",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "sensitive_data_in_prompts",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "privilege_escalation_risks",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "overall_risk_level",
            sa.String(20),
            nullable=False,
            server_default="unknown",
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
        "ix_analysis_security_reports_run_id",
        "analysis_security_reports",
        ["analysis_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_analysis_security_reports_updated_at
        BEFORE UPDATE ON analysis_security_reports
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── analysis_reliability_reports ──────────────────────────────────────────

    op.create_table(
        "analysis_reliability_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "missing_retries",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "missing_timeouts",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "missing_fallbacks",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "single_points_of_failure",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "unprotected_tool_calls",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "missing_input_validation",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("reliability_score", sa.Float(), nullable=True),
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
        "ix_analysis_reliability_reports_run_id",
        "analysis_reliability_reports",
        ["analysis_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_analysis_reliability_reports_updated_at
        BEFORE UPDATE ON analysis_reliability_reports
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)


def downgrade() -> None:
    # Drop tables in reverse dependency order (most-derived children first)

    # Sub-reports (all reference analysis_runs — drop in any order)
    op.drop_index(
        "ix_analysis_reliability_reports_run_id",
        table_name="analysis_reliability_reports",
    )
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_reliability_reports_updated_at "
        "ON analysis_reliability_reports"
    )
    op.drop_table("analysis_reliability_reports")

    op.drop_index(
        "ix_analysis_security_reports_run_id",
        table_name="analysis_security_reports",
    )
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_security_reports_updated_at "
        "ON analysis_security_reports"
    )
    op.drop_table("analysis_security_reports")

    op.drop_index(
        "ix_analysis_memory_reports_run_id",
        table_name="analysis_memory_reports",
    )
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_memory_reports_updated_at "
        "ON analysis_memory_reports"
    )
    op.drop_table("analysis_memory_reports")

    op.drop_index(
        "ix_analysis_tool_reports_run_id", table_name="analysis_tool_reports"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_tool_reports_updated_at "
        "ON analysis_tool_reports"
    )
    op.drop_table("analysis_tool_reports")

    op.drop_index(
        "ix_analysis_model_reports_run_id", table_name="analysis_model_reports"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_model_reports_updated_at "
        "ON analysis_model_reports"
    )
    op.drop_table("analysis_model_reports")

    op.drop_index(
        "ix_analysis_prompt_reports_run_id", table_name="analysis_prompt_reports"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_prompt_reports_updated_at "
        "ON analysis_prompt_reports"
    )
    op.drop_table("analysis_prompt_reports")

    op.drop_index(
        "ix_analysis_latency_reports_run_id", table_name="analysis_latency_reports"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_latency_reports_updated_at "
        "ON analysis_latency_reports"
    )
    op.drop_table("analysis_latency_reports")

    op.drop_index(
        "ix_analysis_cost_reports_run_id", table_name="analysis_cost_reports"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_cost_reports_updated_at "
        "ON analysis_cost_reports"
    )
    op.drop_table("analysis_cost_reports")

    # Recommendations (references analysis_findings via SET NULL FK — safe to drop before findings)
    op.drop_index(
        "ix_analysis_recommendations_priority", table_name="analysis_recommendations"
    )
    op.drop_index(
        "ix_analysis_recommendations_run_id", table_name="analysis_recommendations"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_recommendations_updated_at "
        "ON analysis_recommendations"
    )
    op.drop_table("analysis_recommendations")

    # Findings
    op.drop_index(
        "ix_analysis_findings_run_category", table_name="analysis_findings"
    )
    op.drop_index(
        "ix_analysis_findings_run_severity", table_name="analysis_findings"
    )
    op.drop_index("ix_analysis_findings_severity", table_name="analysis_findings")
    op.drop_index("ix_analysis_findings_category", table_name="analysis_findings")
    op.drop_index(
        "ix_analysis_findings_repository_id", table_name="analysis_findings"
    )
    op.drop_index("ix_analysis_findings_run_id", table_name="analysis_findings")
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_findings_updated_at "
        "ON analysis_findings"
    )
    op.drop_table("analysis_findings")

    # Scores
    op.drop_index("ix_analysis_scores_run_id", table_name="analysis_scores")
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_scores_updated_at ON analysis_scores"
    )
    op.drop_table("analysis_scores")

    # Analysis runs (parent)
    op.drop_index("ix_analysis_runs_created_at", table_name="analysis_runs")
    op.drop_index("ix_analysis_runs_status", table_name="analysis_runs")
    op.drop_index("ix_analysis_runs_project_id", table_name="analysis_runs")
    op.drop_index("ix_analysis_runs_repository_id", table_name="analysis_runs")
    op.execute(
        "DROP TRIGGER IF EXISTS update_analysis_runs_updated_at ON analysis_runs"
    )
    op.drop_table("analysis_runs")

    # Drop enum types
    sa.Enum(name="finding_category_enum").drop(op.get_bind())
    sa.Enum(name="finding_severity_enum").drop(op.get_bind())
    sa.Enum(name="analysis_status_enum").drop(op.get_bind())
