"""Real Runtime Deployment Platform — cloud runtime infrastructure

Revision ID: 017
Revises: 016
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "017"
down_revision: Union[str, None] = "016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TYPE cloud_deploy_status_enum AS ENUM (
            'pending', 'building', 'pushing', 'provisioning', 'running',
            'paused', 'stopping', 'stopped', 'failed', 'terminated', 'archived'
        )
    """)
    op.execute("""
        CREATE TYPE cloud_replica_status_enum AS ENUM (
            'pending', 'starting', 'running', 'unhealthy', 'stopping', 'stopped', 'failed'
        )
    """)
    op.execute("""
        CREATE TYPE cloud_build_status_enum AS ENUM (
            'pending', 'building', 'succeeded', 'failed', 'cancelled'
        )
    """)
    op.execute("""
        CREATE TYPE cloud_secret_type_enum AS ENUM (
            'api_key', 'database_url', 'oauth_token', 'certificate',
            'env_var', 'file', 'ssh_key', 'custom'
        )
    """)
    op.execute("""
        CREATE TYPE cloud_scaling_direction_enum AS ENUM (
            'scale_up', 'scale_down', 'scale_to_zero', 'stable'
        )
    """)

    # ── cloud_clusters ─────────────────────────────────────────────────────────
    # Compute environments (local Docker, k8s cluster, etc.)

    op.create_table(
        "cloud_clusters",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("cluster_type", sa.String(64), nullable=False, server_default="docker"),  # docker | kubernetes | fargate | cloud_run
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("endpoint", sa.String(512), nullable=True),
        sa.Column("region", sa.String(64), nullable=True),
        sa.Column("phase", sa.String(16), nullable=False, server_default="A"),  # A=local | B=k8s | C=multi-region
        sa.Column("total_cpu_cores", sa.Float, nullable=True),
        sa.Column("total_memory_gb", sa.Float, nullable=True),
        sa.Column("used_cpu_cores", sa.Float, nullable=False, server_default="0"),
        sa.Column("used_memory_gb", sa.Float, nullable=False, server_default="0"),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_cloud_clusters_project_id", "cloud_clusters", ["project_id"])

    # ── cloud_images ───────────────────────────────────────────────────────────
    # Built container images

    op.create_table(
        "cloud_images",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True),

        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("tag", sa.String(128), nullable=False, server_default="latest"),
        sa.Column("full_name", sa.String(512), nullable=True),   # registry/name:tag
        sa.Column("digest", sa.String(128), nullable=True),       # SHA256 image digest
        sa.Column("size_bytes", sa.BigInteger, nullable=True),
        sa.Column("framework", sa.String(64), nullable=True),

        sa.Column("build_status", postgresql.ENUM(name="cloud_build_status_enum", create_type=False), nullable=False, server_default="pending"),
        sa.Column("build_log", sa.Text, nullable=True),
        sa.Column("build_duration_s", sa.Float, nullable=True),
        sa.Column("dockerfile_content", sa.Text, nullable=True),
        sa.Column("build_args", postgresql.JSONB, nullable=True),

        sa.Column("scan_passed", sa.Boolean, nullable=True),
        sa.Column("vulnerabilities", postgresql.JSONB, nullable=True),
        sa.Column("labels", postgresql.JSONB, nullable=True),

        sa.Column("built_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_cloud_images_project_id", "cloud_images", ["project_id"])
    op.create_index("ix_cloud_images_build_status", "cloud_images", ["build_status"])

    # ── cloud_deployments ──────────────────────────────────────────────────────
    # The central deployment record

    op.create_table(
        "cloud_deployments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cluster_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_clusters.id", ondelete="SET NULL"), nullable=True),
        sa.Column("image_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_images.id", ondelete="SET NULL"), nullable=True),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=True, unique=True),
        sa.Column("framework", sa.String(64), nullable=True),
        sa.Column("status", postgresql.ENUM(name="cloud_deploy_status_enum", create_type=False), nullable=False, server_default="pending"),

        # Resource requirements
        sa.Column("cpu_request", sa.Float, nullable=False, server_default="0.25"),   # vCPUs
        sa.Column("cpu_limit", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("memory_request_mb", sa.Integer, nullable=False, server_default="256"),
        sa.Column("memory_limit_mb", sa.Integer, nullable=False, server_default="512"),
        sa.Column("port", sa.Integer, nullable=True),

        # Scaling
        sa.Column("replicas_desired", sa.Integer, nullable=False, server_default="1"),
        sa.Column("replicas_ready", sa.Integer, nullable=False, server_default="0"),
        sa.Column("min_replicas", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_replicas", sa.Integer, nullable=False, server_default="10"),

        # Version control
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("rollout_strategy", sa.String(32), nullable=False, server_default="rolling"),  # rolling | blue_green | canary

        # Environment
        sa.Column("env_vars", postgresql.JSONB, nullable=True),
        sa.Column("entrypoint", sa.String(500), nullable=True),

        # Error tracking
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("last_deployed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_healthy_at", sa.DateTime(timezone=True), nullable=True),

        sa.Column("extra_data", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_cloud_deployments_project_id", "cloud_deployments", ["project_id"])
    op.create_index("ix_cloud_deployments_status", "cloud_deployments", ["status"])
    op.create_index("ix_cloud_deployments_slug", "cloud_deployments", ["slug"])

    # ── cloud_replicas ─────────────────────────────────────────────────────────
    # Individual container instances

    op.create_table(
        "cloud_replicas",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cluster_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_clusters.id", ondelete="SET NULL"), nullable=True),

        sa.Column("replica_index", sa.Integer, nullable=False),
        sa.Column("container_id", sa.String(64), nullable=True),  # Docker container ID
        sa.Column("container_name", sa.String(255), nullable=True),
        sa.Column("status", postgresql.ENUM(name="cloud_replica_status_enum", create_type=False), nullable=False, server_default="pending"),
        sa.Column("host_ip", sa.String(64), nullable=True),
        sa.Column("container_port", sa.Integer, nullable=True),
        sa.Column("host_port", sa.Integer, nullable=True),
        sa.Column("cpu_usage_pct", sa.Float, nullable=True),
        sa.Column("memory_usage_mb", sa.Float, nullable=True),
        sa.Column("restart_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_health_check", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_healthy", sa.Boolean, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_cloud_replicas_deployment_id", "cloud_replicas", ["deployment_id"])
    op.create_index("ix_cloud_replicas_status", "cloud_replicas", ["status"])

    # ── cloud_networking ───────────────────────────────────────────────────────
    # Endpoints, domains, routing

    op.create_table(
        "cloud_networking",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False),

        sa.Column("public_url", sa.String(512), nullable=True),
        sa.Column("internal_url", sa.String(512), nullable=True),
        sa.Column("custom_domain", sa.String(255), nullable=True),
        sa.Column("tls_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("tls_cert_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("port", sa.Integer, nullable=False, server_default="8080"),
        sa.Column("protocol", sa.String(16), nullable=False, server_default="http"),
        sa.Column("rate_limit_rpm", sa.Integer, nullable=True),
        sa.Column("allowed_origins", postgresql.JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("deployment_id", name="uq_cloud_networking_deployment"),
    )
    op.create_index("ix_cloud_networking_deployment_id", "cloud_networking", ["deployment_id"])

    # ── cloud_secrets ──────────────────────────────────────────────────────────
    # Encrypted runtime secrets

    op.create_table(
        "cloud_secrets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        sa.Column("name", sa.String(255), nullable=False),           # env var name, e.g. OPENAI_API_KEY
        sa.Column("secret_type", postgresql.ENUM(name="cloud_secret_type_enum", create_type=False), nullable=False, server_default="api_key"),
        sa.Column("encrypted_value", sa.Text, nullable=False),       # Fernet-encrypted
        sa.Column("value_hint", sa.String(32), nullable=True),       # last 4 chars for display
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("rotate_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accessed_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("project_id", "deployment_id", "name", name="uq_cloud_secret"),
    )
    op.create_index("ix_cloud_secrets_project_id", "cloud_secrets", ["project_id"])
    op.create_index("ix_cloud_secrets_deployment_id", "cloud_secrets", ["deployment_id"])

    # ── cloud_autoscaling ──────────────────────────────────────────────────────

    op.create_table(
        "cloud_autoscaling",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False, unique=True),

        sa.Column("enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("scale_to_zero", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("cpu_target_pct", sa.Float, nullable=False, server_default="70"),
        sa.Column("memory_target_pct", sa.Float, nullable=False, server_default="80"),
        sa.Column("queue_depth_threshold", sa.Integer, nullable=True),
        sa.Column("latency_threshold_ms", sa.Float, nullable=True),
        sa.Column("cooldown_seconds", sa.Integer, nullable=False, server_default="120"),
        sa.Column("idle_timeout_seconds", sa.Integer, nullable=False, server_default="1800"),
        sa.Column("last_scale_event_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_direction", postgresql.ENUM(name="cloud_scaling_direction_enum", create_type=False), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── cloud_events ───────────────────────────────────────────────────────────

    op.create_table(
        "cloud_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),   # deploy | scale | health_check | restart | rollback
        sa.Column("severity", sa.String(16), nullable=False, server_default="info"),  # info | warning | error | critical
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("payload", postgresql.JSONB, nullable=True),
        sa.Column("replica_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_cloud_events_deployment_id", "cloud_events", ["deployment_id"])
    op.create_index("ix_cloud_events_occurred_at", "cloud_events", ["occurred_at"])
    op.create_index("ix_cloud_events_severity", "cloud_events", ["severity"])

    # ── cloud_metrics ──────────────────────────────────────────────────────────

    op.create_table(
        "cloud_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("replica_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metric_name", sa.String(128), nullable=False),   # cpu_pct | memory_mb | req_per_sec | latency_ms | error_rate
        sa.Column("value", sa.Float, nullable=False),
        sa.Column("unit", sa.String(32), nullable=True),
        sa.Column("labels", postgresql.JSONB, nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_cloud_metrics_deployment_id", "cloud_metrics", ["deployment_id"])
    op.create_index("ix_cloud_metrics_name", "cloud_metrics", ["metric_name"])
    op.create_index("ix_cloud_metrics_recorded_at", "cloud_metrics", ["recorded_at"])

    # ── cloud_logs ─────────────────────────────────────────────────────────────

    op.create_table(
        "cloud_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("replica_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("level", sa.String(16), nullable=False, server_default="info"),
        sa.Column("stream", sa.String(8), nullable=False, server_default="stdout"),  # stdout | stderr
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_cloud_logs_deployment_id", "cloud_logs", ["deployment_id"])
    op.create_index("ix_cloud_logs_timestamp", "cloud_logs", ["timestamp"])

    # ── cloud_resource_allocations ─────────────────────────────────────────────

    op.create_table(
        "cloud_resource_allocations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_deployments.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("cluster_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cloud_clusters.id", ondelete="SET NULL"), nullable=True),
        sa.Column("allocated_cpu_cores", sa.Float, nullable=False),
        sa.Column("allocated_memory_mb", sa.Integer, nullable=False),
        sa.Column("allocated_storage_gb", sa.Float, nullable=False, server_default="1"),
        sa.Column("gpu_units", sa.Integer, nullable=False, server_default="0"),
        sa.Column("network_bandwidth_mbps", sa.Integer, nullable=True),
        sa.Column("allocated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("cloud_resource_allocations")
    op.drop_table("cloud_logs")
    op.drop_table("cloud_metrics")
    op.drop_table("cloud_events")
    op.drop_table("cloud_autoscaling")
    op.drop_table("cloud_secrets")
    op.drop_table("cloud_networking")
    op.drop_table("cloud_replicas")
    op.drop_table("cloud_deployments")
    op.drop_table("cloud_images")
    op.drop_table("cloud_clusters")

    op.execute("DROP TYPE IF EXISTS cloud_scaling_direction_enum")
    op.execute("DROP TYPE IF EXISTS cloud_secret_type_enum")
    op.execute("DROP TYPE IF EXISTS cloud_build_status_enum")
    op.execute("DROP TYPE IF EXISTS cloud_replica_status_enum")
    op.execute("DROP TYPE IF EXISTS cloud_deploy_status_enum")
