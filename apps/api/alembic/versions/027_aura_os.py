"""Aura OS — Agent Operating System Layer — 10 tables

Revision ID: 027
Revises: 026
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "027"
down_revision: Union[str, None] = "026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── os_resources ──────────────────────────────────────────────────────────
    # Every entity in Aura is a Resource. This is the central OS registry.
    op.create_table(
        "os_resources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("kind", sa.String(64), nullable=False),
        # kind: agent | workflow | deployment | memory | tool | swarm |
        #       knowledge | workspace | policy | task | process | event | runtime
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("namespace", sa.String(128), nullable=False, server_default="default"),
        sa.Column("version", sa.String(32), nullable=False, server_default="1.0.0"),
        # status: pending | active | paused | terminated | failed | unknown
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_id", sa.String(255), nullable=True),  # FK to actual entity
        sa.Column("source_table", sa.String(128), nullable=True),
        sa.Column("labels", postgresql.JSONB, nullable=True),   # k/v labels for selection
        sa.Column("annotations", postgresql.JSONB, nullable=True),
        sa.Column("spec", postgresql.JSONB, nullable=True),     # resource specification
        sa.Column("status_detail", postgresql.JSONB, nullable=True),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=True),  # parent resource
        sa.Column("finalizers", postgresql.JSONB, nullable=True),
        sa.Column("generation", sa.Integer, nullable=False, server_default="1"),
        sa.Column("resource_version", sa.String(64), nullable=True),  # ETag-style
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_os_resources_kind", "os_resources", ["kind"])
    op.create_index("ix_os_resources_namespace", "os_resources", ["namespace"])
    op.create_index("ix_os_resources_status", "os_resources", ["status"])
    op.create_index("ix_os_resources_org_id", "os_resources", ["org_id"])
    op.create_index("ix_os_resources_kind_ns", "os_resources", ["kind", "namespace"])
    # GIN index for label-based selection (like k8s label selectors)
    op.create_index("ix_os_resources_labels", "os_resources", ["labels"], postgresql_using="gin")

    # ── os_tasks ──────────────────────────────────────────────────────────────
    op.create_table(
        "os_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("namespace", sa.String(128), nullable=False, server_default="default"),
        sa.Column("task_type", sa.String(64), nullable=False),
        # status: pending | queued | running | waiting | paused | completed | failed | killed | timeout
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("priority", sa.Integer, nullable=False, server_default="5"),
        sa.Column("input", postgresql.JSONB, nullable=True),
        sa.Column("output", postgresql.JSONB, nullable=True),
        sa.Column("error", sa.Text, nullable=True),
        sa.Column("assigned_agent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("assigned_runtime_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("workflow_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("parent_task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("depends_on", postgresql.JSONB, nullable=True),
        sa.Column("labels", postgresql.JSONB, nullable=True),
        sa.Column("scheduling_mode", sa.String(32), nullable=False, server_default="priority"),
        sa.Column("max_retries", sa.Integer, nullable=False, server_default="3"),
        sa.Column("retry_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("timeout_seconds", sa.Integer, nullable=True),
        sa.Column("estimated_tokens", sa.Integer, nullable=True),
        sa.Column("actual_tokens", sa.Integer, nullable=True),
        sa.Column("cost_usd", sa.Float, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_os_tasks_status", "os_tasks", ["status"])
    op.create_index("ix_os_tasks_priority", "os_tasks", ["priority"])
    op.create_index("ix_os_tasks_resource_id", "os_tasks", ["resource_id"])
    op.create_index("ix_os_tasks_workflow_run_id", "os_tasks", ["workflow_run_id"])
    # Partial index: active queue
    op.execute(
        "CREATE INDEX ix_os_tasks_active_queue ON os_tasks(priority DESC, created_at ASC) "
        "WHERE status IN ('pending', 'queued')"
    )

    # ── os_processes ──────────────────────────────────────────────────────────
    op.create_table(
        "os_processes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("pid", sa.String(64), nullable=False, unique=True),  # human-readable PID
        sa.Column("agent_resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("framework", sa.String(64), nullable=True),
        # state: created | queued | running | waiting | paused | completed | failed | killed
        sa.Column("state", sa.String(32), nullable=False, server_default="created"),
        sa.Column("previous_state", sa.String(32), nullable=True),
        sa.Column("runtime_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("cpu_ms", sa.Integer, nullable=True),
        sa.Column("memory_mb", sa.Float, nullable=True),
        sa.Column("tokens_used", sa.Integer, nullable=True),
        sa.Column("tool_calls", sa.Integer, nullable=False, server_default="0"),
        sa.Column("exit_code", sa.Integer, nullable=True),   # 0=success, non-zero=error
        sa.Column("exit_reason", sa.Text, nullable=True),
        sa.Column("signals", postgresql.JSONB, nullable=True),  # OS signals sent to process
        sa.Column("env", postgresql.JSONB, nullable=True),       # process environment
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_os_processes_state", "os_processes", ["state"])
    op.create_index("ix_os_processes_agent_resource", "os_processes", ["agent_resource_id"])

    # ── os_events ─────────────────────────────────────────────────────────────
    op.create_table(
        "os_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("event_type", sa.String(128), nullable=False),
        sa.Column("source_kind", sa.String(64), nullable=False),
        sa.Column("source_id", sa.String(255), nullable=False),
        sa.Column("source_name", sa.String(255), nullable=True),
        sa.Column("namespace", sa.String(128), nullable=False, server_default="default"),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payload", postgresql.JSONB, nullable=True),
        sa.Column("severity", sa.String(16), nullable=False, server_default="info"),
        # severity: debug | info | warning | error | critical
        sa.Column("correlation_id", sa.String(255), nullable=True),  # trace ID
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_os_events_type", "os_events", ["event_type"])
    op.create_index("ix_os_events_source", "os_events", ["source_kind", "source_id"])
    op.create_index("ix_os_events_created_at", "os_events", ["created_at"])
    op.create_index("ix_os_events_correlation", "os_events", ["correlation_id"])
    op.create_index("ix_os_events_namespace", "os_events", ["namespace"])

    # ── os_scheduler ─────────────────────────────────────────────────────────
    op.create_table(
        "os_scheduler",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scheduling_mode", sa.String(32), nullable=False),
        sa.Column("selected_agent_id", sa.String(255), nullable=True),
        sa.Column("selected_runtime_id", sa.String(255), nullable=True),
        sa.Column("decision_reason", sa.Text, nullable=True),
        sa.Column("score", sa.Float, nullable=True),
        sa.Column("alternatives_considered", sa.Integer, nullable=False, server_default="0"),
        sa.Column("queue_wait_ms", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── os_runtime ────────────────────────────────────────────────────────────
    op.create_table(
        "os_runtime",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("runtime_type", sa.String(64), nullable=False),
        # runtime_type: docker | kubernetes | serverless | local | wasm | custom
        sa.Column("status", sa.String(32), nullable=False, server_default="available"),
        sa.Column("capacity_cpu", sa.Float, nullable=True),
        sa.Column("capacity_memory_mb", sa.Integer, nullable=True),
        sa.Column("used_cpu", sa.Float, nullable=False, server_default="0"),
        sa.Column("used_memory_mb", sa.Integer, nullable=False, server_default="0"),
        sa.Column("active_processes", sa.Integer, nullable=False, server_default="0"),
        sa.Column("supported_frameworks", postgresql.JSONB, nullable=True),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("region", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── os_memory_routes ──────────────────────────────────────────────────────
    op.create_table(
        "os_memory_routes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("namespace", sa.String(128), nullable=False),
        sa.Column("memory_type", sa.String(64), nullable=False),
        # memory_type: short_term | long_term | workspace | organization | swarm | repository | agent | decision | procedural
        sa.Column("backend", sa.String(64), nullable=False),
        # backend: redis | qdrant | postgres | in_memory | chroma | neo4j
        sa.Column("read_priority", sa.Integer, nullable=False, server_default="5"),
        sa.Column("write_enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("ttl_seconds", sa.Integer, nullable=True),
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_os_memory_routes_namespace", "os_memory_routes", ["namespace"])
    op.create_index("ix_os_memory_routes_type", "os_memory_routes", ["memory_type"])

    # ── os_resource_graph ─────────────────────────────────────────────────────
    op.create_table(
        "os_resource_graph",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("from_resource_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("to_resource_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("edge_type", sa.String(64), nullable=False),
        # edge_type: owns | uses | depends_on | produces | triggers | monitors | routes_to
        sa.Column("weight", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("properties", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_os_resource_graph_from", "os_resource_graph", ["from_resource_id"])
    op.create_index("ix_os_resource_graph_to", "os_resource_graph", ["to_resource_id"])
    op.create_index("ix_os_resource_graph_edge_type", "os_resource_graph", ["edge_type"])

    # ── os_state_snapshots ────────────────────────────────────────────────────
    op.create_table(
        "os_state_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("resource_kind", sa.String(64), nullable=False),
        sa.Column("snapshot_type", sa.String(32), nullable=False, server_default="checkpoint"),
        # snapshot_type: checkpoint | recovery | fork | final
        sa.Column("state_data", postgresql.JSONB, nullable=False),
        sa.Column("checksum", sa.String(64), nullable=True),
        sa.Column("is_recoverable", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("correlation_id", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_os_state_snapshots_resource", "os_state_snapshots", ["resource_id"])

    # ── os_workflow_runs ──────────────────────────────────────────────────────
    op.create_table(
        "os_workflow_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("workflow_resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("workflow_name", sa.String(255), nullable=False),
        sa.Column("namespace", sa.String(128), nullable=False, server_default="default"),
        sa.Column("run_number", sa.Integer, nullable=False, server_default="1"),
        # status: pending | running | paused | completed | failed | cancelled | timeout
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("trigger", sa.String(64), nullable=False, server_default="manual"),
        sa.Column("input", postgresql.JSONB, nullable=True),
        sa.Column("output", postgresql.JSONB, nullable=True),
        sa.Column("error", sa.Text, nullable=True),
        sa.Column("task_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("completed_tasks", sa.Integer, nullable=False, server_default="0"),
        sa.Column("failed_tasks", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_cost_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("total_ms", sa.Integer, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_os_workflow_runs_resource", "os_workflow_runs", ["workflow_resource_id"])
    op.create_index("ix_os_workflow_runs_status", "os_workflow_runs", ["status"])


def downgrade() -> None:
    op.drop_table("os_workflow_runs")
    op.drop_table("os_state_snapshots")
    op.drop_table("os_resource_graph")
    op.drop_table("os_memory_routes")
    op.drop_table("os_runtime")
    op.drop_table("os_scheduler")
    op.drop_table("os_events")
    op.drop_table("os_processes")
    op.drop_table("os_tasks")
    op.drop_table("os_resources")
