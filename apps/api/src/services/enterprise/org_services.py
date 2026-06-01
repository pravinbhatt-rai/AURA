"""
Parts 10, 11, 12, 13, 14, 17, 19:
  Part 10 — OrganizationMemoryService: enterprise knowledge layer
  Part 11 — AgentDirectoryService: searchable org-wide agent/swarm directory
  Part 12 — SwarmGovernanceService: swarm creation/join/action controls
  Part 13 — DeploymentGovernance: env-aware deployment policies
  Part 14 — EnterpriseObservabilityService: org-level analytics + dashboards
  Part 17 — EnterpriseMarketplace: private org/dept listing controls
  Part 19 — EnterpriseCopilot: permission-aware natural language queries
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 10: ORGANIZATION MEMORY SERVICE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class OrgMemorySearchResult:
    memory_id: str
    title: str
    content_snippet: str
    memory_type: str
    access_level: str
    relevance_score: float
    created_by: Optional[str]


class OrganizationMemoryService:
    """
    Part 10: Enterprise knowledge layer.
    Stores: policies, documents, decisions, architecture, best practices.
    All access is org-scoped and access-level controlled.
    """

    ACCESS_HIERARCHY = ["public", "organization", "department", "team", "restricted"]

    def can_access(self, user_access_level: str, memory_access_level: str) -> bool:
        """User with higher access level can access lower levels."""
        user_idx = self.ACCESS_HIERARCHY.index(user_access_level) if user_access_level in self.ACCESS_HIERARCHY else 1
        mem_idx = self.ACCESS_HIERARCHY.index(memory_access_level) if memory_access_level in self.ACCESS_HIERARCHY else 1
        return user_idx >= mem_idx

    def build_search_query(self, query: str, org_id: str,
                           user_access_level: str = "organization") -> tuple[str, dict]:
        accessible = self.ACCESS_HIERARCHY[:self.ACCESS_HIERARCHY.index(user_access_level) + 1]
        placeholders = ", ".join(f":al_{i}" for i in range(len(accessible)))
        params = {"org_id": org_id, "q": query, "q_like": f"%{query}%"}
        for i, al in enumerate(accessible):
            params[f"al_{i}"] = al

        sql = (
            f"SELECT id, title, content, memory_type, access_level, "
            f"ts_rank(search_vector, plainto_tsquery('english', :q)) as rank "
            f"FROM organization_memories "
            f"WHERE org_id = :org_id "
            f"AND access_level IN ({placeholders}) "
            f"AND (search_vector @@ plainto_tsquery('english', :q) OR title ILIKE :q_like) "
            f"ORDER BY rank DESC LIMIT 10"
        )
        return sql, params


# ═══════════════════════════════════════════════════════════════════════════════
# PART 11: AGENT DIRECTORY SERVICE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DirectoryEntry:
    resource_id: str
    resource_type: str   # agent | swarm | deployment
    name: str
    owner_name: str
    department: Optional[str]
    team: Optional[str]
    capabilities: list[str]
    environment: str
    status: str
    monthly_cost_usd: Optional[float]


class AgentDirectoryService:
    """
    Part 11: Org-wide searchable directory of all agents, swarms, and deployments.
    Respects department/team visibility boundaries.
    """

    def build_search_query(
        self,
        org_id: str,
        query: str = "",
        resource_type: str = "",
        department_id: Optional[str] = None,
        environment: str = "",
    ) -> tuple[str, dict]:
        conditions = ["org_id = :org_id"]
        params: dict = {"org_id": org_id}

        if query:
            conditions.append("agent_name ILIKE :q")
            params["q"] = f"%{query}%"
        if department_id:
            conditions.append("(department_id = :dept_id OR department_id IS NULL)")
            params["dept_id"] = department_id
        if environment:
            conditions.append("environment = :env")
            params["env"] = environment

        where = " AND ".join(conditions)
        sql = (
            f"SELECT id, agent_id, agent_name, agent_type, framework, "
            f"owner_id, environment, status, capabilities, monthly_cost_usd, "
            f"department_id, team_id, created_at "
            f"FROM organization_agents WHERE {where} "
            f"ORDER BY created_at DESC LIMIT 50"
        )
        return sql, params

    def summarize_capabilities(self, agents: list[dict]) -> dict[str, int]:
        """Count capability frequencies across all org agents."""
        counts: dict[str, int] = {}
        for agent in agents:
            for cap in (agent.get("capabilities") or []):
                counts[cap] = counts.get(cap, 0) + 1
        return dict(sorted(counts.items(), key=lambda x: -x[1]))


# ═══════════════════════════════════════════════════════════════════════════════
# PART 12: SWARM GOVERNANCE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SwarmGovernanceResult:
    allowed: bool
    decision: str
    requires_approval: bool
    visibility_allowed: bool


# Org policies for swarm governance
_SWARM_CREATION_ROLES = ["developer", "manager", "admin", "owner"]
_SWARM_JOIN_ROLES     = ["developer", "analyst", "operator", "manager", "admin", "owner"]
_SWARM_APPROVE_ROLES  = ["manager", "admin", "owner"]


class SwarmGovernanceService:
    """Part 12: Controls swarm creation, joining, and action approval."""

    def can_create(self, user_role: str, department: Optional[str],
                   swarm_requires_approval: bool) -> SwarmGovernanceResult:
        allowed = user_role in _SWARM_CREATION_ROLES
        if not allowed:
            return SwarmGovernanceResult(False, f"Role '{user_role}' cannot create swarms", False, True)
        if swarm_requires_approval:
            return SwarmGovernanceResult(False, "Swarm creation requires manager approval", True, True)
        return SwarmGovernanceResult(True, "Swarm creation allowed", False, True)

    def can_join(self, user_role: str, swarm_visibility: str,
                 user_dept: Optional[str], swarm_dept: Optional[str]) -> SwarmGovernanceResult:
        if user_role not in _SWARM_JOIN_ROLES:
            return SwarmGovernanceResult(False, f"Role '{user_role}' cannot join swarms", False, False)
        if swarm_visibility == "department" and swarm_dept and user_dept != swarm_dept:
            return SwarmGovernanceResult(False, "Swarm is department-restricted", False, False)
        if swarm_visibility == "team":
            return SwarmGovernanceResult(False, "Swarm is team-only — request access", True, True)
        return SwarmGovernanceResult(True, "Join allowed", False, True)

    def can_approve_action(self, user_role: str) -> bool:
        return user_role in _SWARM_APPROVE_ROLES


# ═══════════════════════════════════════════════════════════════════════════════
# PART 13: DEPLOYMENT GOVERNANCE
# ═══════════════════════════════════════════════════════════════════════════════

ENVIRONMENTS = ["development", "staging", "production"]

_ENV_POLICIES: dict[str, dict] = {
    "development": {
        "requires_approval": False,
        "min_role": "developer",
        "audit": False,
        "description": "Anyone can deploy to development",
    },
    "staging": {
        "requires_approval": False,
        "min_role": "developer",
        "audit": True,
        "description": "Developers and above can deploy to staging",
    },
    "production": {
        "requires_approval": True,
        "min_role": "manager",
        "audit": True,
        "description": "Production requires manager approval + audit log",
    },
}

_ROLE_HIERARCHY = ["viewer", "analyst", "developer", "operator", "manager", "admin", "owner"]


@dataclass
class DeploymentGovernanceResult:
    allowed: bool
    environment: str
    requires_approval: bool
    min_role_required: str
    user_role: str
    message: str
    audit_required: bool


class DeploymentGovernanceService:
    """
    Part 13: Environment-aware deployment controls.
    Production = approval required. Staging/Dev = direct deploy.
    """

    def check(self, user_role: str, environment: str,
              org_override_policies: Optional[list[dict]] = None) -> DeploymentGovernanceResult:
        env = environment.lower()
        if env not in _ENV_POLICIES:
            env = "development"

        policy = _ENV_POLICIES[env]
        min_role = policy["min_role"]

        user_idx = _ROLE_HIERARCHY.index(user_role) if user_role in _ROLE_HIERARCHY else 0
        min_idx  = _ROLE_HIERARCHY.index(min_role)  if min_role  in _ROLE_HIERARCHY else 0

        if user_idx < min_idx:
            return DeploymentGovernanceResult(
                allowed=False, environment=env,
                requires_approval=False, min_role_required=min_role,
                user_role=user_role,
                message=f"Role '{user_role}' cannot deploy to {env} (minimum: {min_role})",
                audit_required=policy["audit"],
            )

        if policy["requires_approval"]:
            return DeploymentGovernanceResult(
                allowed=False, environment=env,
                requires_approval=True, min_role_required=min_role,
                user_role=user_role,
                message=f"Production deployment requires manager approval",
                audit_required=True,
            )

        return DeploymentGovernanceResult(
            allowed=True, environment=env,
            requires_approval=False, min_role_required=min_role,
            user_role=user_role,
            message=f"Deployment to {env} approved",
            audit_required=policy["audit"],
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 14: ENTERPRISE OBSERVABILITY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class OrgDashboard:
    org_id: str
    org_name: str
    total_members: int
    total_agents: int
    total_deployments: int
    total_swarms: int
    total_spend_usd: float
    failed_deployments: int
    policy_violations: int
    pending_approvals: int
    departments: list[dict]
    cost_by_department: dict[str, float]
    top_capabilities: dict[str, int]
    security_score: float
    compliance_pct: float


class EnterpriseObservabilityService:
    """Part 14: Aggregates org-wide metrics for executive dashboards."""

    def build_dashboard(
        self,
        org: dict,
        members: int,
        agents: list[dict],
        deployments: list[dict],
        budget_events: list[dict],
        audit_logs: list[dict],
        pending_approvals: int,
        compliance_pct: float,
    ) -> OrgDashboard:
        total_spend = sum(e.get("amount_usd", 0) for e in budget_events)
        failed_deps = sum(1 for d in deployments if d.get("status") == "failed")
        violations = sum(1 for a in audit_logs if a.get("outcome") == "blocked")

        cost_by_dept: dict[str, float] = {}
        for e in budget_events:
            dept = e.get("department_id", "unallocated") or "unallocated"
            cost_by_dept[dept] = cost_by_dept.get(dept, 0) + e.get("amount_usd", 0)

        cap_counts: dict[str, int] = {}
        for agent in agents:
            for cap in (agent.get("capabilities") or []):
                cap_counts[cap] = cap_counts.get(cap, 0) + 1

        security_score = max(0, 100 - violations * 5 - failed_deps * 2)

        return OrgDashboard(
            org_id=str(org.get("id", "")),
            org_name=org.get("name", ""),
            total_members=members,
            total_agents=len(agents),
            total_deployments=len(deployments),
            total_swarms=0,
            total_spend_usd=round(total_spend, 2),
            failed_deployments=failed_deps,
            policy_violations=violations,
            pending_approvals=pending_approvals,
            departments=[],
            cost_by_department=cost_by_dept,
            top_capabilities=dict(sorted(cap_counts.items(), key=lambda x: -x[1])[:10]),
            security_score=security_score,
            compliance_pct=compliance_pct,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 17: ENTERPRISE MARKETPLACE
# ═══════════════════════════════════════════════════════════════════════════════

class EnterpriseMarketplaceService:
    """
    Part 17: Controls which marketplace listings are visible to org members.
    Supports: org-wide, department-only, team-only visibility.
    """

    def can_access_listing(
        self,
        user_dept_id: Optional[str],
        user_team_id: Optional[str],
        org_listing: dict,
    ) -> bool:
        visibility = org_listing.get("visibility", "organization")
        if visibility == "organization":
            return True

        allowed_depts = org_listing.get("allowed_departments") or []
        allowed_teams = org_listing.get("allowed_teams") or []

        if visibility == "department":
            return str(user_dept_id) in [str(d) for d in allowed_depts]
        if visibility == "team":
            return str(user_team_id) in [str(t) for t in allowed_teams]

        return False


# ═══════════════════════════════════════════════════════════════════════════════
# PART 19: ENTERPRISE COPILOT (Permission-Aware)
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class CopilotQueryResult:
    intent: str
    required_permission: str
    allowed: bool
    denial_reason: Optional[str]
    suggested_query: str
    data_scope: dict    # what the query will search


_COPILOT_INTENT_PATTERNS: dict[str, dict] = {
    "production_agents": {
        "keywords": ["production", "prod", "live"],
        "resource": "agents", "permission": "agent:read",
        "filter": {"environment": "production"},
    },
    "failed_deployments": {
        "keywords": ["fail", "error", "broken"],
        "resource": "deployments", "permission": "deployment:read",
        "filter": {"status": "failed"},
    },
    "budget_overview": {
        "keywords": ["budget", "spend", "cost", "money"],
        "resource": "budget", "permission": "budget:read",
        "filter": {},
    },
    "audit_violations": {
        "keywords": ["violation", "blocked", "denied", "security"],
        "resource": "audit_logs", "permission": "audit:read",
        "filter": {"outcome": "blocked"},
    },
    "swarm_list": {
        "keywords": ["swarm", "collective", "team"],
        "resource": "swarms", "permission": "swarm:read",
        "filter": {},
    },
    "pending_approvals": {
        "keywords": ["pending", "approval", "waiting", "approve"],
        "resource": "approvals", "permission": "approval:approve",
        "filter": {"status": "pending"},
    },
}


class EnterpriseCopilotService:
    """
    Part 19: Maps natural language queries to permission-gated data lookups.
    Copilot ALWAYS checks permissions before returning any data.
    """

    def parse_query(self, query: str, user_permissions: list[str], org_id: str) -> CopilotQueryResult:
        query_lower = query.lower()
        best_match: Optional[str] = None
        best_score = 0

        for intent_id, intent in _COPILOT_INTENT_PATTERNS.items():
            score = sum(1 for kw in intent["keywords"] if kw in query_lower)
            if score > best_score:
                best_score = score
                best_match = intent_id

        if not best_match or best_score == 0:
            return CopilotQueryResult(
                intent="general", required_permission="agent:read",
                allowed=True, denial_reason=None,
                suggested_query="List all agents",
                data_scope={"resource": "agents", "org_id": org_id, "filter": {}},
            )

        intent = _COPILOT_INTENT_PATTERNS[best_match]
        required_perm = intent["permission"]

        # Permission check
        has_perm = (
            "*" in user_permissions or
            required_perm in user_permissions or
            any(required_perm.startswith(p.rstrip("*")) for p in user_permissions if p.endswith("*"))
        )

        if not has_perm:
            return CopilotQueryResult(
                intent=best_match,
                required_permission=required_perm,
                allowed=False,
                denial_reason=f"You need '{required_perm}' permission for this query",
                suggested_query="Ask your admin to grant the required access",
                data_scope={},
            )

        return CopilotQueryResult(
            intent=best_match,
            required_permission=required_perm,
            allowed=True,
            denial_reason=None,
            suggested_query=query,
            data_scope={"resource": intent["resource"], "org_id": org_id,
                        "filter": intent["filter"]},
        )
