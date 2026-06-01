"""Enterprise Organizations & Multi-Tenant Governance — 19 tables

Revision ID: 026
Revises: 025
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "026"
down_revision: Union[str, None] = "025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── organizations ─────────────────────────────────────────────────────────
    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("logo_url", sa.Text, nullable=True),
        sa.Column("website", sa.Text, nullable=True),
        sa.Column("industry", sa.String(128), nullable=True),
        # plan: free | starter | pro | enterprise | enterprise_plus
        sa.Column("plan", sa.String(32), nullable=False, server_default="free"),
        # status: active | suspended | trial | cancelled
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("member_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("agent_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_members", sa.Integer, nullable=True),
        sa.Column("max_agents", sa.Integer, nullable=True),
        sa.Column("settings", postgresql.JSONB, nullable=True),
        sa.Column("sso_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("sso_provider_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_organizations_slug", "organizations", ["slug"])
    op.create_index("ix_organizations_status", "organizations", ["status"])

    # ── departments ───────────────────────────────────────────────────────────
    op.create_table(
        "departments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("head_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("member_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("budget_usd", sa.Float, nullable=True),
        sa.Column("spent_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_departments_org_id", "departments", ["org_id"])

    # ── teams ─────────────────────────────────────────────────────────────────
    op.create_table(
        "teams",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("lead_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("member_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_private", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_teams_org_id", "teams", ["org_id"])
    op.create_index("ix_teams_department_id", "teams", ["department_id"])

    # ── roles ─────────────────────────────────────────────────────────────────
    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        # null org_id = system-level role
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_custom", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("permissions", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_roles_org_id", "roles", ["org_id"])

    # ── memberships ───────────────────────────────────────────────────────────
    op.create_table(
        "memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("team_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("teams.id", ondelete="SET NULL"), nullable=True),
        sa.Column("role_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False),
        # status: active | invited | suspended | removed
        sa.Column("status", sa.String(32), nullable=False, server_default="invited"),
        sa.Column("invited_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("invite_token", sa.String(255), nullable=True),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_memberships_user_id", "memberships", ["user_id"])
    op.create_index("ix_memberships_org_id", "memberships", ["org_id"])
    op.create_index("ix_memberships_user_org", "memberships", ["user_id", "org_id"], unique=True)

    # ── permissions ───────────────────────────────────────────────────────────
    op.create_table(
        "permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("code", sa.String(128), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("is_dangerous", sa.Boolean, nullable=False, server_default="false"),
    )

    # ── policies ──────────────────────────────────────────────────────────────
    op.create_table(
        "policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        # policy_type: deployment | budget | access | model | secret | swarm | custom
        sa.Column("policy_type", sa.String(64), nullable=False),
        # effect: allow | deny | require_approval | alert
        sa.Column("effect", sa.String(32), nullable=False, server_default="deny"),
        sa.Column("conditions", postgresql.JSONB, nullable=False),
        # conditions: [{field, operator, value}]  e.g. {field: "environment", op: "eq", value: "production"}
        sa.Column("scope", postgresql.JSONB, nullable=True),
        # scope: {departments: [], teams: [], roles: []}
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("priority", sa.Integer, nullable=False, server_default="50"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_policies_org_id", "policies", ["org_id"])
    op.create_index("ix_policies_type_active", "policies", ["policy_type", "is_active"])

    # ── audit_logs ────────────────────────────────────────────────────────────
    op.create_table(
        "enterprise_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_name", sa.String(255), nullable=True),
        sa.Column("action", sa.String(128), nullable=False),
        # resource_type: agent | deployment | policy | secret | member | swarm | budget | marketplace
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(255), nullable=True),
        sa.Column("resource_name", sa.String(255), nullable=True),
        # outcome: success | failure | blocked | pending
        sa.Column("outcome", sa.String(32), nullable=False, server_default="success"),
        sa.Column("reason", sa.Text, nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.Text, nullable=True),
        sa.Column("context", postgresql.JSONB, nullable=True),
        sa.Column("policy_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_ent_audit_org_id", "enterprise_audit_logs", ["org_id"])
    op.create_index("ix_ent_audit_user_id", "enterprise_audit_logs", ["user_id"])
    op.create_index("ix_ent_audit_action", "enterprise_audit_logs", ["action"])
    op.create_index("ix_ent_audit_created_at", "enterprise_audit_logs", ["created_at"])
    # Partial index for recent high-priority audit events
    op.execute(
        "CREATE INDEX ix_ent_audit_failures ON enterprise_audit_logs(org_id, created_at DESC) "
        "WHERE outcome IN ('failure', 'blocked')"
    )

    # ── approval_requests ─────────────────────────────────────────────────────
    op.create_table(
        "enterprise_approval_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requester_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        # request_type: deployment | publish | budget | access | policy | secret_access
        sa.Column("request_type", sa.String(64), nullable=False),
        # status: pending | approved | rejected | cancelled | expired
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("resource_type", sa.String(64), nullable=True),
        sa.Column("resource_id", sa.String(255), nullable=True),
        sa.Column("resource_name", sa.String(255), nullable=True),
        sa.Column("payload", postgresql.JSONB, nullable=True),
        sa.Column("policy_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("required_approvers", sa.Integer, nullable=False, server_default="1"),
        sa.Column("approvals_received", sa.Integer, nullable=False, server_default="0"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_approval_requests_org_id", "enterprise_approval_requests", ["org_id"])
    op.create_index("ix_approval_requests_status", "enterprise_approval_requests", ["status"])
    op.create_index("ix_approval_requests_requester", "enterprise_approval_requests", ["requester_id"])

    # ── approval_steps ────────────────────────────────────────────────────────
    op.create_table(
        "enterprise_approval_steps",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("approver_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approver_role", sa.String(64), nullable=True),
        # decision: approved | rejected | delegated | skipped
        sa.Column("decision", sa.String(32), nullable=True),
        sa.Column("comment", sa.Text, nullable=True),
        sa.Column("step_order", sa.Integer, nullable=False, server_default="1"),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_approval_steps_request_id", "enterprise_approval_steps", ["request_id"])

    # ── budgets ───────────────────────────────────────────────────────────────
    op.create_table(
        "budgets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("team_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        # scope: organization | department | team | project | workspace
        sa.Column("scope", sa.String(32), nullable=False),
        sa.Column("period", sa.String(32), nullable=False, server_default="monthly"),
        sa.Column("limit_usd", sa.Float, nullable=False),
        sa.Column("spent_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("alert_threshold_pct", sa.Float, nullable=False, server_default="80"),
        sa.Column("hard_limit", sa.Boolean, nullable=False, server_default="false"),
        # categories tracked: tokens | models | cloud | runtime | marketplace
        sa.Column("spend_by_category", postgresql.JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_budgets_org_id", "budgets", ["org_id"])

    # ── budget_events ─────────────────────────────────────────────────────────
    op.create_table(
        "budget_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("budget_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("budgets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        # event_type: token_spend | model_spend | cloud_spend | runtime_spend | marketplace_spend | alert
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("amount_usd", sa.Float, nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("resource_id", sa.String(255), nullable=True),
        sa.Column("resource_type", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_budget_events_budget_id", "budget_events", ["budget_id"])
    op.create_index("ix_budget_events_created_at", "budget_events", ["created_at"])

    # ── organization_memories ─────────────────────────────────────────────────
    op.create_table(
        "organization_memories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        # memory_type: policy | document | knowledge | decision | architecture | best_practice
        sa.Column("memory_type", sa.String(64), nullable=False),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("access_level", sa.String(32), nullable=False, server_default="organization"),
        # access_level: public | organization | department | team | restricted
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("search_vector", postgresql.TSVECTOR, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_org_memories_org_id", "organization_memories", ["org_id"])
    op.create_index("ix_org_memories_search", "organization_memories",
                    ["search_vector"], postgresql_using="gin")

    # ── organization_documents ────────────────────────────────────────────────
    op.create_table(
        "organization_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("doc_type", sa.String(64), nullable=False),
        sa.Column("content", sa.Text, nullable=True),
        sa.Column("url", sa.Text, nullable=True),
        sa.Column("version", sa.String(32), nullable=False, server_default="1.0"),
        sa.Column("access_level", sa.String(32), nullable=False, server_default="organization"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_org_documents_org_id", "organization_documents", ["org_id"])

    # ── organization_agents ───────────────────────────────────────────────────
    op.create_table(
        "organization_agents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("team_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("agent_type", sa.String(64), nullable=True),
        sa.Column("framework", sa.String(64), nullable=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("environment", sa.String(32), nullable=False, server_default="development"),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("capabilities", postgresql.JSONB, nullable=True),
        sa.Column("monthly_cost_usd", sa.Float, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_org_agents_org_id", "organization_agents", ["org_id"])

    # ── organization_swarms ───────────────────────────────────────────────────
    op.create_table(
        "organization_swarms",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("swarm_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("swarm_name", sa.String(255), nullable=False),
        sa.Column("visibility", sa.String(32), nullable=False, server_default="team"),
        # visibility: org_wide | department | team | private
        sa.Column("requires_approval", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # ── organization_marketplace ──────────────────────────────────────────────
    op.create_table(
        "organization_marketplace",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("listing_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("listing_name", sa.String(255), nullable=False),
        sa.Column("visibility", sa.String(32), nullable=False, server_default="organization"),
        sa.Column("allowed_departments", postgresql.JSONB, nullable=True),
        sa.Column("allowed_teams", postgresql.JSONB, nullable=True),
        sa.Column("is_approved", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_org_marketplace_org_id", "organization_marketplace", ["org_id"])

    # ── compliance_controls ───────────────────────────────────────────────────
    op.create_table(
        "compliance_controls",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        # framework: soc2 | iso27001 | hipaa | gdpr | pci_dss | custom
        sa.Column("framework", sa.String(64), nullable=False),
        sa.Column("control_id", sa.String(64), nullable=False),
        sa.Column("control_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        # status: not_started | in_progress | implemented | not_applicable
        sa.Column("status", sa.String(32), nullable=False, server_default="not_started"),
        sa.Column("evidence", postgresql.JSONB, nullable=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("due_date", sa.Date, nullable=True),
        sa.Column("last_reviewed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_compliance_controls_org_id", "compliance_controls", ["org_id"])
    op.create_index("ix_compliance_controls_framework", "compliance_controls", ["framework"])

    # ── sso_providers ─────────────────────────────────────────────────────────
    op.create_table(
        "sso_providers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False,
                  unique=True),
        # provider: google | microsoft | okta | onelogin | saml | oidc | custom
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="false"),
        # config stores provider-specific settings (encrypted at application level)
        sa.Column("config", postgresql.JSONB, nullable=True),
        sa.Column("attribute_mapping", postgresql.JSONB, nullable=True),
        # attribute_mapping: {email, first_name, last_name, department, groups}
        sa.Column("auto_provision", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("default_role_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )

    # FTS trigger for organization memories
    op.execute("""
        CREATE OR REPLACE FUNCTION org_memories_search_update() RETURNS trigger AS $$
        BEGIN
            NEW.search_vector :=
                setweight(to_tsvector('english', coalesce(NEW.title, '')), 'A') ||
                setweight(to_tsvector('english', coalesce(NEW.content, '')), 'B');
            RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER org_memories_search_trigger
        BEFORE INSERT OR UPDATE OF title, content
        ON organization_memories
        FOR EACH ROW EXECUTE FUNCTION org_memories_search_update();
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS org_memories_search_trigger ON organization_memories")
    op.execute("DROP FUNCTION IF EXISTS org_memories_search_update()")
    op.drop_table("sso_providers")
    op.drop_table("compliance_controls")
    op.drop_table("organization_marketplace")
    op.drop_table("organization_swarms")
    op.drop_table("organization_agents")
    op.drop_table("organization_documents")
    op.drop_table("organization_memories")
    op.drop_table("budget_events")
    op.drop_table("budgets")
    op.drop_table("enterprise_approval_steps")
    op.drop_table("enterprise_approval_requests")
    op.drop_table("enterprise_audit_logs")
    op.drop_table("policies")
    op.drop_table("permissions")
    op.drop_table("memberships")
    op.drop_table("roles")
    op.drop_table("teams")
    op.drop_table("departments")
    op.drop_table("organizations")
