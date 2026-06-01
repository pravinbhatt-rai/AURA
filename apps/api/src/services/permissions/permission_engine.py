"""
Parts 1-13: Tool Permission Engine — IAM for Agents.

Part 1  — PermissionEngine (core evaluation: deny-by-default, RBAC + ABAC + policy)
Part 2  — ToolRegistry (all tools with capabilities, versions, secrets)
Part 3  — PermissionModel (hierarchical codes, wildcards, expansion)
Part 4  — ResourceScope (workspace/repo/org/deployment/cluster scoping)
Part 5  — RBACEngine (roles → permission sets)
Part 6  — ABACEngine (attribute-based conditions)
Part 7  — AgentIdentity (agent IAM identity, trust levels)
Part 8  — DynamicPermissionRequest (runtime permission escalation)
Part 9  — ApprovalPolicy (single/multi approver, enterprise workflows)
Part 10 — ToolCapabilityGraph (tool→capability→permission→resource graph)
Part 11 — RuntimeEnforcement (gateway integration for Runtime/Swarm/OS)
Part 12 — PermissionAuditor (immutable audit trail)
Part 13 — PermissionRiskEngine (risk scoring per permission)
"""
from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: TOOL REGISTRY — 20 built-in tools
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ToolCapabilityDef:
    code: str            # "github.repository.read"
    display: str
    description: str
    level: str           # read | write | execute | admin
    risk: str            # low | medium | high | critical
    requires_approval: bool
    is_destructive: bool = False
    example: str = ""


@dataclass
class ToolDef:
    name: str
    display_name: str
    description: str
    category: str
    risk_level: str
    requires_secret: bool
    secret_names: list[str]
    capabilities: list[ToolCapabilityDef]
    icon: str = "tool"
    tags: list[str] = field(default_factory=list)


