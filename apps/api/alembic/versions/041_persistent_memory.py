"""Persistent Memory Runtime — Batch 41

Revision ID: 041
Revises: 040
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "041"
down_revision: Union[str, None] = "040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── agent_memories ────────────────────────────────────────────────────────
    op.create_table(
        "agent_memories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_id", sa.String(255), nullable=False),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("memory_type", sa.String(32), nullable=False),
        # short_term | long_term | episodic | working | task | knowledge
        sa.Column("memory_scope", sa.String(32), nullable=False, server_default="private"),
        # private | workspace | swarm | organization
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("entities", postgresql.JSONB, nullable=True),
        # [{name, type, value}]
        sa.Column("keywords", postgresql.JSONB, nullable=True),
        sa.Column("importance_score", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("access_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_accessed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_task_id", sa.String(255), nullable=True),
        sa.Column("ttl_seconds", sa.Integer, nullable=True),
        # null = retain forever
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("is_archived", sa.Boolean, nullable=False, server_default="false"),
        # FTS
        sa.Column("search_vector", postgresql.TSVECTOR, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_agent_memories_agent", "agent_memories", ["agent_id"])
    op.create_index("ix_agent_memories_type", "agent_memories", ["memory_type"])
    op.create_index("ix_agent_memories_workspace", "agent_memories", ["workspace_id"])
    op.create_index("ix_agent_memories_importance", "agent_memories",
                    ["agent_id", "importance_score"], postgresql_where=sa.text("is_archived = false"))
    op.create_index("ix_agent_memories_fts", "agent_memories",
                    ["search_vector"], postgresql_using="gin")
    op.execute("""
        CREATE OR REPLACE FUNCTION agent_memories_fts_update() RETURNS trigger AS $$
        BEGIN
            NEW.search_vector :=
                setweight(to_tsvector('english', coalesce(NEW.title, '')), 'A') ||
                setweight(to_tsvector('english', coalesce(NEW.content, '')), 'B');
            RETURN NEW;
        END $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER agent_memories_fts_trigger
        BEFORE INSERT OR UPDATE OF title, content ON agent_memories
        FOR EACH ROW EXECUTE FUNCTION agent_memories_fts_update();
    """)

    # ── memory_sessions ───────────────────────────────────────────────────────
    op.create_table(
        "memory_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_id", sa.String(255), nullable=False),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("session_id", sa.String(64), nullable=False),
        sa.Column("task_id", sa.String(255), nullable=True),
        sa.Column("context_window", postgresql.JSONB, nullable=True),
        # [{role, content, timestamp}] — current conversation context
        sa.Column("memory_ids_loaded", postgresql.JSONB, nullable=True),
        # IDs of memories loaded into this session
        sa.Column("token_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_memory_sessions_agent", "memory_sessions", ["agent_id"])
    op.create_index("ix_memory_sessions_session", "memory_sessions", ["session_id"])

    # ── memory_access_logs ────────────────────────────────────────────────────
    op.create_table(
        "memory_access_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("memory_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_id", sa.String(255), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        # read | write | update | delete | share
        sa.Column("context", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_memory_access_logs_memory", "memory_access_logs", ["memory_id"])
    op.create_index("ix_memory_access_logs_agent", "memory_access_logs", ["agent_id"])


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS agent_memories_fts_trigger ON agent_memories")
    op.execute("DROP FUNCTION IF EXISTS agent_memories_fts_update()")
    op.drop_table("memory_access_logs")
    op.drop_table("memory_sessions")
    op.drop_table("agent_memories")
