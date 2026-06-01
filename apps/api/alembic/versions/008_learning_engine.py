"""Learning Engine — 9 learn_ tables

Revision ID: 008
Revises: 007
Create Date: 2026-05-31 00:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ─────────────────────────────────────────────────────────────────

    op.execute(
        "CREATE TYPE agenttype AS ENUM ("
        "'research', 'coding', 'customer_support', 'rag', 'workflow', "
        "'multi_agent', 'voice', 'seo', 'data_analysis', 'general')"
    )
    op.execute(
        "CREATE TYPE patterncategory AS ENUM ("
        "'prompt', 'routing', 'architecture', 'memory', 'tool', 'model_selection')"
    )

    # ── 1. learn_agent_dna ────────────────────────────────────────────────────

    op.create_table(
        "learn_agent_dna",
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
            unique=True,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "agent_type",
            postgresql.ENUM(name="agenttype", create_type=False),
            nullable=False,
        ),
        sa.Column("framework", sa.String(100), nullable=False),
        sa.Column("architecture_pattern", sa.String(100), nullable=False),
        sa.Column("memory_strategy", sa.String(100), nullable=True),
        sa.Column("tool_strategy", sa.String(100), nullable=True),
        sa.Column("routing_strategy", sa.String(100), nullable=True),
        sa.Column(
            "models",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "tools",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "complexity_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "risk_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column("analysis_score", sa.Float(), nullable=True),
        sa.Column("evaluation_score", sa.Float(), nullable=True),
        sa.Column(
            "agent_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "tool_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "prompt_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "features",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "computed_at",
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
    op.create_index("ix_learn_agent_dna_id", "learn_agent_dna", ["id"])
    op.create_index(
        "ix_learn_agent_dna_repository_id", "learn_agent_dna", ["repository_id"]
    )
    op.create_index(
        "ix_learn_agent_dna_agent_type", "learn_agent_dna", ["agent_type"]
    )

    # ── 2. learn_patterns ─────────────────────────────────────────────────────

    op.create_table(
        "learn_patterns",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "category",
            postgresql.ENUM(name="patterncategory", create_type=False),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("pattern_hash", sa.String(64), nullable=False),
        sa.Column("canonical_form", sa.Text(), nullable=False),
        sa.Column(
            "occurrence_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "success_rate",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column("avg_cost_usd", sa.Float(), nullable=True),
        sa.Column("avg_latency_ms", sa.Float(), nullable=True),
        sa.Column("avg_hallucination_rate", sa.Float(), nullable=True),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.5"),
        ),
        sa.Column(
            "frameworks",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "agent_types",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "is_antipattern",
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
        sa.UniqueConstraint(
            "category", "pattern_hash", name="uq_learn_patterns_category_hash"
        ),
    )
    op.create_index("ix_learn_patterns_id", "learn_patterns", ["id"])
    op.create_index("ix_learn_patterns_category", "learn_patterns", ["category"])
    op.create_index("ix_learn_patterns_name", "learn_patterns", ["name"])
    op.create_index(
        "ix_learn_patterns_pattern_hash", "learn_patterns", ["pattern_hash"]
    )

    # ── 3. learn_model_intelligence ───────────────────────────────────────────

    op.create_table(
        "learn_model_intelligence",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("model_identifier", sa.String(100), nullable=False, unique=True),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column(
            "sample_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "avg_latency_ms",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "p95_latency_ms",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "avg_cost_per_1k_tokens_usd",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column("observed_cost_input_per_1m", sa.Float(), nullable=True),
        sa.Column("observed_cost_output_per_1m", sa.Float(), nullable=True),
        sa.Column(
            "hallucination_rate",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "success_rate",
            sa.Float(),
            nullable=False,
            server_default=sa.text("1.0"),
        ),
        sa.Column(
            "retry_rate",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "timeout_rate",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "best_for_tasks",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "worst_for_tasks",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "last_updated",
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
        "ix_learn_model_intelligence_id", "learn_model_intelligence", ["id"]
    )
    op.create_index(
        "ix_learn_model_intelligence_model_identifier",
        "learn_model_intelligence",
        ["model_identifier"],
    )

    # ── 4. learn_routing_rules ────────────────────────────────────────────────

    op.create_table(
        "learn_routing_rules",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("task_type", sa.String(100), nullable=False),
        sa.Column("recommended_model", sa.String(100), nullable=False),
        sa.Column(
            "alternative_models",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.5"),
        ),
        sa.Column(
            "sample_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("avg_cost_savings_vs_gpt4o", sa.Float(), nullable=True),
        sa.Column("avg_quality_score", sa.Float(), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column(
            "last_updated",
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
        sa.UniqueConstraint(
            "task_type",
            "recommended_model",
            name="uq_learn_routing_rules_task_model",
        ),
    )
    op.create_index("ix_learn_routing_rules_id", "learn_routing_rules", ["id"])
    op.create_index(
        "ix_learn_routing_rules_task_type", "learn_routing_rules", ["task_type"]
    )

    # ── 5. learn_prompt_patterns ──────────────────────────────────────────────

    op.create_table(
        "learn_prompt_patterns",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("prompt_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("prompt_type", sa.String(50), nullable=False),
        sa.Column(
            "token_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("template_id", sa.String(255), nullable=True),
        sa.Column(
            "occurrence_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "avg_hallucination_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column("avg_latency_ms", sa.Float(), nullable=True),
        sa.Column("avg_cost_usd", sa.Float(), nullable=True),
        sa.Column(
            "success_rate",
            sa.Float(),
            nullable=False,
            server_default=sa.text("1.0"),
        ),
        sa.Column("quality_score", sa.Float(), nullable=True),
        sa.Column(
            "risk_flags",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("cluster_id", sa.String(64), nullable=True),
        sa.Column(
            "is_optimized",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "last_seen_at",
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
    op.create_index("ix_learn_prompt_patterns_id", "learn_prompt_patterns", ["id"])
    op.create_index(
        "ix_learn_prompt_patterns_prompt_hash",
        "learn_prompt_patterns",
        ["prompt_hash"],
    )

    # ── 6. learn_architecture_patterns ───────────────────────────────────────

    op.create_table(
        "learn_architecture_patterns",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("pattern_name", sa.String(255), nullable=False, unique=True),
        sa.Column("pattern_type", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "occurrence_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "avg_complexity_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column("avg_performance_score", sa.Float(), nullable=True),
        sa.Column("scalability_rating", sa.String(20), nullable=True),
        sa.Column(
            "common_frameworks",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "typical_use_cases",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "known_bottlenecks",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "recommended_improvements",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "is_antipattern",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "first_seen_at",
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
        "ix_learn_architecture_patterns_id", "learn_architecture_patterns", ["id"]
    )
    op.create_index(
        "ix_learn_architecture_patterns_pattern_name",
        "learn_architecture_patterns",
        ["pattern_name"],
    )

    # ── 7. learn_repository_similarity ────────────────────────────────────────

    op.create_table(
        "learn_repository_similarity",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "repo_a_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "repo_b_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("similarity_score", sa.Float(), nullable=False),
        sa.Column(
            "shared_patterns",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "shared_frameworks",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "shared_tools",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "computed_at",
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
        sa.UniqueConstraint(
            "repo_a_id", "repo_b_id", name="uq_learn_repo_similarity_pair"
        ),
    )
    op.create_index(
        "ix_learn_repository_similarity_id", "learn_repository_similarity", ["id"]
    )
    op.create_index(
        "ix_learn_repository_similarity_repo_a_id",
        "learn_repository_similarity",
        ["repo_a_id"],
    )
    op.create_index(
        "ix_learn_repository_similarity_repo_b_id",
        "learn_repository_similarity",
        ["repo_b_id"],
    )

    # ── 8. learn_recommendations ──────────────────────────────────────────────

    op.create_table(
        "learn_recommendations",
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
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "category",
            postgresql.ENUM(name="patterncategory", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "priority",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("5"),
        ),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column(
            "supporting_evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("recommended_action", sa.Text(), nullable=False),
        sa.Column("expected_improvement", sa.String(500), nullable=False),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.5"),
        ),
        sa.Column("estimated_cost_savings_percent", sa.Float(), nullable=True),
        sa.Column("estimated_latency_reduction_percent", sa.Float(), nullable=True),
        sa.Column(
            "was_applied",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("outcome_score", sa.Float(), nullable=True),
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
        "ix_learn_recommendations_id", "learn_recommendations", ["id"]
    )
    op.create_index(
        "ix_learn_recommendations_repository_id",
        "learn_recommendations",
        ["repository_id"],
    )
    op.create_index(
        "ix_learn_recommendations_category", "learn_recommendations", ["category"]
    )

    # ── 9. learn_training_datasets ────────────────────────────────────────────

    op.create_table(
        "learn_training_datasets",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("source_type", sa.String(50), nullable=False),
        sa.Column("source_id", sa.String(255), nullable=False),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "input_data",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "output_data",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "quality_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.5"),
        ),
        sa.Column("task_type", sa.String(100), nullable=True),
        sa.Column("model_used", sa.String(100), nullable=True),
        sa.Column("dataset_name", sa.String(255), nullable=True),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "is_validated",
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
        "ix_learn_training_datasets_id", "learn_training_datasets", ["id"]
    )
    op.create_index(
        "ix_learn_training_datasets_repository_id",
        "learn_training_datasets",
        ["repository_id"],
    )
    op.create_index(
        "ix_learn_training_datasets_source_type",
        "learn_training_datasets",
        ["source_type"],
    )
    op.create_index(
        "ix_learn_training_datasets_task_type",
        "learn_training_datasets",
        ["task_type"],
    )
    op.execute(
        "CREATE INDEX ix_learn_training_datasets_created_at "
        "ON learn_training_datasets USING BRIN (created_at)"
    )


def downgrade() -> None:
    # Drop in reverse creation order

    # 9. learn_training_datasets
    op.execute("DROP INDEX IF EXISTS ix_learn_training_datasets_created_at")
    op.drop_index(
        "ix_learn_training_datasets_task_type",
        table_name="learn_training_datasets",
    )
    op.drop_index(
        "ix_learn_training_datasets_source_type",
        table_name="learn_training_datasets",
    )
    op.drop_index(
        "ix_learn_training_datasets_repository_id",
        table_name="learn_training_datasets",
    )
    op.drop_index("ix_learn_training_datasets_id", table_name="learn_training_datasets")
    op.drop_table("learn_training_datasets")

    # 8. learn_recommendations
    op.drop_index(
        "ix_learn_recommendations_category", table_name="learn_recommendations"
    )
    op.drop_index(
        "ix_learn_recommendations_repository_id",
        table_name="learn_recommendations",
    )
    op.drop_index("ix_learn_recommendations_id", table_name="learn_recommendations")
    op.drop_table("learn_recommendations")

    # 7. learn_repository_similarity
    op.drop_index(
        "ix_learn_repository_similarity_repo_b_id",
        table_name="learn_repository_similarity",
    )
    op.drop_index(
        "ix_learn_repository_similarity_repo_a_id",
        table_name="learn_repository_similarity",
    )
    op.drop_index(
        "ix_learn_repository_similarity_id",
        table_name="learn_repository_similarity",
    )
    op.drop_table("learn_repository_similarity")

    # 6. learn_architecture_patterns
    op.drop_index(
        "ix_learn_architecture_patterns_pattern_name",
        table_name="learn_architecture_patterns",
    )
    op.drop_index(
        "ix_learn_architecture_patterns_id", table_name="learn_architecture_patterns"
    )
    op.drop_table("learn_architecture_patterns")

    # 5. learn_prompt_patterns
    op.drop_index(
        "ix_learn_prompt_patterns_prompt_hash", table_name="learn_prompt_patterns"
    )
    op.drop_index("ix_learn_prompt_patterns_id", table_name="learn_prompt_patterns")
    op.drop_table("learn_prompt_patterns")

    # 4. learn_routing_rules
    op.drop_index(
        "ix_learn_routing_rules_task_type", table_name="learn_routing_rules"
    )
    op.drop_index("ix_learn_routing_rules_id", table_name="learn_routing_rules")
    op.drop_table("learn_routing_rules")

    # 3. learn_model_intelligence
    op.drop_index(
        "ix_learn_model_intelligence_model_identifier",
        table_name="learn_model_intelligence",
    )
    op.drop_index(
        "ix_learn_model_intelligence_id", table_name="learn_model_intelligence"
    )
    op.drop_table("learn_model_intelligence")

    # 2. learn_patterns
    op.drop_index(
        "ix_learn_patterns_pattern_hash", table_name="learn_patterns"
    )
    op.drop_index("ix_learn_patterns_name", table_name="learn_patterns")
    op.drop_index("ix_learn_patterns_category", table_name="learn_patterns")
    op.drop_index("ix_learn_patterns_id", table_name="learn_patterns")
    op.drop_table("learn_patterns")

    # 1. learn_agent_dna
    op.drop_index("ix_learn_agent_dna_agent_type", table_name="learn_agent_dna")
    op.drop_index("ix_learn_agent_dna_repository_id", table_name="learn_agent_dna")
    op.drop_index("ix_learn_agent_dna_id", table_name="learn_agent_dna")
    op.drop_table("learn_agent_dna")

    # Drop enums
    op.execute("DROP TYPE IF EXISTS patterncategory")
    op.execute("DROP TYPE IF EXISTS agenttype")
