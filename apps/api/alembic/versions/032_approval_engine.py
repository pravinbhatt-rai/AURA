"""Human Approval Engine — 13 tables

Revision ID: 032
Revises: 031
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "032"
down_revision: Union[str, None] = "031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Rename old enterprise approval tables to avoid conflicts ──────────────
    op.execute("ALTER TABLE IF EXISTS approval_requests RENAME TO enterprise_approval_requests")
    op.execute("ALTER TABLE IF EXISTS approval_steps RENAME TO enterprise_approval_steps")
    # ── Rename associated indexes ─────────────────────────────────────────────
    op.execute("ALTER INDEX IF EXISTS ix_approval_requests_org RENAME TO ix_ent_approval_requests_org")
    op.execute("ALTER INDEX IF EXISTS ix_approval_requests_status RENAME TO ix_ent_approval_requests_status")
    op.execute("ALTER INDEX IF EXISTS ix_approval_requests_requester RENAME TO ix_ent_approval_requests_requester")
    op.execute("ALTER INDEX IF EXISTS ix_approval_steps_request_id RENAME TO ix_ent_approval_steps_request")

    # ── approval_policies ─────────────────────────────────────────────────────
    op.create_table(
        "approval_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        # category: operational | financial | security | development | enterprise | custom
        sa.Column("category", sa.String(32), nullable=False),
        # trigger_type: action_type | permission_code | risk_level | resource_type
        sa.Column("trigger_type", sa.String(32), nullable=False, server_default="action_type"),
        sa.Column("trigger_value", sa.String(255), nullable=False),
        # e.g. "deploy.production" or "stripe.payment.create" or "critical"
        sa.Column("min_approvers", sa.Integer, nullable=False, server_default="1"),
        sa.Column("required_roles", postgresql.JSONB, nullable=True),
        # ["manager", "security"] — all required, not just any
        sa.Column("required_departments", postgresql.JSONB, nullable=True),
        sa.Column("require_sequential", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("approval_timeout_hours", sa.Float, nullable=False, server_default="24"),
        sa.Column("escalation_delay_hours", sa.Float, nullable=False, server_default="4"),
        sa.Column("auto_deny_on_expire", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("require_evidence", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("require_simulation", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("priority", sa.Integer, nullable=False, server_default="50"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_approval_policies_org", "approval_policies", ["org_id"])
    op.create_index("ix_approval_policies_trigger", "approval_policies", ["trigger_value"])
    op.create_index("ix_approval_policies_category", "approval_policies", ["category"])

    # ── approval_templates ────────────────────────────────────────────────────
    op.create_table(
        "approval_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("action_type", sa.String(128), nullable=False),
        sa.Column("title_template", sa.String(255), nullable=False),
        sa.Column("description_template", sa.Text, nullable=True),
        sa.Column("default_policy_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("evidence_schema", postgresql.JSONB, nullable=True),
        sa.Column("required_context_fields", postgresql.JSONB, nullable=True),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_approval_templates_category", "approval_templates", ["category"])

    # ── approval_requests ─────────────────────────────────────────────────────
    op.create_table(
        "approval_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        # requester
        sa.Column("requester_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("requester_agent_id", sa.String(255), nullable=True),
        sa.Column("requester_name", sa.String(255), nullable=True),
        sa.Column("requester_type", sa.String(32), nullable=False, server_default="user"),
        # user | agent | swarm | system
        # target
        sa.Column("action_type", sa.String(128), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=True),
        sa.Column("resource_id", sa.String(255), nullable=True),
        sa.Column("resource_name", sa.String(255), nullable=True),
        sa.Column("action_payload", postgresql.JSONB, nullable=True),
        # status: pending | approved | denied | expired | cancelled | executed | changes_requested
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        # risk
        sa.Column("risk_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="medium"),
        # policy
        sa.Column("policy_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("template_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("required_approvers", sa.Integer, nullable=False, server_default="1"),
        sa.Column("approvals_received", sa.Integer, nullable=False, server_default="0"),
        sa.Column("denials_received", sa.Integer, nullable=False, server_default="0"),
        # timing
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_approval_requests_org", "approval_requests", ["org_id"])
    op.create_index("ix_approval_requests_status", "approval_requests", ["status"])
    op.create_index("ix_approval_requests_requester_user", "approval_requests", ["requester_user_id"])
    op.create_index("ix_approval_requests_action", "approval_requests", ["action_type"])
    op.create_index("ix_approval_requests_created", "approval_requests", ["created_at"])
    # Partial index for fast inbox queries
    op.execute(
        "CREATE INDEX ix_approval_requests_pending ON approval_requests(org_id, created_at DESC) "
        "WHERE status = 'pending'"
    )

    # ── approval_workflows ────────────────────────────────────────────────────
    op.create_table(
        "approval_workflows",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False,
                  unique=True),
        sa.Column("workflow_type", sa.String(32), nullable=False, server_default="sequential"),
        # sequential | parallel | conditional
        sa.Column("total_steps", sa.Integer, nullable=False, server_default="1"),
        sa.Column("current_step", sa.Integer, nullable=False, server_default="1"),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_approval_workflows_request", "approval_workflows", ["request_id"])

    # ── approval_steps ────────────────────────────────────────────────────────
    op.create_table(
        "approval_steps",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("workflow_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("approval_workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("step_number", sa.Integer, nullable=False),
        sa.Column("step_name", sa.String(255), nullable=True),
        sa.Column("required_role", sa.String(64), nullable=True),
        sa.Column("required_department", sa.String(128), nullable=True),
        sa.Column("approver_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approver_name", sa.String(255), nullable=True),
        # status: pending | approved | denied | skipped | escalated
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("decision", sa.String(32), nullable=True),
        # approve | deny | request_changes
        sa.Column("comment", sa.Text, nullable=True),
        sa.Column("conditions", sa.Text, nullable=True),
        # e.g. "Approved if deployed to staging first"
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_approval_steps_workflow", "approval_steps", ["workflow_id"])
    op.create_index("ix_approval_steps_approver", "approval_steps", ["approver_user_id"])

    # ── approval_decisions ────────────────────────────────────────────────────
    op.create_table(
        "approval_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approver_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approver_name", sa.String(255), nullable=True),
        sa.Column("approver_role", sa.String(64), nullable=True),
        # decision: approve | deny | request_changes | delegate | abstain
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("comment", sa.Text, nullable=True),
        sa.Column("conditions", sa.Text, nullable=True),
        sa.Column("is_final", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_approval_decisions_request", "approval_decisions", ["request_id"])
    op.create_index("ix_approval_decisions_approver", "approval_decisions", ["approver_id"])

    # ── approval_evidence ─────────────────────────────────────────────────────
    op.create_table(
        "approval_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False,
                  unique=True),
        sa.Column("agent_reasoning", sa.Text, nullable=True),
        sa.Column("tool_calls", postgresql.JSONB, nullable=True),
        # [{tool, action, result, timestamp}]
        sa.Column("files_changed", postgresql.JSONB, nullable=True),
        # [{path, additions, deletions, diff_snippet}]
        sa.Column("affected_resources", postgresql.JSONB, nullable=True),
        # [{type, name, impact}]
        sa.Column("risk_analysis", postgresql.JSONB, nullable=True),
        sa.Column("simulation_result", postgresql.JSONB, nullable=True),
        sa.Column("cost_estimate", postgresql.JSONB, nullable=True),
        # {current_usd, delta_usd, period}
        sa.Column("rollback_plan", sa.Text, nullable=True),
        sa.Column("test_results", postgresql.JSONB, nullable=True),
        # [{test, passed, details}]
        sa.Column("swarm_votes", postgresql.JSONB, nullable=True),
        # for swarm approvals: [{agent, vote, confidence, rationale}]
        sa.Column("additional_context", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )

    # ── approval_simulations ──────────────────────────────────────────────────
    op.create_table(
        "approval_simulations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False,
                  unique=True),
        sa.Column("simulation_type", sa.String(64), nullable=False),
        # deployment | trade | database | pr_merge | secret_access | cloud_resource | custom
        sa.Column("success_probability", sa.Float, nullable=True),
        sa.Column("estimated_duration_seconds", sa.Integer, nullable=True),
        sa.Column("downtime_seconds", sa.Integer, nullable=True),
        sa.Column("cost_impact_usd", sa.Float, nullable=True),
        sa.Column("risk_factors", postgresql.JSONB, nullable=True),
        sa.Column("warnings", postgresql.JSONB, nullable=True),
        sa.Column("rollback_feasible", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("rollback_steps", postgresql.JSONB, nullable=True),
        sa.Column("blast_radius", postgresql.JSONB, nullable=True),
        # {users_affected, services_affected, data_at_risk_gb}
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.8"),
        sa.Column("raw_output", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )

    # ── approval_escalations ──────────────────────────────────────────────────
    op.create_table(
        "approval_escalations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_approver_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("to_approver_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("to_approver_role", sa.String(64), nullable=True),
        sa.Column("reason", sa.Text, nullable=True),
        # timeout | manual | no_response | policy
        sa.Column("escalation_type", sa.String(32), nullable=False, server_default="timeout"),
        sa.Column("escalation_level", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_approval_escalations_request", "approval_escalations", ["request_id"])

    # ── approval_notifications ────────────────────────────────────────────────
    op.create_table(
        "approval_notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recipient_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("recipient_email", sa.String(255), nullable=True),
        # channel: email | slack | teams | webhook | in_app
        sa.Column("channel", sa.String(32), nullable=False),
        # notification_type: new_request | reminder | escalation | expiration | completed | denied
        sa.Column("notification_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        # pending | sent | delivered | failed
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_approval_notifications_request", "approval_notifications", ["request_id"])

    # ── approval_audit_logs ───────────────────────────────────────────────────
    op.create_table(
        "approval_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_id", sa.String(255), nullable=True),
        sa.Column("actor_name", sa.String(255), nullable=True),
        sa.Column("actor_type", sa.String(32), nullable=False, server_default="user"),
        # user | agent | system
        sa.Column("event_type", sa.String(64), nullable=False),
        # request_created | decision_made | escalated | executed | expired | cancelled
        sa.Column("event_data", postgresql.JSONB, nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_approval_audit_request", "approval_audit_logs", ["request_id"])
    op.create_index("ix_approval_audit_org", "approval_audit_logs", ["org_id"])
    op.create_index("ix_approval_audit_created", "approval_audit_logs", ["created_at"])

    # ── agent_approval_requests ───────────────────────────────────────────────
    op.create_table(
        "agent_approval_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False,
                  unique=True),
        sa.Column("agent_id", sa.String(255), nullable=False),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("agent_source", sa.String(32), nullable=True),
        sa.Column("sandbox_session_id", sa.String(255), nullable=True),
        sa.Column("permission_code", sa.String(255), nullable=True),
        sa.Column("tool_name", sa.String(128), nullable=True),
        sa.Column("capability", sa.String(255), nullable=True),
        sa.Column("agent_reasoning", sa.Text, nullable=True),
        sa.Column("trust_level", sa.String(16), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )

    # ── swarm_approval_requests ───────────────────────────────────────────────
    op.create_table(
        "swarm_approval_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False,
                  unique=True),
        sa.Column("swarm_id", sa.String(255), nullable=False),
        sa.Column("swarm_name", sa.String(255), nullable=False),
        sa.Column("swarm_goal", sa.Text, nullable=True),
        sa.Column("member_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("votes", postgresql.JSONB, nullable=True),
        # [{agent, vote, confidence, rationale}]
        sa.Column("approve_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("reject_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("abstain_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("consensus_pct", sa.Float, nullable=True),
        sa.Column("swarm_confidence", sa.Float, nullable=True),
        sa.Column("swarm_reasoning", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )


def downgrade() -> None:
    op.drop_table("swarm_approval_requests")
    op.drop_table("agent_approval_requests")
    op.drop_table("approval_audit_logs")
    op.drop_table("approval_notifications")
    op.drop_table("approval_escalations")
    op.drop_table("approval_simulations")
    op.drop_table("approval_evidence")
    op.drop_table("approval_decisions")
    op.drop_table("approval_steps")
    op.drop_table("approval_workflows")
    op.drop_table("approval_requests")
    op.drop_table("approval_templates")
    op.drop_table("approval_policies")
