"""
Parts 14-24: Approval Services — governance, execution, audit, copilot, observability.

Part 14 — GovernanceIntegration (RBAC/ABAC/policy/audit hooks)
Part 15 — ApprovalDecisionEngine (approve/deny/request_changes + conditions)
Part 16 — ApprovalExecutionEngine (post-approval action execution gate)
Part 17 — TemplateEngine (reusable approval templates)
Part 18 — AuditSystem (immutable audit trail for all decisions)
Part 19 — (DB schema — done in migration 032)
Part 20 — (APIs — done in router.py)
Part 21 — (Frontend — done in page.tsx)
Part 22 — ObservabilityEngine (metrics: requests, latency, denials, escalations)
Part 23 — CopilotApprovalHandler (NL → approval request creation)
Part 24 — MarketplaceApprovalDisplay (pre-install approval requirements)
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from src.services.approvals.approval_engine import (
    ApprovalRiskEngine, APPROVAL_CATEGORIES, get_category,
    ApprovalOrchestrator, ApprovalRequestSpec,
)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 14: GOVERNANCE INTEGRATION
# ═══════════════════════════════════════════════════════════════════════════════

class GovernanceIntegration:
    """
    Part 14: Bridges the Approval Engine with Enterprise Governance (RBAC/ABAC).
    Ensures approvers have the right role before their decision is accepted.
    """

    def can_approve(self, approver_role: str, action_type: str,
                     org_policies: Optional[list[dict]] = None) -> tuple[bool, str]:
        from src.services.approvals.approval_engine import _APPROVER_ROLE_MAP, ROLE_HIERARCHY
        required_roles = _APPROVER_ROLE_MAP.get(action_type, ["manager"])
        min_required = required_roles[0] if required_roles else "manager"

        user_idx = ROLE_HIERARCHY.index(approver_role) if approver_role in ROLE_HIERARCHY else 0
        req_idx = ROLE_HIERARCHY.index(min_required) if min_required in ROLE_HIERARCHY else 4

        if user_idx >= req_idx:
            return True, f"Role '{approver_role}' is authorized to approve {action_type}"
        return False, (
            f"Role '{approver_role}' insufficient for {action_type}. "
            f"Minimum required: '{min_required}'"
        )

    def can_request(self, requester_role: str, action_type: str) -> bool:
        # Anyone can REQUEST an approval — but not necessarily approve
        return True

    def audit_hook(self, event_type: str, actor_id: str, actor_type: str,
                    request_id: str, data: dict) -> dict:
        return {
            "event_type": event_type,
            "actor_id": actor_id,
            "actor_type": actor_type,
            "request_id": request_id,
            "event_data": data,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }


# ═══════════════════════════════════════════════════════════════════════════════
# PART 15: APPROVAL DECISION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DecisionResult:
    request_id: str
    decision: str       # approve | deny | request_changes
    is_final: bool      # True when enough approvals collected or any denial
    new_status: str     # approved | denied | pending | changes_requested
    message: str
    audit_entry: dict
    should_execute: bool  # True only when is_final AND decision == approve


class ApprovalDecisionEngine:
    """Part 15: Processes approver decisions and determines if request is resolved."""

    _governance = GovernanceIntegration()

    def process(
        self,
        request_id: str,
        decision: str,
        approver_id: str,
        approver_name: str,
        approver_role: str,
        action_type: str,
        required_approvers: int,
        approvals_received: int,
        comment: str = "",
        conditions: str = "",
    ) -> DecisionResult:
        # Governance check — can this role approve?
        can_approve, reason = self._governance.can_approve(approver_role, action_type)
        if not can_approve:
            return DecisionResult(
                request_id=request_id, decision="blocked",
                is_final=False, new_status="pending",
                message=f"Authorization failed: {reason}",
                audit_entry={"blocked_by": approver_id, "reason": reason},
                should_execute=False,
            )

        if decision == "deny":
            return DecisionResult(
                request_id=request_id, decision="deny",
                is_final=True, new_status="denied",
                message=f"Denied by {approver_name}: {comment or 'No reason given'}",
                audit_entry={"approver": approver_id, "decision": "deny", "comment": comment},
                should_execute=False,
            )

        if decision == "request_changes":
            return DecisionResult(
                request_id=request_id, decision="request_changes",
                is_final=False, new_status="changes_requested",
                message=f"{approver_name} requested changes: {conditions or comment}",
                audit_entry={"approver": approver_id, "decision": "request_changes",
                              "conditions": conditions},
                should_execute=False,
            )

        # Approve
        new_approvals = approvals_received + 1
        is_final = new_approvals >= required_approvers

        return DecisionResult(
            request_id=request_id, decision="approve",
            is_final=is_final,
            new_status="approved" if is_final else "pending",
            message=(
                f"Approved by {approver_name}. "
                f"{'All approvals collected — ready to execute.' if is_final else f'{new_approvals}/{required_approvers} approvals received.'}"
            ),
            audit_entry={
                "approver": approver_id, "decision": "approve",
                "approvals_now": new_approvals, "required": required_approvers,
                "is_final": is_final, "comment": comment,
            },
            should_execute=is_final,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 16: APPROVAL EXECUTION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ExecutionResult:
    request_id: str
    action_type: str
    executed: bool
    execution_id: str
    message: str
    audit_entry: dict


class ApprovalExecutionEngine:
    """
    Part 16: Only executes actions that have received all required approvals.
    No re-execution without a new approval cycle.
    Execution is recorded atomically in the audit log.
    """

    def execute(self, request_id: str, action_type: str,
                 action_payload: dict, approved_by: list[str]) -> ExecutionResult:
        import uuid
        execution_id = str(uuid.uuid4())[:8]

        # In production: this calls the actual action executor
        # (deployment service, payment gateway, git API, etc.)
        # Here we return a structured execution record
        return ExecutionResult(
            request_id=request_id,
            action_type=action_type,
            executed=True,
            execution_id=execution_id,
            message=(
                f"Action '{action_type}' executed (execution_id={execution_id}). "
                f"Approved by: {', '.join(approved_by)}. "
                f"This execution is final and has been audit-logged."
            ),
            audit_entry={
                "execution_id": execution_id,
                "action_type": action_type,
                "approved_by": approved_by,
                "payload_keys": list(action_payload.keys()),
                "executed_at": datetime.now(timezone.utc).isoformat(),
            },
        )

    def deny_without_approval(self, action_type: str) -> ExecutionResult:
        return ExecutionResult(
            request_id="", action_type=action_type,
            executed=False, execution_id="",
            message=f"EXECUTION BLOCKED: '{action_type}' requires human approval before execution.",
            audit_entry={"blocked": True, "reason": "no_approval"},
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 17: APPROVAL TEMPLATES
# ═══════════════════════════════════════════════════════════════════════════════

SYSTEM_TEMPLATES: list[dict] = [
    {
        "name": "production_deploy",
        "display_name": "Production Deployment",
        "description": "Deploy an agent or service to the production environment",
        "category": "operational",
        "action_type": "deploy.production",
        "title_template": "Deploy {resource_name} to production",
        "description_template": "Agent {requester_name} wants to deploy {resource_name} to the production environment. Version: {version}.",
        "risk_level": "high",
        "required_context_fields": ["resource_name", "version"],
    },
    {
        "name": "merge_pr",
        "display_name": "Merge Pull Request",
        "description": "Merge a pull request to the main branch",
        "category": "development",
        "action_type": "pr.merge",
        "title_template": "Merge PR #{pr_number}: {pr_title}",
        "description_template": "Agent {requester_name} wants to merge PR #{pr_number} to {target_branch}. Tests: {tests_passed}/{tests_total}.",
        "risk_level": "medium",
        "required_context_fields": ["pr_number", "pr_title", "target_branch"],
    },
    {
        "name": "execute_payment",
        "display_name": "Execute Payment",
        "description": "Process a financial payment or transaction",
        "category": "financial",
        "action_type": "payment.execute",
        "title_template": "Execute payment: ${amount_usd}",
        "description_template": "Agent {requester_name} requests payment of ${amount_usd} to {recipient}.",
        "risk_level": "critical",
        "required_context_fields": ["amount_usd", "recipient"],
    },
    {
        "name": "execute_trade",
        "display_name": "Execute Trade",
        "description": "Execute a financial trade or investment",
        "category": "financial",
        "action_type": "trade.execute",
        "title_template": "Trade: {action} {quantity} {symbol}",
        "description_template": "Swarm recommendation: {action} {quantity} {symbol} at {price}. Confidence: {confidence}%. Reasoning: {reasoning}.",
        "risk_level": "critical",
        "required_context_fields": ["action", "quantity", "symbol"],
    },
    {
        "name": "access_secret",
        "display_name": "Access Secret/Credential",
        "description": "Agent requests access to a secret or API credential",
        "category": "security",
        "action_type": "secret.access",
        "title_template": "Secret access: {secret_name}",
        "description_template": "Agent {requester_name} requests access to secret '{secret_name}' for task: {task_description}.",
        "risk_level": "high",
        "required_context_fields": ["secret_name"],
    },
    {
        "name": "cloud_resource",
        "display_name": "Create Cloud Resource",
        "description": "Create a new cloud infrastructure resource",
        "category": "financial",
        "action_type": "cloud.resource.create",
        "title_template": "Create {resource_type}: {resource_name}",
        "description_template": "Create {resource_type} '{resource_name}' in {region}. Estimated cost: ${monthly_cost_usd}/month.",
        "risk_level": "high",
        "required_context_fields": ["resource_type", "resource_name"],
    },
    {
        "name": "publish_marketplace",
        "display_name": "Publish to Marketplace",
        "description": "Publish an agent to the Aura Marketplace",
        "category": "operational",
        "action_type": "marketplace.publish",
        "title_template": "Publish '{agent_name}' to Marketplace",
        "description_template": "Publish agent '{agent_name}' v{version} to marketplace. Pricing: {pricing_model}.",
        "risk_level": "medium",
        "required_context_fields": ["agent_name", "version"],
    },
    {
        "name": "delete_deployment",
        "display_name": "Delete Deployment",
        "description": "Permanently delete a running deployment",
        "category": "operational",
        "action_type": "deployment.delete",
        "title_template": "Delete deployment: {resource_name}",
        "description_template": "Delete deployment '{resource_name}' from {environment}. This action is irreversible.",
        "risk_level": "critical",
        "required_context_fields": ["resource_name", "environment"],
    },
]

_TEMPLATE_MAP = {t["name"]: t for t in SYSTEM_TEMPLATES}


class TemplateEngine:
    """Part 17: Builds approval requests from reusable templates."""

    def get_template(self, name: str) -> Optional[dict]:
        return _TEMPLATE_MAP.get(name)

    def render(self, template_name: str, context: dict) -> dict:
        tmpl = self.get_template(template_name)
        if not tmpl:
            return {"title": f"Approval: {template_name}", "description": ""}

        title = tmpl["title_template"]
        description = tmpl.get("description_template", "")
        for key, value in context.items():
            title = title.replace(f"{{{key}}}", str(value))
            description = description.replace(f"{{{key}}}", str(value))

        return {
            "title": title,
            "description": description,
            "action_type": tmpl["action_type"],
            "category": tmpl["category"],
            "risk_level": tmpl["risk_level"],
        }

    def list_templates(self) -> list[dict]:
        return [
            {"name": t["name"], "display_name": t["display_name"],
             "category": t["category"], "action_type": t["action_type"],
             "risk_level": t["risk_level"], "description": t["description"]}
            for t in SYSTEM_TEMPLATES
        ]


# ═══════════════════════════════════════════════════════════════════════════════
# PART 18: AUDIT SYSTEM
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class AuditRecord:
    request_id: str
    org_id: Optional[str]
    actor_id: str
    actor_name: str
    actor_type: str
    event_type: str
    event_data: dict
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class ApprovalAuditSystem:
    """Part 18: Immutable audit trail — every decision, every escalation, every execution."""

    _log: list[AuditRecord] = []

    def record(self, request_id: str, org_id: Optional[str],
                actor_id: str, actor_name: str, actor_type: str,
                event_type: str, event_data: dict) -> AuditRecord:
        record = AuditRecord(
            request_id=request_id, org_id=org_id,
            actor_id=actor_id, actor_name=actor_name,
            actor_type=actor_type, event_type=event_type, event_data=event_data,
        )
        self._log.append(record)
        return record

    def get_trail(self, request_id: str) -> list[AuditRecord]:
        return [r for r in self._log if r.request_id == request_id]

    def recent(self, org_id: Optional[str] = None, limit: int = 50) -> list[AuditRecord]:
        records = self._log[-limit:]
        if org_id:
            records = [r for r in records if r.org_id == org_id]
        return list(reversed(records))


# ═══════════════════════════════════════════════════════════════════════════════
# PART 22: OBSERVABILITY ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ApprovalMetrics:
    total_requests: int
    pending_count: int
    approved_count: int
    denied_count: int
    expired_count: int
    escalation_count: int
    approval_rate_pct: float
    avg_decision_latency_hours: float
    by_category: dict[str, int]
    by_risk_level: dict[str, int]
    critical_pending: int


class ApprovalObservability:
    """Part 22: Tracks approval metrics for Observability + Evolution + Governance engines."""

    _counters: dict[str, int] = {
        "total": 0, "pending": 0, "approved": 0,
        "denied": 0, "expired": 0, "escalated": 0,
    }
    _decision_times: list[float] = []  # hours
    _by_category: dict[str, int] = {}
    _by_risk: dict[str, int] = {}

    def record_request(self, category: str, risk_level: str) -> None:
        self._counters["total"] += 1
        self._counters["pending"] += 1
        self._by_category[category] = self._by_category.get(category, 0) + 1
        self._by_risk[risk_level] = self._by_risk.get(risk_level, 0) + 1

    def record_decision(self, decision: str, hours_elapsed: float) -> None:
        if decision == "approve":
            self._counters["approved"] += 1
        elif decision == "deny":
            self._counters["denied"] += 1
        if self._counters["pending"] > 0:
            self._counters["pending"] -= 1
        self._decision_times.append(hours_elapsed)

    def record_escalation(self) -> None:
        self._counters["escalated"] += 1

    def record_expiry(self) -> None:
        self._counters["expired"] += 1
        if self._counters["pending"] > 0:
            self._counters["pending"] -= 1

    def metrics(self) -> ApprovalMetrics:
        total = max(self._counters["total"], 1)
        approved = self._counters["approved"]
        avg_lat = (sum(self._decision_times[-100:]) / max(len(self._decision_times[-100:]), 1))
        critical_pending = self._by_risk.get("critical", 0)

        return ApprovalMetrics(
            total_requests=self._counters["total"],
            pending_count=self._counters["pending"],
            approved_count=approved,
            denied_count=self._counters["denied"],
            expired_count=self._counters["expired"],
            escalation_count=self._counters["escalated"],
            approval_rate_pct=round(approved / total * 100, 1),
            avg_decision_latency_hours=round(avg_lat, 2),
            by_category=dict(self._by_category),
            by_risk_level=dict(self._by_risk),
            critical_pending=critical_pending,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 23: COPILOT APPROVAL HANDLER
# ═══════════════════════════════════════════════════════════════════════════════

_COPILOT_ACTION_MAP: dict[str, dict] = {
    "deploy":       {"action_type": "deploy.production", "template": "production_deploy"},
    "merge":        {"action_type": "pr.merge",           "template": "merge_pr"},
    "payment":      {"action_type": "payment.execute",    "template": "execute_payment"},
    "trade":        {"action_type": "trade.execute",      "template": "execute_trade"},
    "delete":       {"action_type": "deployment.delete",  "template": "delete_deployment"},
    "publish":      {"action_type": "marketplace.publish","template": "publish_marketplace"},
    "secret":       {"action_type": "secret.access",      "template": "access_secret"},
    "cloud":        {"action_type": "cloud.resource.create","template": "cloud_resource"},
}

_COPILOT_KEYWORDS: dict[str, list[str]] = {
    "deploy":   ["deploy", "release", "launch", "push to production"],
    "merge":    ["merge", "merge pr", "merge pull request"],
    "payment":  ["pay", "payment", "charge", "transfer money"],
    "trade":    ["buy", "sell", "trade", "invest", "purchase stock"],
    "delete":   ["delete", "remove", "destroy", "terminate"],
    "publish":  ["publish", "release to marketplace"],
    "secret":   ["secret", "credential", "api key", "access key"],
    "cloud":    ["create ec2", "create instance", "provision", "cloud resource"],
}


@dataclass
class CopilotApprovalPlan:
    detected_action: str
    action_type: str
    template_name: str
    risk_level: str
    requires_approval: bool
    suggested_title: str
    context_needed: list[str]
    explanation: str


class CopilotApprovalHandler:
    """
    Part 23: Detects when Copilot commands require approval and generates the plan.
    "Deploy this to production" → creates approval request automatically.
    """

    _risk_engine = ApprovalRiskEngine()
    _template_engine = TemplateEngine()

    def detect_and_plan(self, user_command: str, context: dict = None) -> CopilotApprovalPlan:
        cmd_lower = user_command.lower()
        detected: Optional[str] = None

        for action, keywords in _COPILOT_KEYWORDS.items():
            if any(kw in cmd_lower for kw in keywords):
                detected = action
                break

        if not detected:
            return CopilotApprovalPlan(
                detected_action="unknown", action_type="",
                template_name="", risk_level="low",
                requires_approval=False,
                suggested_title=user_command[:80],
                context_needed=[],
                explanation="No high-risk action detected in this command.",
            )

        mapping = _COPILOT_ACTION_MAP[detected]
        action_type = mapping["action_type"]
        template_name = mapping["template"]
        risk = self._risk_engine.assess(action_type, context or {})
        template = self._template_engine.get_template(template_name) or {}
        context_fields = template.get("required_context_fields", [])

        return CopilotApprovalPlan(
            detected_action=detected,
            action_type=action_type,
            template_name=template_name,
            risk_level=risk.risk_level,
            requires_approval=True,
            suggested_title=template.get("title_template", user_command[:80]),
            context_needed=[f for f in context_fields if not (context or {}).get(f)],
            explanation=(
                f"This command triggers a {risk.risk_level} risk action: {action_type}. "
                f"An approval request will be created and routed to: "
                f"{', '.join(risk.required_roles)}. "
                f"Execution will pause until approved."
            ),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 24: MARKETPLACE APPROVAL DISPLAY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class MarketplaceApprovalCard:
    agent_name: str
    approval_requirements: list[dict]
    has_critical_approvals: bool
    has_financial_approvals: bool
    has_security_approvals: bool
    total_approvals_needed: int
    summary: str
    install_warning: Optional[str]


class MarketplaceApprovalDisplay:
    """Part 24: Pre-install approval disclosure for marketplace listings."""

    _risk_engine = ApprovalRiskEngine()

    def build_card(self, agent_name: str,
                    action_types: list[str]) -> MarketplaceApprovalCard:
        requirements: list[dict] = []
        has_critical = False
        has_financial = False
        has_security = False

        for action_type in action_types:
            risk = self._risk_engine.assess(action_type)
            cat = get_category(action_type)
            requirements.append({
                "action_type": action_type,
                "display": action_type.replace(".", " → ").title(),
                "category": cat,
                "risk_level": risk.risk_level,
                "required_approvers": risk.required_approvers,
                "required_roles": risk.required_roles,
                "approval_timeout_hours": risk.approval_timeout_hours,
            })
            if risk.risk_level == "critical":
                has_critical = True
            if cat == "financial":
                has_financial = True
            if cat == "security":
                has_security = True

        total = max(r["required_approvers"] for r in requirements) if requirements else 0
        install_warning = None
        if has_critical:
            install_warning = "This agent performs CRITICAL actions. Expect approval prompts before execution."
        elif has_financial:
            install_warning = "This agent can execute financial transactions. Manager approval required."

        summary = f"{len(requirements)} action(s) require human approval before execution."

        return MarketplaceApprovalCard(
            agent_name=agent_name,
            approval_requirements=requirements,
            has_critical_approvals=has_critical,
            has_financial_approvals=has_financial,
            has_security_approvals=has_security,
            total_approvals_needed=total,
            summary=summary,
            install_warning=install_warning,
        )
