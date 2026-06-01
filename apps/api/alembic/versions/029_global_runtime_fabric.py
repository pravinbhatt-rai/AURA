"""Aura Global Runtime Fabric — 10 tables

Revision ID: 029
Revises: 028
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "029"
down_revision: Union[str, None] = "028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── fabric_regions ────────────────────────────────────────────────────────
    op.create_table(
        "fabric_regions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        # e.g. us-east-1, eu-west-1, ap-southeast-1
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("geography", sa.String(64), nullable=False),
        # us-east | us-west | europe | asia-pacific | middle-east | india
        sa.Column("cloud_provider", sa.String(32), nullable=False, server_default="cloud_agnostic"),
        sa.Column("endpoint", sa.Text, nullable=True),
        # status: active | degraded | outage | maintenance | disabled
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("is_primary", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("supports_gpu", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("supports_edge", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("compliance_zones", postgresql.JSONB, nullable=True),
        # [{standard: gdpr|hipaa|soc2, enabled: bool}]
        sa.Column("latency_baseline_ms", sa.Integer, nullable=True),
        sa.Column("cost_multiplier", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("max_clusters", sa.Integer, nullable=False, server_default="10"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_fabric_regions_status", "fabric_regions", ["status"])
    op.create_index("ix_fabric_regions_geography", "fabric_regions", ["geography"])

    # ── fabric_clusters ───────────────────────────────────────────────────────
    op.create_table(
        "fabric_clusters",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("region_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("fabric_regions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("cluster_type", sa.String(32), nullable=False, server_default="kubernetes"),
        # kubernetes | edge | gpu | serverless | bare_metal
        sa.Column("k8s_version", sa.String(32), nullable=True),
        sa.Column("api_endpoint", sa.Text, nullable=True),
        # status: provisioning | active | degraded | draining | offline
        sa.Column("status", sa.String(32), nullable=False, server_default="provisioning"),
        sa.Column("node_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_cpu", sa.Float, nullable=True),
        sa.Column("total_memory_gb", sa.Float, nullable=True),
        sa.Column("total_gpu", sa.Integer, nullable=False, server_default="0"),
        sa.Column("used_cpu", sa.Float, nullable=False, server_default="0"),
        sa.Column("used_memory_gb", sa.Float, nullable=False, server_default="0"),
        sa.Column("active_deployments", sa.Integer, nullable=False, server_default="0"),
        sa.Column("active_pods", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_primary", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_edge", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("labels", postgresql.JSONB, nullable=True),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("last_heartbeat", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_fabric_clusters_region", "fabric_clusters", ["region_id"])
    op.create_index("ix_fabric_clusters_status", "fabric_clusters", ["status"])

    # ── fabric_nodes ──────────────────────────────────────────────────────────
    op.create_table(
        "fabric_nodes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("cluster_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("fabric_clusters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("node_type", sa.String(32), nullable=False, server_default="worker"),
        # master | worker | gpu | edge | spot
        sa.Column("instance_type", sa.String(64), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="ready"),
        sa.Column("cpu_cores", sa.Float, nullable=True),
        sa.Column("memory_gb", sa.Float, nullable=True),
        sa.Column("gpu_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("gpu_type", sa.String(64), nullable=True),
        sa.Column("used_cpu", sa.Float, nullable=False, server_default="0"),
        sa.Column("used_memory_gb", sa.Float, nullable=False, server_default="0"),
        sa.Column("pod_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_spot", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("taints", postgresql.JSONB, nullable=True),
        sa.Column("labels", postgresql.JSONB, nullable=True),
        sa.Column("last_heartbeat", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_fabric_nodes_cluster", "fabric_nodes", ["cluster_id"])
    op.create_index("ix_fabric_nodes_status", "fabric_nodes", ["status"])

    # ── fabric_deployments ────────────────────────────────────────────────────
    op.create_table(
        "fabric_deployments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("cluster_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("fabric_clusters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("namespace", sa.String(128), nullable=False, server_default="default"),
        sa.Column("workload_type", sa.String(32), nullable=False, server_default="deployment"),
        # deployment | statefulset | job | cronjob
        sa.Column("strategy", sa.String(32), nullable=False, server_default="rolling"),
        # rolling | blue_green | canary | shadow
        # status: pending | rolling_out | active | degraded | failed | scaling | terminated
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("desired_replicas", sa.Integer, nullable=False, server_default="1"),
        sa.Column("ready_replicas", sa.Integer, nullable=False, server_default="0"),
        sa.Column("image", sa.Text, nullable=True),
        sa.Column("image_tag", sa.String(128), nullable=False, server_default="latest"),
        sa.Column("resources", postgresql.JSONB, nullable=True),
        # {cpu_request, cpu_limit, memory_request, memory_limit, gpu_count}
        sa.Column("env_vars", postgresql.JSONB, nullable=True),
        sa.Column("secrets", postgresql.JSONB, nullable=True),
        sa.Column("labels", postgresql.JSONB, nullable=True),
        sa.Column("annotations", postgresql.JSONB, nullable=True),
        sa.Column("endpoint", sa.Text, nullable=True),
        sa.Column("canary_weight", sa.Integer, nullable=True),
        sa.Column("previous_version", sa.String(128), nullable=True),
        sa.Column("cost_per_hour_usd", sa.Float, nullable=True),
        sa.Column("total_cost_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_fabric_deployments_cluster", "fabric_deployments", ["cluster_id"])
    op.create_index("ix_fabric_deployments_org", "fabric_deployments", ["org_id"])
    op.create_index("ix_fabric_deployments_status", "fabric_deployments", ["status"])

    # ── fabric_routes ─────────────────────────────────────────────────────────
    op.create_table(
        "fabric_routes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("primary_cluster_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("failover_cluster_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("routing_policy", sa.String(32), nullable=False, server_default="latency"),
        # latency | cost | compliance | capacity | region | round_robin
        sa.Column("traffic_splits", postgresql.JSONB, nullable=True),
        # [{cluster_id, weight_pct}] for canary/traffic-split
        sa.Column("health_check_url", sa.Text, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_fabric_routes_agent", "fabric_routes", ["agent_name"])
    op.create_index("ix_fabric_routes_org", "fabric_routes", ["org_id"])

    # ── fabric_scaling ────────────────────────────────────────────────────────
    op.create_table(
        "fabric_scaling",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("fabric_deployments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("min_replicas", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_replicas", sa.Integer, nullable=False, server_default="10"),
        sa.Column("current_replicas", sa.Integer, nullable=False, server_default="1"),
        sa.Column("target_cpu_pct", sa.Integer, nullable=False, server_default="70"),
        sa.Column("target_memory_pct", sa.Integer, nullable=False, server_default="80"),
        sa.Column("target_rps", sa.Integer, nullable=True),
        sa.Column("target_queue_depth", sa.Integer, nullable=True),
        sa.Column("target_token_throughput", sa.Integer, nullable=True),
        sa.Column("scale_down_delay_seconds", sa.Integer, nullable=False, server_default="300"),
        sa.Column("scale_up_cooldown_seconds", sa.Integer, nullable=False, server_default="60"),
        sa.Column("use_spot_for_burst", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("scale_to_zero", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("last_scale_event", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_scale_reason", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── fabric_health ─────────────────────────────────────────────────────────
    op.create_table(
        "fabric_health",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("entity_type", sa.String(32), nullable=False),
        # cluster | node | deployment | region
        sa.Column("entity_id", sa.String(255), nullable=False),
        sa.Column("entity_name", sa.String(255), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("cpu_pct", sa.Float, nullable=True),
        sa.Column("memory_pct", sa.Float, nullable=True),
        sa.Column("disk_pct", sa.Float, nullable=True),
        sa.Column("request_rate", sa.Float, nullable=True),
        sa.Column("error_rate_pct", sa.Float, nullable=True),
        sa.Column("p99_latency_ms", sa.Float, nullable=True),
        sa.Column("availability_pct", sa.Float, nullable=True),
        sa.Column("details", postgresql.JSONB, nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_fabric_health_entity", "fabric_health", ["entity_type", "entity_id"])
    op.create_index("ix_fabric_health_recorded", "fabric_health", ["recorded_at"])

    # ── fabric_failovers ──────────────────────────────────────────────────────
    op.create_table(
        "fabric_failovers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("trigger_entity_type", sa.String(32), nullable=False),
        sa.Column("trigger_entity_id", sa.String(255), nullable=False),
        sa.Column("trigger_entity_name", sa.String(255), nullable=True),
        # trigger_type: region_outage | cluster_failure | node_failure | deployment_crash
        sa.Column("trigger_type", sa.String(64), nullable=False),
        sa.Column("source_cluster_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_cluster_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_region", sa.String(64), nullable=True),
        sa.Column("target_region", sa.String(64), nullable=True),
        sa.Column("deployments_migrated", sa.Integer, nullable=False, server_default="0"),
        # status: initiated | in_progress | complete | failed | rolled_back
        sa.Column("status", sa.String(32), nullable=False, server_default="initiated"),
        sa.Column("rto_seconds", sa.Integer, nullable=True),     # actual recovery time
        sa.Column("rpo_minutes", sa.Integer, nullable=True),     # data loss window
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("initiated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_fabric_failovers_source", "fabric_failovers", ["source_cluster_id"])

    # ── fabric_capacity ───────────────────────────────────────────────────────
    op.create_table(
        "fabric_capacity",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("cluster_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("fabric_clusters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("total_cpu", sa.Float, nullable=False),
        sa.Column("used_cpu", sa.Float, nullable=False),
        sa.Column("total_memory_gb", sa.Float, nullable=False),
        sa.Column("used_memory_gb", sa.Float, nullable=False),
        sa.Column("total_gpu", sa.Integer, nullable=False, server_default="0"),
        sa.Column("used_gpu", sa.Integer, nullable=False, server_default="0"),
        sa.Column("node_count", sa.Integer, nullable=False),
        sa.Column("pod_count", sa.Integer, nullable=False),
        sa.Column("deployment_count", sa.Integer, nullable=False),
        sa.Column("cpu_utilization_pct", sa.Float, nullable=False),
        sa.Column("memory_utilization_pct", sa.Float, nullable=False),
        sa.Column("cost_per_hour_usd", sa.Float, nullable=True),
    )
    op.create_index("ix_fabric_capacity_cluster_ts", "fabric_capacity", ["cluster_id", "timestamp"])

    # ── fabric_registry ───────────────────────────────────────────────────────
    op.create_table(
        "fabric_registry",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("artifact_type", sa.String(32), nullable=False),
        # image | agent | workflow | config | secret_ref
        sa.Column("tag", sa.String(128), nullable=False, server_default="latest"),
        sa.Column("digest", sa.String(128), nullable=True),
        sa.Column("size_mb", sa.Float, nullable=True),
        sa.Column("registry_url", sa.Text, nullable=True),
        sa.Column("is_public", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("scan_status", sa.String(32), nullable=False, server_default="pending"),
        # pending | clean | warnings | critical
        sa.Column("scan_results", postgresql.JSONB, nullable=True),
        sa.Column("vulnerabilities_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_approved", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_fabric_registry_org", "fabric_registry", ["org_id"])
    op.create_index("ix_fabric_registry_type", "fabric_registry", ["artifact_type"])


def downgrade() -> None:
    op.drop_table("fabric_registry")
    op.drop_table("fabric_capacity")
    op.drop_table("fabric_failovers")
    op.drop_table("fabric_health")
    op.drop_table("fabric_scaling")
    op.drop_table("fabric_routes")
    op.drop_table("fabric_deployments")
    op.drop_table("fabric_nodes")
    op.drop_table("fabric_clusters")
    op.drop_table("fabric_regions")
