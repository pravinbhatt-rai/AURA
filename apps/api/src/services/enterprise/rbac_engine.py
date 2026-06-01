"""
Parts 2, 3, 4, 5: Tenant Isolation, RBAC, ABAC, Policy Engine.

Part 2  — TenantContext + IsolationMiddleware
Part 3  — RBAC engine: roles, permissions, access checks
Part 4  — ABAC engine: attribute-based rules
Part 5  — PolicyEngine: enterprise policy evaluation
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: TENANT ISOLATION
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class TenantContext:
    org_id: str
    user_id: str
    role: str
    department_id: Optional[str] = None
    team_id: Optional[str] = None
    permissions: list[str] = field(default_factory=list)
    is_org_owner: bool = False
    is_admin: bool = False


class TenantIsolation:
    """
    Part 2: Validates resource access within a tenant context.
    Enforces: every resource must belong to the requesting tenant.
    """

    def validate(self, ctx: TenantContext, resource_org_id: str) -> bool:
        """Returns True only if the resource belongs to the user's organization."""
        return str(ctx.org_id) == str(resource_org_id)

    def assert_same_tenant(self, ctx: TenantContext, resource_org_id: str) -> None:
        if not self.validate(ctx, resource_org_id):
            raise PermissionError(
                f"Cross-tenant access denied: user org={ctx.org_id}, resource org={resource_org_id}"
            )

    def filter_to_tenant(self, ctx: TenantContext, resources: list[dict]) -> list[dict]:
        """Filter any list of resources to only those belonging to the current tenant."""
        return [r for r in resources if str(r.get("org_id", "")) == str(ctx.org_id)]


# ═══════════════════════════════════════════════════════════════════════════════
# PART 3: RBAC ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

# System role definitions — applied org-wide
SYSTEM_ROLES: dict[str, dict] = {
    "owner": {
        "display_name": "Owner",
        "description": "Full control over the organization",
        "permissions": ["*"],  # all permissions
    },
    "admin": {
        "display_name": "Admin",
        "description": "Manage org settings, members, policies",
        "permissions": [
            "org:manage", "member:invite", "member:remove", "member:update",
            "role:assign", "policy:create", "policy:update", "policy:delete",
            "budget:manage", "agent:create", "agent:deploy", "agent:delete",
            "deployment:create", "deployment:delete", "secret:manage",
            "swarm:create", "swarm:manage", "marketplace:publish",
            "audit:read", "compliance:manage",
        ],
    },
    "manager": {
        "display_name": "Manager",
        "description": "Manage team, approve requests, view all resources",
        "permissions": [
            "member:invite", "agent:create", "agent:deploy",
            "deployment:create", "deployment:approve",
            "swarm:create", "budget:read", "approval:approve",
            "audit:read", "team:manage",
        ],
    },
    "developer": {
        "display_name": "Developer",
        "description": "Build and deploy agents in non-production environments",
        "permissions": [
            "agent:create", "agent:update", "agent:delete",
            "deployment:create_dev", "deployment:create_staging",
            "swarm:create", "swarm:join", "marketplace:install",
            "secret:read_own",
        ],
    },
    "analyst": {
        "display_name": "Analyst",
        "description": "Read-only access to agents, metrics, and swarm data",
        "permissions": [
            "agent:read", "deployment:read", "swarm:read",
            "analytics:read", "audit:read_own",
        ],
    },
    "operator": {
        "display_name": "Operator",
        "description": "Manage deployments and runtime operations",
        "permissions": [
            "deployment:create", "deployment:delete", "deployment:scale",
            "agent:read", "swarm:read", "analytics:read",
        ],
    },
    "viewer": {
        "display_name": "Viewer",
        "description": "Read-only access to permitted resources",
        "permissions": ["agent:read", "deployment:read", "swarm:read"],
    },
}

