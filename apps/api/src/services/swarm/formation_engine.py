"""
Parts 2, 12, 13, 20: Formation, Leadership, Task Decomposition, Enterprise Swarms.

Part 2  — SwarmFormationEngine: auto-assemble optimal teams from a goal
Part 12 — LeadershipEngine: dynamic leader selection per task domain
Part 13 — TaskDecompositionEngine: break complex goals into dependency DAGs
Part 20 — EnterpriseSwarmManager: department/org scoping + cross-team swarms
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: SWARM FORMATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SwarmRole:
    role: str
    agent_name: str
    capabilities: list[str]
    framework: str
    voting_weight: float
    description: str


@dataclass
class SwarmBlueprint:
    name: str
    domain: str
    goal: str
    roles: list[SwarmRole]
    consensus_threshold: float
    voting_strategy: str
    tags: list[str]
    rationale: str


# Domain → required roles + capabilities
_DOMAIN_BLUEPRINTS: dict[str, dict] = {
    "trading": {
        "name": "Trading Intelligence Swarm",
        "roles": [
            {"role": "researcher",     "name": "Research Agent",    "caps": ["web_search", "data_analysis"],     "fw": "langgraph",     "weight": 1.0},
            {"role": "predictor",      "name": "Prediction Agent",  "caps": ["reasoning", "data_analysis"],      "fw": "pydantic_ai",   "weight": 1.2},
            {"role": "risk_analyst",   "name": "Risk Agent",        "caps": ["reasoning", "data_analysis"],      "fw": "openai_agents", "weight": 1.3},
            {"role": "executor",       "name": "Execution Agent",   "caps": ["trading", "api_calling"],          "fw": "langgraph",     "weight": 0.8},
            {"role": "observer",       "name": "Monitor Agent",     "caps": ["notifications", "data_analysis"],  "fw": "custom",        "weight": 0.7},
        ],
        "consensus": 0.60, "voting": "weighted",
        "tags": ["finance", "trading", "prediction"],
    },
    "healthcare": {
        "name": "Doctor Appointment Swarm",
        "roles": [
            {"role": "communicator",   "name": "Voice Agent",       "caps": ["voice_speech", "api_calling"],     "fw": "pydantic_ai",   "weight": 1.0},
            {"role": "planner",        "name": "Scheduler Agent",   "caps": ["calendar", "planning"],            "fw": "langgraph",     "weight": 1.1},
            {"role": "coordinator",    "name": "Coordinator Agent", "caps": ["multi_agent", "reasoning"],        "fw": "crewai",        "weight": 1.2},
            {"role": "observer",       "name": "Reminder Agent",    "caps": ["notifications", "email"],          "fw": "custom",        "weight": 0.9},
            {"role": "qa",             "name": "QA Agent",          "caps": ["reasoning", "document_processing"],"fw": "openai_agents", "weight": 1.0},
        ],
        "consensus": 0.67, "voting": "capability_based",
        "tags": ["healthcare", "scheduling", "voice"],
    },
    "content": {
        "name": "Content Creation Swarm",
        "roles": [
            {"role": "researcher",     "name": "Research Agent",    "caps": ["web_search", "data_analysis"],     "fw": "langgraph",     "weight": 1.1},
            {"role": "domain_expert",  "name": "SEO Agent",         "caps": ["web_search", "reasoning"],         "fw": "crewai",        "weight": 1.0},
            {"role": "executor",       "name": "Writer Agent",      "caps": ["write", "document_processing"],    "fw": "openai_agents", "weight": 1.0},
            {"role": "qa",             "name": "Editor Agent",      "caps": ["reasoning", "document_processing"],"fw": "pydantic_ai",   "weight": 1.2},
            {"role": "observer",       "name": "Publisher Agent",   "caps": ["api_calling", "notifications"],    "fw": "custom",        "weight": 0.8},
        ],
        "consensus": 0.67, "voting": "majority",
        "tags": ["content", "seo", "writing"],
    },
    "research": {
        "name": "Research Intelligence Swarm",
        "roles": [
            {"role": "researcher",     "name": "Search Agent",      "caps": ["web_search", "web_scraping"],      "fw": "langgraph",     "weight": 1.0},
            {"role": "researcher",     "name": "Analysis Agent",    "caps": ["data_analysis", "reasoning"],      "fw": "langgraph",     "weight": 1.1},
            {"role": "predictor",      "name": "Synthesis Agent",   "caps": ["reasoning", "write"],              "fw": "openai_agents", "weight": 1.0},
            {"role": "qa",             "name": "Fact-Check Agent",  "caps": ["web_search", "reasoning"],         "fw": "pydantic_ai",   "weight": 1.3},
        ],
        "consensus": 0.75, "voting": "expert",
        "tags": ["research", "intelligence", "data"],
    },
    "engineering": {
        "name": "Engineering Swarm",
        "roles": [
            {"role": "planner",        "name": "Architect Agent",   "caps": ["reasoning", "planning"],           "fw": "langgraph",     "weight": 1.3},
            {"role": "executor",       "name": "Backend Agent",     "caps": ["api_calling", "database_query"],   "fw": "openai_agents", "weight": 1.0},
            {"role": "executor",       "name": "Frontend Agent",    "caps": ["write", "api_calling"],            "fw": "openai_agents", "weight": 1.0},
            {"role": "qa",             "name": "QA Agent",          "caps": ["reasoning", "api_calling"],        "fw": "pydantic_ai",   "weight": 1.2},
            {"role": "observer",       "name": "DevOps Agent",      "caps": ["api_calling", "notifications"],    "fw": "custom",        "weight": 1.0},
        ],
        "consensus": 0.67, "voting": "weighted",
        "tags": ["engineering", "saas", "software"],
    },
    "support": {
        "name": "Customer Support Swarm",
        "roles": [
            {"role": "communicator",   "name": "Intake Agent",      "caps": ["reasoning", "email"],              "fw": "pydantic_ai",   "weight": 1.0},
            {"role": "domain_expert",  "name": "Knowledge Agent",   "caps": ["document_processing", "reasoning"],"fw": "langgraph",     "weight": 1.2},
            {"role": "executor",       "name": "Response Agent",    "caps": ["write", "email"],                  "fw": "openai_agents", "weight": 1.0},
            {"role": "coordinator",    "name": "Escalation Agent",  "caps": ["multi_agent", "notifications"],    "fw": "crewai",        "weight": 1.1},
        ],
        "consensus": 0.60, "voting": "majority",
        "tags": ["support", "customer", "helpdesk"],
    },
}

_DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "trading":     ["trade", "trading", "crypto", "stock", "invest", "portfolio", "hedge", "fund", "bitcoin", "btc"],
    "healthcare":  ["doctor", "appointment", "clinic", "medical", "health", "patient", "schedule", "hospital"],
    "content":     ["content", "blog", "seo", "write", "article", "publish", "media", "marketing"],
    "research":    ["research", "investigate", "analyze", "intelligence", "data", "report", "study"],
    "engineering": ["saas", "build", "software", "app", "backend", "frontend", "code", "engineering", "startup"],
    "support":     ["support", "helpdesk", "customer", "service", "ticket", "faq"],
}


class SwarmFormationEngine:
    """
    Part 2: Auto-assembles optimal swarm teams from a natural language goal.
    Zero LLM calls — pure domain keyword matching + role template library.
    """

    def form(self, goal: str, name: str = "") -> SwarmBlueprint:
        domain = self._detect_domain(goal)
        template = _DOMAIN_BLUEPRINTS.get(domain, _DOMAIN_BLUEPRINTS["research"])

        roles = [
            SwarmRole(
                role=r["role"], agent_name=r["name"],
                capabilities=r["caps"], framework=r["fw"],
                voting_weight=r["weight"],
                description=f"{r['name']} handles {', '.join(r['caps'][:2])}",
            )
            for r in template["roles"]
        ]

        swarm_name = name or template["name"]
        rationale = (
            f"Assembled {len(roles)} agents for '{domain}' domain. "
            f"Uses {template['voting']} voting with {int(template['consensus'] * 100)}% consensus threshold. "
            f"Leader will be dynamically selected per task."
        )

        return SwarmBlueprint(
            name=swarm_name, domain=domain, goal=goal,
            roles=roles,
            consensus_threshold=template["consensus"],
            voting_strategy=template["voting"],
            tags=template["tags"],
            rationale=rationale,
        )

    def _detect_domain(self, goal: str) -> str:
        goal_lower = goal.lower()
        scores: dict[str, int] = {}
        for domain, keywords in _DOMAIN_KEYWORDS.items():
            scores[domain] = sum(1 for kw in keywords if kw in goal_lower)
        return max(scores, key=lambda d: scores[d]) if any(scores.values()) else "research"


# ═══════════════════════════════════════════════════════════════════════════════
# PART 12: LEADERSHIP ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

# Task domain → best role for leadership
_LEADERSHIP_ROLE_MAP: dict[str, str] = {
    "research":   "researcher",
    "analysis":   "domain_expert",
    "prediction": "predictor",
    "risk":       "risk_analyst",
    "execution":  "executor",
    "planning":   "planner",
    "qa":         "qa",
    "communication": "communicator",
    "coordination":  "coordinator",
}

_TASK_DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "research":    ["research", "search", "find", "gather", "collect"],
    "analysis":    ["analyze", "evaluate", "assess", "score", "measure"],
    "prediction":  ["predict", "forecast", "probability", "estimate", "will"],
    "risk":        ["risk", "danger", "threat", "vulnerability", "compliance"],
    "execution":   ["execute", "trade", "buy", "sell", "run", "deploy", "send"],
    "planning":    ["plan", "schedule", "design", "architect", "strategy"],
    "qa":          ["validate", "check", "verify", "test", "review", "quality"],
    "communication": ["communicate", "message", "notify", "call", "email"],
    "coordination":  ["coordinate", "orchestrate", "manage", "assign"],
}


@dataclass
class LeadershipDecision:
    leader_member_id: str
    leader_name: str
    task_domain: str
    selection_score: float
    reason: str


class LeadershipEngine:
    """
    Part 12: Selects the best leader for a given task based on:
    1. Task domain match → preferred role
    2. Reputation score
    3. Prediction accuracy
    """

    def select_leader(
        self, task_description: str, members: list[dict]
    ) -> LeadershipDecision:
        task_domain = self._detect_task_domain(task_description)
        preferred_role = _LEADERSHIP_ROLE_MAP.get(task_domain, "coordinator")

        best_member = None
        best_score = -1.0

        for m in members:
            score = 0.0
            # Role match is the primary factor
            if m.get("role") == preferred_role:
                score += 50.0
            elif m.get("role") in ("coordinator", "planner"):
                score += 20.0

            # Reputation bonus
            score += m.get("reputation_score", 0.5) * 30

            # Prediction accuracy bonus
            acc = m.get("prediction_accuracy")
            if acc is not None:
                score += acc * 20

            if score > best_score:
                best_score = score
                best_member = m

        if not best_member and members:
            best_member = members[0]
            best_score = 30.0

        if not best_member:
            return LeadershipDecision("unknown", "No Leader", task_domain, 0.0, "No members")

        return LeadershipDecision(
            leader_member_id=str(best_member.get("id", "")),
            leader_name=best_member.get("agent_name", "Unknown"),
            task_domain=task_domain,
            selection_score=round(best_score, 2),
            reason=(
                f"Selected as leader for '{task_domain}' task. "
                f"Role '{best_member.get('role')}' matched preferred '{preferred_role}'. "
                f"Reputation: {best_member.get('reputation_score', 0.5):.2f}."
            ),
        )

    def _detect_task_domain(self, task: str) -> str:
        task_lower = task.lower()
        scores: dict[str, int] = {}
        for domain, kws in _TASK_DOMAIN_KEYWORDS.items():
            scores[domain] = sum(1 for kw in kws if kw in task_lower)
        return max(scores, key=lambda d: scores[d]) if any(scores.values()) else "coordination"


# ═══════════════════════════════════════════════════════════════════════════════
# PART 13: TASK DECOMPOSITION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DecomposedTask:
    title: str
    description: str
    depth: int
    order_index: int
    priority: int
    depends_on_indices: list[int]   # indices into the flat task list
    preferred_role: str
    estimated_ms: int
    subtasks: list["DecomposedTask"] = field(default_factory=list)


# Goal domain → decomposition templates
_DECOMPOSITION_TEMPLATES: dict[str, list[dict]] = {
    "trading": [
        {"title": "Market Data Collection",  "role": "researcher",   "priority": 10, "deps": [],  "ms": 2000},
        {"title": "Technical Analysis",      "role": "researcher",   "priority": 9,  "deps": [0], "ms": 3000},
        {"title": "Fundamental Analysis",    "role": "domain_expert","priority": 9,  "deps": [0], "ms": 3000},
        {"title": "Risk Assessment",         "role": "risk_analyst", "priority": 8,  "deps": [1, 2], "ms": 2000},
        {"title": "Generate Prediction",     "role": "predictor",    "priority": 8,  "deps": [1, 2], "ms": 1500},
        {"title": "Swarm Vote on Strategy",  "role": "coordinator",  "priority": 7,  "deps": [3, 4], "ms": 500},
        {"title": "Execute Strategy",        "role": "executor",     "priority": 6,  "deps": [5], "ms": 1000},
        {"title": "Monitor & Alert",         "role": "observer",     "priority": 5,  "deps": [6], "ms": 0},
    ],
    "engineering": [
        {"title": "Requirements Gathering",  "role": "planner",      "priority": 10, "deps": [],  "ms": 2000},
        {"title": "System Architecture",     "role": "planner",      "priority": 9,  "deps": [0], "ms": 3000},
        {"title": "Backend Development",     "role": "executor",     "priority": 8,  "deps": [1], "ms": 8000},
        {"title": "Frontend Development",    "role": "executor",     "priority": 8,  "deps": [1], "ms": 6000},
        {"title": "Database Design",         "role": "executor",     "priority": 8,  "deps": [1], "ms": 2000},
        {"title": "Integration Testing",     "role": "qa",           "priority": 7,  "deps": [2, 3, 4], "ms": 3000},
        {"title": "Deployment Setup",        "role": "executor",     "priority": 6,  "deps": [5], "ms": 2000},
        {"title": "Documentation",           "role": "executor",     "priority": 5,  "deps": [5], "ms": 1500},
    ],
    "research": [
        {"title": "Define Research Scope",   "role": "planner",      "priority": 10, "deps": [],  "ms": 1000},
        {"title": "Primary Data Gathering",  "role": "researcher",   "priority": 9,  "deps": [0], "ms": 4000},
        {"title": "Secondary Research",      "role": "researcher",   "priority": 9,  "deps": [0], "ms": 3000},
        {"title": "Data Analysis",           "role": "domain_expert","priority": 8,  "deps": [1, 2], "ms": 3000},
        {"title": "Fact Verification",       "role": "qa",           "priority": 8,  "deps": [1, 2], "ms": 2000},
        {"title": "Synthesis & Insights",    "role": "predictor",    "priority": 7,  "deps": [3, 4], "ms": 2000},
        {"title": "Report Generation",       "role": "executor",     "priority": 6,  "deps": [5], "ms": 2000},
    ],
    "healthcare": [
        {"title": "Intake & Triage",         "role": "communicator", "priority": 10, "deps": [],  "ms": 1000},
        {"title": "Check Provider Availability","role": "planner",   "priority": 9,  "deps": [0], "ms": 1500},
        {"title": "Book Appointment",        "role": "planner",      "priority": 8,  "deps": [1], "ms": 1000},
        {"title": "Patient Confirmation",    "role": "communicator", "priority": 7,  "deps": [2], "ms": 500},
        {"title": "Send Reminders",          "role": "observer",     "priority": 6,  "deps": [3], "ms": 0},
        {"title": "Post-Visit Follow-up",    "role": "communicator", "priority": 5,  "deps": [4], "ms": 0},
    ],
    "content": [
        {"title": "Topic Research",          "role": "researcher",   "priority": 10, "deps": [],  "ms": 3000},
        {"title": "Keyword Analysis",        "role": "domain_expert","priority": 9,  "deps": [0], "ms": 2000},
        {"title": "Outline Generation",      "role": "executor",     "priority": 8,  "deps": [0, 1], "ms": 1000},
        {"title": "Content Drafting",        "role": "executor",     "priority": 7,  "deps": [2], "ms": 3000},
        {"title": "SEO Optimization",        "role": "domain_expert","priority": 7,  "deps": [3], "ms": 1500},
        {"title": "Editorial Review",        "role": "qa",           "priority": 6,  "deps": [4], "ms": 1500},
        {"title": "Publication",             "role": "observer",     "priority": 5,  "deps": [5], "ms": 500},
    ],
}


class TaskDecompositionEngine:
    """
    Part 13: Breaks a high-level goal into a dependency DAG of subtasks.
    Each task maps to a preferred role, priority, and estimated duration.
    """

    def decompose(self, goal: str, domain: str) -> list[DecomposedTask]:
        template = _DECOMPOSITION_TEMPLATES.get(domain, _DECOMPOSITION_TEMPLATES["research"])

        tasks = [
            DecomposedTask(
                title=t["title"],
                description=f"{t['title']} for: {goal[:80]}",
                depth=0,
                order_index=i,
                priority=t["priority"],
                depends_on_indices=t["deps"],
                preferred_role=t["role"],
                estimated_ms=t["ms"],
            )
            for i, t in enumerate(template)
        ]
        return tasks

    def estimate_total_ms(self, tasks: list[DecomposedTask]) -> int:
        """Critical path estimation (longest dependency chain)."""
        if not tasks:
            return 0
        # Build completion times via topological pass
        times: list[int] = [0] * len(tasks)
        for i, task in enumerate(tasks):
            dep_max = max((times[d] for d in task.depends_on_indices), default=0)
            times[i] = dep_max + task.estimated_ms
        return max(times)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 20: ENTERPRISE SWARM MANAGER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class EnterpriseSwarmConfig:
    org_id: str
    department: str
    swarm_type: str   # department | organization | cross_team | external
    allowed_domains: list[str]
    max_members: int
    require_human_approval: bool
    audit_all_decisions: bool
    data_classification: str   # public | internal | confidential | restricted


_ENTERPRISE_PRESETS: dict[str, dict] = {
    "finance":        {"max": 8,  "approval": True,  "audit": True,  "classification": "confidential"},
    "engineering":    {"max": 10, "approval": False, "audit": True,  "classification": "internal"},
    "legal":          {"max": 5,  "approval": True,  "audit": True,  "classification": "restricted"},
    "marketing":      {"max": 6,  "approval": False, "audit": False, "classification": "internal"},
    "hr":             {"max": 4,  "approval": True,  "audit": True,  "classification": "restricted"},
    "product":        {"max": 8,  "approval": False, "audit": False, "classification": "internal"},
    "operations":     {"max": 6,  "approval": True,  "audit": True,  "classification": "confidential"},
}


class EnterpriseSwarmManager:
    """Part 20: Applies org-level governance rules to swarm configurations."""

    def configure(self, org_id: str, department: str,
                  swarm_type: str = "department") -> EnterpriseSwarmConfig:
        preset = _ENTERPRISE_PRESETS.get(department.lower(), {
            "max": 6, "approval": False, "audit": True, "classification": "internal"
        })
        return EnterpriseSwarmConfig(
            org_id=org_id, department=department, swarm_type=swarm_type,
            allowed_domains=list(_DECOMPOSITION_TEMPLATES.keys()),
            max_members=preset["max"],
            require_human_approval=preset["approval"],
            audit_all_decisions=preset["audit"],
            data_classification=preset["classification"],
        )

    def validate_swarm(self, blueprint: SwarmBlueprint, config: EnterpriseSwarmConfig) -> list[str]:
        """Returns list of policy violations (empty = OK)."""
        violations: list[str] = []
        if len(blueprint.roles) > config.max_members:
            violations.append(
                f"Team size {len(blueprint.roles)} exceeds org limit of {config.max_members}"
            )
        if blueprint.domain not in [d.lower() for d in config.allowed_domains]:
            violations.append(f"Domain '{blueprint.domain}' not in org allowed list")
        return violations