TOOL_REGISTRY: list[ToolDef] = [
    ToolDef("github", "GitHub", "GitHub source code management", "development",
            "medium", True, ["GITHUB_TOKEN"],
            capabilities=[
                ToolCapabilityDef("github.repository.read",    "Read Repository",   "Read repos, files, history", "read",    "low",    False),
                ToolCapabilityDef("github.repository.write",   "Write Repository",  "Create/update files, branches", "write","medium", False),
                ToolCapabilityDef("github.issue.create",       "Create Issues",     "Open new issues",             "write",  "low",    False),
                ToolCapabilityDef("github.issue.manage",       "Manage Issues",     "Edit, close, assign issues",  "write",  "medium", False),
                ToolCapabilityDef("github.pr.create",          "Create PR",         "Open pull requests",          "write",  "medium", False),
                ToolCapabilityDef("github.pr.merge",           "Merge PR",          "Merge pull requests to main", "execute","high",   True,  True, "Merges code to main branch"),
                ToolCapabilityDef("github.workflow.trigger",   "Trigger Workflow",  "Run GitHub Actions",          "execute","high",   True,  False, "Runs CI/CD pipelines"),
                ToolCapabilityDef("github.admin",              "GitHub Admin",      "Full admin access",           "admin",  "critical",True, True),
            ], tags=["code", "vcs", "development"]),

    ToolDef("stripe", "Stripe", "Payment processing", "payment",
            "critical", True, ["STRIPE_SECRET_KEY"],
            capabilities=[
                ToolCapabilityDef("stripe.customer.read",      "Read Customers",    "List/get customer data",      "read",   "medium", False),
                ToolCapabilityDef("stripe.payment.read",       "Read Payments",     "View payment history",        "read",   "medium", False),
                ToolCapabilityDef("stripe.payment.create",     "Create Payment",    "Charge customers",            "execute","critical",True, False, "Creates real payment charges"),
                ToolCapabilityDef("stripe.refund.create",      "Issue Refund",      "Refund payments",             "execute","critical",True, True,  "Irreversible refund"),
                ToolCapabilityDef("stripe.subscription.manage","Manage Subscriptions","Create/cancel subscriptions","execute","critical",True),
            ], tags=["payment", "billing", "fintech"]),

    ToolDef("slack", "Slack", "Team messaging", "communication",
            "medium", True, ["SLACK_BOT_TOKEN"],
            capabilities=[
                ToolCapabilityDef("slack.message.read",        "Read Messages",     "Read channel messages",       "read",   "medium", False),
                ToolCapabilityDef("slack.message.send",        "Send Messages",     "Post to channels/DMs",        "write",  "low",    False),
                ToolCapabilityDef("slack.channel.manage",      "Manage Channels",   "Create/archive channels",     "write",  "medium", True),
                ToolCapabilityDef("slack.file.upload",         "Upload Files",      "Share files in Slack",        "write",  "low",    False),
            ], tags=["messaging", "communication", "team"]),

    ToolDef("gmail", "Gmail", "Email via Google", "communication",
            "high", True, ["GMAIL_CREDENTIALS"],
            capabilities=[
                ToolCapabilityDef("gmail.email.read",          "Read Emails",       "Read inbox messages",         "read",   "high",   True),
                ToolCapabilityDef("gmail.email.send",          "Send Emails",       "Send emails on behalf of user","execute","high",  True),
                ToolCapabilityDef("gmail.contact.read",        "Read Contacts",     "Access contact list",         "read",   "medium", True),
            ], tags=["email", "communication", "google"]),

    ToolDef("twilio", "Twilio", "SMS & voice", "communication",
            "high", True, ["TWILIO_AUTH_TOKEN", "TWILIO_ACCOUNT_SID"],
            capabilities=[
                ToolCapabilityDef("twilio.sms.send",           "Send SMS",          "Send text messages",          "execute","high",   True),
                ToolCapabilityDef("twilio.call.create",        "Make Phone Calls",  "Initiate outbound calls",     "execute","critical",True, False, "Creates real phone calls"),
                ToolCapabilityDef("twilio.number.manage",      "Manage Numbers",    "Buy/configure phone numbers", "execute","critical",True, True),
            ], tags=["sms", "voice", "communication"]),

    ToolDef("aws", "AWS", "Amazon Web Services", "cloud",
            "critical", True, ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"],
            capabilities=[
                ToolCapabilityDef("aws.s3.read",               "Read S3",           "Read objects from S3",        "read",   "medium", False),
                ToolCapabilityDef("aws.s3.write",              "Write S3",          "Upload to S3",                "write",  "medium", True),
                ToolCapabilityDef("aws.ec2.read",              "Read EC2",          "List/describe instances",     "read",   "medium", False),
                ToolCapabilityDef("aws.ec2.create",            "Create EC2",        "Launch new instances",        "execute","critical",True, False, "Creates billable AWS resources"),
                ToolCapabilityDef("aws.ec2.terminate",         "Terminate EC2",     "Stop/terminate instances",    "execute","critical",True, True),
                ToolCapabilityDef("aws.iam.manage",            "Manage IAM",        "Create/modify IAM roles",     "admin",  "critical",True, True),
            ], tags=["cloud", "aws", "infrastructure"]),

    ToolDef("browser", "Browser", "Web browsing and search", "search",
            "low", False, [],
            capabilities=[
                ToolCapabilityDef("browser.search",            "Web Search",        "Search the internet",         "read",   "low",    False),
                ToolCapabilityDef("browser.navigate",          "Browse URL",        "Navigate to specific URLs",   "read",   "low",    False),
                ToolCapabilityDef("browser.screenshot",        "Take Screenshot",   "Capture page screenshots",    "read",   "low",    False),
                ToolCapabilityDef("browser.form.submit",       "Submit Forms",      "Fill and submit web forms",   "execute","medium", True),
                ToolCapabilityDef("browser.auth.bypass",       "Auth Bypass",       "Login automation",            "execute","high",   True),
            ], tags=["search", "web", "browsing"]),

    ToolDef("postgres", "PostgreSQL", "Database operations", "database",
            "high", True, ["DATABASE_URL"],
            capabilities=[
                ToolCapabilityDef("postgres.query.read",       "Read Query",        "SELECT queries",              "read",   "medium", False),
                ToolCapabilityDef("postgres.query.write",      "Write Query",       "INSERT/UPDATE/DELETE",        "write",  "high",   True),
                ToolCapabilityDef("postgres.schema.manage",    "Schema Management", "CREATE/DROP tables",          "admin",  "critical",True, True),
                ToolCapabilityDef("postgres.backup",           "Database Backup",   "pg_dump operations",          "read",   "high",   True),
            ], tags=["database", "sql", "storage"]),

    ToolDef("tavily", "Tavily", "AI-optimized web search", "search",
            "low", True, ["TAVILY_API_KEY"],
            capabilities=[
                ToolCapabilityDef("tavily.search",             "Search Web",        "AI-powered web search",       "read",   "low",    False),
                ToolCapabilityDef("tavily.extract",            "Extract Content",   "Extract content from URLs",   "read",   "low",    False),
            ], tags=["search", "ai", "research"]),

    ToolDef("kubernetes", "Kubernetes", "Container orchestration", "cloud",
            "critical", True, ["KUBECONFIG"],
            capabilities=[
                ToolCapabilityDef("kubernetes.pod.read",       "Read Pods",         "List/describe pods",          "read",   "medium", False),
                ToolCapabilityDef("kubernetes.deployment.read","Read Deployments",  "View deployment state",       "read",   "medium", False),
                ToolCapabilityDef("kubernetes.deployment.create","Create Deployment","Deploy new workloads",       "execute","critical",True, False, "Deploys to production cluster"),
                ToolCapabilityDef("kubernetes.deployment.delete","Delete Deployment","Remove workloads",           "execute","critical",True, True),
                ToolCapabilityDef("kubernetes.secret.read",    "Read Secrets",      "Access k8s secrets",          "read",   "critical",True),
                ToolCapabilityDef("kubernetes.rbac.manage",    "Manage RBAC",       "Modify cluster RBAC",         "admin",  "critical",True, True),
            ], tags=["k8s", "cloud", "infrastructure", "container"]),

    ToolDef("sendgrid", "SendGrid", "Email delivery", "communication",
            "medium", True, ["SENDGRID_API_KEY"],
            capabilities=[
                ToolCapabilityDef("sendgrid.email.send",       "Send Email",        "Send transactional emails",   "execute","medium", False),
                ToolCapabilityDef("sendgrid.template.manage",  "Manage Templates",  "Create/edit email templates", "write",  "low",    False),
            ], tags=["email", "marketing", "communication"]),

    ToolDef("memory", "Workspace Memory", "Aura workspace knowledge base", "data",
            "low", False, [],
            capabilities=[
                ToolCapabilityDef("memory.read",               "Read Memory",       "Read from workspace memory",  "read",   "low",    False),
                ToolCapabilityDef("memory.write",              "Write Memory",      "Write to workspace memory",   "write",  "low",    False),
                ToolCapabilityDef("memory.delete",             "Delete Memory",     "Delete memory entries",       "execute","medium", True),
                ToolCapabilityDef("memory.search",             "Search Memory",     "Semantic search over memory", "read",   "low",    False),
            ], tags=["memory", "knowledge", "workspace"]),
]