# All defined permissions
ALL_PERMISSIONS: list[dict] = [
    # Organization
    {"code": "org:manage",           "category": "organization", "display_name": "Manage Organization",    "dangerous": False},
    {"code": "org:delete",           "category": "organization", "display_name": "Delete Organization",    "dangerous": True},
    # Members
    {"code": "member:invite",        "category": "membership",   "display_name": "Invite Members",         "dangerous": False},
    {"code": "member:remove",        "category": "membership",   "display_name": "Remove Members",         "dangerous": True},
    {"code": "member:update",        "category": "membership",   "display_name": "Update Member Roles",    "dangerous": True},
    # Agents
    {"code": "agent:create",         "category": "agents",       "display_name": "Create Agents",          "dangerous": False},
    {"code": "agent:update",         "category": "agents",       "display_name": "Update Agents",          "dangerous": False},
    {"code": "agent:delete",         "category": "agents",       "display_name": "Delete Agents",          "dangerous": True},
    {"code": "agent:deploy",         "category": "agents",       "display_name": "Deploy Agents",          "dangerous": True},
    {"code": "agent:read",           "category": "agents",       "display_name": "Read Agents",            "dangerous": False},
    # Deployments
    {"code": "deployment:create",    "category": "deployments",  "display_name": "Create Deployments",     "dangerous": False},
    {"code": "deployment:create_dev",    "category": "deployments",  "display_name": "Deploy to Development", "dangerous": False},
    {"code": "deployment:create_staging","category": "deployments",  "display_name": "Deploy to Staging",   "dangerous": False},
    {"code": "deployment:create_prod",   "category": "deployments",  "display_name": "Deploy to Production","dangerous": True},
    {"code": "deployment:delete",    "category": "deployments",  "display_name": "Delete Deployments",     "dangerous": True},
    {"code": "deployment:scale",     "category": "deployments",  "display_name": "Scale Deployments",      "dangerous": False},
    {"code": "deployment:read",      "category": "deployments",  "display_name": "View Deployments",       "dangerous": False},
    {"code": "deployment:approve",   "category": "deployments",  "display_name": "Approve Deployments",    "dangerous": True},
    # Policies
    {"code": "policy:create",        "category": "governance",   "display_name": "Create Policies",        "dangerous": True},
    {"code": "policy:update",        "category": "governance",   "display_name": "Update Policies",        "dangerous": True},
    {"code": "policy:delete",        "category": "governance",   "display_name": "Delete Policies",        "dangerous": True},
    # Secrets
    {"code": "secret:manage",        "category": "security",     "display_name": "Manage Secrets",         "dangerous": True},
    {"code": "secret:read_own",      "category": "security",     "display_name": "Read Own Secrets",       "dangerous": False},
    # Budget
    {"code": "budget:manage",        "category": "billing",      "display_name": "Manage Budgets",         "dangerous": True},
    {"code": "budget:read",          "category": "billing",      "display_name": "View Budgets",           "dangerous": False},
    # Swarms
    {"code": "swarm:create",         "category": "swarms",       "display_name": "Create Swarms",          "dangerous": False},
    {"code": "swarm:manage",         "category": "swarms",       "display_name": "Manage Swarms",          "dangerous": False},
    {"code": "swarm:join",           "category": "swarms",       "display_name": "Join Swarms",            "dangerous": False},
    {"code": "swarm:read",           "category": "swarms",       "display_name": "View Swarms",            "dangerous": False},
    # Marketplace
    {"code": "marketplace:publish",  "category": "marketplace",  "display_name": "Publish to Marketplace", "dangerous": False},
    {"code": "marketplace:install",  "category": "marketplace",  "display_name": "Install from Marketplace","dangerous": False},
    # Audit & compliance
    {"code": "audit:read",           "category": "compliance",   "display_name": "Read Audit Logs",        "dangerous": False},
    {"code": "audit:read_own",       "category": "compliance",   "display_name": "Read Own Audit Logs",    "dangerous": False},
    {"code": "compliance:manage",    "category": "compliance",   "display_name": "Manage Compliance",      "dangerous": False},
    {"code": "analytics:read",       "category": "analytics",    "display_name": "View Analytics",         "dangerous": False},
    {"code": "approval:approve",     "category": "governance",   "display_name": "Approve Requests",       "dangerous": True},
    {"code": "role:assign",          "category": "membership",   "display_name": "Assign Roles",           "dangerous": True},
    {"code": "team:manage",          "category": "membership",   "display_name": "Manage Teams",           "dangerous": False},
]


