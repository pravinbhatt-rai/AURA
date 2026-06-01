"""Agent Package Registry — 14 tables for installable, versioned, certified agent packages

Revision ID: 011
Revises: 010
Create Date: 2026-05-31 00:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "011"
down_revision: Union[str, None] = "010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ─────────────────────────────────────────────────────────────────

    op.execute(
        "CREATE TYPE package_status_enum AS ENUM "
        "('draft', 'published', 'deprecated', 'archived')"
    )
    op.execute(
        "CREATE TYPE installation_status_enum AS ENUM "
        "('pending', 'installing', 'running', 'stopped', 'failed', 'uninstalled')"
    )
    op.execute(
        "CREATE TYPE registry_certification_level_enum AS ENUM "
        "('none', 'verified', 'certified', 'enterprise_ready', 'optimized', 'secure')"
    )
    op.execute(
        "CREATE TYPE permission_type_enum AS ENUM "
        "('internet', 'filesystem', 'memory', 'database', "
        "'email', 'browser', 'voice', 'external_api')"
    )

    # ── 1. registry_packages ──────────────────────────────────────────────────

    op.create_table(
        "registry_packages",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "publisher_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("slug", sa.String(255), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "status",
            postgresql.ENUM(name="package_status_enum", create_type=False),
            nullable=False,
            server_default="draft",
        ),
        sa.Column(
            "category",
            sa.String(100),
            nullable=False,
            server_default="general",
        ),
        sa.Column(
            "tags",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("latest_version", sa.String(50), nullable=True),
        sa.Column(
            "total_installs",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "certification_level",
            postgresql.ENUM(name="registry_certification_level_enum", create_type=False),
            nullable=False,
            server_default="none",
        ),
        sa.Column(
            "is_public",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "is_official",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("license", sa.String(50), nullable=False, server_default="MIT"),
        sa.Column("homepage_url", sa.String(500), nullable=True),
        sa.Column("source_url", sa.String(500), nullable=True),
        sa.Column("readme", sa.Text(), nullable=True),
        sa.Column("icon_url", sa.String(500), nullable=True),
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
    op.create_index("ix_registry_packages_id", "registry_packages", ["id"])
    op.create_index("ix_registry_packages_name", "registry_packages", ["name"])
    op.create_index("ix_registry_packages_slug", "registry_packages", ["slug"])
    op.create_index("ix_registry_packages_status", "registry_packages", ["status"])
    op.create_index("ix_registry_packages_category", "registry_packages", ["category"])
    op.create_index(
        "ix_registry_packages_publisher_id", "registry_packages", ["publisher_id"]
    )
    op.create_index(
        "ix_registry_packages_created_at", "registry_packages", ["created_at"]
    )

    # ── 2. registry_versions ──────────────────────────────────────────────────

    op.create_table(
        "registry_versions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "package_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_packages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column(
            "manifest",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "runtime_python",
            sa.String(20),
            nullable=False,
            server_default="3.12",
        ),
        sa.Column(
            "entrypoint",
            sa.String(500),
            nullable=False,
            server_default="app/main.py",
        ),
        sa.Column(
            "permissions",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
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
        sa.Column("memory_type", sa.String(50), nullable=True),
        sa.Column(
            "min_memory_mb",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("256"),
        ),
        sa.Column(
            "min_cpu_millicores",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("100"),
        ),
        sa.Column("artifact_path", sa.String(1000), nullable=True),
        sa.Column("artifact_size_bytes", sa.Integer(), nullable=True),
        sa.Column("checksum_sha256", sa.String(64), nullable=True),
        sa.Column("signature", sa.Text(), nullable=True),
        sa.Column("changelog", sa.Text(), nullable=True),
        sa.Column(
            "download_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "is_prerelease",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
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
            "package_id", "version", name="uq_registry_versions_package_version"
        ),
    )
    op.create_index("ix_registry_versions_id", "registry_versions", ["id"])
    op.create_index(
        "ix_registry_versions_package_id", "registry_versions", ["package_id"]
    )
    op.create_index(
        "ix_registry_versions_created_at", "registry_versions", ["created_at"]
    )

    # ── 3. registry_dependencies ──────────────────────────────────────────────

    op.create_table(
        "registry_dependencies",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("depends_on_name", sa.String(255), nullable=False),
        sa.Column("depends_on_version", sa.String(50), nullable=False),
        sa.Column(
            "is_optional",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "dependency_type",
            sa.String(20),
            nullable=False,
            server_default="runtime",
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
    op.create_index("ix_registry_dependencies_id", "registry_dependencies", ["id"])
    op.create_index(
        "ix_registry_dependencies_version_id", "registry_dependencies", ["version_id"]
    )

    # ── 4. registry_installations ─────────────────────────────────────────────

    op.create_table(
        "registry_installations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "package_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_packages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "installed_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "status",
            postgresql.ENUM(name="installation_status_enum", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("alias", sa.String(255), nullable=True),
        sa.Column(
            "config_overrides",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "allocated_memory_mb",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("256"),
        ),
        sa.Column("installed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version_pinned", sa.String(50), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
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
    op.create_index("ix_registry_installations_id", "registry_installations", ["id"])
    op.create_index(
        "ix_registry_installations_package_id",
        "registry_installations",
        ["package_id"],
    )
    op.create_index(
        "ix_registry_installations_project_id",
        "registry_installations",
        ["project_id"],
    )
    op.create_index(
        "ix_registry_installations_status", "registry_installations", ["status"]
    )
    op.create_index(
        "ix_registry_installations_created_at", "registry_installations", ["created_at"]
    )

    # ── 5. registry_certifications ────────────────────────────────────────────

    op.create_table(
        "registry_certifications",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_versions.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "level",
            postgresql.ENUM(name="registry_certification_level_enum", create_type=False),
            nullable=False,
            server_default="none",
        ),
        sa.Column("analysis_score", sa.Float(), nullable=True),
        sa.Column("evaluation_score", sa.Float(), nullable=True),
        sa.Column("security_score", sa.Float(), nullable=True),
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column(
            "passed_checks",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "failed_checks",
            postgresql.JSONB(astext_type=sa.Text()),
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
        "ix_registry_certifications_id", "registry_certifications", ["id"]
    )
    op.create_index(
        "ix_registry_certifications_version_id",
        "registry_certifications",
        ["version_id"],
    )
    op.create_index(
        "ix_registry_certifications_level", "registry_certifications", ["level"]
    )

    # ── 6. registry_permissions ───────────────────────────────────────────────

    op.create_table(
        "registry_permissions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "installation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_installations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "permission",
            postgresql.ENUM(name="permission_type_enum", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "granted_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "granted_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("reason", sa.String(500), nullable=True),
        sa.Column(
            "is_active",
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
        sa.UniqueConstraint(
            "installation_id",
            "permission",
            name="uq_registry_permissions_installation_permission",
        ),
    )
    op.create_index("ix_registry_permissions_id", "registry_permissions", ["id"])
    op.create_index(
        "ix_registry_permissions_installation_id",
        "registry_permissions",
        ["installation_id"],
    )
    op.create_index(
        "ix_registry_permissions_permission", "registry_permissions", ["permission"]
    )

    # ── 7. registry_reviews ───────────────────────────────────────────────────

    op.create_table(
        "registry_reviews",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "package_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_packages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reviewer_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column(
            "is_verified_install",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "is_published",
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
        sa.UniqueConstraint(
            "package_id", "reviewer_id", name="uq_registry_reviews_package_reviewer"
        ),
    )
    op.create_index("ix_registry_reviews_id", "registry_reviews", ["id"])
    op.create_index(
        "ix_registry_reviews_package_id", "registry_reviews", ["package_id"]
    )
    op.create_index(
        "ix_registry_reviews_reviewer_id", "registry_reviews", ["reviewer_id"]
    )

    # ── 8. registry_ratings ───────────────────────────────────────────────────

    op.create_table(
        "registry_ratings",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "package_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_packages.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "avg_rating",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "total_reviews",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("five_star", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("four_star", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("three_star", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("two_star", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("one_star", sa.Integer(), nullable=False, server_default=sa.text("0")),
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
    op.create_index("ix_registry_ratings_id", "registry_ratings", ["id"])
    op.create_index(
        "ix_registry_ratings_package_id", "registry_ratings", ["package_id"]
    )

    # ── 9. workspace_agents ───────────────────────────────────────────────────

    op.create_table(
        "workspace_agents",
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
            "installation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_installations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "package_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_packages.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("role", sa.String(100), nullable=False, server_default="worker"),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "priority",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("5"),
        ),
        sa.Column(
            "config",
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
    op.create_index("ix_workspace_agents_id", "workspace_agents", ["id"])
    op.create_index(
        "ix_workspace_agents_project_id", "workspace_agents", ["project_id"]
    )
    op.create_index(
        "ix_workspace_agents_installation_id", "workspace_agents", ["installation_id"]
    )

    # ── 10. agent_messages ────────────────────────────────────────────────────

    op.create_table(
        "agent_messages",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "from_agent_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_installations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "to_agent_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_installations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("message_type", sa.String(50), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("correlation_id", sa.String(100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_agent_messages_id", "agent_messages", ["id"])
    op.create_index("ix_agent_messages_project_id", "agent_messages", ["project_id"])
    # BRIN index — efficient for append-only time-range scans
    op.execute(
        "CREATE INDEX ix_agent_messages_created_at_brin "
        "ON agent_messages USING brin (created_at)"
    )

    # ── 11. agent_tasks ───────────────────────────────────────────────────────

    op.create_table(
        "agent_tasks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "installation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_installations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("task_type", sa.String(100), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="queued",
        ),
        sa.Column(
            "priority",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("5"),
        ),
        sa.Column(
            "result",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
    op.create_index("ix_agent_tasks_id", "agent_tasks", ["id"])
    op.create_index(
        "ix_agent_tasks_installation_id", "agent_tasks", ["installation_id"]
    )
    op.create_index("ix_agent_tasks_project_id", "agent_tasks", ["project_id"])
    op.create_index("ix_agent_tasks_task_type", "agent_tasks", ["task_type"])
    op.create_index("ix_agent_tasks_status", "agent_tasks", ["status"])
    # BRIN index for task time-range scans
    op.execute(
        "CREATE INDEX ix_agent_tasks_created_at_brin "
        "ON agent_tasks USING brin (created_at)"
    )

    # ── 12. agent_capabilities ────────────────────────────────────────────────

    op.create_table(
        "agent_capabilities",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("capability_name", sa.String(255), nullable=False),
        sa.Column("capability_type", sa.String(50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "input_schema",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "output_schema",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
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
            "version_id",
            "capability_name",
            name="uq_agent_capabilities_version_name",
        ),
    )
    op.create_index("ix_agent_capabilities_id", "agent_capabilities", ["id"])
    op.create_index(
        "ix_agent_capabilities_version_id", "agent_capabilities", ["version_id"]
    )
    op.create_index(
        "ix_agent_capabilities_capability_name",
        "agent_capabilities",
        ["capability_name"],
    )

    # ── 13. agent_runtime_profiles ────────────────────────────────────────────

    op.create_table(
        "agent_runtime_profiles",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "installation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("registry_installations.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "python_version",
            sa.String(20),
            nullable=False,
            server_default="3.12",
        ),
        sa.Column(
            "environment_vars",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "resource_limits",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "scaling_config",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "health_check_path",
            sa.String(100),
            nullable=False,
            server_default="/health",
        ),
        sa.Column(
            "restart_policy",
            sa.String(20),
            nullable=False,
            server_default="always",
        ),
        sa.Column(
            "network_policy",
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
        "ix_agent_runtime_profiles_id", "agent_runtime_profiles", ["id"]
    )
    op.create_index(
        "ix_agent_runtime_profiles_installation_id",
        "agent_runtime_profiles",
        ["installation_id"],
    )

    # ── 14. registry_audit_logs ───────────────────────────────────────────────

    op.create_table(
        "registry_audit_logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", sa.String(255), nullable=False),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_registry_audit_logs_id", "registry_audit_logs", ["id"])
    op.create_index(
        "ix_registry_audit_logs_user_id", "registry_audit_logs", ["user_id"]
    )
    op.create_index(
        "ix_registry_audit_logs_action", "registry_audit_logs", ["action"]
    )
    # BRIN index for audit log time-range scans
    op.execute(
        "CREATE INDEX ix_registry_audit_logs_created_at_brin "
        "ON registry_audit_logs USING brin (created_at)"
    )


def downgrade() -> None:
    # ── Drop tables in reverse FK-safe order ──────────────────────────────────

    # 14. registry_audit_logs
    op.execute("DROP INDEX IF EXISTS ix_registry_audit_logs_created_at_brin")
    op.drop_index("ix_registry_audit_logs_action", table_name="registry_audit_logs")
    op.drop_index("ix_registry_audit_logs_user_id", table_name="registry_audit_logs")
    op.drop_index("ix_registry_audit_logs_id", table_name="registry_audit_logs")
    op.drop_table("registry_audit_logs")

    # 13. agent_runtime_profiles
    op.drop_index(
        "ix_agent_runtime_profiles_installation_id",
        table_name="agent_runtime_profiles",
    )
    op.drop_index("ix_agent_runtime_profiles_id", table_name="agent_runtime_profiles")
    op.drop_table("agent_runtime_profiles")

    # 12. agent_capabilities
    op.drop_index(
        "ix_agent_capabilities_capability_name", table_name="agent_capabilities"
    )
    op.drop_index("ix_agent_capabilities_version_id", table_name="agent_capabilities")
    op.drop_index("ix_agent_capabilities_id", table_name="agent_capabilities")
    op.drop_table("agent_capabilities")

    # 11. agent_tasks
    op.execute("DROP INDEX IF EXISTS ix_agent_tasks_created_at_brin")
    op.drop_index("ix_agent_tasks_status", table_name="agent_tasks")
    op.drop_index("ix_agent_tasks_task_type", table_name="agent_tasks")
    op.drop_index("ix_agent_tasks_project_id", table_name="agent_tasks")
    op.drop_index("ix_agent_tasks_installation_id", table_name="agent_tasks")
    op.drop_index("ix_agent_tasks_id", table_name="agent_tasks")
    op.drop_table("agent_tasks")

    # 10. agent_messages
    op.execute("DROP INDEX IF EXISTS ix_agent_messages_created_at_brin")
    op.drop_index("ix_agent_messages_project_id", table_name="agent_messages")
    op.drop_index("ix_agent_messages_id", table_name="agent_messages")
    op.drop_table("agent_messages")

    # 9. workspace_agents
    op.drop_index("ix_workspace_agents_installation_id", table_name="workspace_agents")
    op.drop_index("ix_workspace_agents_project_id", table_name="workspace_agents")
    op.drop_index("ix_workspace_agents_id", table_name="workspace_agents")
    op.drop_table("workspace_agents")

    # 8. registry_ratings
    op.drop_index("ix_registry_ratings_package_id", table_name="registry_ratings")
    op.drop_index("ix_registry_ratings_id", table_name="registry_ratings")
    op.drop_table("registry_ratings")

    # 7. registry_reviews
    op.drop_index("ix_registry_reviews_reviewer_id", table_name="registry_reviews")
    op.drop_index("ix_registry_reviews_package_id", table_name="registry_reviews")
    op.drop_index("ix_registry_reviews_id", table_name="registry_reviews")
    op.drop_table("registry_reviews")

    # 6. registry_permissions
    op.drop_index(
        "ix_registry_permissions_permission", table_name="registry_permissions"
    )
    op.drop_index(
        "ix_registry_permissions_installation_id", table_name="registry_permissions"
    )
    op.drop_index("ix_registry_permissions_id", table_name="registry_permissions")
    op.drop_table("registry_permissions")

    # 5. registry_certifications
    op.drop_index(
        "ix_registry_certifications_level", table_name="registry_certifications"
    )
    op.drop_index(
        "ix_registry_certifications_version_id", table_name="registry_certifications"
    )
    op.drop_index("ix_registry_certifications_id", table_name="registry_certifications")
    op.drop_table("registry_certifications")

    # 4. registry_installations
    op.drop_index(
        "ix_registry_installations_created_at", table_name="registry_installations"
    )
    op.drop_index(
        "ix_registry_installations_status", table_name="registry_installations"
    )
    op.drop_index(
        "ix_registry_installations_project_id", table_name="registry_installations"
    )
    op.drop_index(
        "ix_registry_installations_package_id", table_name="registry_installations"
    )
    op.drop_index("ix_registry_installations_id", table_name="registry_installations")
    op.drop_table("registry_installations")

    # 3. registry_dependencies
    op.drop_index(
        "ix_registry_dependencies_version_id", table_name="registry_dependencies"
    )
    op.drop_index("ix_registry_dependencies_id", table_name="registry_dependencies")
    op.drop_table("registry_dependencies")

    # 2. registry_versions
    op.drop_index("ix_registry_versions_created_at", table_name="registry_versions")
    op.drop_index("ix_registry_versions_package_id", table_name="registry_versions")
    op.drop_index("ix_registry_versions_id", table_name="registry_versions")
    op.drop_table("registry_versions")

    # 1. registry_packages
    op.drop_index("ix_registry_packages_created_at", table_name="registry_packages")
    op.drop_index(
        "ix_registry_packages_publisher_id", table_name="registry_packages"
    )
    op.drop_index("ix_registry_packages_category", table_name="registry_packages")
    op.drop_index("ix_registry_packages_status", table_name="registry_packages")
    op.drop_index("ix_registry_packages_slug", table_name="registry_packages")
    op.drop_index("ix_registry_packages_name", table_name="registry_packages")
    op.drop_index("ix_registry_packages_id", table_name="registry_packages")
    op.drop_table("registry_packages")

    # ── Drop enums ────────────────────────────────────────────────────────────
    op.execute("DROP TYPE IF EXISTS permission_type_enum")
    op.execute("DROP TYPE IF EXISTS registry_certification_level_enum")
    op.execute("DROP TYPE IF EXISTS installation_status_enum")
    op.execute("DROP TYPE IF EXISTS package_status_enum")
