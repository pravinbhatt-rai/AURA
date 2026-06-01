"""Optimization Engine — 8 optimization tables

Revision ID: 005
Revises: 004
Create Date: 2026-05-30 00:05:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ─────────────────────────────────────────────────────────────────

    op.execute("CREATE TYPE optimization_status_enum AS ENUM ('pending','running','completed','failed')")

    op.execute("CREATE TYPE optimization_category_enum AS ENUM ('model','prompt','routing','memory','tool','architecture','security','reliability')")

    op.execute("CREATE TYPE effort_level_enum AS ENUM ('low','medium','high')")

    # ── 1. optimization_runs ──────────────────────────────────────────────────

    op.create_table(
        "optimization_runs",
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
            "analysis_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "evaluation_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evaluation_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "status",
            postgresql.ENUM(name="optimization_status_enum", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("overall_opportunity_score", sa.Float(), nullable=True),
        sa.Column("projected_cost_savings_percent", sa.Float(), nullable=True),
        sa.Column("projected_latency_reduction_percent", sa.Float(), nullable=True),
        sa.Column("projected_reliability_gain_percent", sa.Float(), nullable=True),
        sa.Column(
            "projected_hallucination_reduction_percent", sa.Float(), nullable=True
        ),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column(
            "total_recommendations",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "high_impact_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("estimated_monthly_savings_usd", sa.Float(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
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
        "ix_opt_runs_repository_id", "optimization_runs", ["repository_id"]
    )
    op.create_index("ix_opt_runs_project_id", "optimization_runs", ["project_id"])
    op.create_index("ix_opt_runs_status", "optimization_runs", ["status"])
    op.create_index("ix_opt_runs_created_at", "optimization_runs", ["created_at"])
    op.execute("""
        CREATE TRIGGER update_optimization_runs_updated_at
        BEFORE UPDATE ON optimization_runs
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 2. optimization_findings ──────────────────────────────────────────────

    op.create_table(
        "optimization_findings",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "optimization_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_runs.id", ondelete="CASCADE"),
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
            postgresql.ENUM(name="optimization_category_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "evidence",
            sa.Text(),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column("file_path", sa.String(500), nullable=True),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column("current_value", sa.String(500), nullable=True),
        sa.Column(
            "source",
            sa.String(50),
            nullable=False,
            server_default="analysis",
        ),
        sa.Column(
            "metadata",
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_opt_findings_run_id", "optimization_findings", ["optimization_run_id"]
    )
    op.create_index(
        "ix_opt_findings_repository_id", "optimization_findings", ["repository_id"]
    )
    op.create_index(
        "ix_opt_findings_category", "optimization_findings", ["category"]
    )
    op.create_index(
        "ix_opt_findings_severity", "optimization_findings", ["severity"]
    )
    # GIN index on metadata for flexible JSON queries
    op.execute(
        "CREATE INDEX ix_opt_findings_metadata_gin ON optimization_findings "
        "USING GIN (metadata)"
    )
    op.execute("""
        CREATE TRIGGER update_optimization_findings_updated_at
        BEFORE UPDATE ON optimization_findings
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 3. optimization_recommendations ──────────────────────────────────────

    op.create_table(
        "optimization_recommendations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "optimization_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "finding_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_findings.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "category",
            postgresql.ENUM(name="optimization_category_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "rationale",
            sa.Text(),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column(
            "current_state",
            sa.Text(),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column(
            "recommended_change",
            sa.Text(),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column(
            "expected_impact",
            sa.Text(),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column(
            "effort_level",
            postgresql.ENUM(name="effort_level_enum", create_type=False),
            nullable=False,
            server_default="medium",
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.8"),
        ),
        sa.Column("projected_cost_savings_percent", sa.Float(), nullable=True),
        sa.Column("projected_latency_reduction_ms", sa.Float(), nullable=True),
        sa.Column("projected_reliability_gain_percent", sa.Float(), nullable=True),
        sa.Column("file_path", sa.String(500), nullable=True),
        sa.Column("code_hint", sa.Text(), nullable=True),
        sa.Column(
            "metadata",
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_opt_recs_run_id",
        "optimization_recommendations",
        ["optimization_run_id"],
    )
    op.create_index(
        "ix_opt_recs_category", "optimization_recommendations", ["category"]
    )
    op.create_index(
        "ix_opt_recs_priority", "optimization_recommendations", ["priority"]
    )
    # GIN index on metadata for flexible JSON queries
    op.execute(
        "CREATE INDEX ix_opt_recs_metadata_gin ON optimization_recommendations "
        "USING GIN (metadata)"
    )
    op.execute("""
        CREATE TRIGGER update_optimization_recommendations_updated_at
        BEFORE UPDATE ON optimization_recommendations
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 4. optimization_simulations ───────────────────────────────────────────

    op.create_table(
        "optimization_simulations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "optimization_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("current_cost_per_request_usd", sa.Float(), nullable=True),
        sa.Column("optimized_cost_per_request_usd", sa.Float(), nullable=True),
        sa.Column("current_latency_ms", sa.Float(), nullable=True),
        sa.Column("optimized_latency_ms", sa.Float(), nullable=True),
        sa.Column("current_reliability_percent", sa.Float(), nullable=True),
        sa.Column("optimized_reliability_percent", sa.Float(), nullable=True),
        sa.Column("current_hallucination_percent", sa.Float(), nullable=True),
        sa.Column("optimized_hallucination_percent", sa.Float(), nullable=True),
        sa.Column("current_overall_score", sa.Float(), nullable=True),
        sa.Column("optimized_overall_score", sa.Float(), nullable=True),
        sa.Column(
            "simulation_details",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "confidence_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.7"),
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
        "ix_opt_simulations_run_id",
        "optimization_simulations",
        ["optimization_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_optimization_simulations_updated_at
        BEFORE UPDATE ON optimization_simulations
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 5. optimization_scores ────────────────────────────────────────────────

    op.create_table(
        "optimization_scores",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "optimization_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dimension", sa.String(50), nullable=False),
        sa.Column("opportunity_score", sa.Float(), nullable=False),
        sa.Column("current_score", sa.Float(), nullable=True),
        sa.Column("projected_score", sa.Float(), nullable=True),
        sa.Column(
            "num_recommendations",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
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
            "optimization_run_id",
            "dimension",
            name="uq_opt_scores_run_dimension",
        ),
    )
    op.create_index(
        "ix_opt_scores_run_id", "optimization_scores", ["optimization_run_id"]
    )
    op.execute("""
        CREATE TRIGGER update_optimization_scores_updated_at
        BEFORE UPDATE ON optimization_scores
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 6. optimization_patches ───────────────────────────────────────────────

    op.create_table(
        "optimization_patches",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "optimization_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recommendation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_recommendations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("patch_type", sa.String(50), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "before_code",
            sa.Text(),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column(
            "after_code",
            sa.Text(),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column(
            "is_applicable",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "estimated_lines_changed",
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
        "ix_opt_patches_run_id", "optimization_patches", ["optimization_run_id"]
    )
    op.create_index(
        "ix_opt_patches_patch_type", "optimization_patches", ["patch_type"]
    )
    op.execute("""
        CREATE TRIGGER update_optimization_patches_updated_at
        BEFORE UPDATE ON optimization_patches
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 7. optimization_before_after ──────────────────────────────────────────

    op.create_table(
        "optimization_before_after",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "optimization_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_runs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "metrics",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "narrative",
            sa.Text(),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column(
            "top_wins",
            postgresql.JSONB(astext_type=sa.Text()),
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
        "ix_opt_before_after_run_id",
        "optimization_before_after",
        ["optimization_run_id"],
    )
    op.execute("""
        CREATE TRIGGER update_optimization_before_after_updated_at
        BEFORE UPDATE ON optimization_before_after
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 8. optimization_knowledge ─────────────────────────────────────────────

    op.create_table(
        "optimization_knowledge",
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
        sa.Column(
            "optimization_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_runs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("pattern", sa.String(500), nullable=False),
        sa.Column("recommendation", sa.String(500), nullable=False),
        sa.Column("projected_savings_percent", sa.Float(), nullable=True),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.7"),
        ),
        sa.Column("framework", sa.String(100), nullable=True),
        sa.Column(
            "metadata",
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_opt_knowledge_repository_id",
        "optimization_knowledge",
        ["repository_id"],
    )
    op.create_index(
        "ix_opt_knowledge_category", "optimization_knowledge", ["category"]
    )
    # GIN index on metadata for flexible JSON queries
    op.execute(
        "CREATE INDEX ix_opt_knowledge_metadata_gin ON optimization_knowledge "
        "USING GIN (metadata)"
    )
    op.execute("""
        CREATE TRIGGER update_optimization_knowledge_updated_at
        BEFORE UPDATE ON optimization_knowledge
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)


def downgrade() -> None:
    # Drop tables in reverse dependency order

    # 8. optimization_knowledge
    op.execute(
        "DROP TRIGGER IF EXISTS update_optimization_knowledge_updated_at "
        "ON optimization_knowledge"
    )
    op.execute(
        "DROP INDEX IF EXISTS ix_opt_knowledge_metadata_gin"
    )
    op.drop_index("ix_opt_knowledge_category", table_name="optimization_knowledge")
    op.drop_index(
        "ix_opt_knowledge_repository_id", table_name="optimization_knowledge"
    )
    op.drop_table("optimization_knowledge")

    # 7. optimization_before_after
    op.execute(
        "DROP TRIGGER IF EXISTS update_optimization_before_after_updated_at "
        "ON optimization_before_after"
    )
    op.drop_index(
        "ix_opt_before_after_run_id", table_name="optimization_before_after"
    )
    op.drop_table("optimization_before_after")

    # 6. optimization_patches
    op.execute(
        "DROP TRIGGER IF EXISTS update_optimization_patches_updated_at "
        "ON optimization_patches"
    )
    op.drop_index("ix_opt_patches_patch_type", table_name="optimization_patches")
    op.drop_index("ix_opt_patches_run_id", table_name="optimization_patches")
    op.drop_table("optimization_patches")

    # 5. optimization_scores
    op.execute(
        "DROP TRIGGER IF EXISTS update_optimization_scores_updated_at "
        "ON optimization_scores"
    )
    op.drop_index("ix_opt_scores_run_id", table_name="optimization_scores")
    op.drop_table("optimization_scores")

    # 4. optimization_simulations
    op.execute(
        "DROP TRIGGER IF EXISTS update_optimization_simulations_updated_at "
        "ON optimization_simulations"
    )
    op.drop_index(
        "ix_opt_simulations_run_id", table_name="optimization_simulations"
    )
    op.drop_table("optimization_simulations")

    # 3. optimization_recommendations
    op.execute(
        "DROP TRIGGER IF EXISTS update_optimization_recommendations_updated_at "
        "ON optimization_recommendations"
    )
    op.execute(
        "DROP INDEX IF EXISTS ix_opt_recs_metadata_gin"
    )
    op.drop_index("ix_opt_recs_priority", table_name="optimization_recommendations")
    op.drop_index("ix_opt_recs_category", table_name="optimization_recommendations")
    op.drop_index("ix_opt_recs_run_id", table_name="optimization_recommendations")
    op.drop_table("optimization_recommendations")

    # 2. optimization_findings
    op.execute(
        "DROP TRIGGER IF EXISTS update_optimization_findings_updated_at "
        "ON optimization_findings"
    )
    op.execute(
        "DROP INDEX IF EXISTS ix_opt_findings_metadata_gin"
    )
    op.drop_index("ix_opt_findings_severity", table_name="optimization_findings")
    op.drop_index("ix_opt_findings_category", table_name="optimization_findings")
    op.drop_index(
        "ix_opt_findings_repository_id", table_name="optimization_findings"
    )
    op.drop_index("ix_opt_findings_run_id", table_name="optimization_findings")
    op.drop_table("optimization_findings")

    # 1. optimization_runs
    op.execute(
        "DROP TRIGGER IF EXISTS update_optimization_runs_updated_at "
        "ON optimization_runs"
    )
    op.drop_index("ix_opt_runs_created_at", table_name="optimization_runs")
    op.drop_index("ix_opt_runs_status", table_name="optimization_runs")
    op.drop_index("ix_opt_runs_project_id", table_name="optimization_runs")
    op.drop_index("ix_opt_runs_repository_id", table_name="optimization_runs")
    op.drop_table("optimization_runs")

    # Drop enum types in reverse creation order
    sa.Enum(name="effort_level_enum").drop(op.get_bind())
    sa.Enum(name="optimization_category_enum").drop(op.get_bind())
    sa.Enum(name="optimization_status_enum").drop(op.get_bind())
