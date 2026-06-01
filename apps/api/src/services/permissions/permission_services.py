"""
Parts 8-19: Permission Services Layer.

Part 8  — DynamicPermissionRequest (runtime escalation with pause/resume)
Part 9  — ApprovalPolicy (single/multi/enterprise workflows)
Part 10 — ToolCapabilityGraph (tool→capability→permission visualization)
Part 11 — RuntimeEnforcement (gateway for Runtime/Swarm/OS)
Part 12 — PermissionAuditor (immutable audit trail)
Part 14 — CopilotPermissionPlanner (NL intent → tool plan + permissions)
Part 15 — MarketplacePermissionDisplay (pre-install permission disclosure)
Part 19 — PermissionObservability (metrics for observability + evolution engines)
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from src.services.permissions.permission_engine import (
    PermissionEngine, PermissionDecision, PermissionRiskEngine,
    RBACEngine, TOOL_REGISTRY, _CAP_MAP, _TOOL_MAP,
    ToolDef, ToolCapabilityDef, AgentIdentityManager,
    matches_permission, expand_permission,
)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 8: DYNAMIC PERMISSION REQUEST
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DynamicPermissionRequest:
    request_id: str
    requester_id: str
    requester_name: str
    permission_code: str
    resource_scope: Optional[str]
    reason: str
    risk_level: str
    status: str = "pending"
    auto_expire_seconds: int = 600
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: Optional[datetime] = None
    approved_by: Optional[str] = None


class DynamicPermissionEngine:
    """
    Part 8: Handles runtime permission escalation.
    Agent pauses execution, requests permission, waits for human decision.
    """

    _pending: dict[str, DynamicPermissionRequest] = {}

    def request(self, requester_id: str, requester_name: str,
                 permission_code: str, resource_scope: Optional[str] = None,
                 reason: str = "") -> DynamicPermissionRequest:
        from src.services.permissions.permission_engine import PermissionRiskEngine
        risk = PermissionRiskEngine().score(permission_code)
        req = DynamicPermissionRequest(
            request_id=str(uuid.uuid4()),
            requester_id=requester_id, requester_name=requester_name,
            permission_code=permission_code, resource_scope=resource_scope,
            reason=reason, risk_level=risk.risk_level,
        )
        self._pending[req.request_id] = req
        return req

    def approve(self, request_id: str, approver_id: str) -> tuple[bool, str]:
        req = self._pending.get(request_id)
        if not req: return False, "Not found"
        if self._expired(req): req.status = "expired"; return False, "Expired"
        req.status = "approved"
        req.resolved_at = datetime.now(timezone.utc)
        req.approved_by = approver_id
        return True, "Approved"

    def reject(self, request_id: str, approver_id: str) -> tuple[bool, str]:
        req = self._pending.get(request_id)
        if not req: return False, "Not found"
        req.status = "rejected"
        req.resolved_at = datetime.now(timezone.utc)
        return True, "Rejected"

    def check_status(self, request_id: str) -> Optional[DynamicPermissionRequest]:
        req = self._pending.get(request_id)
        if req and self._expired(req): req.status = "expired"
        return req

    def pending_for(self, requester_id: str) -> list[DynamicPermissionRequest]:
        return [r for r in self._pending.values()
                if r.requester_id == requester_id and r.status == "pending"]

    def _expired(self, req: DynamicPermissionRequest) -> bool:
        return (datetime.now(timezone.utc) - req.created_at).total_seconds() > req.auto_expire_seconds


# ═══════════════════════════════════════════════════════════════════════════════
# PART 9: APPROVAL POLICY ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

APPROVAL_REQUIREMENTS: dict[str, dict] = {
    "low":      {"approvers": 0, "role": None,      "auto_approve": True,  "ttl_hours": 24},
    "medium":   {"approvers": 1, "role": "manager", "auto_approve": False, "ttl_hours": 4},
    "high":     {"approvers": 1, "role": "manager", "auto_approve": False, "ttl_hours": 1},
    "critical": {"approvers": 2, "role": "admin",   "auto_approve": False, "ttl_hours": 0.5},
}


@dataclass
class ApprovalRequirement:
    required_approvers: int
    min_approver_role: Optional[str]
    auto_approve: bool
    ttl_hours: float
    message: str


class ApprovalPolicyEngine:
    """Part 9: Determines approval workflow for permission requests."""

    def get_requirement(self, permission_code: str,
                         override_risk: Optional[str] = None) -> ApprovalRequirement:
        from src.services.permissions.permission_engine import PermissionRiskEngine
        risk = override_risk or PermissionRiskEngine().score(permission_code).risk_level
        policy = APPROVAL_REQUIREMENTS.get(risk, APPROVAL_REQUIREMENTS["medium"])

        return ApprovalRequirement(
            required_approvers=policy["approvers"],
            min_approver_role=policy["role"],
            auto_approve=policy["auto_approve"],
            ttl_hours=policy["ttl_hours"],
            message=(
                "Auto-approved (low risk)" if policy["auto_approve"] else
                f"Requires {policy['approvers']} approval(s) from {policy['role']} within {policy['ttl_hours']}h"
            ),
        )

    def can_approve(self, approver_role: str, permission_code: str) -> bool:
        from src.services.permissions.permission_engine import ROLE_HIERARCHY
        req = self.get_requirement(permission_code)
        if not req.min_approver_role: return True
        try:
            return ROLE_HIERARCHY.index(approver_role) >= ROLE_HIERARCHY.index(req.min_approver_role)
        except ValueError:
            return False


# ═══════════════════════════════════════════════════════════════════════════════
# PART 10: TOOL CAPABILITY GRAPH
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class GraphNode:
    id: str
    node_type: str   # tool | capability | permission | resource
    name: str
    label: str
    risk_level: str
    metadata: dict = field(default_factory=dict)


@dataclass
class GraphEdge:
    source: str
    target: str
    edge_type: str   # has_capability | requires_permission | accesses_resource
    label: str = ""


class ToolCapabilityGraph:
    """
    Part 10: Builds the tool→capability→permission→resource graph.
    Used by Copilot, Marketplace, Governance.
    """

    def build(self, tool_names: Optional[list[str]] = None) -> dict:
        nodes: list[GraphNode] = []
        edges: list[GraphEdge] = []
        tools = [t for t in TOOL_REGISTRY if not tool_names or t.name in tool_names]

        for tool in tools:
            tool_node_id = f"tool:{tool.name}"
            nodes.append(GraphNode(
                id=tool_node_id, node_type="tool",
                name=tool.name, label=tool.display_name,
                risk_level=tool.risk_level,
                metadata={"category": tool.category, "requires_secret": tool.requires_secret},
            ))

            for cap in tool.capabilities:
                cap_node_id = f"cap:{cap.code}"
                nodes.append(GraphNode(
                    id=cap_node_id, node_type="capability",
                    name=cap.code, label=cap.display,
                    risk_level=cap.risk_level,
                    metadata={"level": cap.level, "is_destructive": cap.is_destructive,
                               "requires_approval": cap.requires_approval},
                ))
                edges.append(GraphEdge(tool_node_id, cap_node_id, "has_capability", "provides"))

                perm_node_id = f"perm:{cap.code}"
                nodes.append(GraphNode(
                    id=perm_node_id, node_type="permission",
                    name=cap.code, label=f"{cap.level}: {cap.code}",
                    risk_level=cap.risk_level,
                    metadata={"level": cap.level},
                ))
                edges.append(GraphEdge(cap_node_id, perm_node_id, "requires_permission", "maps to"))

        return {
            "nodes": [n.__dict__ for n in nodes],
            "edges": [e.__dict__ for e in edges],
            "tool_count": len(tools),
            "capability_count": sum(len(t.capabilities) for t in tools),
        }

    def get_permissions_for_tools(self, tool_names: list[str]) -> dict:
        result: dict[str, list[dict]] = {}
        for name in tool_names:
            tool = _TOOL_MAP.get(name)
            if tool:
                result[name] = [
                    {"code": c.code, "display": c.display, "level": c.level,
                     "risk": c.risk_level, "requires_approval": c.requires_approval}
                    for c in tool.capabilities
                ]
        return result


# ═══════════════════════════════════════════════════════════════════════════════
# PART 11: RUNTIME ENFORCEMENT
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ToolCallEnforcement:
    allowed: bool
    tool_name: str
    permission_code: str
    outcome: str
    reason: str
    audit_entry: dict
    requires_approval: bool
    request_id: Optional[str] = None


class RuntimeEnforcer:
    """
    Part 11: Integrates PermissionEngine into Runtime/Swarm/OS tool calls.
    Every tool.call() in any agent context passes through here first.
    """

    def __init__(self):
        self._engine = PermissionEngine()
        self._dynamic = DynamicPermissionEngine()
        self._approval_policy = ApprovalPolicyEngine()

    def check_tool_call(
        self,
        agent_id: str,
        tool_name: str,
        capability: str,
        resource_scope: Optional[str] = None,
        role: str = "developer",
        org_policies: Optional[list[dict]] = None,
        context: Optional[dict] = None,
    ) -> ToolCallEnforcement:
        permission_code = f"{tool_name}.{capability}" if "." not in capability else capability

        decision = self._engine.evaluate(
            requester_id=agent_id,
            requester_type="agent",
            permission_code=permission_code,
            resource_scope=resource_scope,
            role=role,
            org_policies=org_policies,
            context=context,
        )

        if decision.requires_approval:
            req = self._dynamic.request(
                requester_id=agent_id, requester_name=agent_id,
                permission_code=permission_code, resource_scope=resource_scope,
                reason=f"Tool call requires approval: {tool_name}.{capability}",
            )
            return ToolCallEnforcement(
                allowed=False, tool_name=tool_name,
                permission_code=permission_code, outcome="require_approval",
                reason=decision.reason, audit_entry=decision.audit_entry,
                requires_approval=True, request_id=req.request_id,
            )

        return ToolCallEnforcement(
            allowed=decision.allowed, tool_name=tool_name,
            permission_code=permission_code, outcome=decision.outcome,
            reason=decision.reason, audit_entry=decision.audit_entry,
            requires_approval=False,
        )

    def check_swarm_agent(self, swarm_id: str, agent_id: str,
                           tool_name: str, capability: str,
                           agent_role: str = "developer") -> ToolCallEnforcement:
        """
        Part 11: Swarm agents are evaluated independently.
        No permission inheritance from leader to workers.
        """
        context = {"swarm_id": swarm_id, "evaluation": "independent"}
        return self.check_tool_call(
            agent_id=f"{swarm_id}:{agent_id}",
            tool_name=tool_name, capability=capability,
            role=agent_role, context=context,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 12: PERMISSION AUDITOR
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class AuditRecord:
    audit_id: str
    requester_type: str
    requester_id: str
    requester_name: Optional[str]
    org_id: Optional[str]
    permission_code: str
    tool_name: Optional[str]
    action: str
    resource_scope: Optional[str]
    outcome: str
    policy_applied: Optional[str]
    risk_level: Optional[str]
    latency_ms: float
    context: dict
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class PermissionAuditor:
    """Part 12: Immutable audit trail for every permission decision."""

    _log: list[AuditRecord] = []

    def record(self, decision: PermissionDecision, requester_type: str,
                requester_id: str, requester_name: Optional[str] = None,
                org_id: Optional[str] = None, action: str = "tool_call") -> AuditRecord:
        record = AuditRecord(
            audit_id=str(uuid.uuid4()),
            requester_type=requester_type,
            requester_id=requester_id,
            requester_name=requester_name,
            org_id=org_id,
            permission_code=decision.permission_code,
            tool_name=decision.tool_name,
            action=action,
            resource_scope=decision.resource_scope,
            outcome=decision.outcome,
            policy_applied=decision.policy_applied,
            risk_level=decision.risk_level,
            latency_ms=decision.latency_ms,
            context=decision.audit_entry,
        )
        self._log.append(record)
        return record

    def query(self, requester_id: Optional[str] = None,
               outcome: Optional[str] = None,
               tool_name: Optional[str] = None,
               limit: int = 100) -> list[AuditRecord]:
        results = self._log[-limit:]
        if requester_id: results = [r for r in results if r.requester_id == requester_id]
        if outcome: results = [r for r in results if r.outcome == outcome]
        if tool_name: results = [r for r in results if r.tool_name == tool_name]
        return list(reversed(results))

    def stats(self) -> dict:
        total = len(self._log)
        outcomes: dict[str, int] = {}
        tools: dict[str, int] = {}
        for r in self._log:
            outcomes[r.outcome] = outcomes.get(r.outcome, 0) + 1
            if r.tool_name:
                tools[r.tool_name] = tools.get(r.tool_name, 0) + 1
        return {
            "total_checks": total,
            "by_outcome": outcomes,
            "top_tools": sorted(tools.items(), key=lambda x: -x[1])[:10],
            "deny_rate_pct": round(outcomes.get("deny", 0) / max(total, 1) * 100, 1),
        }


# ═══════════════════════════════════════════════════════════════════════════════
# PART 14: COPILOT PERMISSION PLANNER
# ═══════════════════════════════════════════════════════════════════════════════

_INTENT_TOOL_MAP: dict[str, list[str]] = {
    "trading":         ["browser", "tavily", "memory"],
    "research":        ["browser", "tavily", "github", "memory"],
    "email":           ["gmail", "sendgrid"],
    "code":            ["github", "memory"],
    "deploy":          ["kubernetes", "aws", "github"],
    "support":         ["slack", "sendgrid", "memory"],
    "payment":         ["stripe"],
    "sms":             ["twilio"],
    "data":            ["postgres", "memory"],
    "automation":      ["browser", "github", "sendgrid"],
    "content":         ["browser", "tavily", "memory", "sendgrid"],
    "appointment":     ["gmail", "twilio", "memory"],
}

_INTENT_KEYWORDS: dict[str, list[str]] = {
    "trading":     ["trade", "trading", "crypto", "stock", "invest"],
    "research":    ["research", "analyze", "investigate", "study"],
    "email":       ["email", "mail", "gmail", "inbox"],
    "code":        ["code", "github", "pr", "repository", "commit"],
    "deploy":      ["deploy", "kubernetes", "aws", "cloud", "production"],
    "support":     ["support", "helpdesk", "slack", "notify"],
    "payment":     ["payment", "stripe", "charge", "billing"],
    "sms":         ["sms", "twilio", "text", "message"],
    "data":        ["database", "postgres", "query", "sql"],
    "content":     ["content", "blog", "seo", "write"],
    "appointment": ["appointment", "schedule", "calendar", "book"],
}


@dataclass
class CopilotPermissionPlan:
    intent: str
    detected_domains: list[str]
    required_tools: list[str]
    required_permissions: list[dict]
    required_secrets: list[str]
    risk_assessment: dict
    requires_approval: bool
    approval_permissions: list[str]
    explanation: str


class CopilotPermissionPlanner:
    """Part 14: Maps user intent to tool+permission plan before agent generation."""

    _graph = ToolCapabilityGraph()
    _risk_engine = PermissionRiskEngine()

    def plan(self, user_intent: str) -> CopilotPermissionPlan:
        intent_lower = user_intent.lower()
        detected: list[str] = []

        for domain, keywords in _INTENT_KEYWORDS.items():
            if any(kw in intent_lower for kw in keywords):
                detected.append(domain)

        tools_needed: list[str] = []
        for domain in detected:
            for t in _INTENT_TOOL_MAP.get(domain, []):
                if t not in tools_needed:
                    tools_needed.append(t)

        if not tools_needed:
            tools_needed = ["browser", "memory", "tavily"]

        # Collect permissions + secrets
        perms: list[dict] = []
        secrets: set[str] = set()
        approval_needed: list[str] = []

        for tool_name in tools_needed[:5]:  # cap at 5 tools
            tool = _TOOL_MAP.get(tool_name)
            if not tool: continue
            for secret in tool.secret_names:
                secrets.add(secret)
            # Take first 2-3 capabilities per tool (most commonly needed)
            for cap in tool.capabilities[:3]:
                assessment = self._risk_engine.score(cap.code)
                perms.append({
                    "tool": tool_name, "permission": cap.code,
                    "display": cap.display, "level": cap.level,
                    "risk": cap.risk, "requires_approval": assessment.requires_approval,
                })
                if assessment.requires_approval:
                    approval_needed.append(cap.code)

        risk_summary = self._risk_engine.score_set([p["permission"] for p in perms])

        return CopilotPermissionPlan(
            intent=user_intent,
            detected_domains=detected,
            required_tools=tools_needed,
            required_permissions=perms,
            required_secrets=sorted(secrets),
            risk_assessment=risk_summary,
            requires_approval=bool(approval_needed),
            approval_permissions=approval_needed,
            explanation=(
                f"For '{user_intent[:60]}', I need {len(tools_needed)} tool(s): "
                f"{', '.join(tools_needed[:3])}. "
                f"Overall risk: {risk_summary.get('overall_level', 'medium')}. "
                f"{len(approval_needed)} permission(s) require human approval."
            ),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 15: MARKETPLACE PERMISSION DISPLAY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class MarketplacePermissionCard:
    agent_name: str
    tools_requested: list[str]
    permissions_by_risk: dict    # {low: [...], medium: [...], high: [...], critical: [...]}
    secrets_required: list[str]
    overall_risk: str
    overall_score: float
    requires_approval: list[str]
    is_safe_to_install: bool
    install_warnings: list[str]
    permission_summary: str


class MarketplacePermissionDisplay:
    """
    Part 15: Generates the pre-install permission disclosure (like mobile app permissions).
    Shows user exactly what the agent will access before they install it.
    """

    _risk_engine = PermissionRiskEngine()

    def build_card(self, agent_name: str,
                    tool_names: list[str],
                    permission_codes: list[str]) -> MarketplacePermissionCard:
        by_risk: dict[str, list[str]] = {"low": [], "medium": [], "high": [], "critical": []}
        secrets: set[str] = set()
        requires_approval: list[str] = []
        warnings: list[str] = []

        for perm in permission_codes:
            assessment = self._risk_engine.score(perm)
            cap = _CAP_MAP.get(perm)
            display = cap.display if cap else perm
            by_risk[assessment.risk_level].append(display)
            if assessment.requires_approval:
                requires_approval.append(perm)
            if assessment.risk_level == "critical":
                warnings.append(f"⚠ Critical: {display}")

        for tool_name in tool_names:
            tool = _TOOL_MAP.get(tool_name)
            if tool:
                for s in tool.secret_names:
                    secrets.add(s)

        risk_assessment = self._risk_engine.score_set(permission_codes)
        overall_score = risk_assessment.get("overall_score", 0)
        overall_level = risk_assessment.get("overall_level", "low")

        is_safe = overall_level not in ("critical",) or not by_risk.get("critical")

        summary_parts = []
        if by_risk["low"]: summary_parts.append(f"{len(by_risk['low'])} low-risk")
        if by_risk["medium"]: summary_parts.append(f"{len(by_risk['medium'])} medium-risk")
        if by_risk["high"]: summary_parts.append(f"{len(by_risk['high'])} high-risk ⚠")
        if by_risk["critical"]: summary_parts.append(f"{len(by_risk['critical'])} critical ⛔")

        return MarketplacePermissionCard(
            agent_name=agent_name,
            tools_requested=tool_names,
            permissions_by_risk=by_risk,
            secrets_required=sorted(secrets),
            overall_risk=overall_level,
            overall_score=overall_score,
            requires_approval=requires_approval,
            is_safe_to_install=is_safe,
            install_warnings=warnings,
            permission_summary=", ".join(summary_parts) or "Read-only access",
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 19: PERMISSION OBSERVABILITY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class PermissionMetrics:
    total_checks: int
    allow_count: int
    deny_count: int
    approval_pending: int
    deny_rate_pct: float
    avg_latency_ms: float
    top_denied_permissions: list[dict]
    top_used_tools: list[dict]
    high_risk_operations: int


class PermissionObservabilityEngine:
    """Part 19: Tracks permission metrics for Observability + Evolution engines."""

    _counters: dict[str, int] = {
        "total_checks": 0, "allow": 0, "deny": 0, "require_approval": 0
    }
    _latencies: list[float] = []
    _denied: dict[str, int] = {}
    _tool_usage: dict[str, int] = {}

    def record(self, decision: PermissionDecision) -> None:
        self._counters["total_checks"] += 1
        self._counters[decision.outcome] = self._counters.get(decision.outcome, 0) + 1
        self._latencies.append(decision.latency_ms)
        if decision.outcome == "deny":
            self._denied[decision.permission_code] = self._denied.get(decision.permission_code, 0) + 1
        if decision.tool_name:
            self._tool_usage[decision.tool_name] = self._tool_usage.get(decision.tool_name, 0) + 1

    def metrics(self) -> PermissionMetrics:
        total = self._counters["total_checks"]
        allows = self._counters.get("allow", 0)
        denies = self._counters.get("deny", 0)
        avg_lat = sum(self._latencies[-100:]) / max(len(self._latencies[-100:]), 1)

        top_denied = sorted(
            [{"permission": k, "count": v} for k, v in self._denied.items()],
            key=lambda x: -x["count"]
        )[:5]
        top_tools = sorted(
            [{"tool": k, "count": v} for k, v in self._tool_usage.items()],
            key=lambda x: -x["count"]
        )[:5]

        from src.services.permissions.permission_engine import PermissionRiskEngine
        _risk = PermissionRiskEngine()
        high_risk_ops = sum(1 for p in self._denied
                            if _risk.score(p).risk_level in ("high", "critical"))

        return PermissionMetrics(
            total_checks=total,
            allow_count=allows,
            deny_count=denies,
            approval_pending=self._counters.get("require_approval", 0),
            deny_rate_pct=round(denies / max(total, 1) * 100, 1),
            avg_latency_ms=round(avg_lat, 3),
            top_denied_permissions=top_denied,
            top_used_tools=top_tools,
            high_risk_operations=high_risk_ops,
        )