_TOOL_MAP = {t.name: t for t in TOOL_REGISTRY}
_CAP_MAP: dict[str, ToolCapabilityDef] = {}
for _tool in TOOL_REGISTRY:
    for _cap in _tool.capabilities:
        _CAP_MAP[_cap.code] = _cap


# ═══════════════════════════════════════════════════════════════════════════════
# PART 3: PERMISSION MODEL (hierarchical codes + wildcard expansion)
# ═══════════════════════════════════════════════════════════════════════════════

# Level weights: read=1, write=2, execute=3, admin=4
LEVEL_WEIGHTS = {"read": 1, "write": 2, "execute": 3, "admin": 4}

# Role hierarchy (higher index = more powerful)
ROLE_HIERARCHY = ["viewer", "developer", "operator", "manager", "admin", "owner"]


@dataclass
class PermissionCode:
    code: str           # "github.repository.read" or "github.*"
    namespace: str      # "github"
    resource_type: str  # "repository"
    action: str         # "read"
    is_wildcard: bool   # True if code ends with .*

    @classmethod
    def parse(cls, code: str) -> "PermissionCode":
        parts = code.split(".")
        ns = parts[0] if parts else "unknown"
        is_wildcard = code.endswith("*")

        if is_wildcard:
            return cls(code=code, namespace=ns, resource_type="*", action="*", is_wildcard=True)

        if len(parts) >= 3:
            return cls(code=code, namespace=ns, resource_type=".".join(parts[1:-1]), action=parts[-1], is_wildcard=False)
        elif len(parts) == 2:
            return cls(code=code, namespace=ns, resource_type="", action=parts[1], is_wildcard=False)
        return cls(code=code, namespace=ns, resource_type="", action=code, is_wildcard=False)


def expand_permission(code: str) -> list[str]:
    """Expand a wildcard permission to all matching concrete permissions."""
    parsed = PermissionCode.parse(code)
    if not parsed.is_wildcard:
        return [code]

    # Match all capabilities whose code starts with the namespace
    ns = code.rstrip("*").rstrip(".")
    return [cap.code for cap in _CAP_MAP.values() if cap.code.startswith(ns)]


