"""Repository Reasoning Engine — 12 rr_ tables + 4 support tables

Revision ID: 009
Revises: 008
Create Date: 2026-05-31 00:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "009"
down_revision: Union[str, None] = "008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ─────────────────────────────────────────────────────────────────

    op.execute(
        "CREATE TYPE skillcategory AS ENUM ("
        "'research', 'rag', 'coding', 'seo', 'evaluation', "
        "'optimization', 'customer_support', 'data_analysis', 'workflow', 'general')"
    )
    op.execute(
        "CREATE TYPE nodetype AS ENUM ("
        "'repository', 'domain', 'service', 'package', 'module', 'file', "
        "'class', 'function', 'prompt', 'agent', 'tool', 'model', "
        "'workflow', 'memory', 'deployment')"
    )
    op.execute(
        "CREATE TYPE memorylayer AS ENUM ("
        "'structural', 'architectural', 'execution', "
        "'optimization', 'evaluation', 'deployment')"
    )

    # ── 1. skill_library ──────────────────────────────────────────────────────

    op.create_table(
        "skill_library",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column(
            "category",
            postgresql.ENUM(name="skillcategory", create_type=False),
            nullable=False,
        ),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("canonical_implementation", sa.Text(), nullable=False),
        sa.Column(
            "frameworks",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "required_tools",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "required_models",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "success_rate",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "avg_complexity",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "occurrence_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.5"),
        ),
        sa.Column(
            "is_composable",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "tags",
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
        sa.UniqueConstraint("name", "category", name="uq_skill_library_name_category"),
    )
    op.create_index("ix_skill_library_id", "skill_library", ["id"])
    op.create_index("ix_skill_library_name", "skill_library", ["name"])
    op.create_index("ix_skill_library_category", "skill_library", ["category"])

    # ── 2. skill_versions ─────────────────────────────────────────────────────

    op.create_table(
        "skill_versions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "skill_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("skill_library.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.String(20), nullable=False),
        sa.Column("changes", sa.Text(), nullable=False),
        sa.Column("performance_delta", sa.Float(), nullable=True),
        sa.Column("created_by", sa.String(50), nullable=False),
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
            "skill_id", "version", name="uq_skill_versions_skill_version"
        ),
    )
    op.create_index("ix_skill_versions_id", "skill_versions", ["id"])
    op.create_index("ix_skill_versions_skill_id", "skill_versions", ["skill_id"])

    # ── 3. repository_memory ──────────────────────────────────────────────────

    op.create_table(
        "repository_memory",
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
            "layer",
            postgresql.ENUM(name="memorylayer", create_type=False),
            nullable=False,
        ),
        sa.Column("key", sa.String(255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source", sa.String(100), nullable=False),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.8"),
        ),
        sa.Column(
            "importance",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("5"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "tags",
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
        sa.UniqueConstraint(
            "repository_id",
            "layer",
            "key",
            name="uq_repository_memory_repo_layer_key",
        ),
    )
    op.create_index("ix_repository_memory_id", "repository_memory", ["id"])
    op.create_index(
        "ix_repository_memory_repository_id", "repository_memory", ["repository_id"]
    )
    op.create_index("ix_repository_memory_layer", "repository_memory", ["layer"])
    op.create_index("ix_repository_memory_key", "repository_memory", ["key"])

    # ── 4. repository_snapshots ───────────────────────────────────────────────

    op.create_table(
        "repository_snapshots",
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
        sa.Column("snapshot_type", sa.String(50), nullable=False),
        sa.Column(
            "state",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("analysis_score", sa.Float(), nullable=True),
        sa.Column("evaluation_score", sa.Float(), nullable=True),
        sa.Column("optimization_score", sa.Float(), nullable=True),
        sa.Column("commit_sha", sa.String(40), nullable=True),
        sa.Column(
            "taken_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_repository_snapshots_id", "repository_snapshots", ["id"])
    op.create_index(
        "ix_repository_snapshots_repository_id",
        "repository_snapshots",
        ["repository_id"],
    )
    op.execute(
        "CREATE INDEX ix_repository_snapshots_taken_at "
        "ON repository_snapshots USING BRIN (taken_at)"
    )

    # ── 5. rr_tree_nodes ──────────────────────────────────────────────────────

    op.create_table(
        "rr_tree_nodes",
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
            "parent_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rr_tree_nodes.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "node_type",
            postgresql.ENUM(name="nodetype", create_type=False),
            nullable=False,
        ),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("qualified_name", sa.String(1000), nullable=False),
        sa.Column("file_path", sa.String(1000), nullable=True),
        sa.Column("line_start", sa.Integer(), nullable=True),
        sa.Column("line_end", sa.Integer(), nullable=True),
        sa.Column(
            "depth", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "sibling_order", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("architecture_role", sa.String(100), nullable=True),
        sa.Column("language", sa.String(50), nullable=True),
        sa.Column("content_hash", sa.String(64), nullable=True),
        sa.Column(
            "attributes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "is_entry_point",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "is_exported",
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
    op.create_index("ix_rr_tree_nodes_id", "rr_tree_nodes", ["id"])
    op.create_index(
        "ix_rr_tree_nodes_repository_id", "rr_tree_nodes", ["repository_id"]
    )
    op.create_index("ix_rr_tree_nodes_parent_id", "rr_tree_nodes", ["parent_id"])
    op.create_index("ix_rr_tree_nodes_node_type", "rr_tree_nodes", ["node_type"])
    op.create_index(
        "ix_rr_tree_nodes_qualified_name", "rr_tree_nodes", ["qualified_name"]
    )
    op.create_index(
        "ix_rr_tree_nodes_repo_qualified",
        "rr_tree_nodes",
        ["repository_id", "qualified_name"],
    )
    op.create_index(
        "ix_rr_tree_nodes_repo_node_type",
        "rr_tree_nodes",
        ["repository_id", "node_type"],
    )
    op.create_index(
        "ix_rr_tree_nodes_repo_parent",
        "rr_tree_nodes",
        ["repository_id", "parent_id"],
    )

    # ── 6. rr_tree_edges ──────────────────────────────────────────────────────

    op.create_table(
        "rr_tree_edges",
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
            "source_node_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rr_tree_nodes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "target_node_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rr_tree_nodes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("edge_type", sa.String(50), nullable=False),
        sa.Column(
            "weight", sa.Float(), nullable=False, server_default=sa.text("1.0")
        ),
        sa.Column(
            "attributes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.UniqueConstraint(
            "source_node_id",
            "target_node_id",
            "edge_type",
            name="uq_rr_tree_edges_source_target_type",
        ),
    )
    op.create_index("ix_rr_tree_edges_id", "rr_tree_edges", ["id"])
    op.create_index(
        "ix_rr_tree_edges_repository_id", "rr_tree_edges", ["repository_id"]
    )
    op.create_index(
        "ix_rr_tree_edges_source_node_id", "rr_tree_edges", ["source_node_id"]
    )
    op.create_index(
        "ix_rr_tree_edges_target_node_id", "rr_tree_edges", ["target_node_id"]
    )

    # ── 7. rr_node_index ──────────────────────────────────────────────────────

    op.create_table(
        "rr_node_index",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "tree_node_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rr_tree_nodes.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=True),
        sa.Column(
            "key_concepts",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "dependencies",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "consumers",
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
        sa.Column("architecture_role", sa.String(100), nullable=True),
        sa.Column(
            "confidence_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.5"),
        ),
        sa.Column(
            "generation_method",
            sa.String(50),
            nullable=False,
            server_default=sa.text("'structural'"),
        ),
        sa.Column(
            "last_indexed_at",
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
    op.create_index("ix_rr_node_index_id", "rr_node_index", ["id"])
    op.create_index(
        "ix_rr_node_index_tree_node_id", "rr_node_index", ["tree_node_id"]
    )
    op.create_index(
        "ix_rr_node_index_repository_id", "rr_node_index", ["repository_id"]
    )

    # ── 8. rr_reasoning_sessions ──────────────────────────────────────────────

    op.create_table(
        "rr_reasoning_sessions",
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
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("intent", sa.String(100), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column(
            "evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "traversal_path",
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
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_rr_reasoning_sessions_id", "rr_reasoning_sessions", ["id"]
    )
    op.create_index(
        "ix_rr_reasoning_sessions_repository_id",
        "rr_reasoning_sessions",
        ["repository_id"],
    )
    op.execute(
        "CREATE INDEX ix_rr_reasoning_sessions_created_at "
        "ON rr_reasoning_sessions USING BRIN (created_at)"
    )

    # ── 9. rr_architecture_metrics ────────────────────────────────────────────

    op.create_table(
        "rr_architecture_metrics",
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
            "total_nodes", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "total_edges", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "max_depth", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "avg_fan_out", sa.Float(), nullable=False, server_default=sa.text("0.0")
        ),
        sa.Column(
            "circular_deps_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "dead_code_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "god_class_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "complexity_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "maintainability_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "architecture_smells",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "bottlenecks",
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
    )
    op.create_index(
        "ix_rr_architecture_metrics_id", "rr_architecture_metrics", ["id"]
    )
    op.create_index(
        "ix_rr_architecture_metrics_repository_id",
        "rr_architecture_metrics",
        ["repository_id"],
    )

    # ── 10. rr_graph_views ────────────────────────────────────────────────────

    op.create_table(
        "rr_graph_views",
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
        sa.Column("view_type", sa.String(50), nullable=False),
        sa.Column(
            "nodes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "edges",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "layout_hints",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "node_count", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "edge_count", sa.Integer(), nullable=False, server_default=sa.text("0")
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
            "repository_id", "view_type", name="uq_rr_graph_views_repo_view_type"
        ),
    )
    op.create_index("ix_rr_graph_views_id", "rr_graph_views", ["id"])
    op.create_index(
        "ix_rr_graph_views_repository_id", "rr_graph_views", ["repository_id"]
    )
    op.create_index("ix_rr_graph_views_view_type", "rr_graph_views", ["view_type"])

    # ── 11. workspace_context ─────────────────────────────────────────────────

    op.create_table(
        "workspace_context",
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
        sa.Column("context_type", sa.String(50), nullable=False),
        sa.Column("key", sa.String(255), nullable=False),
        sa.Column(
            "value",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "visibility",
            sa.String(20),
            nullable=False,
            server_default=sa.text("'project'"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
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
            "project_id",
            "context_type",
            "key",
            name="uq_workspace_context_project_type_key",
        ),
    )
    op.create_index("ix_workspace_context_id", "workspace_context", ["id"])
    op.create_index(
        "ix_workspace_context_project_id", "workspace_context", ["project_id"]
    )

    # ── 12. agent_packages ────────────────────────────────────────────────────

    op.create_table(
        "agent_packages",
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
            sa.ForeignKey("repositories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column(
            "runtime_python",
            sa.String(20),
            nullable=False,
            server_default=sa.text("'3.12'"),
        ),
        sa.Column(
            "permissions",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("memory_type", sa.String(50), nullable=True),
        sa.Column(
            "required_env_vars",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "skill_refs",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "manifest",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "is_valid",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "validation_errors",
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
        sa.UniqueConstraint("name", "version", name="uq_agent_packages_name_version"),
    )
    op.create_index("ix_agent_packages_id", "agent_packages", ["id"])
    op.create_index("ix_agent_packages_name", "agent_packages", ["name"])
    op.create_index(
        "ix_agent_packages_repository_id", "agent_packages", ["repository_id"]
    )
    op.create_index(
        "ix_agent_packages_project_id", "agent_packages", ["project_id"]
    )


def downgrade() -> None:
    # Drop in reverse creation order

    # 12. agent_packages
    op.drop_index("ix_agent_packages_project_id", table_name="agent_packages")
    op.drop_index("ix_agent_packages_repository_id", table_name="agent_packages")
    op.drop_index("ix_agent_packages_name", table_name="agent_packages")
    op.drop_index("ix_agent_packages_id", table_name="agent_packages")
    op.drop_table("agent_packages")

    # 11. workspace_context
    op.drop_index("ix_workspace_context_project_id", table_name="workspace_context")
    op.drop_index("ix_workspace_context_id", table_name="workspace_context")
    op.drop_table("workspace_context")

    # 10. rr_graph_views
    op.drop_index("ix_rr_graph_views_view_type", table_name="rr_graph_views")
    op.drop_index("ix_rr_graph_views_repository_id", table_name="rr_graph_views")
    op.drop_index("ix_rr_graph_views_id", table_name="rr_graph_views")
    op.drop_table("rr_graph_views")

    # 9. rr_architecture_metrics
    op.drop_index(
        "ix_rr_architecture_metrics_repository_id",
        table_name="rr_architecture_metrics",
    )
    op.drop_index("ix_rr_architecture_metrics_id", table_name="rr_architecture_metrics")
    op.drop_table("rr_architecture_metrics")

    # 8. rr_reasoning_sessions
    op.execute("DROP INDEX IF EXISTS ix_rr_reasoning_sessions_created_at")
    op.drop_index(
        "ix_rr_reasoning_sessions_repository_id",
        table_name="rr_reasoning_sessions",
    )
    op.drop_index("ix_rr_reasoning_sessions_id", table_name="rr_reasoning_sessions")
    op.drop_table("rr_reasoning_sessions")

    # 7. rr_node_index
    op.drop_index("ix_rr_node_index_repository_id", table_name="rr_node_index")
    op.drop_index("ix_rr_node_index_tree_node_id", table_name="rr_node_index")
    op.drop_index("ix_rr_node_index_id", table_name="rr_node_index")
    op.drop_table("rr_node_index")

    # 6. rr_tree_edges
    op.drop_index("ix_rr_tree_edges_target_node_id", table_name="rr_tree_edges")
    op.drop_index("ix_rr_tree_edges_source_node_id", table_name="rr_tree_edges")
    op.drop_index("ix_rr_tree_edges_repository_id", table_name="rr_tree_edges")
    op.drop_index("ix_rr_tree_edges_id", table_name="rr_tree_edges")
    op.drop_table("rr_tree_edges")

    # 5. rr_tree_nodes
    op.drop_index("ix_rr_tree_nodes_repo_parent", table_name="rr_tree_nodes")
    op.drop_index("ix_rr_tree_nodes_repo_node_type", table_name="rr_tree_nodes")
    op.drop_index("ix_rr_tree_nodes_repo_qualified", table_name="rr_tree_nodes")
    op.drop_index("ix_rr_tree_nodes_qualified_name", table_name="rr_tree_nodes")
    op.drop_index("ix_rr_tree_nodes_node_type", table_name="rr_tree_nodes")
    op.drop_index("ix_rr_tree_nodes_parent_id", table_name="rr_tree_nodes")
    op.drop_index("ix_rr_tree_nodes_repository_id", table_name="rr_tree_nodes")
    op.drop_index("ix_rr_tree_nodes_id", table_name="rr_tree_nodes")
    op.drop_table("rr_tree_nodes")

    # 4. repository_snapshots
    op.execute("DROP INDEX IF EXISTS ix_repository_snapshots_taken_at")
    op.drop_index(
        "ix_repository_snapshots_repository_id", table_name="repository_snapshots"
    )
    op.drop_index("ix_repository_snapshots_id", table_name="repository_snapshots")
    op.drop_table("repository_snapshots")

    # 3. repository_memory
    op.drop_index("ix_repository_memory_key", table_name="repository_memory")
    op.drop_index("ix_repository_memory_layer", table_name="repository_memory")
    op.drop_index(
        "ix_repository_memory_repository_id", table_name="repository_memory"
    )
    op.drop_index("ix_repository_memory_id", table_name="repository_memory")
    op.drop_table("repository_memory")

    # 2. skill_versions
    op.drop_index("ix_skill_versions_skill_id", table_name="skill_versions")
    op.drop_index("ix_skill_versions_id", table_name="skill_versions")
    op.drop_table("skill_versions")

    # 1. skill_library
    op.drop_index("ix_skill_library_category", table_name="skill_library")
    op.drop_index("ix_skill_library_name", table_name="skill_library")
    op.drop_index("ix_skill_library_id", table_name="skill_library")
    op.drop_table("skill_library")

    # Drop enums
    op.execute("DROP TYPE IF EXISTS memorylayer")
    op.execute("DROP TYPE IF EXISTS nodetype")
    op.execute("DROP TYPE IF EXISTS skillcategory")
