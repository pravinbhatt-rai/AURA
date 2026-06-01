"""Deployment Platform — 10 deployment tables

Revision ID: 006
Revises: 005
Create Date: 2026-05-30 00:06:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ─────────────────────────────────────────────────────────────────

    op.execute("CREATE TYPE deployment_status_enum AS ENUM ('pending','building','deploying','running','failed','stopped','archived')")

    op.execute("CREATE TYPE build_status_enum AS ENUM ('pending','running','succeeded','failed')")

    op.execute("CREATE TYPE deployment_tier_enum AS ENUM ('free','standard','pro')")

    # ── 1. deployments ────────────────────────────────────────────────────────
    # Created first; deployment_builds has a self-referencing FK back to it via
    # current_build_id, so we add that FK after deployment_builds is created.

    op.create_table(
        "deployments",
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
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(name="deployment_status_enum", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "tier",
            postgresql.ENUM(name="deployment_tier_enum", create_type=False),
            nullable=False,
            server_default="free",
        ),
        sa.Column("current_version", sa.String(50), nullable=True),
        # current_build_id FK added after deployment_builds is created
        sa.Column("current_build_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("endpoint_url", sa.String(500), nullable=True),
        sa.Column(
            "internal_port",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("8080"),
        ),
        sa.Column(
            "replicas",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "max_replicas",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "env_vars",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("framework", sa.String(100), nullable=True),
        sa.Column(
            "python_version",
            sa.String(20),
            nullable=False,
            server_default="3.12",
        ),
        sa.Column("last_deployed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_healthy_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "agent_manifest",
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
    op.create_index("ix_deployments_project_id", "deployments", ["project_id"])
    op.create_index("ix_deployments_repository_id", "deployments", ["repository_id"])
    op.create_index("ix_deployments_status", "deployments", ["status"])
    op.create_index("ix_deployments_slug", "deployments", ["slug"], unique=True)
    op.create_index("ix_deployments_created_at", "deployments", ["created_at"])
    op.execute(
        "CREATE INDEX ix_deployments_env_vars_gin ON deployments USING GIN (env_vars)"
    )
    op.execute(
        "CREATE INDEX ix_deployments_agent_manifest_gin ON deployments USING GIN (agent_manifest)"
    )
    op.execute("""
        CREATE TRIGGER update_deployments_updated_at
        BEFORE UPDATE ON deployments
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 2. deployment_builds ──────────────────────────────────────────────────

    op.create_table(
        "deployment_builds",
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
            sa.ForeignKey("deployments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(name="build_status_enum", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("commit_sha", sa.String(40), nullable=True),
        sa.Column("commit_message", sa.String(500), nullable=True),
        sa.Column("dockerfile_content", sa.Text(), nullable=True),
        sa.Column(
            "build_args",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("image_tag", sa.String(500), nullable=True),
        sa.Column("image_size_mb", sa.Float(), nullable=True),
        sa.Column("build_duration_seconds", sa.Float(), nullable=True),
        sa.Column(
            "build_log",
            sa.Text(),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "triggered_by",
            sa.String(50),
            nullable=False,
            server_default="manual",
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
        "ix_deployment_builds_deployment_id", "deployment_builds", ["deployment_id"]
    )
    op.create_index("ix_deployment_builds_status", "deployment_builds", ["status"])
    op.execute("""
        CREATE TRIGGER update_deployment_builds_updated_at
        BEFORE UPDATE ON deployment_builds
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # Now add the self-referencing FK on deployments.current_build_id
    op.create_foreign_key(
        "fk_deployments_current_build_id",
        "deployments",
        "deployment_builds",
        ["current_build_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # ── 3. deployment_versions ────────────────────────────────────────────────

    op.create_table(
        "deployment_versions",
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
            sa.ForeignKey("deployments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "build_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("deployment_builds.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column(
            "is_current",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "is_rollback_target",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "deployed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "deployed_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "agent_manifest_snapshot",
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
        sa.UniqueConstraint(
            "deployment_id",
            "version",
            name="uq_deployment_versions_dep_ver",
        ),
    )
    op.create_index(
        "ix_deployment_versions_deployment_id",
        "deployment_versions",
        ["deployment_id"],
    )
    op.create_index("ix_deployment_versions_version", "deployment_versions", ["version"])
    op.create_index(
        "ix_deployment_versions_is_current", "deployment_versions", ["is_current"]
    )
    op.execute("""
        CREATE TRIGGER update_deployment_versions_updated_at
        BEFORE UPDATE ON deployment_versions
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 4. deployment_logs (immutable) ────────────────────────────────────────

    op.create_table(
        "deployment_logs",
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
            sa.ForeignKey("deployments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "build_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("deployment_builds.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "level",
            sa.String(10),
            nullable=False,
            server_default="info",
        ),
        sa.Column(
            "source",
            sa.String(50),
            nullable=False,
            server_default="runtime",
        ),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
    )
    op.create_index(
        "ix_deployment_logs_dep_created",
        "deployment_logs",
        ["deployment_id", "created_at"],
    )
    op.create_index(
        "ix_deployment_logs_dep_level",
        "deployment_logs",
        ["deployment_id", "level"],
    )

    # ── 5. runtime_instances ─────────────────────────────────────────────────

    op.create_table(
        "runtime_instances",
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
            sa.ForeignKey("deployments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("instance_id", sa.String(255), nullable=False, unique=True),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="starting",
        ),
        sa.Column("host", sa.String(255), nullable=True),
        sa.Column(
            "port",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("8080"),
        ),
        sa.Column(
            "replica_index",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("health_check_url", sa.String(500), nullable=True),
        sa.Column("last_health_check", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_healthy",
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
        "ix_runtime_instances_deployment_id", "runtime_instances", ["deployment_id"]
    )
    op.execute("""
        CREATE TRIGGER update_runtime_instances_updated_at
        BEFORE UPDATE ON runtime_instances
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 6. runtime_metrics (immutable time-series) ────────────────────────────

    op.create_table(
        "runtime_metrics",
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
            sa.ForeignKey("deployments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "request_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "error_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "avg_latency_ms",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "p95_latency_ms",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "total_tokens_used",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "total_cost_usd",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("cpu_usage_percent", sa.Float(), nullable=True),
        sa.Column("memory_usage_mb", sa.Float(), nullable=True),
        sa.Column(
            "active_replicas",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
    )
    op.create_index(
        "ix_runtime_metrics_deployment_id", "runtime_metrics", ["deployment_id"]
    )
    op.create_index("ix_runtime_metrics_timestamp", "runtime_metrics", ["timestamp"])

    # ── 7. runtime_requests (immutable time-series) ───────────────────────────

    op.create_table(
        "runtime_requests",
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
            sa.ForeignKey("deployments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("request_id", sa.String(100), nullable=False),
        sa.Column("endpoint", sa.String(255), nullable=False),
        sa.Column("method", sa.String(10), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=False),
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
        sa.Column("user_id", sa.String(255), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_runtime_requests_dep_created",
        "runtime_requests",
        ["deployment_id", "created_at"],
    )
    op.create_index(
        "ix_runtime_requests_deployment_id", "runtime_requests", ["deployment_id"]
    )

    # ── 8. runtime_secrets ────────────────────────────────────────────────────

    op.create_table(
        "runtime_secrets",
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
            sa.ForeignKey("deployments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("key_name", sa.String(255), nullable=False),
        sa.Column("encrypted_value", sa.Text(), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("last_rotated_at", sa.DateTime(timezone=True), nullable=True),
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
            "deployment_id",
            "key_name",
            name="uq_runtime_secrets_dep_key",
        ),
    )
    op.create_index(
        "ix_runtime_secrets_deployment_id", "runtime_secrets", ["deployment_id"]
    )
    op.execute("""
        CREATE TRIGGER update_runtime_secrets_updated_at
        BEFORE UPDATE ON runtime_secrets
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 9. usage_records ─────────────────────────────────────────────────────

    op.create_table(
        "usage_records",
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
            sa.ForeignKey("deployments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "total_requests",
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
            "runtime_hours",
            sa.Float(),
            nullable=False,
            server_default=sa.text("0.0"),
        ),
        sa.Column(
            "is_billed",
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
        "ix_usage_records_deployment_id", "usage_records", ["deployment_id"]
    )
    op.create_index("ix_usage_records_project_id", "usage_records", ["project_id"])
    op.create_index("ix_usage_records_period_start", "usage_records", ["period_start"])
    op.execute("""
        CREATE TRIGGER update_usage_records_updated_at
        BEFORE UPDATE ON usage_records
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── 10. runtime_scaling_events (immutable) ────────────────────────────────

    op.create_table(
        "runtime_scaling_events",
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
            sa.ForeignKey("deployments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("from_replicas", sa.Integer(), nullable=False),
        sa.Column("to_replicas", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(255), nullable=False),
        sa.Column(
            "triggered_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_runtime_scaling_events_deployment_id",
        "runtime_scaling_events",
        ["deployment_id"],
    )
    op.create_index(
        "ix_runtime_scaling_events_created_at",
        "runtime_scaling_events",
        ["created_at"],
    )


def downgrade() -> None:
    # Drop in reverse dependency order

    # 10. runtime_scaling_events
    op.drop_index(
        "ix_runtime_scaling_events_created_at", table_name="runtime_scaling_events"
    )
    op.drop_index(
        "ix_runtime_scaling_events_deployment_id",
        table_name="runtime_scaling_events",
    )
    op.drop_table("runtime_scaling_events")

    # 9. usage_records
    op.execute(
        "DROP TRIGGER IF EXISTS update_usage_records_updated_at ON usage_records"
    )
    op.drop_index("ix_usage_records_period_start", table_name="usage_records")
    op.drop_index("ix_usage_records_project_id", table_name="usage_records")
    op.drop_index("ix_usage_records_deployment_id", table_name="usage_records")
    op.drop_table("usage_records")

    # 8. runtime_secrets
    op.execute(
        "DROP TRIGGER IF EXISTS update_runtime_secrets_updated_at ON runtime_secrets"
    )
    op.drop_index("ix_runtime_secrets_deployment_id", table_name="runtime_secrets")
    op.drop_table("runtime_secrets")

    # 7. runtime_requests
    op.drop_index(
        "ix_runtime_requests_deployment_id", table_name="runtime_requests"
    )
    op.drop_index("ix_runtime_requests_dep_created", table_name="runtime_requests")
    op.drop_table("runtime_requests")

    # 6. runtime_metrics
    op.drop_index("ix_runtime_metrics_timestamp", table_name="runtime_metrics")
    op.drop_index("ix_runtime_metrics_deployment_id", table_name="runtime_metrics")
    op.drop_table("runtime_metrics")

    # 5. runtime_instances
    op.execute(
        "DROP TRIGGER IF EXISTS update_runtime_instances_updated_at "
        "ON runtime_instances"
    )
    op.drop_index(
        "ix_runtime_instances_deployment_id", table_name="runtime_instances"
    )
    op.drop_table("runtime_instances")

    # 4. deployment_logs
    op.drop_index("ix_deployment_logs_dep_level", table_name="deployment_logs")
    op.drop_index("ix_deployment_logs_dep_created", table_name="deployment_logs")
    op.drop_table("deployment_logs")

    # 3. deployment_versions
    op.execute(
        "DROP TRIGGER IF EXISTS update_deployment_versions_updated_at "
        "ON deployment_versions"
    )
    op.drop_index(
        "ix_deployment_versions_is_current", table_name="deployment_versions"
    )
    op.drop_index("ix_deployment_versions_version", table_name="deployment_versions")
    op.drop_index(
        "ix_deployment_versions_deployment_id", table_name="deployment_versions"
    )
    op.drop_table("deployment_versions")

    # Drop self-referencing FK before dropping deployment_builds
    op.drop_constraint(
        "fk_deployments_current_build_id", "deployments", type_="foreignkey"
    )

    # 2. deployment_builds
    op.execute(
        "DROP TRIGGER IF EXISTS update_deployment_builds_updated_at "
        "ON deployment_builds"
    )
    op.drop_index("ix_deployment_builds_status", table_name="deployment_builds")
    op.drop_index(
        "ix_deployment_builds_deployment_id", table_name="deployment_builds"
    )
    op.drop_table("deployment_builds")

    # 1. deployments
    op.execute(
        "DROP TRIGGER IF EXISTS update_deployments_updated_at ON deployments"
    )
    op.execute("DROP INDEX IF EXISTS ix_deployments_agent_manifest_gin")
    op.execute("DROP INDEX IF EXISTS ix_deployments_env_vars_gin")
    op.drop_index("ix_deployments_created_at", table_name="deployments")
    op.drop_index("ix_deployments_slug", table_name="deployments")
    op.drop_index("ix_deployments_status", table_name="deployments")
    op.drop_index("ix_deployments_repository_id", table_name="deployments")
    op.drop_index("ix_deployments_project_id", table_name="deployments")
    op.drop_table("deployments")

    # Drop enum types in reverse creation order
    sa.Enum(name="deployment_tier_enum").drop(op.get_bind())
    sa.Enum(name="build_status_enum").drop(op.get_bind())
    sa.Enum(name="deployment_status_enum").drop(op.get_bind())
