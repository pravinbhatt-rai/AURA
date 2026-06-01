"""
Parts 1-13: Human Approval Engine — core engines.

Part 1  — ApprovalOrchestrator (central gateway: intercept → policy → route → decision)
Part 2  — ApprovalTypes + Categories (operational/financial/security/development/enterprise)
Part 3  — ApprovalRequestBuilder (structured request with evidence + simulation)
Part 4  — ApprovalPolicyEngine (policy evaluation, min_approvers, required_roles)
Part 5  — ApprovalRouter (auto-find approvers from org hierarchy)
Part 6  — MultiStepWorkflowEngine (sequential/parallel/conditional workflows)
Part 7  — AgentApprovalHandler (agent-specific approval requests)
Part 8  — SwarmApprovalHandler (swarm consensus → human approval)
Part 9  — ApprovalRiskEngine (financial/security/production/compliance scoring)
Part 10 — EvidenceBuilder (agent reasoning, tool calls, files, cost estimate)
Part 11 — ApprovalSimulator (pre-approval outcome simulation)
Part 12 — ApprovalNotifier (email/slack/teams/webhook/in-app channels)
Part 13 — EscalationEngine (SLA enforcement, escalation chain)
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: APPROVAL TYPES & CATEGORIES
# ═══════════════════════════════════════════════════════════════════════════════

APPROVAL_CATEGORIES = {
    "operational": {
        "display": "Operational",
        "description": "Deployments, scaling, service management",
        "icon": "Cpu",
        "color": "blue",
        "action_types": [
            "deploy.production", "deploy.staging", "service.restart",
            "cluster.scale", "deployment.delete", "service.rollback",
        ],
    },
    "financial": {
        "display": "Financial",
        "description": "Payments, trades, cloud resource creation",
        "icon": "DollarSign",
        "color": "amber",
        "action_types": [
            "payment.execute", "trade.execute", "cloud.resource.create",
            "marketplace.purchase", "api.credits.purchase", "budget.exceed",
        ],
    },
    "security": {
        "display": "Security",
        "description": "Secret access, permission grants, data export",
        "icon": "Shield",
        "color": "red",
        "action_types": [
            "secret.access", "permission.grant", "data.export",
            "policy.modify", "rbac.admin", "credentials.rotate",
        ],
    },
    "development": {
        "display": "Development",
        "description": "Code merges, repository operations",
        "icon": "GitBranch",
        "color": "violet",
        "action_types": [
            "pr.merge", "repository.delete", "branch.force_push",
            "release.create", "production.code.push", "tag.create",
        ],
    },
    "enterprise": {
        "display": "Enterprise",
        "description": "Compliance overrides, policy exceptions",
        "icon": "Building2",
        "color": "slate",
        "action_types": [
            "compliance.override", "policy.exception", "restricted.document.access",
            "audit.export", "user.privileged.access", "org.settings.modify",
        ],
    },
}

# Action type → category mapping
_ACTION_CATEGORY_MAP: dict[str, str] = {
    action: cat
    for cat, data in APPROVAL_CATEGORIES.items()
    for action in data["action_types"]
}


def get_category(action_type: str) -> str:
    return _ACTION_CATEGORY_MAP.get(action_type, "operational")


# ═══════════════════════════════════════════════════════════════════════════════
# PART 9: APPROVAL RISK ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

# Risk factors and weights
_RISK_SCORES: dict[str, tuple[float, str]] = {
    # (score, level)  lower is safer
    # Operational
    "deploy.production":         (70, "high"),
    "deploy.staging":            (25, "medium"),
    "service.restart":           (40, "medium"),
    "cluster.scale":             (50, "high"),
    "deployment.delete":         (80, "critical"),
    "service.rollback":          (35, "medium"),
    # Financial
    "payment.execute":           (95, "critical"),
    "trade.execute":             (85, "critical"),
    "cloud.resource.create":     (65, "high"),
    "marketplace.purchase":      (45, "medium"),
    "api.credits.purchase":      (30, "medium"),
    "budget.exceed":             (75, "high"),
    # Security
    "secret.access":             (80, "critical"),
    "permission.grant":          (70, "high"),
    "data.export":               (85, "critical"),
    "policy.modify":             (90, "critical"),
    "rbac.admin":                (95, "critical"),
    "credentials.rotate":        (60, "high"),
    # Development
    "pr.merge":                  (50, "medium"),
    "repository.delete":         (90, "critical"),
    "branch.force_push":         (65, "high"),
    "release.create":            (55, "high"),
    "production.code.push":      (80, "critical"),
    "tag.create":                (20, "low"),
    # Enterprise
    "compliance.override":       (90, "critical"),
    "policy.exception":          (85, "critical"),
    "restricted.document.access":(75, "high"),
    "audit.export":              (60, "high"),
}

_LEVEL_THRESHOLDS = [(80, "critical"), (55, "high"), (30, "medium"), (0, "low")]


@dataclass
class RiskAssessment:
    action_type: str
    risk_score: float
    risk_level: str
    category: str
    required_approvers: int
    required_roles: list[str]
    approval_timeout_hours: float
    escalation_delay_hours: float
    require_simulation: bool
    factors: list[str]


_ROLE_REQUIREMENTS: dict[str, tuple[int, list[str], float]] = {
    # level → (min_approvers, required_roles, timeout_hours)
    "critical": (2, ["manager", "security"],    1.0),
    "high":     (1, ["manager"],                4.0),
    "medium":   (1, ["manager"],               24.0),
    "low":      (1, [],                        72.0),
}


class ApprovalRiskEngine:
    """Part 9: Scores every action across financial, security, production, compliance dimensions."""

    def assess(self, action_type: str, context: dict = None) -> RiskAssessment:
        context = context or {}
        base_score, base_level = _RISK_SCORES.get(action_type, (50.0, "medium"))
        score = float(base_score)
        factors: list[str] = []

        # Contextual risk modifiers
        amount = float(context.get("amount_usd", 0))
        if amount > 100_000:
            score = min(100, score + 15)
            factors.append(f"High financial amount: ${amount:,.0f}")
        elif amount > 10_000:
            score = min(100, score + 8)
            factors.append(f"Significant amount: ${amount:,.0f}")

        env = context.get("environment", "")
        if env == "production":
            score = min(100, score + 10)
            factors.append("Production environment")

        if context.get("affects_customer_data"):
            score = min(100, score + 10)
            factors.append("Affects customer data")

        if context.get("is_irreversible"):
            score = min(100, score + 15)
            factors.append("Irreversible action")

        # Final level
        level = base_level
        for threshold, lvl in _LEVEL_THRESHOLDS:
            if score >= threshold:
                level = lvl
                break

        min_approvers, roles, timeout = _ROLE_REQUIREMENTS[level]
        category = get_category(action_type)
        require_sim = level in ("critical", "high") and action_type in (
            "deploy.production", "payment.execute", "trade.execute",
            "database.delete", "deployment.delete",
        )

        return RiskAssessment(
            action_type=action_type, risk_score=round(score, 1),
            risk_level=level, category=category,
            required_approvers=min_approvers, required_roles=roles,
            approval_timeout_hours=timeout,
            escalation_delay_hours=min(timeout * 0.25, 4.0),
            require_simulation=require_sim,
            factors=factors,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 10: EVIDENCE BUILDER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class EvidencePackage:
    request_id: str
    agent_reasoning: Optional[str]
    tool_calls: list[dict]
    files_changed: list[dict]
    affected_resources: list[dict]
    risk_analysis: dict
    simulation_result: Optional[dict]
    cost_estimate: dict
    rollback_plan: str
    test_results: list[dict]
    swarm_votes: list[dict]
    additional_context: dict


class EvidenceBuilder:
    """
    Part 10: Builds the evidence package every approver sees.
    Evidence makes approval decisions informed, not blind.
    """

    def build(
        self,
        request_id: str,
        action_type: str,
        risk: RiskAssessment,
        context: dict = None,
        agent_reasoning: Optional[str] = None,
        tool_calls: Optional[list] = None,
        files_changed: Optional[list] = None,
        swarm_votes: Optional[list] = None,
    ) -> EvidencePackage:
        ctx = context or {}

        # Auto-generate affected resources from context
        affected = []
        if ctx.get("resource_name"):
            affected.append({
                "type": ctx.get("resource_type", "unknown"),
                "name": ctx.get("resource_name"),
                "impact": "directly affected",
            })
        if ctx.get("environment"):
            affected.append({
                "type": "environment",
                "name": ctx.get("environment"),
                "impact": f"deployment target",
            })

        # Cost estimate
        cost_est = {"action": action_type}
        if ctx.get("amount_usd"):
            cost_est["amount_usd"] = ctx["amount_usd"]
        if ctx.get("estimated_cost_usd"):
            cost_est["estimated_cost_usd"] = ctx["estimated_cost_usd"]
            cost_est["delta_usd"] = ctx.get("cost_delta_usd", 0)
            cost_est["period"] = ctx.get("cost_period", "monthly")

        # Rollback plan
        rollback_plans = {
            "deploy.production":  "Rollback via: `aura deploy rollback --to previous`. Estimated 60s.",
            "pr.merge":           "Revert merge commit: `git revert <merge_sha>`. Create revert PR.",
            "payment.execute":    "Issue refund via Stripe API. Contact finance team.",
            "trade.execute":      "Close position immediately. Contact trading desk.",
            "deployment.delete":  "Restore from last backup. Estimated 10-30min.",
            "secret.access":      "Rotate secret immediately after use. Audit access log.",
            "data.export":        "Request deletion of exported data. Notify DPO.",
        }
        rollback = rollback_plans.get(action_type, "Manual rollback required. Contact operations team.")

        # Risk analysis summary
        risk_analysis = {
            "risk_score": risk.risk_score,
            "risk_level": risk.risk_level,
            "factors": risk.factors,
            "category": risk.category,
            "reversible": not ctx.get("is_irreversible", False),
        }

        return EvidencePackage(
            request_id=request_id,
            agent_reasoning=agent_reasoning or f"Automated {action_type} request",
            tool_calls=tool_calls or [],
            files_changed=files_changed or ctx.get("files_changed", []),
            affected_resources=affected,
            risk_analysis=risk_analysis,
            simulation_result=None,  # filled by simulator
            cost_estimate=cost_est,
            rollback_plan=rollback,
            test_results=ctx.get("test_results", []),
            swarm_votes=swarm_votes or [],
            additional_context={k: v for k, v in ctx.items()
                                 if k not in ("amount_usd", "resource_name", "environment")},
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 11: APPROVAL SIMULATOR
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SimulationResult:
    simulation_type: str
    success_probability: float
    estimated_duration_seconds: int
    downtime_seconds: int
    cost_impact_usd: float
    risk_factors: list[str]
    warnings: list[str]
    rollback_feasible: bool
    rollback_steps: list[str]
    blast_radius: dict
    confidence: float
    summary: str


_SIMULATION_PROFILES: dict[str, dict] = {
    "deploy.production": {
        "type": "deployment",
        "success_prob": 0.97, "duration_s": 120, "downtime_s": 0,
        "rollback_steps": ["kubectl rollout undo deployment/$NAME", "Verify pods healthy", "Update DNS if needed"],
    },
    "pr.merge": {
        "type": "pr_merge",
        "success_prob": 0.99, "duration_s": 30, "downtime_s": 0,
        "rollback_steps": ["git revert <merge_sha>", "Push revert PR", "Merge revert"],
    },
    "payment.execute": {
        "type": "financial",
        "success_prob": 0.98, "duration_s": 5, "downtime_s": 0,
        "rollback_steps": ["Issue refund via payment API", "Notify finance team", "Update accounting records"],
    },
    "trade.execute": {
        "type": "trade",
        "success_prob": 0.95, "duration_s": 2, "downtime_s": 0,
        "rollback_steps": ["Close position at market price", "Document trade details", "Risk team notification"],
    },
    "deployment.delete": {
        "type": "deployment",
        "success_prob": 1.0, "duration_s": 15, "downtime_s": 0,
        "rollback_steps": ["Restore from last backup", "Re-deploy from registry", "Update routing"],
    },
    "secret.access": {
        "type": "secret_access",
        "success_prob": 1.0, "duration_s": 1, "downtime_s": 0,
        "rollback_steps": ["Rotate secret after use", "Audit who accessed", "Update all consumers if compromised"],
    },
    "data.export": {
        "type": "data",
        "success_prob": 1.0, "duration_s": 60, "downtime_s": 0,
        "rollback_steps": ["Request deletion of exported files", "Notify DPO within 72h", "Document in audit log"],
    },
}


class ApprovalSimulator:
    """
    Part 11: Simulates outcomes before approval so approvers make informed decisions.
    Zero LLM calls — deterministic simulation based on action type and context.
    """

    def simulate(self, action_type: str, context: dict = None,
                  risk: Optional[RiskAssessment] = None) -> SimulationResult:
        ctx = context or {}
        profile = _SIMULATION_PROFILES.get(action_type, {
            "type": "custom", "success_prob": 0.90, "duration_s": 60, "downtime_s": 0,
            "rollback_steps": ["Manual rollback required"],
        })

        # Adjust success probability based on context
        base_success = profile["success_prob"]
        warnings: list[str] = []
        risk_factors: list[str] = []

        if ctx.get("environment") == "production" and action_type.startswith("deploy"):
            if not ctx.get("staging_validated"):
                warnings.append("Staging validation not confirmed — higher risk")
                base_success = max(0.80, base_success - 0.10)
            if not ctx.get("tests_passed"):
                warnings.append("No test results provided")
                base_success = max(0.80, base_success - 0.05)

        if risk and risk.risk_level == "critical":
            risk_factors.append("Critical risk level — manual verification recommended")

        amount = float(ctx.get("amount_usd", 0))
        cost_impact = amount if action_type in ("payment.execute", "trade.execute") else 0.0

        blast_radius = {
            "users_affected": ctx.get("users_affected", 0),
            "services_affected": ctx.get("services_affected", 1),
            "data_at_risk_gb": ctx.get("data_size_gb", 0),
        }

        summary = (
            f"Simulated {profile['type']} action: "
            f"{base_success:.0%} success probability, "
            f"~{profile['duration_s']}s duration, "
            f"rollback {'feasible' if profile.get('rollback_steps') else 'not feasible'}."
        )
        if warnings:
            summary += f" Warnings: {'; '.join(warnings)}"

        return SimulationResult(
            simulation_type=profile["type"],
            success_probability=round(base_success, 3),
            estimated_duration_seconds=profile["duration_s"],
            downtime_seconds=profile.get("downtime_s", 0),
            cost_impact_usd=cost_impact,
            risk_factors=risk_factors,
            warnings=warnings,
            rollback_feasible=bool(profile.get("rollback_steps")),
            rollback_steps=profile.get("rollback_steps", []),
            blast_radius=blast_radius,
            confidence=0.85,
            summary=summary,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 5: APPROVAL ROUTER
# ═══════════════════════════════════════════════════════════════════════════════

# Role hierarchy for escalation
ROLE_HIERARCHY = ["viewer", "developer", "operator", "manager", "admin", "owner"]

# Action type → approver roles
_APPROVER_ROLE_MAP: dict[str, list[str]] = {
    "deploy.production":        ["manager", "operator"],
    "deploy.staging":           ["manager"],
    "service.restart":          ["operator", "manager"],
    "cluster.scale":            ["manager"],
    "deployment.delete":        ["admin", "manager"],
    "payment.execute":          ["admin", "manager"],
    "trade.execute":            ["admin", "manager"],
    "cloud.resource.create":    ["admin", "manager"],
    "secret.access":            ["admin", "security"],
    "permission.grant":         ["admin"],
    "data.export":              ["admin", "compliance"],
    "policy.modify":            ["admin"],
    "rbac.admin":               ["owner"],
    "pr.merge":                 ["manager", "developer"],
    "repository.delete":        ["admin"],
    "compliance.override":      ["admin", "compliance"],
    "policy.exception":         ["admin", "compliance"],
}


@dataclass
class ApproverRoute:
    request_id: str
    required_roles: list[str]
    min_approvers: int
    workflow_type: str          # sequential | parallel
    steps: list[dict]           # [{step, role, name_hint}]
    timeout_hours: float
    escalation_delay_hours: float
    escalation_chain: list[str]


class ApprovalRouter:
    """Part 5: Automatically determines who should approve based on action type and org hierarchy."""

    def route(self, request_id: str, action_type: str,
               risk: RiskAssessment,
               org_members: Optional[list[dict]] = None,
               policy: Optional[dict] = None) -> ApproverRoute:
        required_roles = (
            policy.get("required_roles") if policy else None
        ) or _APPROVER_ROLE_MAP.get(action_type, ["manager"])

        min_approvers = (policy.get("min_approvers") if policy else None) or risk.required_approvers
        require_sequential = (policy.get("require_sequential") if policy else None) or False
        workflow_type = "sequential" if require_sequential or min_approvers > 1 else "parallel"

        # Build steps — find real approvers from org members if provided
        steps = []
        for i, role in enumerate(required_roles[:min_approvers]):
            approver = None
            if org_members:
                approver = next(
                    (m for m in org_members
                     if m.get("role") == role and m.get("status") == "active"),
                    None
                )
            steps.append({
                "step": i + 1,
                "role": role,
                "approver_id": approver.get("user_id") if approver else None,
                "approver_name": approver.get("name") if approver else f"Any {role}",
            })

        # Escalation chain: go up the role hierarchy
        base_role_idx = ROLE_HIERARCHY.index(required_roles[0]) if required_roles[0] in ROLE_HIERARCHY else 4
        escalation_chain = ROLE_HIERARCHY[base_role_idx + 1:] or ["owner"]

        return ApproverRoute(
            request_id=request_id,
            required_roles=required_roles,
            min_approvers=min_approvers,
            workflow_type=workflow_type,
            steps=steps,
            timeout_hours=risk.approval_timeout_hours,
            escalation_delay_hours=risk.escalation_delay_hours,
            escalation_chain=escalation_chain,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 6: MULTI-STEP WORKFLOW ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowState:
    request_id: str
    workflow_type: str
    total_steps: int
    current_step: int
    steps: list[dict]
    status: str    # active | completed | denied | expired
    is_complete: bool
    final_decision: Optional[str]  # approved | denied


class MultiStepWorkflowEngine:
    """Part 6: Manages sequential, parallel, and conditional approval workflows."""

    def create(self, route: ApproverRoute) -> WorkflowState:
        steps = [
            {
                "step_number": s["step"],
                "step_name": f"Step {s['step']}: {s['role'].title()} Approval",
                "required_role": s["role"],
                "approver_user_id": s.get("approver_id"),
                "approver_name": s.get("approver_name"),
                "status": "pending" if s["step"] == 1 or route.workflow_type == "parallel" else "waiting",
                "due_at": (datetime.now(timezone.utc) + timedelta(hours=route.timeout_hours)).isoformat(),
            }
            for s in route.steps
        ]
        return WorkflowState(
            request_id=route.request_id,
            workflow_type=route.workflow_type,
            total_steps=len(steps),
            current_step=1,
            steps=steps,
            status="active",
            is_complete=False,
            final_decision=None,
        )

    def apply_decision(self, state: WorkflowState, step_number: int,
                        decision: str, comment: str = "") -> WorkflowState:
        for step in state.steps:
            if step["step_number"] == step_number:
                step["status"] = "approved" if decision == "approve" else "denied"
                step["decision"] = decision
                step["comment"] = comment
                step["decided_at"] = datetime.now(timezone.utc).isoformat()
                break

        if decision == "deny":
            state.status = "denied"
            state.is_complete = True
            state.final_decision = "denied"
            return state

        # Check if workflow is complete
        if state.workflow_type == "sequential":
            approved = [s for s in state.steps if s.get("decision") == "approve"]
            if len(approved) >= state.total_steps:
                state.status = "completed"
                state.is_complete = True
                state.final_decision = "approved"
            else:
                # Activate next step
                next_step = step_number + 1
                for s in state.steps:
                    if s["step_number"] == next_step:
                        s["status"] = "pending"
                        state.current_step = next_step
        else:  # parallel
            approved = sum(1 for s in state.steps if s.get("decision") == "approve")
            if approved >= state.total_steps:
                state.status = "completed"
                state.is_complete = True
                state.final_decision = "approved"

        return state


# ═══════════════════════════════════════════════════════════════════════════════
# PARTS 7 & 8: AGENT + SWARM APPROVAL HANDLERS
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class AgentApprovalSpec:
    agent_id: str
    agent_name: str
    agent_source: str
    permission_code: str
    tool_name: str
    capability: str
    agent_reasoning: str
    trust_level: str
    sandbox_session_id: Optional[str]


@dataclass
class SwarmApprovalSpec:
    swarm_id: str
    swarm_name: str
    swarm_goal: str
    member_count: int
    votes: list[dict]
    approve_count: int
    reject_count: int
    abstain_count: int
    consensus_pct: float
    swarm_confidence: float
    swarm_reasoning: str


def build_agent_title(spec: AgentApprovalSpec, action_type: str) -> str:
    return f"Agent '{spec.agent_name}' requests: {action_type.replace('.', ' ').title()}"


def build_swarm_title(spec: SwarmApprovalSpec, action_type: str) -> str:
    return (
        f"Swarm '{spec.swarm_name}' consensus decision: "
        f"{action_type.replace('.', ' ').title()} "
        f"({spec.consensus_pct:.0f}% approval)"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 12: APPROVAL NOTIFIER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class NotificationSpec:
    request_id: str
    recipient_id: Optional[str]
    recipient_email: Optional[str]
    channel: str   # email | slack | teams | webhook | in_app
    notification_type: str
    subject: str
    body: str


class ApprovalNotifier:
    """
    Part 12: Notification abstraction — real delivery plugged via env vars.
    Generates notification specs; actual sending via external services.
    """

    def create_new_request_notification(
        self, request_id: str, title: str, risk_level: str,
        category: str, approver_id: Optional[str], approver_email: Optional[str],
        expires_in_hours: float,
    ) -> NotificationSpec:
        emoji = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}.get(risk_level, "⚪")
        subject = f"{emoji} Approval Required [{risk_level.upper()}]: {title}"
        body = (
            f"A new {risk_level} {category} approval request requires your review.\n\n"
            f"Action: {title}\n"
            f"Risk Level: {risk_level.upper()}\n"
            f"Category: {category.title()}\n"
            f"Expires in: {expires_in_hours:.0f} hours\n\n"
            f"Review at: /approvals/{request_id}\n\n"
            f"This request will expire automatically if not reviewed."
        )
        return NotificationSpec(
            request_id=request_id, recipient_id=approver_id,
            recipient_email=approver_email, channel="in_app",
            notification_type="new_request", subject=subject, body=body,
        )

    def create_reminder_notification(self, request_id: str, title: str,
                                      hours_remaining: float) -> NotificationSpec:
        return NotificationSpec(
            request_id=request_id, recipient_id=None, recipient_email=None,
            channel="in_app", notification_type="reminder",
            subject=f"⏰ Reminder: Approval needed — {title}",
            body=f"This approval expires in {hours_remaining:.0f} hours. Please review: /approvals/{request_id}",
        )

    def create_decision_notification(self, request_id: str, title: str,
                                      decision: str, requester_id: Optional[str]) -> NotificationSpec:
        icon = "✅" if decision == "approve" else "❌"
        return NotificationSpec(
            request_id=request_id, recipient_id=requester_id, recipient_email=None,
            channel="in_app", notification_type="completed",
            subject=f"{icon} Approval {decision.title()}d: {title}",
            body=f"Your approval request has been {decision}d. Request: /approvals/{request_id}",
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 13: ESCALATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class EscalationDecision:
    should_escalate: bool
    escalation_level: int
    escalate_to_role: Optional[str]
    reason: str
    hours_overdue: float


class EscalationEngine:
    """Part 13: SLA enforcement — escalates overdue approvals up the hierarchy."""

    def check(
        self,
        created_at: datetime,
        escalation_delay_hours: float,
        current_escalation_level: int,
        escalation_chain: list[str],
    ) -> EscalationDecision:
        now = datetime.now(timezone.utc)
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)

        elapsed_hours = (now - created_at).total_seconds() / 3600
        threshold = escalation_delay_hours * (current_escalation_level + 1)

        if elapsed_hours < threshold:
            return EscalationDecision(
                should_escalate=False, escalation_level=current_escalation_level,
                escalate_to_role=None, reason="Within SLA",
                hours_overdue=0.0,
            )

        next_level = current_escalation_level + 1
        next_role = escalation_chain[min(current_escalation_level, len(escalation_chain) - 1)]
        hours_overdue = elapsed_hours - threshold

        return EscalationDecision(
            should_escalate=True,
            escalation_level=next_level,
            escalate_to_role=next_role,
            reason=f"No response after {elapsed_hours:.1f}h (threshold: {threshold:.1f}h). Escalating to {next_role}.",
            hours_overdue=round(hours_overdue, 1),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 1: APPROVAL ORCHESTRATOR
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ApprovalRequestSpec:
    """Complete specification for creating an approval request."""
    action_type: str
    title: str
    description: Optional[str]
    requester_user_id: Optional[str]
    requester_agent_id: Optional[str]
    requester_name: str
    requester_type: str   # user | agent | swarm | system
    org_id: Optional[str]
    resource_type: Optional[str]
    resource_id: Optional[str]
    resource_name: Optional[str]
    context: dict = field(default_factory=dict)
    agent_spec: Optional[AgentApprovalSpec] = None
    swarm_spec: Optional[SwarmApprovalSpec] = None


@dataclass
class ApprovalCreationResult:
    request_id: str
    action_type: str
    category: str
    risk_level: str
    risk_score: float
    status: str
    workflow_type: str
    required_approvers: int
    steps: list[dict]
    expires_at: str
    simulation: Optional[dict]
    evidence_summary: dict
    requires_immediate_attention: bool
    message: str


class ApprovalOrchestrator:
    """
    Part 1: Central gateway — all high-risk actions pass through here.
    Intercepts → evaluates risk → routes → creates workflow → attaches evidence + simulation.
    """

    def __init__(self):
        self._risk_engine = ApprovalRiskEngine()
        self._router = ApprovalRouter()
        self._workflow_engine = MultiStepWorkflowEngine()
        self._evidence_builder = EvidenceBuilder()
        self._simulator = ApprovalSimulator()
        self._notifier = ApprovalNotifier()
        self._escalation_engine = EscalationEngine()

    def create(self, spec: ApprovalRequestSpec,
                policy: Optional[dict] = None,
                org_members: Optional[list[dict]] = None) -> ApprovalCreationResult:
        request_id = str(uuid.uuid4())

        # 1. Assess risk
        risk = self._risk_engine.assess(spec.action_type, spec.context)

        # 2. Build routing
        route = self._router.route(
            request_id=request_id,
            action_type=spec.action_type,
            risk=risk,
            org_members=org_members,
            policy=policy,
        )

        # 3. Create workflow
        workflow = self._workflow_engine.create(route)

        # 4. Build evidence
        agent_reasoning = None
        swarm_votes = None
        if spec.agent_spec:
            agent_reasoning = spec.agent_spec.agent_reasoning
        if spec.swarm_spec:
            swarm_votes = spec.swarm_spec.votes
            agent_reasoning = spec.swarm_spec.swarm_reasoning

        evidence = self._evidence_builder.build(
            request_id=request_id,
            action_type=spec.action_type,
            risk=risk,
            context=spec.context,
            agent_reasoning=agent_reasoning,
            swarm_votes=swarm_votes,
        )

        # 5. Run simulation if required or high-risk
        simulation = None
        if risk.require_simulation or risk.risk_level in ("critical", "high"):
            sim_result = self._simulator.simulate(spec.action_type, spec.context, risk)
            simulation = sim_result.__dict__

        # 6. Compute expiry
        expires_at = datetime.now(timezone.utc) + timedelta(hours=route.timeout_hours)

        # 7. Build notification
        first_step = route.steps[0] if route.steps else {}
        notif = self._notifier.create_new_request_notification(
            request_id=request_id,
            title=spec.title,
            risk_level=risk.risk_level,
            category=risk.category,
            approver_id=first_step.get("approver_id"),
            approver_email=None,
            expires_in_hours=route.timeout_hours,
        )

        requires_immediate = risk.risk_level == "critical"

        return ApprovalCreationResult(
            request_id=request_id,
            action_type=spec.action_type,
            category=risk.category,
            risk_level=risk.risk_level,
            risk_score=risk.risk_score,
            status="pending",
            workflow_type=route.workflow_type,
            required_approvers=route.min_approvers,
            steps=workflow.steps,
            expires_at=expires_at.isoformat(),
            simulation=simulation,
            evidence_summary={
                "has_reasoning": bool(agent_reasoning),
                "tool_calls": len(evidence.tool_calls),
                "files_changed": len(evidence.files_changed),
                "has_simulation": simulation is not None,
                "rollback_plan": bool(evidence.rollback_plan),
                "risk_factors": risk.factors,
            },
            requires_immediate_attention=requires_immediate,
            message=(
                f"Approval request created. "
                f"Requires {route.min_approvers} {route.workflow_type} approval(s) from: "
                f"{', '.join(route.required_roles)}. "
                f"Expires in {route.timeout_hours:.0f}h."
            ),
        )
