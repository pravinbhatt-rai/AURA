"""Agent Runtime Engine — runtimes, sessions, executions, events, health

Revision ID: 012
Revises: 011
Create Date: 2026-05-31
"""
from __future__ import annotations

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "012"
down_revision: Union[str, None] = "011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Enums ──────────────────────────────────────────────────────────────────

    op.execute("""
        CREATE TYPE framework_type_enum AS ENUM (
            'langgraph', 'crewai', 'pydantic_ai', 'openai_agents',
            'hermes', 'openhands', 'autogen', 'llama_index',
            'fastapi', 'cli', 'custom'
        )
    """)

    op.execute("""
        CREATE TYPE runtime_status_enum AS ENUM (
            'pending', 'cloning', 'analyzing', 'building',
            'deploying', 'running', 'stopped', 'failed', 'crashed'
        )
    """)

    op.execute("""
        CREATE TYPE execution_status_enum AS ENUM (
            'pending', 'running', 'completed', 'failed', 'timeout', 'cancelled'
        )
    """)

    op.execute("""
        CREATE TYPE runtime_event_type_enum AS ENUM (
            'tool_call', 'model_call', 'memory_read', 'memory_write',
            'agent_start', 'agent_stop', 'error', 'stream_token',
            'state_update', 'handoff'
        )
    """)

    op.execute("""
        CREATE TYPE capability_type_enum AS ENUM (
            'streaming', 'tools', 'memory', 'multi_model', 'multi_agent',
            'async_execution', 'file_access', 'web_access', 'code_execution',
            'human_in_loop', 'structured_output'
        )
    """)

    # ── agent_runtimes ─────────────────────────────────────────────────────────

    op.create_table(
        "agent_runtimes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("repository_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("deployment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("deployments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("github_url", sa.String(500), nullable=True),
        sa.Column("commit_sha", sa.String(40), nullable=True),

        sa.Column("framework", postgresql.ENUM(name="framework_type_enum", create_type=False), nullable=True),
        sa.Column("status", postgresql.ENUM(name="runtime_status_enum", create_type=False), nullable=False, server_default="pending"),

        sa.Column("entrypoint", sa.String(500), nullable=True),
        sa.Column("agent_class", sa.String(255), nullable=True),
        sa.Column("runtime_config", postgresql.JSONB, nullable=True),
        sa.Column("environment_vars", postgresql.JSONB, nullable=True),
        sa.Column("detected_agents", postgresql.JSONB, nullable=True),
        sa.Column("detected_tools", postgresql.JSONB, nullable=True),
        sa.Column("detected_models", postgresql.JSONB, nullable=True),

        sa.Column("container_image", sa.String(500), nullable=True),
        sa.Column("container_id", sa.String(255), nullable=True),
        sa.Column("endpoint_url", sa.String(500), nullable=True),
        sa.Column("port", sa.Integer, nullable=True),

        sa.Column("build_log", sa.Text, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("last_health_check", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_healthy", sa.Boolean, nullable=True),

        sa.Column("total_executions", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_cost_usd", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),

        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_agent_runtimes_project_id", "agent_runtimes", ["project_id"])
    op.create_index("ix_agent_runtimes_status", "agent_runtimes", ["status"])
    op.create_index("ix_agent_runtimes_framework", "agent_runtimes", ["framework"])
    op.create_index("ix_agent_runtimes_repository_id", "agent_runtimes", ["repository_id"])

    # ── runtime_capabilities ───────────────────────────────────────────────────

    op.create_table(
        "runtime_capabilities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("runtime_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("capability", postgresql.ENUM(name="capability_type_enum", create_type=False), nullable=False),
        sa.Column("confidence", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("runtime_id", "capability", name="uq_runtime_capability"),
    )
    op.create_index("ix_runtime_capabilities_runtime_id", "runtime_capabilities", ["runtime_id"])

    # ── runtime_sessions ───────────────────────────────────────────────────────

    op.create_table(
        "runtime_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("runtime_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),

        sa.Column("session_key", sa.String(128), nullable=True, unique=True),
        sa.Column("status", postgresql.ENUM(name="execution_status_enum", create_type=False), nullable=False, server_default="pending"),
        sa.Column("input_data", postgresql.JSONB, nullable=True),
        sa.Column("output_data", postgresql.JSONB, nullable=True),
        sa.Column("state", postgresql.JSONB, nullable=True),

        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Float, nullable=True),
        sa.Column("total_cost_usd", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("total_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text, nullable=True),

        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_runtime_sessions_runtime_id", "runtime_sessions", ["runtime_id"])
    op.create_index("ix_runtime_sessions_status", "runtime_sessions", ["status"])

    # ── runtime_executions ─────────────────────────────────────────────────────

    op.create_table(
        "runtime_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("runtime_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("runtime_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=False),

        sa.Column("trace_id", sa.String(128), nullable=True, index=True),
        sa.Column("status", postgresql.ENUM(name="execution_status_enum", create_type=False), nullable=False, server_default="pending"),
        sa.Column("step_name", sa.String(255), nullable=True),
        sa.Column("step_index", sa.Integer, nullable=False, server_default="0"),

        sa.Column("input_data", postgresql.JSONB, nullable=True),
        sa.Column("output_data", postgresql.JSONB, nullable=True),
        sa.Column("tool_calls", postgresql.JSONB, nullable=True),
        sa.Column("model_calls", postgresql.JSONB, nullable=True),

        sa.Column("input_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("latency_ms", sa.Float, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("error_traceback", sa.Text, nullable=True),

        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_runtime_executions_session_id", "runtime_executions", ["session_id"])
    op.create_index("ix_runtime_executions_runtime_id", "runtime_executions", ["runtime_id"])
    op.create_index("ix_runtime_executions_status", "runtime_executions", ["status"])

    # ── runtime_events ─────────────────────────────────────────────────────────

    op.create_table(
        "runtime_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("execution_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("runtime_executions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("runtime_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("runtime_id", postgresql.UUID(as_uuid=True), nullable=False),

        sa.Column("event_type", postgresql.ENUM(name="runtime_event_type_enum", create_type=False), nullable=False),
        sa.Column("event_name", sa.String(255), nullable=True),
        sa.Column("payload", postgresql.JSONB, nullable=True),

        sa.Column("model_name", sa.String(255), nullable=True),
        sa.Column("tool_name", sa.String(255), nullable=True),
        sa.Column("input_tokens", sa.Integer, nullable=True),
        sa.Column("output_tokens", sa.Integer, nullable=True),
        sa.Column("cost_usd", sa.Float, nullable=True),
        sa.Column("latency_ms", sa.Float, nullable=True),
        sa.Column("is_error", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("error_message", sa.Text, nullable=True),

        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_runtime_events_execution_id", "runtime_events", ["execution_id"])
    op.create_index("ix_runtime_events_session_id", "runtime_events", ["session_id"])
    op.create_index("ix_runtime_events_event_type", "runtime_events", ["event_type"])
    op.create_index("ix_runtime_events_occurred_at", "runtime_events", ["occurred_at"])

    # ── runtime_health ─────────────────────────────────────────────────────────

    op.create_table(
        "runtime_health",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("runtime_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("is_healthy", sa.Boolean, nullable=False),
        sa.Column("response_time_ms", sa.Float, nullable=True),
        sa.Column("status_code", sa.Integer, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_runtime_health_runtime_id", "runtime_health", ["runtime_id"])
    op.create_index("ix_runtime_health_checked_at", "runtime_health", ["checked_at"])

    # ── runtime_artifacts ─────────────────────────────────────────────────────

    op.create_table(
        "runtime_artifacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("runtime_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("artifact_type", sa.String(64), nullable=False),  # dockerfile, requirements, config, build_log
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("content", sa.Text, nullable=True),
        sa.Column("size_bytes", sa.Integer, nullable=True),
        sa.Column("checksum", sa.String(64), nullable=True),
        sa.Column("extra_data", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_runtime_artifacts_runtime_id", "runtime_artifacts", ["runtime_id"])


def downgrade() -> None:
    op.drop_table("runtime_artifacts")
    op.drop_table("runtime_health")
    op.drop_table("runtime_events")
    op.drop_table("runtime_executions")
    op.drop_table("runtime_sessions")
    op.drop_table("runtime_capabilities")
    op.drop_table("agent_runtimes")

    op.execute("DROP TYPE IF EXISTS capability_type_enum")
    op.execute("DROP TYPE IF EXISTS runtime_event_type_enum")
    op.execute("DROP TYPE IF EXISTS execution_status_enum")
    op.execute("DROP TYPE IF EXISTS runtime_status_enum")
    op.execute("DROP TYPE IF EXISTS framework_type_enum")