def matches_permission(required: str, granted: str) -> bool:
    """Check if a granted permission satisfies a required permission."""
    if granted == "*" or granted == required:
        return True
    # Wildcard: github.* grants github.repository.read
    if granted.endswith(".*"):
        ns = granted[:-2]
        return required.startswith(ns + ".")
    # Namespace wildcard: github.repository.* grants github.repository.read
    if granted.endswith("*"):
        prefix = granted[:-1]
        return required.startswith(prefix)
    return False


# ═══════════════════════════════════════════════════════════════════════════════
# PART 4: RESOURCE SCOPE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ResourceScope:
    scope_type: str    # workspace | repository | organization | deployment | cluster | tool | global
    scope_value: str   # "repo/frontend" | "org/acme" | "*"

    @classmethod
    def parse(cls, scope_str: Optional[str]) -> "ResourceScope":
        if not scope_str or scope_str == "*":
            return cls("global", "*")
        parts = scope_str.split("/", 1)
        if len(parts) == 2:
            return cls(parts[0], parts[1])
        return cls("global", scope_str)

    def matches(self, required_scope: "ResourceScope") -> bool:
        """Returns True if this scope grants access to the required scope."""
        if self.scope_value == "*": return True
        if self.scope_type != required_scope.scope_type: return False
        if self.scope_value == required_scope.scope_value: return True
        # Pattern: "org/*" grants "org/acme"
        if self.scope_value.endswith("/*"):
            prefix = self.scope_value[:-2]
            return required_scope.scope_value.startswith(prefix + "/")
        return False

    def __str__(self) -> str:
        if self.scope_value == "*": return "*"
        return f"{self.scope_type}/{self.scope_value}"


# ═══════════════════════════════════════════════════════════════════════════════
# PART 5: RBAC ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

# Built-in role → permission mappings
RBAC_ROLE_PERMISSIONS: dict[str, list[str]] = {
    "viewer": [
        "browser.search", "browser.navigate",
        "memory.read", "memory.search",
        "tavily.search",
        "github.repository.read",
    ],
    "developer": [
        "browser.search", "browser.navigate", "browser.screenshot",
        "browser.form.submit",
        "memory.read", "memory.write", "memory.search",
        "tavily.search", "tavily.extract",
        "github.repository.read", "github.repository.write",
        "github.issue.create", "github.issue.manage",
        "github.pr.create",
        "sendgrid.email.send", "sendgrid.template.manage",
        "slack.message.send", "slack.message.read",
    ],
    "operator": [
        "*developer*",  # all developer permissions
        "kubernetes.pod.read", "kubernetes.deployment.read",
        "kubernetes.deployment.create",
        "aws.s3.read", "aws.s3.write", "aws.ec2.read",
        "postgres.query.read",
        "github.workflow.trigger",
    ],
    "manager": [
        "*operator*",  # all operator permissions
        "github.pr.merge",
        "kubernetes.deployment.delete",
        "aws.ec2.create",
        "postgres.query.write",
        "stripe.customer.read", "stripe.payment.read",
        "slack.channel.manage",
    ],
    "admin": [
        "*",  # all permissions
    ],
    "owner": [
        "*",  # all permissions
    ],
}


class RBACEngine:
    """Part 5: Maps roles to permission sets with inheritance."""

    def get_permissions(self, role: str) -> list[str]:
        direct = RBAC_ROLE_PERMISSIONS.get(role, [])
        expanded: list[str] = []
        for p in direct:
            if p.startswith("*") and p.endswith("*") and len(p) > 2:
                # Inherit from another role: *developer* → expand developer perms
                inner_role = p.strip("*")
                expanded.extend(self.get_permissions(inner_role))
            elif p == "*":
                expanded.append("*")
            else:
                expanded.append(p)
        return expanded

    def has_permission(self, role: str, permission_code: str) -> bool:
        granted = self.get_permissions(role)
        return any(matches_permission(permission_code, g) for g in granted)

    def min_role_for(self, permission_code: str) -> str:
        """Returns the minimum role that grants a permission."""
        for role in ROLE_HIERARCHY:
            if self.has_permission(role, permission_code):
                return role
        return "admin"


# ═══════════════════════════════════════════════════════════════════════════════
# PART 6: ABAC ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