class RBACEngine:
    """
    Part 3: Checks user permissions based on their assigned role.
    Wildcard ("*") grants all permissions — owner-only.
    """

    def has_permission(self, role_permissions: list[str], required: str) -> bool:
        if "*" in role_permissions:
            return True
        if required in role_permissions:
            return True
        # Prefix match: "deployment:create" satisfies "deployment:create_dev"
        category = required.split(":")[0]
        if f"{category}:*" in role_permissions:
            return True
        return False

    def check(self, ctx: TenantContext, permission: str) -> bool:
        if ctx.is_org_owner or "*" in ctx.permissions:
            return True
        return self.has_permission(ctx.permissions, permission)

    def assert_permission(self, ctx: TenantContext, permission: str) -> None:
        if not self.check(ctx, permission):
            raise PermissionError(
                f"User {ctx.user_id} lacks permission '{permission}' (role: {ctx.role})"
            )

    def get_role_permissions(self, role_name: str) -> list[str]:
        role = SYSTEM_ROLES.get(role_name, {})
        return role.get("permissions", [])


# ═══════════════════════════════════════════════════════════════════════════════
# PART 4: ABAC ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ABACPolicy:
    """Attribute-Based Access Control rule."""
    policy_id: str
    name: str
    subject_attributes: dict    # who: {role, department, team}
    resource_attributes: dict   # what: {type, environment, classification}
    action: str                 # deploy | read | write | delete | publish
    effect: str                 # allow | deny
    conditions: list[dict]      # [{field, operator, value}]


class ABACEngine:
    """
    Part 4: Evaluates ABAC policies.
    Subject attributes (user) + resource attributes → allow/deny.

    Example policies:
    - Only Security team can deploy to Production
    - Only Finance dept can access Billing resources
    - Only Medical team can access Patient agents
    """

    OPERATORS = {
        "eq":        lambda a, b: str(a) == str(b),
        "neq":       lambda a, b: str(a) != str(b),
        "in":        lambda a, b: str(a) in (b if isinstance(b, list) else [b]),
        "not_in":    lambda a, b: str(a) not in (b if isinstance(b, list) else [b]),
        "contains":  lambda a, b: str(b).lower() in str(a).lower(),
        "starts_with": lambda a, b: str(a).startswith(str(b)),
    }

    def evaluate(
        self,
        ctx: TenantContext,
        action: str,
        resource_attributes: dict,
        org_policies: list[dict],
    ) -> tuple[bool, Optional[str]]:
        """
        Returns (allowed, reason).
        Policies are evaluated highest-priority first.
        First matching DENY wins; ALLOW only if explicitly permitted or no DENY.
        """
        sorted_policies = sorted(
            [p for p in org_policies if p.get("is_active", True)],
            key=lambda p: p.get("priority", 50),
            reverse=True,
        )

        for policy in sorted_policies:
            conditions = policy.get("conditions", {})
            if not self._conditions_match(ctx, action, resource_attributes, conditions):
                continue

            effect = policy.get("effect", "deny")
            if effect == "deny":
                return False, f"Policy '{policy.get('name')}' denied: {policy.get('description', '')}"
            if effect == "require_approval":
                return False, f"APPROVAL_REQUIRED:{policy['id']}:{policy.get('name')}"
            if effect == "allow":
                return True, f"Policy '{policy.get('name')}' explicitly allowed"

        return True, "No restrictive policies matched"

    def _conditions_match(
        self,
        ctx: TenantContext, action: str,
        resource: dict, conditions: dict,
    ) -> bool:
        """Check if a policy's conditions match the current context."""
        rules = conditions.get("rules", [])
        if not rules:
            return True  # policy applies to all if no conditions

        for rule in rules:
            field = rule.get("field", "")
            operator = rule.get("operator", "eq")
            expected = rule.get("value")
            op_fn = self.OPERATORS.get(operator, self.OPERATORS["eq"])

            # Resolve field value
            actual = self._resolve_field(ctx, resource, action, field)
            if actual is None:
                continue
            if not op_fn(actual, expected):
                return False

        return True

    def _resolve_field(
        self, ctx: TenantContext, resource: dict, action: str, field: str
    ) -> Optional[str]:
        mapping = {
            "action":         action,
            "user.role":      ctx.role,
            "user.department": ctx.department_id or "",
            "user.team":      ctx.team_id or "",
            "resource.type":  resource.get("type", ""),
            "resource.environment": resource.get("environment", ""),
            "resource.classification": resource.get("classification", ""),
            "resource.owner": resource.get("owner_id", ""),
        }
        return mapping.get(field)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 5: POLICY ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class PolicyEvalResult:
    allowed: bool
    effect: str             # allow | deny | require_approval | alert
    decision: str           # final decision text
    policy_id: Optional[str]
    policy_name: Optional[str]
    requires_approval: bool
    approval_policy_id: Optional[str]
    audit_required: bool
    reasons: list[str]


