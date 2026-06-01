"""Copilot data layer — 4 tables for conversational intelligence

Revision ID: 010
Revises: 009
Create Date: 2026-05-31 00:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "010"
down_revision: Union[str, None] = "009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enums ─────────────────────────────────────────────────────────────────

    op.execute(
        "CREATE TYPE message_role_enum AS ENUM ('user', 'assistant', 'system')"
    )
    op.execute(
        "CREATE TYPE intent_type_enum AS ENUM ("
        "'architecture', 'performance', 'cost', 'prompt_quality', "
        "'model', 'tool', 'deployment', 'optimization', 'security', "
        "'memory', 'repository', 'general', 'hallucination')"
    )

    # ── 1. copilot_sessions ───────────────────────────────────────────────────

    op.create_table(
        "copilot_sessions",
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
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "repository_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("repositories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "model_used",
            sa.String(100),
            nullable=False,
            server_default="qwen2.5:3b",
        ),
        sa.Column(
            "message_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "last_message_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "context_snapshot",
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
    op.create_index("ix_copilot_sessions_id", "copilot_sessions", ["id"])
    op.create_index("ix_copilot_sessions_user_id", "copilot_sessions", ["user_id"])
    op.create_index("ix_copilot_sessions_project_id", "copilot_sessions", ["project_id"])
    op.create_index(
        "ix_copilot_sessions_repository_id", "copilot_sessions", ["repository_id"]
    )
    op.create_index("ix_copilot_sessions_created_at", "copilot_sessions", ["created_at"])

    # ── 2. copilot_messages ───────────────────────────────────────────────────

    op.create_table(
        "copilot_messages",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("copilot_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "role",
            postgresql.ENUM(name="message_role_enum", create_type=False),
            nullable=False,
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "intent",
            postgresql.ENUM(name="intent_type_enum", create_type=False),
            nullable=True,
        ),
        sa.Column(
            "evidence",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "context_sources",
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
            "tokens_used",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("model_used", sa.String(100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_copilot_messages_id", "copilot_messages", ["id"])
    op.create_index("ix_copilot_messages_session_id", "copilot_messages", ["session_id"])
    op.create_index("ix_copilot_messages_role", "copilot_messages", ["role"])
    # BRIN index for time-range scans on append-only messages table
    op.execute(
        "CREATE INDEX ix_copilot_messages_created_at_brin "
        "ON copilot_messages USING brin (created_at)"
    )

    # ── 3. copilot_workspace_memory ───────────────────────────────────────────

    op.create_table(
        "copilot_workspace_memory",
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
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("key", sa.String(255), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column(
            "importance",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("5"),
        ),
        sa.Column(
            "source",
            sa.String(50),
            nullable=False,
            server_default="system",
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
            "project_id",
            "user_id",
            "key",
            name="uq_copilot_workspace_memory_project_user_key",
        ),
    )
    op.create_index(
        "ix_copilot_workspace_memory_id", "copilot_workspace_memory", ["id"]
    )
    op.create_index(
        "ix_copilot_workspace_memory_project_id",
        "copilot_workspace_memory",
        ["project_id"],
    )
    op.create_index(
        "ix_copilot_workspace_memory_user_id",
        "copilot_workspace_memory",
        ["user_id"],
    )
    op.create_index(
        "ix_copilot_workspace_memory_key", "copilot_workspace_memory", ["key"]
    )
    op.create_index(
        "ix_copilot_workspace_memory_created_at",
        "copilot_workspace_memory",
        ["created_at"],
    )

    # ── 4. copilot_executive_reports ──────────────────────────────────────────

    op.create_table(
        "copilot_executive_reports",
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
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("report_type", sa.String(50), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("executive_summary", sa.Text(), nullable=False),
        sa.Column(
            "key_findings",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "metrics",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "recommendations",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "generated_by",
            sa.String(50),
            nullable=False,
            server_default="copilot",
        ),
        sa.Column("model_used", sa.String(100), nullable=True),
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
        "ix_copilot_executive_reports_id", "copilot_executive_reports", ["id"]
    )
    op.create_index(
        "ix_copilot_executive_reports_repository_id",
        "copilot_executive_reports",
        ["repository_id"],
    )
    op.create_index(
        "ix_copilot_executive_reports_project_id",
        "copilot_executive_reports",
        ["project_id"],
    )
    op.create_index(
        "ix_copilot_executive_reports_report_type",
        "copilot_executive_reports",
        ["report_type"],
    )
    op.create_index(
        "ix_copilot_executive_reports_created_at",
        "copilot_executive_reports",
        ["created_at"],
    )


def downgrade() -> None:
    # ── Drop tables in reverse FK-safe order ──────────────────────────────────

    op.drop_index(
        "ix_copilot_executive_reports_created_at",
        table_name="copilot_executive_reports",
    )
    op.drop_index(
        "ix_copilot_executive_reports_report_type",
        table_name="copilot_executive_reports",
    )
    op.drop_index(
        "ix_copilot_executive_reports_project_id",
        table_name="copilot_executive_reports",
    )
    op.drop_index(
        "ix_copilot_executive_reports_repository_id",
        table_name="copilot_executive_reports",
    )
    op.drop_index(
        "ix_copilot_executive_reports_id", table_name="copilot_executive_reports"
    )
    op.drop_table("copilot_executive_reports")

    op.drop_index(
        "ix_copilot_workspace_memory_created_at",
        table_name="copilot_workspace_memory",
    )
    op.drop_index(
        "ix_copilot_workspace_memory_key", table_name="copilot_workspace_memory"
    )
    op.drop_index(
        "ix_copilot_workspace_memory_user_id", table_name="copilot_workspace_memory"
    )
    op.drop_index(
        "ix_copilot_workspace_memory_project_id",
        table_name="copilot_workspace_memory",
    )
    op.drop_index(
        "ix_copilot_workspace_memory_id", table_name="copilot_workspace_memory"
    )
    op.drop_table("copilot_workspace_memory")

    op.execute("DROP INDEX IF EXISTS ix_copilot_messages_created_at_brin")
    op.drop_index("ix_copilot_messages_role", table_name="copilot_messages")
    op.drop_index("ix_copilot_messages_session_id", table_name="copilot_messages")
    op.drop_index("ix_copilot_messages_id", table_name="copilot_messages")
    op.drop_table("copilot_messages")

    op.drop_index("ix_copilot_sessions_created_at", table_name="copilot_sessions")
    op.drop_index(
        "ix_copilot_sessions_repository_id", table_name="copilot_sessions"
    )
    op.drop_index("ix_copilot_sessions_project_id", table_name="copilot_sessions")
    op.drop_index("ix_copilot_sessions_user_id", table_name="copilot_sessions")
    op.drop_index("ix_copilot_sessions_id", table_name="copilot_sessions")
    op.drop_table("copilot_sessions")

    # ── Drop enums ────────────────────────────────────────────────────────────
    op.execute("DROP TYPE IF EXISTS intent_type_enum")
    op.execute("DROP TYPE IF EXISTS message_role_enum")