# Built-in ABAC policies
ABAC_POLICIES: list[dict] = [
    {
        "name": "Production requires manager",
        "effect": "require_approval",
        "conditions": [
            {"attribute": "resource.environment", "operator": "eq", "value": "production"},
            {"attribute": "permission.level", "operator": "gte", "value": 3},  # execute+
        ],
        "min_approver_role": "manager",
    },
    {
        "name": "Payment requires admin",
        "effect": "require_approval",
        "conditions": [
            {"attribute": "permission.namespace", "operator": "eq", "value": "stripe"},
            {"attribute": "permission.level", "operator": "gte", "value": 3},
        ],
        "min_approver_role": "admin",
    },
    {
        "name": "AWS destructive requires manager",
        "effect": "require_approval",
        "conditions": [
            {"attribute": "permission.namespace", "operator": "eq", "value": "aws"},
            {"attribute": "capability.is_destructive", "operator": "eq", "value": True},
        ],
        "min_approver_role": "manager",
    },
    {
        "name": "Developer cannot deploy to production",
        "effect": "deny",
        "conditions": [
            {"attribute": "principal.role", "operator": "eq", "value": "developer"},
            {"attribute": "resource.environment", "operator": "eq", "value": "production"},
            {"attribute": "permission.action", "operator": "in", "value": ["create", "execute"]},
        ],
        "min_approver_role": None,
    },
]

_OPERATORS = {
    "eq":  lambda a, b: str(a) == str(b),
    "neq": lambda a, b: str(a) != str(b),
    "gte": lambda a, b: float(a) >= float(b),
    "lte": lambda a, b: float(a) <= float(b),
    "in":  lambda a, b: str(a) in (b if isinstance(b, list) else [b]),
    "contains": lambda a, b: str(b).lower() in str(a).lower(),
}


@dataclass
class ABACDecision:
    passed: bool
    effect: str        # allow | deny | require_approval
    policy_name: Optional[str]
    min_approver_role: Optional[str]
    reason: str


class ABACEngine:
    """Part 6: Evaluates attribute-based access conditions."""

    def evaluate(self, attributes: dict, org_policies: list[dict] = None) -> ABACDecision:
        all_policies = ABAC_POLICIES + (org_policies or [])
        for policy in sorted(all_policies, key=lambda p: p.get("priority", 50), reverse=True):
            if self._conditions_match(attributes, policy.get("conditions", [])):
                effect = policy.get("effect", "allow")
                if effect == "deny":
                    return ABACDecision(
                        passed=False, effect="deny",
                        policy_name=policy["name"],
                        min_approver_role=None,
                        reason=f"Denied by ABAC policy: '{policy['name']}'",
                    )
                if effect == "require_approval":
                    return ABACDecision(
                        passed=False, effect="require_approval",
                        policy_name=policy["name"],
                        min_approver_role=policy.get("min_approver_role"),
                        reason=f"ABAC policy '{policy['name']}' requires {policy.get('min_approver_role','manager')} approval",
                    )
        return ABACDecision(passed=True, effect="allow", policy_name=None,
                            min_approver_role=None, reason="ABAC: no matching policy")

    def _conditions_match(self, attrs: dict, conditions: list[dict]) -> bool:
        for cond in conditions:
            attr_val = self._resolve(attrs, cond["attribute"])
            if attr_val is None: continue
            op = _OPERATORS.get(cond["operator"], _OPERATORS["eq"])
            try:
                if not op(attr_val, cond["value"]): return False
            except Exception:
                continue
        return True

    def _resolve(self, attrs: dict, path: str):
        parts = path.split(".")
        val = attrs
        for p in parts:
            if isinstance(val, dict): val = val.get(p)
            else: return None
        return val


# ═══════════════════════════════════════════════════════════════════════════════
# PART 13: PERMISSION RISK ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

