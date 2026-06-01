"""Shared Workspace Memory System

Revision ID: 015
Revises: 014
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "015"
down_revision: Union[str, None] = "014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Enums ──────────────────────────────────────────────────────────────────

    op.execute("""
        CREATE TYPE memory_type_enum AS ENUM (
            'knowledge', 'task', 'decision', 'goal', 'document',
            'conversation', 'artifact', 'agent_observation', 'entity', 'fact'
        )
    """)

    op.execute("""
        CREATE TYPE memory_status_enum AS ENUM (
            'active', 'archived', 'draft', 'superseded', 'deleted'
        )
    """)

    op.execute("""
        CREATE TYPE edge_type_enum AS ENUM (
            'references', 'depends_on', 'created_by', 'related_to',
            'mentions', 'derived_from', 'assigned_to', 'part_of',
            'contradicts', 'supports', 'precedes', 'follows',
            'owns', 'tagged_with'
        )
    """)

    op.execute("""
        CREATE TYPE task_status_enum AS ENUM (
            'backlog', 'todo', 'in_progress', 'blocked', 'done',
            'cancelled', 'delegated'
        )
    """)

    op.execute("""
        CREATE TYPE goal_status_enum AS ENUM (
            'active', 'paused', 'achieved', 'abandoned', 'superseded'
        )
    """)

    op.execute("""
        CREATE TYPE workspace_role_enum AS ENUM (
            'owner', 'admin', 'member', 'viewer', 'agent'
        )
    """)

    op.execute("""
        CREATE TYPE memory_event_type_enum AS ENUM (
            'created', 'updated', 'read', 'linked', 'archived',
            'deleted', 'versioned', 'queried', 'exported'
        )
    """)

    # ── workspaces ─────────────────────────────────────────────────────────────
    # Top-level container — the "shared brain" unit

    op.create_table(
        "workspaces",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False, unique=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("workspace_type", sa.String(64), nullable=True),  # clinic | startup | team | personal
        sa.Column("industry", sa.String(128), nullable=True),

        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_public", sa.Boolean, nullable=False, server_default="false"),

        # Memory stats (updated via triggers/background)
        sa.Column("total_memory_objects", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_entities", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_relationships", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_agents", sa.Integer, nullable=False, server_default="0"),

        sa.Column("extra_data", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workspaces_project_id", "workspaces", ["project_id"])
    op.create_index("ix_workspaces_slug", "workspaces", ["slug"])

    # ── workspace_members ──────────────────────────────────────────────────────

    op.create_table(
        "workspace_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("agent_address", sa.String(512), nullable=True),  # agent://... for agent members
        sa.Column("role", postgresql.ENUM(name="workspace_role_enum", create_type=False), nullable=False, server_default="member"),
        sa.Column("can_read", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("can_write", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("can_admin", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_workspace_user"),
    )
    op.create_index("ix_workspace_members_workspace_id", "workspace_members", ["workspace_id"])

    # ── workspace_memory ───────────────────────────────────────────────────────
    # The core polymorphic memory table. ALL memory objects live here.

    op.create_table(
        "workspace_memory",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by_agent", sa.String(512), nullable=True),   # agent://... address
        sa.Column("created_by_user", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        # Identity
        sa.Column("memory_type", postgresql.ENUM(name="memory_type_enum", create_type=False), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("slug", sa.String(512), nullable=True),
        sa.Column("status", postgresql.ENUM(name="memory_status_enum", create_type=False), nullable=False, server_default="active"),

        # Content
        sa.Column("content", postgresql.JSONB, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("body", sa.Text, nullable=True),               # freeform text content
        sa.Column("summary", sa.Text, nullable=True),            # auto-generated summary
        sa.Column("tags", postgresql.JSONB, nullable=True),      # ["clinic", "patient", ...]
        sa.Column("extra_data", postgresql.JSONB, nullable=True),

        # Confidence & quality
        sa.Column("confidence", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("quality_score", sa.Float, nullable=True),
        sa.Column("importance", sa.Integer, nullable=False, server_default="5"),  # 1-10

        # Traceability
        sa.Column("trace_id", sa.String(128), nullable=True),
        sa.Column("source_type", sa.String(64), nullable=True),  # agent_inference | user_input | import | derived
        sa.Column("source_ref", sa.String(512), nullable=True),  # original source URL/ID

        # Versioning
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspace_memory.id", ondelete="SET NULL"), nullable=True),

        # Access control
        sa.Column("is_private", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("access_level", sa.String(32), nullable=False, server_default="workspace"),  # workspace | owner | agents | public

        # Full-text search vector (populated by trigger or background)
        sa.Column("search_vector", postgresql.TSVECTOR, nullable=True),

        # Lifecycle
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workspace_memory_workspace_id", "workspace_memory", ["workspace_id"])
    op.create_index("ix_workspace_memory_type", "workspace_memory", ["memory_type"])
    op.create_index("ix_workspace_memory_status", "workspace_memory", ["status"])
    op.create_index("ix_workspace_memory_created_by", "workspace_memory", ["created_by_agent"])
    op.create_index("ix_workspace_memory_created_at", "workspace_memory", ["created_at"])
    op.create_index("ix_workspace_memory_importance", "workspace_memory", ["importance"])
    op.create_index("ix_workspace_memory_fts", "workspace_memory", ["search_vector"], postgresql_using="gin")
    op.create_index("ix_workspace_memory_tags", "workspace_memory", ["tags"], postgresql_using="gin")

    # Full-text search trigger
    op.execute("""
        CREATE OR REPLACE FUNCTION workspace_memory_fts_update()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.search_vector :=
                setweight(to_tsvector('english', coalesce(NEW.title, '')), 'A') ||
                setweight(to_tsvector('english', coalesce(NEW.summary, '')), 'B') ||
                setweight(to_tsvector('english', coalesce(NEW.body, '')), 'C');
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER workspace_memory_fts_trigger
        BEFORE INSERT OR UPDATE OF title, summary, body
        ON workspace_memory
        FOR EACH ROW EXECUTE FUNCTION workspace_memory_fts_update();
    """)

    # ── workspace_entities ─────────────────────────────────────────────────────
    # Named entities: people, places, things, concepts, events

    op.create_table(
        "workspace_entities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspace_memory.id", ondelete="CASCADE"), nullable=False),

        sa.Column("entity_type", sa.String(64), nullable=False),   # person | place | org | event | product | concept
        sa.Column("name", sa.String(512), nullable=False),
        sa.Column("canonical_name", sa.String(512), nullable=True),
        sa.Column("aliases", postgresql.JSONB, nullable=True),      # ["Dr. Smith", "Dr. John Smith"]
        sa.Column("attributes", postgresql.JSONB, nullable=True),   # {"specialty": "cardiology", "phone": "..."}
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("confidence", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("occurrence_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),

        sa.UniqueConstraint("workspace_id", "entity_type", "canonical_name", name="uq_workspace_entity"),
    )
    op.create_index("ix_workspace_entities_workspace_id", "workspace_entities", ["workspace_id"])
    op.create_index("ix_workspace_entities_type", "workspace_entities", ["entity_type"])
    op.create_index("ix_workspace_entities_name", "workspace_entities", ["name"])

    # ── workspace_relationships ────────────────────────────────────────────────
    # The memory graph edges

    op.create_table(
        "workspace_relationships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),

        # Graph edge
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),      # any memory object
        sa.Column("source_type", sa.String(64), nullable=False),                    # memory | entity | task | etc.
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_type", sa.String(64), nullable=False),
        sa.Column("edge_type", postgresql.ENUM(name="edge_type_enum", create_type=False), nullable=False),

        sa.Column("label", sa.String(255), nullable=True),
        sa.Column("weight", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),
        sa.Column("created_by_agent", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),

        sa.UniqueConstraint("workspace_id", "source_id", "target_id", "edge_type", name="uq_workspace_relationship"),
    )
    op.create_index("ix_workspace_rels_workspace_id", "workspace_relationships", ["workspace_id"])
    op.create_index("ix_workspace_rels_source_id", "workspace_relationships", ["source_id"])
    op.create_index("ix_workspace_rels_target_id", "workspace_relationships", ["target_id"])
    op.create_index("ix_workspace_rels_edge_type", "workspace_relationships", ["edge_type"])

    # ── workspace_tasks ────────────────────────────────────────────────────────

    op.create_table(
        "workspace_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspace_memory.id", ondelete="CASCADE"), nullable=False),

        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("status", postgresql.ENUM(name="task_status_enum", create_type=False), nullable=False, server_default="todo"),
        sa.Column("priority", sa.Integer, nullable=False, server_default="5"),  # 1-10

        sa.Column("assigned_to_agent", sa.String(512), nullable=True),
        sa.Column("assigned_to_user", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by_agent", sa.String(512), nullable=True),

        sa.Column("input_data", postgresql.JSONB, nullable=True),
        sa.Column("output_data", postgresql.JSONB, nullable=True),
        sa.Column("depends_on", postgresql.JSONB, nullable=True),   # [task_id, ...]
        sa.Column("tags", postgresql.JSONB, nullable=True),

        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workspace_tasks_workspace_id", "workspace_tasks", ["workspace_id"])
    op.create_index("ix_workspace_tasks_status", "workspace_tasks", ["status"])
    op.create_index("ix_workspace_tasks_assigned_to_agent", "workspace_tasks", ["assigned_to_agent"])

    # ── workspace_goals ────────────────────────────────────────────────────────

    op.create_table(
        "workspace_goals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspace_memory.id", ondelete="CASCADE"), nullable=False),

        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("goal_type", sa.String(64), nullable=False, server_default="workspace"),  # workspace | agent | user
        sa.Column("owner_agent", sa.String(512), nullable=True),
        sa.Column("status", postgresql.ENUM(name="goal_status_enum", create_type=False), nullable=False, server_default="active"),

        sa.Column("target_metric", sa.String(255), nullable=True),  # "reduce_no_show_rate"
        sa.Column("target_value", sa.Float, nullable=True),
        sa.Column("current_value", sa.Float, nullable=True),
        sa.Column("progress_percent", sa.Float, nullable=True),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),

        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("achieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workspace_goals_workspace_id", "workspace_goals", ["workspace_id"])
    op.create_index("ix_workspace_goals_status", "workspace_goals", ["status"])

    # ── workspace_decisions ────────────────────────────────────────────────────

    op.create_table(
        "workspace_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspace_memory.id", ondelete="CASCADE"), nullable=False),

        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("decision", sa.Text, nullable=False),
        sa.Column("reasoning", sa.Text, nullable=True),
        sa.Column("alternatives_considered", postgresql.JSONB, nullable=True),
        sa.Column("outcome", sa.Text, nullable=True),
        sa.Column("confidence", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("decided_by_agent", sa.String(512), nullable=True),
        sa.Column("decided_by_user", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workspace_decisions_workspace_id", "workspace_decisions", ["workspace_id"])

    # ── workspace_documents ────────────────────────────────────────────────────

    op.create_table(
        "workspace_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspace_memory.id", ondelete="CASCADE"), nullable=False),

        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("doc_type", sa.String(64), nullable=False, server_default="note"),  # note | report | contract | policy | template | manual
        sa.Column("content_text", sa.Text, nullable=True),
        sa.Column("content_structured", postgresql.JSONB, nullable=True),
        sa.Column("file_url", sa.String(1024), nullable=True),
        sa.Column("file_type", sa.String(32), nullable=True),
        sa.Column("file_size_bytes", sa.Integer, nullable=True),
        sa.Column("checksum", sa.String(64), nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_by_agent", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workspace_documents_workspace_id", "workspace_documents", ["workspace_id"])
    op.create_index("ix_workspace_documents_type", "workspace_documents", ["doc_type"])

    # ── workspace_artifacts ────────────────────────────────────────────────────

    op.create_table(
        "workspace_artifacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspace_memory.id", ondelete="CASCADE"), nullable=False),

        sa.Column("artifact_type", sa.String(64), nullable=False),  # code | report | image | prediction | analysis | summary
        sa.Column("name", sa.String(512), nullable=False),
        sa.Column("content", sa.Text, nullable=True),
        sa.Column("content_structured", postgresql.JSONB, nullable=True),
        sa.Column("generator_agent", sa.String(512), nullable=True),
        sa.Column("generator_model", sa.String(255), nullable=True),
        sa.Column("generation_prompt", sa.Text, nullable=True),
        sa.Column("quality_score", sa.Float, nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workspace_artifacts_workspace_id", "workspace_artifacts", ["workspace_id"])
    op.create_index("ix_workspace_artifacts_type", "workspace_artifacts", ["artifact_type"])

    # ── workspace_conversations ────────────────────────────────────────────────

    op.create_table(
        "workspace_conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspace_memory.id", ondelete="CASCADE"), nullable=True),

        sa.Column("conversation_type", sa.String(64), nullable=False, server_default="user_agent"),  # user_agent | agent_agent | user_user
        sa.Column("participants", postgresql.JSONB, nullable=False),  # [{"type": "agent", "address": "..."}, ...]
        sa.Column("messages", postgresql.JSONB, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("summary", sa.Text, nullable=True),
        sa.Column("key_points", postgresql.JSONB, nullable=True),  # extracted key information
        sa.Column("decisions_made", postgresql.JSONB, nullable=True),
        sa.Column("tasks_created", postgresql.JSONB, nullable=True),

        sa.Column("trace_id", sa.String(128), nullable=True),
        sa.Column("message_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_workspace_conversations_workspace_id", "workspace_conversations", ["workspace_id"])
    op.create_index("ix_workspace_conversations_trace_id", "workspace_conversations", ["trace_id"])

    # ── workspace_memory_events ────────────────────────────────────────────────
    # Audit log — every read, write, link, archive

    op.create_table(
        "workspace_memory_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_address", sa.String(512), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", postgresql.ENUM(name="memory_event_type_enum", create_type=False), nullable=False),
        sa.Column("event_data", postgresql.JSONB, nullable=True),
        sa.Column("trace_id", sa.String(128), nullable=True),
        sa.Column("latency_ms", sa.Float, nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_mem_events_workspace_id", "workspace_memory_events", ["workspace_id"])
    op.create_index("ix_mem_events_memory_id", "workspace_memory_events", ["memory_id"])
    op.create_index("ix_mem_events_agent", "workspace_memory_events", ["agent_address"])
    op.create_index("ix_mem_events_occurred_at", "workspace_memory_events", ["occurred_at"])

    # ── workspace_memory_versions ─────────────────────────────────────────────
    # Immutable history — every version of every memory object

    op.create_table(
        "workspace_memory_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspace_memory.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("snapshot", postgresql.JSONB, nullable=False),  # full snapshot of memory at this version
        sa.Column("diff", postgresql.JSONB, nullable=True),       # what changed from previous version
        sa.Column("change_summary", sa.Text, nullable=True),
        sa.Column("changed_by_agent", sa.String(512), nullable=True),
        sa.Column("changed_by_user", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("trace_id", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("memory_id", "version", name="uq_memory_version"),
    )
    op.create_index("ix_mem_versions_memory_id", "workspace_memory_versions", ["memory_id"])
    op.create_index("ix_mem_versions_workspace_id", "workspace_memory_versions", ["workspace_id"])

    # ── workspace_memory_stats ─────────────────────────────────────────────────
    # Learning: track memory utilization

    op.create_table(
        "workspace_memory_stats",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspace_memory.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("read_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("write_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("link_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("agent_access_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_written_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("usefulness_score", sa.Float, nullable=True),   # computed by learning engine
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_mem_stats_workspace_id", "workspace_memory_stats", ["workspace_id"])


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS workspace_memory_fts_trigger ON workspace_memory")
    op.execute("DROP FUNCTION IF EXISTS workspace_memory_fts_update()")

    op.drop_table("workspace_memory_stats")
    op.drop_table("workspace_memory_versions")
    op.drop_table("workspace_memory_events")
    op.drop_table("workspace_conversations")
    op.drop_table("workspace_artifacts")
    op.drop_table("workspace_documents")
    op.drop_table("workspace_decisions")
    op.drop_table("workspace_goals")
    op.drop_table("workspace_tasks")
    op.drop_table("workspace_relationships")
    op.drop_table("workspace_entities")
    op.drop_table("workspace_memory")
    op.drop_table("workspace_members")
    op.drop_table("workspaces")

    op.execute("DROP TYPE IF EXISTS memory_event_type_enum")
    op.execute("DROP TYPE IF EXISTS workspace_role_enum")
    op.execute("DROP TYPE IF EXISTS goal_status_enum")
    op.execute("DROP TYPE IF EXISTS task_status_enum")
    op.execute("DROP TYPE IF EXISTS edge_type_enum")
    op.execute("DROP TYPE IF EXISTS memory_status_enum")
    op.execute("DROP TYPE IF EXISTS memory_type_enum")
