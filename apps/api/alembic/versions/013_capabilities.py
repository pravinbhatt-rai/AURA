"""Capability Extraction Engine schema

Revision ID: 013
Revises: 012
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "013"
down_revision: Union[str, None] = "012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Enums ──────────────────────────────────────────────────────────────────

    op.execute("""
        CREATE TYPE capability_category_enum AS ENUM (
            'domain', 'capability', 'skill'
        )
    """)

    op.execute("""
        CREATE TYPE workflow_type_enum AS ENUM (
            'sequential', 'parallel', 'conditional', 'loop',
            'hierarchical', 'event_driven', 'unknown'
        )
    """)

    op.execute("""
        CREATE TYPE agent_role_enum AS ENUM (
            'planner', 'researcher', 'executor', 'reviewer', 'critic',
            'coordinator', 'memory_agent', 'scheduler', 'validator',
            'generator', 'analyst', 'monitor', 'unknown'
        )
    """)

    op.execute("""
        CREATE TYPE io_type_enum AS ENUM (
            'string', 'json', 'file', 'image', 'audio', 'video',
            'dataframe', 'list', 'dict', 'pydantic_model', 'fastapi_route',
            'tool_call', 'unknown'
        )
    """)

    op.execute("""
        CREATE TYPE extraction_status_enum AS ENUM (
            'pending', 'running', 'completed', 'failed', 'partial'
        )
    """)

    # ── capability_taxonomy ────────────────────────────────────────────────────
    # Master taxonomy — seeded at startup, grows with learning

    op.create_table(
        "capability_taxonomy",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("capability_taxonomy.id", ondelete="SET NULL"), nullable=True),
        sa.Column("category", postgresql.ENUM(name="capability_category_enum", create_type=False), nullable=False),
        sa.Column("description", sa.Text, nullable=True),

        # Signal banks (used for static detection)
        sa.Column("keyword_signals", postgresql.JSONB, nullable=True),   # ["search", "query", "find"]
        sa.Column("tool_signals", postgresql.JSONB, nullable=True),      # ["tavily", "serper", "exa"]
        sa.Column("import_signals", postgresql.JSONB, nullable=True),    # ["tavily_python", "duckduckgo"]
        sa.Column("function_signals", postgresql.JSONB, nullable=True),  # ["search_web", "fetch_url"]
        sa.Column("class_signals", postgresql.JSONB, nullable=True),     # ["SearchAgent", "Researcher"]
        sa.Column("prompt_signals", postgresql.JSONB, nullable=True),    # ["search for", "find information"]
        sa.Column("dir_signals", postgresql.JSONB, nullable=True),       # ["research", "search", "crawler"]
        sa.Column("model_signals", postgresql.JSONB, nullable=True),     # models that imply this capability

        # Learning counters
        sa.Column("occurrence_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("confidence_base", sa.Float, nullable=False, server_default="0.7"),
        sa.Column("is_seeded", sa.Boolean, nullable=False, server_default="false"),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_capability_taxonomy_parent_id", "capability_taxonomy", ["parent_id"])
    op.create_index("ix_capability_taxonomy_category", "capability_taxonomy", ["category"])

    # ── capability_extraction_runs ─────────────────────────────────────────────

    op.create_table(
        "capability_extraction_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("triggered_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", postgresql.ENUM(name="extraction_status_enum", create_type=False), nullable=False, server_default="pending"),
        sa.Column("repo_path", sa.String(500), nullable=True),
        sa.Column("files_analyzed", sa.Integer, nullable=False, server_default="0"),
        sa.Column("signals_found", sa.Integer, nullable=False, server_default="0"),
        sa.Column("capabilities_found", sa.Integer, nullable=False, server_default="0"),
        sa.Column("skills_found", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("duration_ms", sa.Float, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_cap_runs_repository_id", "capability_extraction_runs", ["repository_id"])
    op.create_index("ix_cap_runs_status", "capability_extraction_runs", ["status"])

    # ── repository_capabilities ────────────────────────────────────────────────

    op.create_table(
        "repository_capabilities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("extraction_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("capability_extraction_runs.id", ondelete="CASCADE"), nullable=True),
        sa.Column("taxonomy_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("capability_taxonomy.id", ondelete="SET NULL"), nullable=True),

        sa.Column("capability_name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(64), nullable=False, server_default="capability"),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("evidence", postgresql.JSONB, nullable=True),  # [{source_type, source_name, signal, file}]
        sa.Column("evidence_count", sa.Integer, nullable=False, server_default="0"),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("repository_id", "capability_name", name="uq_repo_capability"),
    )
    op.create_index("ix_repo_capabilities_repository_id", "repository_capabilities", ["repository_id"])
    op.create_index("ix_repo_capabilities_name", "repository_capabilities", ["capability_name"])
    op.create_index("ix_repo_capabilities_confidence", "repository_capabilities", ["confidence"])

    # ── repository_skills ──────────────────────────────────────────────────────

    op.create_table(
        "repository_skills",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("extraction_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("capability_extraction_runs.id", ondelete="CASCADE"), nullable=True),
        sa.Column("taxonomy_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("capability_taxonomy.id", ondelete="SET NULL"), nullable=True),

        sa.Column("skill_name", sa.String(255), nullable=False),
        sa.Column("parent_capability", sa.String(255), nullable=True),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("evidence", postgresql.JSONB, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("repository_id", "skill_name", name="uq_repo_skill"),
    )
    op.create_index("ix_repo_skills_repository_id", "repository_skills", ["repository_id"])

    # ── repository_workflows ───────────────────────────────────────────────────

    op.create_table(
        "repository_workflows",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("extraction_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("capability_extraction_runs.id", ondelete="CASCADE"), nullable=True),

        sa.Column("workflow_name", sa.String(255), nullable=False),
        sa.Column("workflow_type", postgresql.ENUM(name="workflow_type_enum", create_type=False), nullable=False, server_default="unknown"),
        sa.Column("entry_point", sa.String(500), nullable=True),
        sa.Column("steps", postgresql.JSONB, nullable=True),           # [{name, type, tool, model, next}]
        sa.Column("tools_used", postgresql.JSONB, nullable=True),
        sa.Column("models_used", postgresql.JSONB, nullable=True),
        sa.Column("agents_involved", postgresql.JSONB, nullable=True),
        sa.Column("has_cycles", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.7"),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_repo_workflows_repository_id", "repository_workflows", ["repository_id"])

    # ── repository_roles ───────────────────────────────────────────────────────

    op.create_table(
        "repository_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("extraction_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("capability_extraction_runs.id", ondelete="CASCADE"), nullable=True),

        sa.Column("role_name", sa.String(255), nullable=False),
        sa.Column("role_type", postgresql.ENUM(name="agent_role_enum", create_type=False), nullable=False, server_default="unknown"),
        sa.Column("agent_class", sa.String(255), nullable=True),
        sa.Column("source_file", sa.String(500), nullable=True),
        sa.Column("capabilities_assigned", postgresql.JSONB, nullable=True),
        sa.Column("tools_assigned", postgresql.JSONB, nullable=True),
        sa.Column("evidence", postgresql.JSONB, nullable=True),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.7"),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_repo_roles_repository_id", "repository_roles", ["repository_id"])

    # ── repository_inputs ──────────────────────────────────────────────────────

    op.create_table(
        "repository_inputs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("extraction_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("capability_extraction_runs.id", ondelete="CASCADE"), nullable=True),

        sa.Column("input_name", sa.String(255), nullable=False),
        sa.Column("input_type", postgresql.ENUM(name="io_type_enum", create_type=False), nullable=False, server_default="unknown"),
        sa.Column("source_file", sa.String(500), nullable=True),
        sa.Column("source_symbol", sa.String(255), nullable=True),
        sa.Column("is_required", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("schema_definition", postgresql.JSONB, nullable=True),
        sa.Column("example_value", sa.Text, nullable=True),
        sa.Column("description", sa.Text, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_repo_inputs_repository_id", "repository_inputs", ["repository_id"])

    # ── repository_outputs ─────────────────────────────────────────────────────

    op.create_table(
        "repository_outputs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("extraction_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("capability_extraction_runs.id", ondelete="CASCADE"), nullable=True),

        sa.Column("output_name", sa.String(255), nullable=False),
        sa.Column("output_type", postgresql.ENUM(name="io_type_enum", create_type=False), nullable=False, server_default="unknown"),
        sa.Column("source_file", sa.String(500), nullable=True),
        sa.Column("source_symbol", sa.String(255), nullable=True),
        sa.Column("schema_definition", postgresql.JSONB, nullable=True),
        sa.Column("description", sa.Text, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_repo_outputs_repository_id", "repository_outputs", ["repository_id"])

    # ── repository_fingerprints ────────────────────────────────────────────────

    op.create_table(
        "repository_fingerprints",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("extraction_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("capability_extraction_runs.id", ondelete="SET NULL"), nullable=True),

        sa.Column("capability_vector", postgresql.JSONB, nullable=True),  # {capability: confidence}
        sa.Column("skill_vector", postgresql.JSONB, nullable=True),
        sa.Column("tool_vector", postgresql.JSONB, nullable=True),
        sa.Column("model_vector", postgresql.JSONB, nullable=True),
        sa.Column("role_vector", postgresql.JSONB, nullable=True),

        sa.Column("fingerprint_hash", sa.String(64), nullable=True),
        sa.Column("similarity_group", sa.String(64), nullable=True),
        sa.Column("primary_domain", sa.String(128), nullable=True),
        sa.Column("secondary_domains", postgresql.JSONB, nullable=True),
        sa.Column("complexity_score", sa.Float, nullable=True),
        sa.Column("coverage_score", sa.Float, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── capability_co_occurrences — for learning ───────────────────────────────

    op.create_table(
        "capability_co_occurrences",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("capability_a", sa.String(255), nullable=False),
        sa.Column("capability_b", sa.String(255), nullable=False),
        sa.Column("co_occurrence_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("capability_a", "capability_b", name="uq_co_occurrence"),
    )
    op.create_index("ix_co_occ_a", "capability_co_occurrences", ["capability_a"])


def downgrade() -> None:
    op.drop_table("capability_co_occurrences")
    op.drop_table("repository_fingerprints")
    op.drop_table("repository_outputs")
    op.drop_table("repository_inputs")
    op.drop_table("repository_roles")
    op.drop_table("repository_workflows")
    op.drop_table("repository_skills")
    op.drop_table("repository_capabilities")
    op.drop_table("capability_extraction_runs")
    op.drop_table("capability_taxonomy")

    op.execute("DROP TYPE IF EXISTS extraction_status_enum")
    op.execute("DROP TYPE IF EXISTS io_type_enum")
    op.execute("DROP TYPE IF EXISTS agent_role_enum")
    op.execute("DROP TYPE IF EXISTS workflow_type_enum")
    op.execute("DROP TYPE IF EXISTS capability_category_enum")
