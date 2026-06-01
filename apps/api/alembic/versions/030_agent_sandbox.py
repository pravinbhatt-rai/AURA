"""Agent Sandbox Engine — 11 tables

Revision ID: 030
Revises: 029
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "030"
down_revision: Union[str, None] = "029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── sandbox_profiles ──────────────────────────────────────────────────────
    op.create_table(
        "sandbox_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        # profile_type: read_only | tool_user | builder | network_agent | trusted
        sa.Column("profile_type", sa.String(32), nullable=False),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        # capabilities: list of allowed capability codes
        sa.Column("allowed_capabilities", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("denied_capabilities", postgresql.JSONB, nullable=False, server_default="[]"),
        # resource limits
        sa.Column("max_memory_mb", sa.Integer, nullable=False, server_default="512"),
        sa.Column("max_cpu_seconds", sa.Integer, nullable=False, server_default="300"),
        sa.Column("max_disk_mb", sa.Integer, nullable=False, server_default="100"),
        sa.Column("max_runtime_seconds", sa.Integer, nullable=False, server_default="120"),
        sa.Column("max_tool_calls", sa.Integer, nullable=False, server_default="50"),
        sa.Column("max_tokens", sa.Integer, nullable=False, server_default="50000"),
        # network policy
        sa.Column("network_mode", sa.String(32), nullable=False, server_default="deny_all"),
        # deny_all | allow_list | api_restricted | unrestricted
        sa.Column("allowed_domains", postgresql.JSONB, nullable=True),
        sa.Column("blocked_domains", postgresql.JSONB, nullable=True),
        # filesystem
        sa.Column("filesystem_mode", sa.String(32), nullable=False, server_default="read_only"),
        # none | read_only | workspace_write | tmp_write | full
        sa.Column("allowed_paths", postgresql.JSONB, nullable=True),
        # risk score assigned to this profile
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="low"),
        # low | medium | high | critical
        sa.Column("requires_approval", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )

    # ── sandbox_policies ──────────────────────────────────────────────────────
    op.create_table(
        "sandbox_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        # policy_type: tool | network | filesystem | secret | resource | import
        sa.Column("policy_type", sa.String(32), nullable=False),
        # effect: allow | deny | require_approval | audit_only
        sa.Column("effect", sa.String(32), nullable=False, server_default="deny"),
        sa.Column("conditions", postgresql.JSONB, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("priority", sa.Integer, nullable=False, server_default="50"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_sandbox_policies_org", "sandbox_policies", ["org_id"])
    op.create_index("ix_sandbox_policies_type", "sandbox_policies", ["policy_type"])

    # ── sandbox_sessions ──────────────────────────────────────────────────────
    op.create_table(
        "sandbox_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("agent_source", sa.String(32), nullable=False, server_default="unknown"),
        # imported | marketplace | generated | composed | user | system
        sa.Column("agent_source_id", sa.String(255), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("profile_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("sandbox_profiles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("profile_name", sa.String(64), nullable=False),
        # status: pending | validating | running | completed | failed | terminated | blocked
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("pid", sa.String(64), nullable=True),
        sa.Column("task_description", sa.Text, nullable=True),
        sa.Column("risk_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="low"),
        # resource usage
        sa.Column("cpu_seconds_used", sa.Float, nullable=False, server_default="0"),
        sa.Column("memory_peak_mb", sa.Float, nullable=False, server_default="0"),
        sa.Column("disk_used_mb", sa.Float, nullable=False, server_default="0"),
        sa.Column("tokens_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("tool_calls_made", sa.Integer, nullable=False, server_default="0"),
        sa.Column("network_requests", sa.Integer, nullable=False, server_default="0"),
        sa.Column("secret_accesses", sa.Integer, nullable=False, server_default="0"),
        sa.Column("violations", sa.Integer, nullable=False, server_default="0"),
        sa.Column("exit_reason", sa.Text, nullable=True),
        sa.Column("output", postgresql.JSONB, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_sandbox_sessions_org", "sandbox_sessions", ["org_id"])
    op.create_index("ix_sandbox_sessions_status", "sandbox_sessions", ["status"])
    op.create_index("ix_sandbox_sessions_agent", "sandbox_sessions", ["agent_name"])

    # ── sandbox_permissions ───────────────────────────────────────────────────
    op.create_table(
        "sandbox_permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("sandbox_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("permission_type", sa.String(64), nullable=False),
        # filesystem_read | filesystem_write | network_call | tool_use | secret_access | shell
        sa.Column("resource", sa.String(255), nullable=True),
        # status: granted | denied | pending_approval | revoked
        sa.Column("status", sa.String(32), nullable=False, server_default="denied"),
        sa.Column("granted_by", sa.String(64), nullable=True),  # policy | human | system
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("usage_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_sandbox_permissions_session", "sandbox_permissions", ["session_id"])

    # ── sandbox_events ────────────────────────────────────────────────────────
    op.create_table(
        "sandbox_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        # event_type: policy_violation | tool_call | network_request | secret_access
        #             filesystem_access | resource_limit | approval_required | terminated
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="info"),
        # info | warning | violation | critical
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("details", postgresql.JSONB, nullable=True),
        sa.Column("was_blocked", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_sandbox_events_session", "sandbox_events", ["session_id"])
    op.create_index("ix_sandbox_events_type", "sandbox_events", ["event_type"])
    op.create_index("ix_sandbox_events_severity", "sandbox_events", ["severity"])
    # Partial index for fast violation lookups
    op.execute(
        "CREATE INDEX ix_sandbox_events_violations ON sandbox_events(session_id, created_at DESC) "
        "WHERE severity IN ('violation', 'critical')"
    )

    # ── sandbox_metrics ───────────────────────────────────────────────────────
    op.create_table(
        "sandbox_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cpu_pct", sa.Float, nullable=True),
        sa.Column("memory_mb", sa.Float, nullable=True),
        sa.Column("disk_mb", sa.Float, nullable=True),
        sa.Column("tokens_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("tool_calls", sa.Integer, nullable=False, server_default="0"),
        sa.Column("network_bytes", sa.Integer, nullable=False, server_default="0"),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_sandbox_metrics_session", "sandbox_metrics", ["session_id"])

    # ── sandbox_risk_reports ──────────────────────────────────────────────────
    op.create_table(
        "sandbox_risk_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("agent_source", sa.String(32), nullable=True),
        sa.Column("agent_source_id", sa.String(255), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("risk_score", sa.Float, nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False),
        sa.Column("recommended_profile", sa.String(64), nullable=False),
        sa.Column("findings", postgresql.JSONB, nullable=False),
        # [{severity, category, description, line, pattern}]
        sa.Column("dangerous_patterns", postgresql.JSONB, nullable=True),
        sa.Column("required_permissions", postgresql.JSONB, nullable=True),
        sa.Column("blocked_patterns", postgresql.JSONB, nullable=True),
        sa.Column("is_safe_to_run", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("requires_human_approval", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("scanned_files", sa.Integer, nullable=False, server_default="0"),
        sa.Column("scanned_lines", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_sandbox_risk_reports_agent", "sandbox_risk_reports", ["agent_name"])
    op.create_index("ix_sandbox_risk_reports_org", "sandbox_risk_reports", ["org_id"])

    # ── sandbox_secret_leases ─────────────────────────────────────────────────
    op.create_table(
        "sandbox_secret_leases",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("secret_name", sa.String(255), nullable=False),
        sa.Column("secret_type", sa.String(64), nullable=False),
        sa.Column("handle", sa.String(255), nullable=False, unique=True),
        # handle = opaque token injected into agent env — NOT the raw secret value
        # status: active | expired | revoked
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("access_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_access_count", sa.Integer, nullable=False, server_default="10"),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.Text, nullable=True),
    )
    op.create_index("ix_sandbox_secret_leases_session", "sandbox_secret_leases", ["session_id"])
    op.create_index("ix_sandbox_secret_leases_handle", "sandbox_secret_leases", ["handle"])

    # ── sandbox_network_policies ──────────────────────────────────────────────
    op.create_table(
        "sandbox_network_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("mode", sa.String(32), nullable=False, server_default="deny_all"),
        sa.Column("allowed_domains", postgresql.JSONB, nullable=True),
        sa.Column("blocked_domains", postgresql.JSONB, nullable=True),
        sa.Column("blocked_cidrs", postgresql.JSONB, nullable=True),
        # always blocked: 169.254.169.254 (metadata), 10.x.x.x (internal)
        sa.Column("allow_internet", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("allow_internal", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )

    # ── sandbox_resource_limits ───────────────────────────────────────────────
    op.create_table(
        "sandbox_resource_limits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("profile_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("max_memory_mb", sa.Integer, nullable=False),
        sa.Column("max_cpu_seconds", sa.Integer, nullable=False),
        sa.Column("max_disk_mb", sa.Integer, nullable=False),
        sa.Column("max_runtime_seconds", sa.Integer, nullable=False),
        sa.Column("max_tool_calls", sa.Integer, nullable=False),
        sa.Column("max_tokens", sa.Integer, nullable=False),
        sa.Column("max_network_requests", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_file_size_mb", sa.Integer, nullable=False, server_default="10"),
        sa.Column("on_exceed", sa.String(32), nullable=False, server_default="terminate"),
        # warn | throttle | terminate
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )

    # ── sandbox_approvals ─────────────────────────────────────────────────────
    op.create_table(
        "sandbox_approvals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("sandbox_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("requester_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approver_id", postgresql.UUID(as_uuid=True), nullable=True),
        # request_type: profile_escalation | secret_access | network_access | filesystem_write
        #               tool_execution | deployment | payment
        sa.Column("request_type", sa.String(64), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("requested_permission", sa.String(255), nullable=True),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="medium"),
        # status: pending | approved | rejected | expired | auto_approved
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("comment", sa.Text, nullable=True),
        sa.Column("auto_expire_seconds", sa.Integer, nullable=False, server_default="300"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_sandbox_approvals_session", "sandbox_approvals", ["session_id"])
    op.create_index("ix_sandbox_approvals_status", "sandbox_approvals", ["status"])


def downgrade() -> None:
    op.drop_table("sandbox_approvals")
    op.drop_table("sandbox_resource_limits")
    op.drop_table("sandbox_network_policies")
    op.drop_table("sandbox_secret_leases")
    op.drop_table("sandbox_risk_reports")
    op.drop_table("sandbox_metrics")
    op.drop_table("sandbox_events")
    op.drop_table("sandbox_permissions")
    op.drop_table("sandbox_sessions")
    op.drop_table("sandbox_policies")
    op.drop_table("sandbox_profiles")