# Built-in enterprise policy templates
POLICY_TEMPLATES: list[dict] = [
    {
        "name": "Production Deployment Requires Approval",
        "policy_type": "deployment",
        "effect": "require_approval",
        "description": "Any deployment to production must be approved by a manager",
        "conditions": {"rules": [
            {"field": "resource.environment", "operator": "eq", "value": "production"},
            {"field": "action", "operator": "eq", "value": "deploy"},
        ]},
        "priority": 90,
    },
    {
        "name": "No Internet-Enabled Agents Without Approval",
        "policy_type": "deployment",
        "effect": "require_approval",
        "description": "Agents with internet access require manager approval",
        "conditions": {"rules": [
            {"field": "resource.type", "operator": "eq", "value": "internet_agent"},
        ]},
        "priority": 85,
    },
    {
        "name": "Budget Hard Stop",
        "policy_type": "budget",
        "effect": "deny",
        "description": "Block all spend when organization budget is exceeded",
        "conditions": {"rules": [
            {"field": "resource.type", "operator": "eq", "value": "budget_exceeded"},
        ]},
        "priority": 100,
    },
    {
        "name": "Developers Cannot Deploy to Production",
        "policy_type": "deployment",
        "effect": "deny",
        "description": "Developer role cannot directly deploy to production",
        "conditions": {"rules": [
            {"field": "user.role", "operator": "eq", "value": "developer"},
            {"field": "resource.environment", "operator": "eq", "value": "production"},
        ]},
        "priority": 95,
    },
    {
        "name": "Marketplace Publishing Requires Admin",
        "policy_type": "access",
        "effect": "deny",
        "description": "Only admins and owners can publish to marketplace",
        "conditions": {"rules": [
            {"field": "action", "operator": "eq", "value": "publish"},
            {"field": "user.role", "operator": "not_in", "value": ["admin", "owner"]},
        ]},
        "priority": 80,
    },
]


class PolicyEngine:
    """
    Part 5: Full enterprise policy evaluation.
    Combines RBAC (role check) + ABAC (attribute check) + org-level policies.
    """

    def __init__(self):
        self._rbac = RBACEngine()
        self._abac = ABACEngine()

    def evaluate(
        self,
        ctx: TenantContext,
        action: str,
        resource_attributes: dict,
        org_policies: list[dict],
        required_permission: Optional[str] = None,
    ) -> PolicyEvalResult:
        reasons: list[str] = []

        # 1. RBAC check first
        if required_permission:
            if not self._rbac.check(ctx, required_permission):
                return PolicyEvalResult(
                    allowed=False, effect="deny",
                    decision=f"Insufficient permissions: '{required_permission}' required",
                    policy_id=None, policy_name="RBAC",
                    requires_approval=False, approval_policy_id=None,
                    audit_required=True, reasons=[f"Role '{ctx.role}' lacks '{required_permission}'"],
                )

        # 2. ABAC policy evaluation
        allowed, reason = self._abac.evaluate(ctx, action, resource_attributes, org_policies)

        if not allowed and reason and reason.startswith("APPROVAL_REQUIRED:"):
            parts = reason.split(":", 2)
            policy_id = parts[1] if len(parts) > 1 else None
            policy_name = parts[2] if len(parts) > 2 else "Approval Policy"
            return PolicyEvalResult(
                allowed=False, effect="require_approval",
                decision=f"Approval required: {policy_name}",
                policy_id=policy_id, policy_name=policy_name,
                requires_approval=True, approval_policy_id=policy_id,
                audit_required=True, reasons=[reason],
            )

        if not allowed:
            reasons.append(reason or "Policy denied")
            return PolicyEvalResult(
                allowed=False, effect="deny",
                decision=f"Access denied: {reasons[0]}",
                policy_id=None, policy_name="Policy",
                requires_approval=False, approval_policy_id=None,
                audit_required=True, reasons=reasons,
            )

        reasons.append(reason or "Access granted")
        return PolicyEvalResult(
            allowed=True, effect="allow",
            decision="Access granted",
            policy_id=None, policy_name=None,
            requires_approval=False, approval_policy_id=None,
            audit_required=False, reasons=reasons,
        )
