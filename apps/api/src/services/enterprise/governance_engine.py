"""
Parts 6, 7, 8, 9, 15, 16, 18, 20:
  Part 6  — AuditLogger (immutable append-only event log)
  Part 7  — ApprovalWorkflowEngine (request → review → approve → execute)
  Part 8  — SecretsGovernance (workspace/org secrets + rotation + expiry)
  Part 9  — BudgetGovernance (token/model/cloud/runtime spend tracking + hard stops)
  Part 15 — ComplianceEngine (SOC2, ISO27001, HIPAA, GDPR control mapping)
  Part 16 — SSOAbstraction (provider-agnostic auth, no hardcoded implementations)
  Part 18 — BillingEngine (org/dept billing, chargeback, usage allocation)
  Part 20 — GlobalGovernanceEngine (unified policy + audit + budget gate)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 6: AUDIT LOGGER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class AuditEvent:
    org_id: str
    user_id: str
    actor_name: str
    action: str
    resource_type: str
    resource_id: str
    resource_name: str
    outcome: str           # success | failure | blocked | pending
    reason: Optional[str] = None
    ip_address: Optional[str] = None
    policy_id: Optional[str] = None
    context: dict = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# Standard action codes for consistent audit trails
AUDIT_ACTIONS = {
    # Agents
    "agent.created":      "Agent created",
    "agent.deployed":     "Agent deployed",
    "agent.deleted":      "Agent deleted",
    "agent.published":    "Agent published to marketplace",
    # Deployments
    "deployment.created": "Deployment created",
    "deployment.deleted": "Deployment deleted",
    "deployment.scaled":  "Deployment scaled",
    # Security
    "secret.accessed":    "Secret accessed",
    "secret.modified":    "Secret modified",
    "secret.rotated":     "Secret rotated",
    # Governance
    "policy.created":     "Policy created",
    "policy.violated":    "Policy violation detected",
    "approval.requested": "Approval requested",
    "approval.granted":   "Approval granted",
    "approval.rejected":  "Approval rejected",
    # Members
    "member.invited":     "Member invited",
    "member.joined":      "Member joined",
    "member.removed":     "Member removed",
    # Budget
    "budget.threshold":   "Budget threshold reached",
    "budget.exceeded":    "Budget limit exceeded",
    "budget.blocked":     "Action blocked by budget",
    # Compliance
    "compliance.export":  "Compliance report exported",
    "data.accessed":      "Sensitive data accessed",
    # Swarms
    "swarm.created":      "Swarm created",
    "swarm.decision":     "Swarm consensus decision made",
}


class AuditLogger:
    """
    Part 6: Builds audit events for DB persistence.
    All writes are append-only — no updates or deletes.
    """

    def build(
        self,
        org_id: str,
        user_id: str,
        actor_name: str,
        action: str,
        resource_type: str,
        resource_id: str = "",
        resource_name: str = "",
        outcome: str = "success",
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        policy_id: Optional[str] = None,
        context: Optional[dict] = None,
    ) -> AuditEvent:
        return AuditEvent(
            org_id=org_id, user_id=user_id, actor_name=actor_name,
            action=action, resource_type=resource_type,
            resource_id=resource_id, resource_name=resource_name,
            outcome=outcome, reason=reason,
            ip_address=ip_address, policy_id=policy_id,
            context=context or {},
        )

    def to_dict(self, event: AuditEvent) -> dict:
        return {
            "org_id": event.org_id,
            "user_id": event.user_id,
            "actor_name": event.actor_name,
            "action": event.action,
            "resource_type": event.resource_type,
            "resource_id": event.resource_id,
            "resource_name": event.resource_name,
            "outcome": event.outcome,
            "reason": event.reason,
            "ip_address": event.ip_address,
            "policy_id": event.policy_id,
            "audit_context": event.context,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# PART 7: APPROVAL WORKFLOW ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ApprovalWorkflow:
    request_id: str
    title: str
    request_type: str
    status: str         # pending | approved | rejected | cancelled | expired
    steps: list[dict]   # [{step_order, approver_role, decision, comment}]
    required_approvers: int
    approvals_received: int
    can_approve: bool   # whether the current user can approve
    next_approver_role: Optional[str]
    message: str


class ApprovalWorkflowEngine:
    """
    Part 7: Manages the approval lifecycle.
    Supports sequential and parallel approval patterns.
    """

    # request_type → required approver role
    APPROVER_ROLE_MAP: dict[str, str] = {
        "deployment":    "manager",
        "publish":       "admin",
        "budget":        "admin",
        "access":        "manager",
        "policy":        "admin",
        "secret_access": "admin",
    }

    def get_required_approver(self, request_type: str) -> str:
        return self.APPROVER_ROLE_MAP.get(request_type, "manager")

    def can_user_approve(self, user_role: str, request: dict) -> bool:
        required = self.get_required_approver(request.get("request_type", ""))
        role_hierarchy = ["viewer", "analyst", "developer", "operator",
                          "manager", "admin", "owner"]
        user_idx = role_hierarchy.index(user_role) if user_role in role_hierarchy else 0
        req_idx = role_hierarchy.index(required) if required in role_hierarchy else 4
        return user_idx >= req_idx

    def build_summary(self, request: dict, steps: list[dict], user_role: str) -> ApprovalWorkflow:
        status = request.get("status", "pending")
        approvals = request.get("approvals_received", 0)
        required = request.get("required_approvers", 1)
        req_type = request.get("request_type", "")
        next_role = self.get_required_approver(req_type)

        messages = {
            "pending":   f"Awaiting approval from {next_role}",
            "approved":  "Approved — action will proceed",
            "rejected":  "Rejected — action will not proceed",
            "cancelled": "Cancelled by requester",
            "expired":   "Approval request expired",
        }

        return ApprovalWorkflow(
            request_id=str(request.get("id", "")),
            title=request.get("title", ""),
            request_type=req_type,
            status=status,
            steps=steps,
            required_approvers=required,
            approvals_received=approvals,
            can_approve=self.can_user_approve(user_role, request),
            next_approver_role=next_role if status == "pending" else None,
            message=messages.get(status, status),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 8: SECRETS GOVERNANCE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SecretPolicy:
    name: str
    scope: str          # workspace | project | organization
    rotation_days: Optional[int]   # None = no rotation required
    expiry_days: Optional[int]     # None = no expiry
    requires_approval: bool
    allowed_roles: list[str]
    audit_access: bool  # log every access


# Standard secret policies per scope
DEFAULT_SECRET_POLICIES: dict[str, SecretPolicy] = {
    "production": SecretPolicy(
        name="Production Secrets Policy",
        scope="organization",
        rotation_days=90,
        expiry_days=365,
        requires_approval=True,
        allowed_roles=["admin", "owner", "operator"],
        audit_access=True,
    ),
    "staging": SecretPolicy(
        name="Staging Secrets Policy",
        scope="project",
        rotation_days=180,
        expiry_days=None,
        requires_approval=False,
        allowed_roles=["admin", "owner", "manager", "developer", "operator"],
        audit_access=True,
    ),
    "development": SecretPolicy(
        name="Development Secrets Policy",
        scope="workspace",
        rotation_days=None,
        expiry_days=None,
        requires_approval=False,
        allowed_roles=["admin", "owner", "manager", "developer"],
        audit_access=False,
    ),
}


class SecretsGovernance:
    """Part 8: Evaluates secret access requests against governance policies."""

    def check_access(self, user_role: str, environment: str) -> tuple[bool, str]:
        policy = DEFAULT_SECRET_POLICIES.get(environment, DEFAULT_SECRET_POLICIES["development"])
        if user_role not in policy.allowed_roles:
            return False, f"Role '{user_role}' cannot access {environment} secrets (allowed: {', '.join(policy.allowed_roles)})"
        if policy.requires_approval:
            return False, f"APPROVAL_REQUIRED: Accessing {environment} secrets requires approval"
        return True, "Access granted"

    def rotation_due(self, last_rotated: Optional[datetime], environment: str) -> bool:
        policy = DEFAULT_SECRET_POLICIES.get(environment, DEFAULT_SECRET_POLICIES["development"])
        if not policy.rotation_days or not last_rotated:
            return False
        days_since = (datetime.now(timezone.utc) - last_rotated).days
        return days_since >= policy.rotation_days


# ═══════════════════════════════════════════════════════════════════════════════
# PART 9: BUDGET GOVERNANCE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class BudgetCheckResult:
    allowed: bool
    budget_id: str
    budget_name: str
    limit_usd: float
    spent_usd: float
    remaining_usd: float
    utilization_pct: float
    is_over_alert: bool
    is_hard_blocked: bool
    message: str


class BudgetGovernance:
    """
    Part 9: Proactive budget controls — checks before every spend event.
    Hard limits block actions; soft limits send alerts.
    """

    SPEND_CATEGORIES = ["tokens", "models", "cloud", "runtime", "marketplace"]

    def check(
        self,
        budget: dict,
        proposed_spend_usd: float,
    ) -> BudgetCheckResult:
        limit = budget.get("limit_usd", 0.0)
        spent = budget.get("spent_usd", 0.0)
        alert_pct = budget.get("alert_threshold_pct", 80.0)
        is_hard = budget.get("hard_limit", False)

        new_spent = spent + proposed_spend_usd
        utilization = round(new_spent / max(limit, 0.001) * 100, 1)
        remaining = max(limit - spent, 0.0)
        over_alert = utilization >= alert_pct
        hard_blocked = is_hard and new_spent > limit

        if hard_blocked:
            message = (
                f"Budget '{budget.get('name')}' hard limit exceeded. "
                f"Remaining: ${remaining:.2f}, proposed: ${proposed_spend_usd:.4f}"
            )
        elif over_alert:
            message = (
                f"Budget alert: {utilization:.0f}% of ${limit:.2f} limit used. "
                f"Remaining: ${remaining:.2f}"
            )
        else:
            message = f"Budget OK: {utilization:.0f}% used, ${remaining:.2f} remaining"

        return BudgetCheckResult(
            allowed=not hard_blocked,
            budget_id=str(budget.get("id", "")),
            budget_name=budget.get("name", ""),
            limit_usd=limit, spent_usd=spent,
            remaining_usd=remaining,
            utilization_pct=utilization,
            is_over_alert=over_alert,
            is_hard_blocked=hard_blocked,
            message=message,
        )

    def breakdown_by_category(self, events: list[dict]) -> dict[str, float]:
        totals: dict[str, float] = {c: 0.0 for c in self.SPEND_CATEGORIES}
        for e in events:
            cat = e.get("event_type", "").replace("_spend", "")
            if cat in totals:
                totals[cat] += e.get("amount_usd", 0.0)
        return totals


# ═══════════════════════════════════════════════════════════════════════════════
# PART 15: COMPLIANCE ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

# Compliance framework control templates
COMPLIANCE_TEMPLATES: dict[str, list[dict]] = {
    "soc2": [
        {"id": "CC1.1", "name": "Security Commitment", "description": "Org commitment to security principles"},
        {"id": "CC2.1", "name": "Communication of Objectives", "description": "Security objectives communicated"},
        {"id": "CC3.1", "name": "Risk Assessment", "description": "Risk identification and assessment process"},
        {"id": "CC6.1", "name": "Logical Access Controls", "description": "Access to assets restricted via RBAC"},
        {"id": "CC6.2", "name": "Authentication Controls", "description": "Multi-factor authentication implemented"},
        {"id": "CC6.3", "name": "Authorization Controls", "description": "Role-based authorization enforced"},
        {"id": "CC7.1", "name": "Security Monitoring", "description": "Audit logs and anomaly detection"},
        {"id": "CC7.2", "name": "Incident Response", "description": "Security incident response procedures"},
        {"id": "CC8.1", "name": "Change Management", "description": "Approval workflows for production changes"},
        {"id": "CC9.1", "name": "Vendor Management", "description": "Third-party risk management"},
    ],
    "hipaa": [
        {"id": "§164.308(a)(1)", "name": "Security Management Process", "description": "Risk analysis and management"},
        {"id": "§164.308(a)(3)", "name": "Workforce Security", "description": "Access authorization procedures"},
        {"id": "§164.308(a)(4)", "name": "Information Access Management", "description": "Access establishment procedures"},
        {"id": "§164.308(a)(5)", "name": "Security Awareness", "description": "Training and awareness programs"},
        {"id": "§164.312(a)(1)", "name": "Access Control", "description": "Unique user ID and emergency access"},
        {"id": "§164.312(b)", "name": "Audit Controls", "description": "Activity review in systems with PHI"},
        {"id": "§164.312(c)(1)", "name": "Integrity", "description": "ePHI not improperly altered or destroyed"},
        {"id": "§164.312(e)(1)", "name": "Transmission Security", "description": "PHI transmission encryption"},
    ],
    "gdpr": [
        {"id": "Art.5", "name": "Data Processing Principles", "description": "Lawfulness, fairness, transparency"},
        {"id": "Art.6", "name": "Lawful Basis", "description": "Consent or legitimate interest documented"},
        {"id": "Art.13", "name": "Privacy Notice", "description": "Data subjects informed at collection"},
        {"id": "Art.17", "name": "Right to Erasure", "description": "Data deletion capability implemented"},
        {"id": "Art.20", "name": "Data Portability", "description": "Export capability for user data"},
        {"id": "Art.25", "name": "Data Protection by Design", "description": "Privacy built into systems"},
        {"id": "Art.30", "name": "Records of Processing", "description": "Activity records maintained"},
        {"id": "Art.32", "name": "Security of Processing", "description": "Technical and org security measures"},
        {"id": "Art.33", "name": "Breach Notification", "description": "72-hour breach notification process"},
    ],
    "iso27001": [
        {"id": "A.5", "name": "Information Security Policies", "description": "Policy framework documented"},
        {"id": "A.6", "name": "Organization of Information Security", "description": "Roles and responsibilities defined"},
        {"id": "A.7", "name": "Human Resource Security", "description": "Screening and training procedures"},
        {"id": "A.8", "name": "Asset Management", "description": "Asset inventory and classification"},
        {"id": "A.9", "name": "Access Control", "description": "Access control policy implemented"},
        {"id": "A.12", "name": "Operations Security", "description": "Documented operating procedures"},
        {"id": "A.16", "name": "Information Security Incident Management", "description": "Incident management process"},
        {"id": "A.18", "name": "Compliance", "description": "Legal and regulatory requirements met"},
    ],
}


@dataclass
class ComplianceReport:
    framework: str
    org_id: str
    total_controls: int
    implemented: int
    in_progress: int
    not_started: int
    not_applicable: int
    compliance_pct: float
    gaps: list[dict]
    export_ready: bool


class ComplianceEngine:
    """Part 15: Tracks compliance controls and generates audit-ready reports."""

    def get_template(self, framework: str) -> list[dict]:
        return COMPLIANCE_TEMPLATES.get(framework, [])

    def generate_report(self, org_id: str, framework: str, controls: list[dict]) -> ComplianceReport:
        total = len(controls)
        by_status: dict[str, int] = {"implemented": 0, "in_progress": 0,
                                      "not_started": 0, "not_applicable": 0}
        gaps: list[dict] = []

        for c in controls:
            status = c.get("status", "not_started")
            by_status[status] = by_status.get(status, 0) + 1
            if status == "not_started":
                gaps.append({"control_id": c.get("control_id"), "name": c.get("control_name"),
                              "priority": "high"})

        applicable = total - by_status["not_applicable"]
        compliance_pct = round(by_status["implemented"] / max(applicable, 1) * 100, 1)

        return ComplianceReport(
            framework=framework, org_id=org_id,
            total_controls=total,
            implemented=by_status["implemented"],
            in_progress=by_status["in_progress"],
            not_started=by_status["not_started"],
            not_applicable=by_status["not_applicable"],
            compliance_pct=compliance_pct,
            gaps=gaps[:10],
            export_ready=compliance_pct >= 80,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 16: SSO ABSTRACTION
# ═══════════════════════════════════════════════════════════════════════════════

# Supported provider types — no hardcoded implementations
SSO_PROVIDERS = {
    "google":    {"display": "Google Workspace", "protocol": "oidc"},
    "microsoft": {"display": "Microsoft Entra ID", "protocol": "oidc"},
    "okta":      {"display": "Okta",              "protocol": "saml"},
    "onelogin":  {"display": "OneLogin",          "protocol": "saml"},
    "saml":      {"display": "Generic SAML 2.0",  "protocol": "saml"},
    "oidc":      {"display": "Generic OIDC",      "protocol": "oidc"},
}

# Default attribute mapping — providers return different field names
DEFAULT_ATTRIBUTE_MAPPINGS: dict[str, dict] = {
    "google":    {"email": "email", "first_name": "given_name", "last_name": "family_name",
                  "department": "department", "groups": "groups"},
    "microsoft": {"email": "email", "first_name": "givenname", "last_name": "surname",
                  "department": "department", "groups": "groups"},
    "okta":      {"email": "email", "first_name": "firstName", "last_name": "lastName",
                  "department": "department", "groups": "groups"},
    "onelogin":  {"email": "email", "first_name": "firstname", "last_name": "lastname",
                  "department": "department", "groups": "memberOf"},
}


class SSOAbstraction:
    """
    Part 16: Provider-agnostic SSO interface.
    Actual provider implementations plugged in via config.
    """

    def get_auth_url(self, provider: str, org_slug: str, redirect_uri: str) -> str:
        """Returns a placeholder auth URL — real implementations inject provider SDKs."""
        return f"/api/v1/enterprise/sso/{org_slug}/{provider}/initiate?redirect={redirect_uri}"

    def map_attributes(self, provider: str, raw_claims: dict,
                       custom_mapping: Optional[dict] = None) -> dict:
        """Map provider-specific claim names to Aura user fields."""
        mapping = custom_mapping or DEFAULT_ATTRIBUTE_MAPPINGS.get(provider, {})
        return {
            "email":      raw_claims.get(mapping.get("email", "email"), ""),
            "first_name": raw_claims.get(mapping.get("first_name", "given_name"), ""),
            "last_name":  raw_claims.get(mapping.get("last_name", "family_name"), ""),
            "department": raw_claims.get(mapping.get("department", "department"), ""),
            "groups":     raw_claims.get(mapping.get("groups", "groups"), []),
        }

    def supported_providers(self) -> list[dict]:
        return [{"id": k, "display": v["display"], "protocol": v["protocol"]}
                for k, v in SSO_PROVIDERS.items()]


# ═══════════════════════════════════════════════════════════════════════════════
# PART 18: BILLING ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class BillingStatement:
    org_id: str
    period: str
    total_spend_usd: float
    by_department: dict[str, float]
    by_category: dict[str, float]
    by_team: dict[str, float]
    top_cost_agents: list[dict]
    trend_pct: float        # vs previous period
    invoice_ready: bool


class BillingEngine:
    """Part 18: Aggregates usage into org/dept billing statements with chargeback."""

    def generate_statement(
        self,
        org_id: str,
        period: str,
        budget_events: list[dict],
        agents: list[dict],
    ) -> BillingStatement:
        total = sum(e.get("amount_usd", 0) for e in budget_events)

        by_dept: dict[str, float] = {}
        by_cat: dict[str, float] = {}
        by_team: dict[str, float] = {}

        for e in budget_events:
            dept = e.get("department_id", "unallocated") or "unallocated"
            by_dept[dept] = by_dept.get(dept, 0) + e.get("amount_usd", 0)
            cat = e.get("event_type", "other").replace("_spend", "")
            by_cat[cat] = by_cat.get(cat, 0) + e.get("amount_usd", 0)

        top_agents = sorted(
            [{"name": a.get("agent_name"), "cost": a.get("monthly_cost_usd", 0)}
             for a in agents if a.get("monthly_cost_usd")],
            key=lambda x: -x["cost"]
        )[:5]

        return BillingStatement(
            org_id=org_id, period=period,
            total_spend_usd=round(total, 4),
            by_department=by_dept, by_category=by_cat, by_team=by_team,
            top_cost_agents=top_agents,
            trend_pct=0.0,  # requires historical data
            invoice_ready=True,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 20: GLOBAL GOVERNANCE ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class GovernanceDecision:
    allowed: bool
    decision: str
    requires_approval: bool
    approval_request_data: Optional[dict]
    audit_event: AuditEvent
    budget_warning: Optional[str]
    policy_id: Optional[str]


class GlobalGovernanceEngine:
    """
    Part 20: Unified governance gate — every significant action passes through this.
    Combines: tenant isolation + RBAC + ABAC + policy + budget + audit.
    """

    def __init__(self):
        from src.services.enterprise.rbac_engine import PolicyEngine, TenantIsolation
        self._policy_engine = PolicyEngine()
        self._isolation = TenantIsolation()
        self._audit = AuditLogger()
        self._budget = BudgetGovernance()
        self._approval = ApprovalWorkflowEngine()

    def gate(
        self,
        ctx,  # TenantContext
        action: str,
        resource_type: str,
        resource_id: str,
        resource_name: str,
        resource_attributes: dict,
        org_policies: list[dict],
        budget: Optional[dict] = None,
        proposed_spend_usd: float = 0.0,
        required_permission: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> GovernanceDecision:
        from src.services.enterprise.rbac_engine import TenantContext

        # 1. Budget check (proactive — before any evaluation)
        budget_warning = None
        if budget and proposed_spend_usd > 0:
            budget_result = self._budget.check(budget, proposed_spend_usd)
            if budget_result.is_hard_blocked:
                audit = self._audit.build(
                    org_id=ctx.org_id, user_id=ctx.user_id, actor_name=getattr(ctx, 'actor_name', ''),
                    action=action, resource_type=resource_type,
                    resource_id=resource_id, resource_name=resource_name,
                    outcome="blocked", reason=budget_result.message,
                    ip_address=ip_address,
                )
                return GovernanceDecision(
                    allowed=False, decision=budget_result.message,
                    requires_approval=False, approval_request_data=None,
                    audit_event=audit, budget_warning=budget_result.message,
                    policy_id=None,
                )
            if budget_result.is_over_alert:
                budget_warning = budget_result.message

        # 2. Policy evaluation (RBAC + ABAC + org policies)
        policy_result = self._policy_engine.evaluate(
            ctx, action, resource_attributes, org_policies, required_permission
        )

        # 3. Build audit event
        outcome = "success" if policy_result.allowed else (
            "pending" if policy_result.requires_approval else "blocked"
        )
        audit = self._audit.build(
            org_id=ctx.org_id, user_id=ctx.user_id,
            actor_name=getattr(ctx, 'actor_name', ctx.user_id),
            action=action, resource_type=resource_type,
            resource_id=resource_id, resource_name=resource_name,
            outcome=outcome, reason=policy_result.decision,
            ip_address=ip_address, policy_id=policy_result.policy_id,
            context={"role": ctx.role, "resource": resource_attributes,
                     "budget_warning": budget_warning},
        )

        # 4. Build approval request if needed
        approval_data = None
        if policy_result.requires_approval:
            approval_data = {
                "title": f"Approval required: {action} on {resource_name}",
                "request_type": resource_type,
                "resource_type": resource_type,
                "resource_id": resource_id,
                "resource_name": resource_name,
                "policy_id": policy_result.approval_policy_id,
                "payload": resource_attributes,
            }

        return GovernanceDecision(
            allowed=policy_result.allowed,
            decision=policy_result.decision,
            requires_approval=policy_result.requires_approval,
            approval_request_data=approval_data,
            audit_event=audit,
            budget_warning=budget_warning,
            policy_id=policy_result.policy_id,
        )
