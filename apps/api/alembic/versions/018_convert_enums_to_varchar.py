"""Convert all custom ENUM columns to VARCHAR — fixes ENUM vs VARCHAR operator errors.

PostgreSQL ENUM columns require explicit casts for all string comparisons and inserts.
Converting to VARCHAR(32/64) maintains all existing values while eliminating type conflicts.
SQLAlchemy String columns work naturally with VARCHAR.

Revision ID: 018
Revises: 017
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "018"
down_revision: Union[str, None] = "017"
branch_labels = None
depends_on = None


def _to_varchar(table: str, column: str, size: int = 32) -> None:
    op.execute(
        f"ALTER TABLE {table} ALTER COLUMN {column} TYPE VARCHAR({size}) "
        f"USING {column}::VARCHAR"
    )


def upgrade() -> None:
    # ── Agent Mesh ─────────────────────────────────────────────────────────────
    _to_varchar("agent_mailboxes", "status")
    _to_varchar("mesh_messages", "message_type")
    _to_varchar("mesh_messages", "status")
    _to_varchar("mesh_messages", "priority")
    _to_varchar("mesh_tasks", "priority")
    _to_varchar("mesh_tasks", "status")
    _to_varchar("agent_heartbeats", "is_healthy", 8)   # bool stored as bool, skip
    _to_varchar("agent_permissions", "permission")

    # ── Agent Runtime ──────────────────────────────────────────────────────────
    _to_varchar("agent_runtimes", "status")
    _to_varchar("runtime_sessions", "status")
    _to_varchar("runtime_executions", "status")
    _to_varchar("runtime_events", "event_type")
    _to_varchar("runtime_capabilities", "capability")

    # ── Capabilities ──────────────────────────────────────────────────────────
    _to_varchar("capability_extraction_runs", "status")
    _to_varchar("repository_workflows", "workflow_type")
    _to_varchar("repository_roles", "role_type")

    # ── Agent Studio ──────────────────────────────────────────────────────────
    _to_varchar("studio_workflows", "status")
    _to_varchar("workflow_executions", "status")
    _to_varchar("workflow_nodes", "node_type")

    # ── Cloud Runtime ──────────────────────────────────────────────────────────
    _to_varchar("cloud_deployments", "status")
    _to_varchar("cloud_images", "build_status")
    _to_varchar("cloud_replicas", "status")
    _to_varchar("cloud_secrets", "secret_type")
    _to_varchar("cloud_autoscaling", "last_direction")

    # ── Workspace Memory ───────────────────────────────────────────────────────
    _to_varchar("workspace_memory", "memory_type")
    _to_varchar("workspace_memory", "status")
    _to_varchar("workspace_tasks", "status")
    _to_varchar("workspace_goals", "status")
    _to_varchar("workspace_memory_events", "event_type")
    _to_varchar("workspace_members", "role")


def downgrade() -> None:
    # Converting back from VARCHAR to ENUM requires knowing all values
    # and re-creating the enum types. Left as no-op intentionally.
    pass
