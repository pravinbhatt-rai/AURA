"""Repository Intelligence Engine — all 12 tables

Revision ID: 002
Revises: 001
Create Date: 2026-05-30 00:01:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Optional extensions ───────────────────────────────────────────────────────
    # Enable pgvector if available (for future native vector support).
    # We use a DO block so the migration doesn't fail if the extension is absent.
    op.execute("""
        DO $$
        BEGIN
            CREATE EXTENSION IF NOT EXISTS vector;
        EXCEPTION WHEN OTHERS THEN
            RAISE NOTICE 'pgvector extension not available, skipping';
        END;
        $$;
    """)

    # ── Enums ─────────────────────────────────────────────────────────────────────
    op.execute("CREATE TYPE ingestion_status_enum AS ENUM ('pending','cloning','scanning','parsing','embedding','graph_building','summarizing','ready','failed')")

    # ── repositories ──────────────────────────────────────────────────────────────
    op.create_table(
        "repositories",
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
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("github_url", sa.String(2048), nullable=True),
        sa.Column("github_owner", sa.String(255), nullable=True),
        sa.Column("github_repo", sa.String(255), nullable=True),
        sa.Column(
            "github_default_branch",
            sa.String(255),
            nullable=True,
            server_default="main",
        ),
        sa.Column("github_installation_id", sa.String(255), nullable=True),
        sa.Column("local_path", sa.String(1024), nullable=True),
        sa.Column(
            "ingestion_status",
            postgresql.ENUM(name="ingestion_status_enum", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("ingestion_error", sa.Text(), nullable=True),
        sa.Column("ingestion_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ingestion_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("primary_language", sa.String(100), nullable=True),
        sa.Column(
            "detected_frameworks",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "file_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "total_lines",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("last_commit_sha", sa.String(40), nullable=True),
        sa.Column("last_indexed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("architecture_summary", sa.Text(), nullable=True),
        sa.Column(
            "settings",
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
    op.create_index("ix_repositories_project_id", "repositories", ["project_id"])
    op.create_index("ix_repositories_ingestion_status", "repositories", ["ingestion_status"])
    op.create_index("ix_repositories_github_url", "repositories", ["github_url"])
    op.create_index(
        "ix_repositories_project_status",
        "repositories",
        ["project_id", "ingestion_status"],
    )
    op.create_index("ix_repositories_last_indexed_at", "repositories", ["last_indexed_at"])
    op.create_index("ix_repositories_created_at", "repositories", ["created_at"])

    # GIN index on detected_frameworks (jsonb column — supports GIN natively)
    op.execute(
        "CREATE INDEX ix_repos_detected_frameworks_gin "
        "ON repositories USING GIN(detected_frameworks)"
    )

    op.execute("""
        CREATE TRIGGER update_repositories_updated_at
        BEFORE UPDATE ON repositories
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── repository_files ──────────────────────────────────────────────────────────
    op.create_table(
        "repository_files",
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
        sa.Column("path", sa.String(1024), nullable=False),
        sa.Column("language", sa.String(100), nullable=True),
        sa.Column(
            "size_bytes",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "line_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("last_modified", sa.DateTime(timezone=True), nullable=True),
        sa.Column("file_type", sa.String(50), nullable=True),
        sa.Column(
            "is_entry_point",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("content_preview", sa.Text(), nullable=True),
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
            "repository_id", "path", name="uq_repository_files_repo_path"
        ),
    )
    op.create_index("ix_repository_files_repository_id", "repository_files", ["repository_id"])
    op.create_index("ix_repository_files_content_hash", "repository_files", ["content_hash"])
    op.create_index("ix_repository_files_language", "repository_files", ["language"])
    op.create_index("ix_repository_files_file_type", "repository_files", ["file_type"])
    op.create_index(
        "ix_repository_files_repo_language",
        "repository_files",
        ["repository_id", "language"],
    )
    op.create_index(
        "ix_repository_files_repo_file_type",
        "repository_files",
        ["repository_id", "file_type"],
    )
    op.execute("""
        CREATE TRIGGER update_repository_files_updated_at
        BEFORE UPDATE ON repository_files
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── repository_functions ──────────────────────────────────────────────────────
    op.create_table(
        "repository_functions",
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
            "file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repository_files.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("qualified_name", sa.String(1000), nullable=False),
        sa.Column("language", sa.String(100), nullable=False),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=False),
        sa.Column("signature", sa.Text(), nullable=True),
        sa.Column("docstring", sa.Text(), nullable=True),
        sa.Column("return_type", sa.String(500), nullable=True),
        sa.Column(
            "is_async",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "is_method",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("parent_class", sa.String(255), nullable=True),
        sa.Column(
            "decorators",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "parameters",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("content_hash", sa.String(64), nullable=False),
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
        "ix_repository_functions_repository_id",
        "repository_functions",
        ["repository_id"],
    )
    op.create_index("ix_repository_functions_file_id", "repository_functions", ["file_id"])
    op.create_index("ix_repository_functions_name", "repository_functions", ["name"])
    op.create_index(
        "ix_repository_functions_repo_name",
        "repository_functions",
        ["repository_id", "name"],
    )
    op.execute("""
        CREATE TRIGGER update_repository_functions_updated_at
        BEFORE UPDATE ON repository_functions
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── repository_classes ────────────────────────────────────────────────────────
    op.create_table(
        "repository_classes",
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
            "file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repository_files.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("qualified_name", sa.String(1000), nullable=False),
        sa.Column("language", sa.String(100), nullable=False),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=False),
        sa.Column("docstring", sa.Text(), nullable=True),
        sa.Column(
            "base_classes",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "decorators",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "method_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("content_hash", sa.String(64), nullable=False),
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
        "ix_repository_classes_repository_id",
        "repository_classes",
        ["repository_id"],
    )
    op.create_index("ix_repository_classes_file_id", "repository_classes", ["file_id"])
    op.create_index("ix_repository_classes_name", "repository_classes", ["name"])
    op.create_index(
        "ix_repository_classes_repo_name",
        "repository_classes",
        ["repository_id", "name"],
    )
    op.execute("""
        CREATE TRIGGER update_repository_classes_updated_at
        BEFORE UPDATE ON repository_classes
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── repository_prompts ────────────────────────────────────────────────────────
    op.create_table(
        "repository_prompts",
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
            "file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repository_files.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(500), nullable=True),
        sa.Column("prompt_type", sa.String(50), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column("function_name", sa.String(255), nullable=True),
        sa.Column("class_name", sa.String(255), nullable=True),
        sa.Column("model_used", sa.String(255), nullable=True),
        sa.Column(
            "template_variables",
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
        "ix_repository_prompts_repository_id",
        "repository_prompts",
        ["repository_id"],
    )
    op.create_index("ix_repository_prompts_file_id", "repository_prompts", ["file_id"])
    op.create_index(
        "ix_repository_prompts_content_hash", "repository_prompts", ["content_hash"]
    )
    op.create_index(
        "ix_repository_prompts_prompt_type", "repository_prompts", ["prompt_type"]
    )
    op.create_index(
        "ix_repository_prompts_repo_type",
        "repository_prompts",
        ["repository_id", "prompt_type"],
    )
    op.execute("""
        CREATE TRIGGER update_repository_prompts_updated_at
        BEFORE UPDATE ON repository_prompts
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── repository_model_usages ───────────────────────────────────────────────────
    op.create_table(
        "repository_model_usages",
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
            "file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repository_files.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("model_identifier", sa.String(255), nullable=False),
        sa.Column("provider", sa.String(100), nullable=False),
        sa.Column("context_window", sa.Integer(), nullable=True),
        sa.Column("usage_type", sa.String(50), nullable=True),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column("function_name", sa.String(255), nullable=True),
        sa.Column(
            "usage_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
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
        "ix_repository_model_usages_repository_id",
        "repository_model_usages",
        ["repository_id"],
    )
    op.create_index(
        "ix_repository_model_usages_file_id", "repository_model_usages", ["file_id"]
    )
    op.create_index(
        "ix_repository_model_usages_model_identifier",
        "repository_model_usages",
        ["model_identifier"],
    )
    op.create_index(
        "ix_repository_model_usages_provider", "repository_model_usages", ["provider"]
    )
    op.create_index(
        "ix_repository_model_usages_repo_provider",
        "repository_model_usages",
        ["repository_id", "provider"],
    )
    op.execute("""
        CREATE TRIGGER update_repository_model_usages_updated_at
        BEFORE UPDATE ON repository_model_usages
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── repository_tools ──────────────────────────────────────────────────────────
    op.create_table(
        "repository_tools",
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
            "file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repository_files.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("tool_type", sa.String(50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "parameters",
            postgresql.JSON(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("return_type", sa.String(255), nullable=True),
        sa.Column("implementation_file", sa.String(1024), nullable=True),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column("framework", sa.String(100), nullable=True),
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
        "ix_repository_tools_repository_id", "repository_tools", ["repository_id"]
    )
    op.create_index("ix_repository_tools_file_id", "repository_tools", ["file_id"])
    op.create_index("ix_repository_tools_name", "repository_tools", ["name"])
    op.create_index("ix_repository_tools_tool_type", "repository_tools", ["tool_type"])
    op.create_index(
        "ix_repository_tools_repo_name",
        "repository_tools",
        ["repository_id", "name"],
    )
    op.execute("""
        CREATE TRIGGER update_repository_tools_updated_at
        BEFORE UPDATE ON repository_tools
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── repository_embeddings ─────────────────────────────────────────────────────
    op.create_table(
        "repository_embeddings",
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
        sa.Column("chunk_type", sa.String(50), nullable=False),
        sa.Column("source_id", sa.String(255), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("qdrant_point_id", sa.String(255), nullable=False),
        sa.Column("embedding_model", sa.String(100), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_repository_embeddings_repository_id",
        "repository_embeddings",
        ["repository_id"],
    )
    op.create_index(
        "ix_repository_embeddings_content_hash",
        "repository_embeddings",
        ["content_hash"],
    )
    op.create_index(
        "ix_repository_embeddings_qdrant_point_id",
        "repository_embeddings",
        ["qdrant_point_id"],
    )
    op.create_index(
        "ix_repository_embeddings_created_at",
        "repository_embeddings",
        ["created_at"],
    )
    op.create_index(
        "ix_repository_embeddings_chunk_type",
        "repository_embeddings",
        ["chunk_type"],
    )
    op.create_index(
        "ix_repository_embeddings_repo_chunk",
        "repository_embeddings",
        ["repository_id", "chunk_type"],
    )

    # ── repository_summaries ──────────────────────────────────────────────────────
    op.create_table(
        "repository_summaries",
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
        sa.Column("summary_type", sa.String(50), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("scope", sa.String(500), nullable=True),
        sa.Column("generated_by", sa.String(50), nullable=False),
        sa.Column("model_used", sa.String(255), nullable=True),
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
        "ix_repository_summaries_repository_id",
        "repository_summaries",
        ["repository_id"],
    )
    op.create_index(
        "ix_repository_summaries_summary_type",
        "repository_summaries",
        ["summary_type"],
    )
    op.create_index(
        "ix_repository_summaries_repo_type",
        "repository_summaries",
        ["repository_id", "summary_type"],
    )
    op.execute("""
        CREATE TRIGGER update_repository_summaries_updated_at
        BEFORE UPDATE ON repository_summaries
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── repository_findings ───────────────────────────────────────────────────────
    op.create_table(
        "repository_findings",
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
        sa.Column("finding_type", sa.String(100), nullable=False),
        sa.Column("severity", sa.String(20), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("file_path", sa.String(1024), nullable=True),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column(
            "metadata",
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
        "ix_repository_findings_repository_id",
        "repository_findings",
        ["repository_id"],
    )
    op.create_index(
        "ix_repository_findings_finding_type", "repository_findings", ["finding_type"]
    )
    op.create_index(
        "ix_repository_findings_severity", "repository_findings", ["severity"]
    )
    op.create_index(
        "ix_repository_findings_repo_type",
        "repository_findings",
        ["repository_id", "finding_type"],
    )
    op.create_index(
        "ix_repository_findings_repo_severity",
        "repository_findings",
        ["repository_id", "severity"],
    )
    op.execute("""
        CREATE TRIGGER update_repository_findings_updated_at
        BEFORE UPDATE ON repository_findings
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── repository_graph_nodes ────────────────────────────────────────────────────
    op.create_table(
        "repository_graph_nodes",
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
        sa.Column("node_type", sa.String(50), nullable=False),
        sa.Column("node_id", sa.String(1000), nullable=False),
        sa.Column("label", sa.String(1000), nullable=False),
        sa.Column(
            "properties",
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
        sa.UniqueConstraint(
            "repository_id", "node_id", name="uq_graph_nodes_repo_node"
        ),
    )
    op.create_index(
        "ix_repository_graph_nodes_repository_id",
        "repository_graph_nodes",
        ["repository_id"],
    )
    op.create_index(
        "ix_repository_graph_nodes_node_type", "repository_graph_nodes", ["node_type"]
    )
    op.create_index(
        "ix_repository_graph_nodes_node_id", "repository_graph_nodes", ["node_id"]
    )
    op.create_index(
        "ix_repository_graph_nodes_created_at",
        "repository_graph_nodes",
        ["created_at"],
    )

    # ── repository_graph_edges ────────────────────────────────────────────────────
    op.create_table(
        "repository_graph_edges",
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
        sa.Column("source_node_id", sa.String(1000), nullable=False),
        sa.Column("target_node_id", sa.String(1000), nullable=False),
        sa.Column("edge_type", sa.String(50), nullable=False),
        sa.Column(
            "properties",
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
    )
    op.create_index(
        "ix_repository_graph_edges_repository_id",
        "repository_graph_edges",
        ["repository_id"],
    )
    op.create_index(
        "ix_repository_graph_edges_source_node_id",
        "repository_graph_edges",
        ["source_node_id"],
    )
    op.create_index(
        "ix_repository_graph_edges_target_node_id",
        "repository_graph_edges",
        ["target_node_id"],
    )
    op.create_index(
        "ix_repository_graph_edges_edge_type", "repository_graph_edges", ["edge_type"]
    )
    op.create_index(
        "ix_repository_graph_edges_repo_source",
        "repository_graph_edges",
        ["repository_id", "source_node_id"],
    )
    op.create_index(
        "ix_repository_graph_edges_repo_target",
        "repository_graph_edges",
        ["repository_id", "target_node_id"],
    )
    op.create_index(
        "ix_repository_graph_edges_created_at",
        "repository_graph_edges",
        ["created_at"],
    )


def downgrade() -> None:
    # Drop tables in reverse dependency order (children before parents)

    # Graph edges / nodes
    op.drop_index("ix_repository_graph_edges_created_at", table_name="repository_graph_edges")
    op.drop_index("ix_repository_graph_edges_repo_target", table_name="repository_graph_edges")
    op.drop_index("ix_repository_graph_edges_repo_source", table_name="repository_graph_edges")
    op.drop_index("ix_repository_graph_edges_edge_type", table_name="repository_graph_edges")
    op.drop_index("ix_repository_graph_edges_target_node_id", table_name="repository_graph_edges")
    op.drop_index("ix_repository_graph_edges_source_node_id", table_name="repository_graph_edges")
    op.drop_index("ix_repository_graph_edges_repository_id", table_name="repository_graph_edges")
    op.drop_table("repository_graph_edges")

    op.drop_index("ix_repository_graph_nodes_created_at", table_name="repository_graph_nodes")
    op.drop_index("ix_repository_graph_nodes_node_id", table_name="repository_graph_nodes")
    op.drop_index("ix_repository_graph_nodes_node_type", table_name="repository_graph_nodes")
    op.drop_index("ix_repository_graph_nodes_repository_id", table_name="repository_graph_nodes")
    op.drop_table("repository_graph_nodes")

    # Findings
    op.drop_index("ix_repository_findings_repo_severity", table_name="repository_findings")
    op.drop_index("ix_repository_findings_repo_type", table_name="repository_findings")
    op.drop_index("ix_repository_findings_severity", table_name="repository_findings")
    op.drop_index("ix_repository_findings_finding_type", table_name="repository_findings")
    op.drop_index("ix_repository_findings_repository_id", table_name="repository_findings")
    op.execute("DROP TRIGGER IF EXISTS update_repository_findings_updated_at ON repository_findings")
    op.drop_table("repository_findings")

    # Summaries
    op.drop_index("ix_repository_summaries_repo_type", table_name="repository_summaries")
    op.drop_index("ix_repository_summaries_summary_type", table_name="repository_summaries")
    op.drop_index("ix_repository_summaries_repository_id", table_name="repository_summaries")
    op.execute("DROP TRIGGER IF EXISTS update_repository_summaries_updated_at ON repository_summaries")
    op.drop_table("repository_summaries")

    # Embeddings
    op.drop_index("ix_repository_embeddings_repo_chunk", table_name="repository_embeddings")
    op.drop_index("ix_repository_embeddings_chunk_type", table_name="repository_embeddings")
    op.drop_index("ix_repository_embeddings_created_at", table_name="repository_embeddings")
    op.drop_index("ix_repository_embeddings_qdrant_point_id", table_name="repository_embeddings")
    op.drop_index("ix_repository_embeddings_content_hash", table_name="repository_embeddings")
    op.drop_index("ix_repository_embeddings_repository_id", table_name="repository_embeddings")
    op.drop_table("repository_embeddings")

    # Tools
    op.drop_index("ix_repository_tools_repo_name", table_name="repository_tools")
    op.drop_index("ix_repository_tools_tool_type", table_name="repository_tools")
    op.drop_index("ix_repository_tools_name", table_name="repository_tools")
    op.drop_index("ix_repository_tools_file_id", table_name="repository_tools")
    op.drop_index("ix_repository_tools_repository_id", table_name="repository_tools")
    op.execute("DROP TRIGGER IF EXISTS update_repository_tools_updated_at ON repository_tools")
    op.drop_table("repository_tools")

    # Model usages
    op.drop_index("ix_repository_model_usages_repo_provider", table_name="repository_model_usages")
    op.drop_index("ix_repository_model_usages_provider", table_name="repository_model_usages")
    op.drop_index("ix_repository_model_usages_model_identifier", table_name="repository_model_usages")
    op.drop_index("ix_repository_model_usages_file_id", table_name="repository_model_usages")
    op.drop_index("ix_repository_model_usages_repository_id", table_name="repository_model_usages")
    op.execute("DROP TRIGGER IF EXISTS update_repository_model_usages_updated_at ON repository_model_usages")
    op.drop_table("repository_model_usages")

    # Prompts
    op.drop_index("ix_repository_prompts_repo_type", table_name="repository_prompts")
    op.drop_index("ix_repository_prompts_prompt_type", table_name="repository_prompts")
    op.drop_index("ix_repository_prompts_content_hash", table_name="repository_prompts")
    op.drop_index("ix_repository_prompts_file_id", table_name="repository_prompts")
    op.drop_index("ix_repository_prompts_repository_id", table_name="repository_prompts")
    op.execute("DROP TRIGGER IF EXISTS update_repository_prompts_updated_at ON repository_prompts")
    op.drop_table("repository_prompts")

    # Classes
    op.drop_index("ix_repository_classes_repo_name", table_name="repository_classes")
    op.drop_index("ix_repository_classes_name", table_name="repository_classes")
    op.drop_index("ix_repository_classes_file_id", table_name="repository_classes")
    op.drop_index("ix_repository_classes_repository_id", table_name="repository_classes")
    op.execute("DROP TRIGGER IF EXISTS update_repository_classes_updated_at ON repository_classes")
    op.drop_table("repository_classes")

    # Functions
    op.drop_index("ix_repository_functions_repo_name", table_name="repository_functions")
    op.drop_index("ix_repository_functions_name", table_name="repository_functions")
    op.drop_index("ix_repository_functions_file_id", table_name="repository_functions")
    op.drop_index("ix_repository_functions_repository_id", table_name="repository_functions")
    op.execute("DROP TRIGGER IF EXISTS update_repository_functions_updated_at ON repository_functions")
    op.drop_table("repository_functions")

    # Files
    op.drop_index("ix_repository_files_repo_file_type", table_name="repository_files")
    op.drop_index("ix_repository_files_repo_language", table_name="repository_files")
    op.drop_index("ix_repository_files_file_type", table_name="repository_files")
    op.drop_index("ix_repository_files_language", table_name="repository_files")
    op.drop_index("ix_repository_files_content_hash", table_name="repository_files")
    op.drop_index("ix_repository_files_repository_id", table_name="repository_files")
    op.execute("DROP TRIGGER IF EXISTS update_repository_files_updated_at ON repository_files")
    op.drop_table("repository_files")

    # Repositories (parent)
    op.execute("DROP INDEX IF EXISTS ix_repos_detected_frameworks_gin")
    op.drop_index("ix_repositories_created_at", table_name="repositories")
    op.drop_index("ix_repositories_last_indexed_at", table_name="repositories")
    op.drop_index("ix_repositories_project_status", table_name="repositories")
    op.drop_index("ix_repositories_github_url", table_name="repositories")
    op.drop_index("ix_repositories_ingestion_status", table_name="repositories")
    op.drop_index("ix_repositories_project_id", table_name="repositories")
    op.execute("DROP TRIGGER IF EXISTS update_repositories_updated_at ON repositories")
    op.drop_table("repositories")

    # Drop enum types
    sa.Enum(name="ingestion_status_enum").drop(op.get_bind())