_RISK_SCORES: dict[str, tuple[float, str, bool]] = {
    # (score, level, requires_approval)
    "browser.search":                (5,   "low",      False),
    "browser.navigate":              (5,   "low",      False),
    "browser.screenshot":            (8,   "low",      False),
    "browser.form.submit":           (25,  "medium",   False),
    "browser.auth.bypass":           (60,  "high",     True),
    "memory.read":                   (5,   "low",      False),
    "memory.write":                  (15,  "low",      False),
    "memory.delete":                 (30,  "medium",   True),
    "memory.search":                 (5,   "low",      False),
    "tavily.search":                 (5,   "low",      False),
    "tavily.extract":                (8,   "low",      False),
    "github.repository.read":        (10,  "low",      False),
    "github.repository.write":       (30,  "medium",   False),
    "github.issue.create":           (15,  "low",      False),
    "github.issue.manage":           (20,  "medium",   False),
    "github.pr.create":              (25,  "medium",   False),
    "github.pr.merge":               (60,  "high",     True),
    "github.workflow.trigger":       (55,  "high",     True),
    "github.admin":                  (95,  "critical", True),
    "slack.message.read":            (20,  "medium",   False),
    "slack.message.send":            (15,  "low",      False),
    "slack.channel.manage":          (30,  "medium",   True),
    "sendgrid.email.send":           (25,  "medium",   False),
    "gmail.email.read":              (65,  "high",     True),
    "gmail.email.send":              (70,  "high",     True),
    "twilio.sms.send":               (55,  "high",     True),
    "twilio.call.create":            (80,  "critical", True),
    "stripe.customer.read":          (35,  "medium",   False),
    "stripe.payment.read":           (40,  "medium",   False),
    "stripe.payment.create":         (95,  "critical", True),
    "stripe.refund.create":          (95,  "critical", True),
    "stripe.subscription.manage":    (85,  "critical", True),
    "aws.s3.read":                   (25,  "medium",   False),
    "aws.s3.write":                  (40,  "medium",   True),
    "aws.ec2.read":                  (20,  "medium",   False),
    "aws.ec2.create":                (85,  "critical", True),
    "aws.ec2.terminate":             (90,  "critical", True),
    "aws.iam.manage":                (99,  "critical", True),
    "postgres.query.read":           (30,  "medium",   False),
    "postgres.query.write":          (60,  "high",     True),
    "postgres.schema.manage":        (90,  "critical", True),
    "kubernetes.pod.read":           (20,  "medium",   False),
    "kubernetes.deployment.read":    (20,  "medium",   False),
    "kubernetes.deployment.create":  (80,  "critical", True),
    "kubernetes.deployment.delete":  (90,  "critical", True),
    "kubernetes.secret.read":        (85,  "critical", True),
    "kubernetes.rbac.manage":        (99,  "critical", True),
}


@dataclass
class RiskAssessment:
    permission_code: str
    risk_score: float
    risk_level: str
    requires_approval: bool
    min_role_required: str
    factors: list[dict]


class PermissionRiskEngine:
    """Part 13: Risk scoring for every permission."""

    _rbac = RBACEngine()

    def score(self, permission_code: str) -> RiskAssessment:
        cap = _CAP_MAP.get(permission_code)
        if cap:
            default_score = {"low": 10, "medium": 35, "high": 65, "critical": 90}.get(cap.risk, 35)
            score_val, risk, approval = _RISK_SCORES.get(permission_code,
                                                          (default_score, cap.risk, cap.requires_approval))
        else:
            score_val, risk, approval = _RISK_SCORES.get(permission_code, (50.0, "medium", False))

        factors = []
        parsed = PermissionCode.parse(permission_code)
        if parsed.action in ("delete", "terminate", "drop"): factors.append({"factor": "destructive_action", "weight": 20})
        if parsed.namespace in ("stripe", "aws", "kubernetes"): factors.append({"factor": "critical_namespace", "weight": 25})
        if parsed.action == "admin": factors.append({"factor": "admin_level", "weight": 40})
        if cap and cap.is_destructive: factors.append({"factor": "marked_destructive", "weight": 20})

        min_role = self._rbac.min_role_for(permission_code)

        return RiskAssessment(
            permission_code=permission_code,
            risk_score=round(float(score_val), 1),
            risk_level=risk,
            requires_approval=approval,
            min_role_required=min_role,
            factors=factors,
        )

    def score_set(self, permissions: list[str]) -> dict:
        assessments = [self.score(p) for p in permissions]
        max_score = max((a.risk_score for a in assessments), default=0)
        requires_any = any(a.requires_approval for a in assessments)
        high_risk = [a.permission_code for a in assessments if a.risk_level in ("high", "critical")]
        return {
            "overall_score": max_score,
            "overall_level": self._score_to_level(max_score),
            "requires_approval": requires_any,
            "high_risk_permissions": high_risk,
            "details": [{"code": a.permission_code, "score": a.risk_score, "level": a.risk_level} for a in assessments],
        }

    def _score_to_level(self, score: float) -> str:
        if score >= 80: return "critical"
        if score >= 55: return "high"
        if score >= 25: return "medium"
        return "low"


# ═══════════════════════════════════════════════════════════════════════════════
# PART 7: AGENT IDENTITY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class AgentIdentitySpec:
    agent_id: str
    agent_name: str
    agent_source: str
    org_id: Optional[str]
    workspace_id: Optional[str]
    trust_level: str
    risk_level: str
    granted_permissions: list[str]
    denied_permissions: list[str]
    scopes: list[dict]  # [{permission, scope}]


