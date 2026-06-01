"""Tool Permission System — IAM for Agents

Revision ID: 031
Revises: 030
Create Date: 2026-06-01
"""
from __future__ import annotations
from typing import Union
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "031"
down_revision: Union[str, None] = "030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── tool_definitions ──────────────────────────────────────────────────────
    op.create_table(
        "tool_definitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(128), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("category", sa.String(64), nullable=False),
        # search | communication | development | data | cloud | payment | database | automation
        sa.Column("version", sa.String(32), nullable=False, server_default="1.0.0"),
        sa.Column("provider", sa.String(128), nullable=True),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="medium"),
        # low | medium | high | critical
        sa.Column("requires_approval", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("requires_secret", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("secret_names", postgresql.JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("homepage_url", sa.Text, nullable=True),
        sa.Column("docs_url", sa.Text, nullable=True),
        sa.Column("icon", sa.String(64), nullable=True),
        sa.Column("tags", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_tool_definitions_category", "tool_definitions", ["category"])
    op.create_index("ix_tool_definitions_risk", "tool_definitions", ["risk_level"])

    # ── tool_capabilities ─────────────────────────────────────────────────────
    op.create_table(
        "tool_capabilities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("tool_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("tool_definitions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        # e.g. "github.read_repository" — always tool_name.action format
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("permission_code", sa.String(255), nullable=False, unique=True),
        # e.g. "github.repository.read"
        sa.Column("level", sa.String(16), nullable=False, server_default="read"),
        # read | write | execute | admin
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="low"),
        sa.Column("requires_approval", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_destructive", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("example_usage", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_tool_capabilities_tool", "tool_capabilities", ["tool_id"])
    op.create_index("ix_tool_capabilities_code", "tool_capabilities", ["permission_code"])

    # ── permissions ───────────────────────────────────────────────────────────
    op.create_table(
        "tool_permissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("code", sa.String(255), nullable=False, unique=True),
        # e.g. "github.repository.read" or "github.*"
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("namespace", sa.String(64), nullable=False),
        # github | stripe | aws | browser | memory | deployment | etc.
        sa.Column("action", sa.String(64), nullable=False),
        # read | write | execute | admin | create | delete | list
        sa.Column("resource_type", sa.String(64), nullable=True),
        # repository | issue | pr | payment | instance | etc.
        sa.Column("level", sa.Integer, nullable=False, server_default="1"),
        # 1=read, 2=write, 3=execute, 4=admin
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="low"),
        sa.Column("requires_approval", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("tool_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("parent_code", sa.String(255), nullable=True),
        # for wildcard expansion: github.* → parent of all github permissions
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_permissions_namespace", "tool_permissions", ["namespace"])
    op.create_index("ix_permissions_level", "tool_permissions", ["level"])
    op.create_index("ix_permissions_risk", "tool_permissions", ["risk_level"])

    # ── permission_groups ─────────────────────────────────────────────────────
    op.create_table(
        "permission_groups",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(128), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("role", sa.String(32), nullable=True),
        # viewer | developer | operator | manager | admin | owner | custom
        sa.Column("permission_codes", postgresql.JSONB, nullable=False),
        # [permission_code, ...]
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_system", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )

    # ── agent_identities ──────────────────────────────────────────────────────
    op.create_table(
        "agent_identities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("agent_id", sa.String(255), nullable=False, unique=True),
        sa.Column("agent_name", sa.String(255), nullable=False),
        sa.Column("agent_source", sa.String(32), nullable=False, server_default="unknown"),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("workspace_id", sa.String(255), nullable=True),
        sa.Column("trust_level", sa.String(16), nullable=False, server_default="untrusted"),
        # untrusted | low | medium | high | trusted
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("granted_permissions", postgresql.JSONB, nullable=False, server_default="[]"),
        # [permission_code, ...]
        sa.Column("denied_permissions", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("scopes", postgresql.JSONB, nullable=True),
        # [{permission, scope_type, scope_value}]
        sa.Column("capabilities", postgresql.JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("last_active", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_agent_identities_org", "agent_identities", ["org_id"])

    # ── permission_requests ───────────────────────────────────────────────────
    op.create_table(
        "permission_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("requester_type", sa.String(32), nullable=False),
        # agent | user | system
        sa.Column("requester_id", sa.String(255), nullable=False),
        sa.Column("requester_name", sa.String(255), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("permission_code", sa.String(255), nullable=False),
        sa.Column("resource_scope", sa.String(255), nullable=True),
        # e.g. "repo/frontend" or "org/*"
        sa.Column("reason", sa.Text, nullable=True),
        sa.Column("context", postgresql.JSONB, nullable=True),
        # status: pending | approved | rejected | expired | auto_approved
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_permission_requests_requester", "permission_requests", ["requester_id"])
    op.create_index("ix_permission_requests_status", "permission_requests", ["status"])
    op.create_index("ix_permission_requests_org", "permission_requests", ["org_id"])

    # ── permission_approvals ──────────────────────────────────────────────────
    op.create_table(
        "permission_approvals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("request_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("permission_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("approver_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approver_role", sa.String(32), nullable=True),
        sa.Column("decision", sa.String(16), nullable=False),
        # approved | rejected | delegated
        sa.Column("comment", sa.Text, nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        # if approved, when does the grant expire?
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_permission_approvals_request", "permission_approvals", ["request_id"])

    # ── permission_policies ───────────────────────────────────────────────────
    op.create_table(
        "permission_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("policy_type", sa.String(32), nullable=False),
        # rbac | abac | tool | resource | time_based
        sa.Column("effect", sa.String(16), nullable=False, server_default="deny"),
        # allow | deny | require_approval
        sa.Column("conditions", postgresql.JSONB, nullable=False),
        sa.Column("permission_codes", postgresql.JSONB, nullable=True),
        # specific permissions this policy applies to
        sa.Column("principal_type", sa.String(32), nullable=True),
        # agent | user | role | group
        sa.Column("principal_ids", postgresql.JSONB, nullable=True),
        sa.Column("priority", sa.Integer, nullable=False, server_default="50"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_permission_policies_org", "permission_policies", ["org_id"])
    op.create_index("ix_permission_policies_type", "permission_policies", ["policy_type"])

    # ── permission_audits ─────────────────────────────────────────────────────
    op.create_table(
        "permission_audits",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("requester_type", sa.String(32), nullable=False),
        sa.Column("requester_id", sa.String(255), nullable=False),
        sa.Column("requester_name", sa.String(255), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("permission_code", sa.String(255), nullable=False),
        sa.Column("tool_name", sa.String(128), nullable=True),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("resource_scope", sa.String(255), nullable=True),
        # outcome: allow | deny | approved | revoked | expired
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("policy_applied", sa.String(255), nullable=True),
        sa.Column("risk_level", sa.String(16), nullable=True),
        sa.Column("latency_ms", sa.Float, nullable=True),
        sa.Column("context", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_permission_audits_requester", "permission_audits", ["requester_id"])
    op.create_index("ix_permission_audits_org", "permission_audits", ["org_id"])
    op.create_index("ix_permission_audits_outcome", "permission_audits", ["outcome"])
    op.create_index("ix_permission_audits_created", "permission_audits", ["created_at"])
    op.create_index("ix_permission_audits_tool", "permission_audits", ["tool_name"])

    # ── permission_risk_scores ────────────────────────────────────────────────
    op.create_table(
        "permission_risk_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("permission_code", sa.String(255), nullable=False, unique=True),
        sa.Column("risk_score", sa.Float, nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False),
        sa.Column("factors", postgresql.JSONB, nullable=True),
        # [{factor, weight, description}]
        sa.Column("requires_approval", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("min_role_required", sa.String(32), nullable=True),
        sa.Column("last_updated", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )

    # ── tool_permission_graph ─────────────────────────────────────────────────
    op.create_table(
        "tool_permission_graph",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("tool_name", sa.String(128), nullable=False),
        sa.Column("capability_code", sa.String(255), nullable=False),
        sa.Column("permission_code", sa.String(255), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=True),
        sa.Column("level", sa.String(16), nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False),
        sa.Column("requires_approval", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("usage_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
    )
    op.create_index("ix_tool_perm_graph_tool", "tool_permission_graph", ["tool_name"])
    op.create_index("ix_tool_perm_graph_perm", "tool_permission_graph", ["permission_code"])


def downgrade() -> None:
    op.drop_table("tool_permission_graph")
    op.drop_table("permission_risk_scores")
    op.drop_table("permission_audits")
    op.drop_table("permission_policies")
    op.drop_table("permission_approvals")
    op.drop_table("permission_requests")
    op.drop_table("agent_identities")
    op.drop_table("permission_groups")
    op.drop_table("tool_permissions")
    op.drop_table("tool_capabilities")
    op.drop_table("tool_definitions")