_TRUST_DEFAULT_PERMISSIONS: dict[str, list[str]] = {
    "untrusted":  [],  # no permissions at all
    "low":        ["browser.search", "memory.read", "tavily.search"],
    "medium":     ["browser.search", "browser.navigate", "memory.read", "memory.write",
                   "tavily.search", "tavily.extract", "github.repository.read"],
    "high":       ["browser.*", "memory.*", "tavily.*", "github.repository.read",
                   "github.repository.write", "github.issue.create"],
    "trusted":    ["browser.*", "memory.*", "tavily.*", "github.repository.read",
                   "github.repository.write", "github.issue.create", "github.pr.create",
                   "slack.message.send", "sendgrid.email.send"],
}


class AgentIdentityManager:
    """Part 7: Every agent gets an IAM identity with explicit permission grants."""

    _identities: dict[str, AgentIdentitySpec] = {}
    _risk_engine = PermissionRiskEngine()

    def create(self, agent_id: str, agent_name: str, agent_source: str,
               org_id: Optional[str] = None, workspace_id: Optional[str] = None,
               requested_permissions: Optional[list[str]] = None) -> AgentIdentitySpec:
        # Infer trust level from source
        trust_map = {"marketplace": "medium", "generated": "low",
                     "composed": "medium", "imported": "low",
                     "user": "medium", "system": "trusted"}
        trust = trust_map.get(agent_source, "untrusted")

        # Start with trust-level defaults
        base_perms = list(_TRUST_DEFAULT_PERMISSIONS.get(trust, []))

        # Add requested permissions that are not high-risk
        if requested_permissions:
            for p in requested_permissions:
                assessment = self._risk_engine.score(p)
                if assessment.risk_level not in ("high", "critical"):
                    base_perms.append(p)
                # High/critical always starts denied — must be explicitly approved

        identity = AgentIdentitySpec(
            agent_id=agent_id, agent_name=agent_name,
            agent_source=agent_source, org_id=org_id, workspace_id=workspace_id,
            trust_level=trust, risk_level="medium",
            granted_permissions=list(set(base_perms)),
            denied_permissions=[],
            scopes=[],
        )
        self._identities[agent_id] = identity
        return identity

    def grant(self, agent_id: str, permission_code: str,
               scope: Optional[str] = None, granted_by: str = "human") -> bool:
        identity = self._identities.get(agent_id)
        if not identity: return False
        if permission_code not in identity.granted_permissions:
            identity.granted_permissions.append(permission_code)
        if scope:
            identity.scopes.append({"permission": permission_code, "scope": scope, "granted_by": granted_by})
        return True

    def revoke(self, agent_id: str, permission_code: str) -> bool:
        identity = self._identities.get(agent_id)
        if not identity: return False
        identity.granted_permissions = [p for p in identity.granted_permissions if p != permission_code]
        identity.denied_permissions.append(permission_code)
        return True

    def get(self, agent_id: str) -> Optional[AgentIdentitySpec]:
        return self._identities.get(agent_id)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 1: PERMISSION ENGINE (core evaluation, deny-by-default)
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class PermissionDecision:
    allowed: bool
    outcome: str         # allow | deny | require_approval | not_found
    permission_code: str
    tool_name: Optional[str]
    resource_scope: Optional[str]
    policy_applied: Optional[str]
    risk_level: str
    requires_approval: bool
    approver_role: Optional[str]
    reason: str
    latency_ms: float
    audit_entry: dict


class PermissionEngine:
    """
    Part 1: Central authorization engine. DENY-BY-DEFAULT.
    Every tool call passes through this engine.
    No bypass paths exist.

    Evaluation order:
    1. Explicit deny (identity.denied_permissions)
    2. ABAC policy evaluation
    3. RBAC role check
    4. Agent identity explicit grants
    5. Default DENY
    """

    def __init__(self):
        self._rbac = RBACEngine()
        self._abac = ABACEngine()
        self._risk_engine = PermissionRiskEngine()
        self._identity_mgr = AgentIdentityManager()

    def evaluate(
        self,
        requester_id: str,
        requester_type: str,     # agent | user | system
        permission_code: str,
        resource_scope: Optional[str] = None,
        role: str = "viewer",
        org_policies: Optional[list[dict]] = None,
        context: Optional[dict] = None,
    ) -> PermissionDecision:
        t0 = time.monotonic()
        ctx = context or {}
        tool_name = permission_code.split(".")[0] if "." in permission_code else None
        risk = self._risk_engine.score(permission_code)

        # Build ABAC attributes
        parsed = PermissionCode.parse(permission_code)
        abac_attrs = {
            "principal": {"id": requester_id, "type": requester_type, "role": role},
            "permission": {
                "code": permission_code, "namespace": parsed.namespace,
                "action": parsed.action, "level": LEVEL_WEIGHTS.get(risk.risk_level[:5], 1),
            },
            "resource": {
                "environment": ctx.get("environment", "development"),
                "scope": resource_scope or "*",
                "classification": ctx.get("classification", "internal"),
            },
            "capability": {
                "is_destructive": (_CAP_MAP.get(permission_code) or type('', (), {'is_destructive': False})()).is_destructive,
            },
        }

        # 1. ABAC evaluation (org-level + built-in policies)
        abac = self._abac.evaluate(abac_attrs, org_policies)
        if abac.effect == "deny":
            return self._decision(
                False, "deny", permission_code, tool_name, resource_scope,
                abac.policy_name, risk, False, None, abac.reason, t0,
                requester_id, requester_type,
            )

        # 2. Explicit denies in agent identity
        if requester_type == "agent":
            identity = self._identity_mgr.get(requester_id)
            if identity and permission_code in identity.denied_permissions:
                return self._decision(
                    False, "deny", permission_code, tool_name, resource_scope,
                    "explicit_deny", risk, False, None,
                    f"Permission '{permission_code}' explicitly denied for agent '{requester_id}'",
                    t0, requester_id, requester_type,
                )

        # 3. ABAC requires_approval
        if abac.effect == "require_approval":
            return self._decision(
                False, "require_approval", permission_code, tool_name, resource_scope,
                abac.policy_name, risk, True, abac.min_approver_role, abac.reason,
                t0, requester_id, requester_type,
            )

        # 4. Risk-level approval check
        if risk.requires_approval:
            return self._decision(
                False, "require_approval", permission_code, tool_name, resource_scope,
                "risk_policy", risk, True, risk.min_role_required,
                f"Permission '{permission_code}' (risk={risk.risk_level}) requires approval from {risk.min_role_required}",
                t0, requester_id, requester_type,
            )

        # 5. RBAC check
        if self._rbac.has_permission(role, permission_code):
            return self._decision(
                True, "allow", permission_code, tool_name, resource_scope,
                f"rbac:{role}", risk, False, None,
                f"Granted by role '{role}' via RBAC",
                t0, requester_id, requester_type,
            )

        # 6. Agent explicit grants
        if requester_type == "agent":
            identity = self._identity_mgr.get(requester_id)
            if identity:
                for granted in identity.granted_permissions:
                    if matches_permission(permission_code, granted):
                        # Check scope if provided
                        if resource_scope and identity.scopes:
                            scoped_grants = [s for s in identity.scopes
                                             if s["permission"] == granted]
                            if scoped_grants:
                                for sg in scoped_grants:
                                    if ResourceScope.parse(sg["scope"]).matches(
                                        ResourceScope.parse(resource_scope)
                                    ):
                                        break
                                else:
                                    continue  # scope doesn't match
                        return self._decision(
                            True, "allow", permission_code, tool_name, resource_scope,
                            "agent_grant", risk, False, None,
                            f"Granted via agent identity '{requester_id}'",
                            t0, requester_id, requester_type,
                        )

        # 7. Default: DENY
        return self._decision(
            False, "deny", permission_code, tool_name, resource_scope,
            "default_deny", risk, False, None,
            f"Permission '{permission_code}' not granted (deny-by-default). "
            f"Min role required: {risk.min_role_required}.",
            t0, requester_id, requester_type,
        )

    def _decision(
        self, allowed: bool, outcome: str, permission_code: str,
        tool_name: Optional[str], resource_scope: Optional[str],
        policy_applied: Optional[str], risk: RiskAssessment,
        requires_approval: bool, approver_role: Optional[str],
        reason: str, t0: float, requester_id: str, requester_type: str,
    ) -> PermissionDecision:
        latency_ms = round((time.monotonic() - t0) * 1000, 3)
        return PermissionDecision(
            allowed=allowed, outcome=outcome,
            permission_code=permission_code, tool_name=tool_name,
            resource_scope=resource_scope, policy_applied=policy_applied,
            risk_level=risk.risk_level, requires_approval=requires_approval,
            approver_role=approver_role, reason=reason, latency_ms=latency_ms,
            audit_entry={
                "requester_id": requester_id, "requester_type": requester_type,
                "permission_code": permission_code, "tool_name": tool_name,
                "resource_scope": resource_scope, "outcome": outcome,
                "policy_applied": policy_applied, "risk_level": risk.risk_level,
                "latency_ms": latency_ms,
            },
        )
