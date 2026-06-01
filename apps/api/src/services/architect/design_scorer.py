"""
Engine 9: Design Scorer

Computes the Aura Design Score (0-100) across 6 dimensions.
Formula-based, deterministic, explainable.

Dimensions:
  Cost (15%)          — lower cost = higher score
  Scalability (20%)   — multi-agent, parallel, horizontal scale
  Reliability (20%)   — retries, fallbacks, monitoring, human approval
  Security (20%)      — audit trail, encryption, RBAC, approval gates
  Maintainability (15%)— local models, open source, simple tools
  Simplicity (10%)    — fewer components = higher score
"""
from __future__ import annotations

from dataclasses import dataclass

from .architecture_generator import ArchitectureBlueprint
from .registries import MODEL_REGISTRY, TOOL_REGISTRY
from .validator import ValidationResult


@dataclass
class DesignScore:
    overall: float          # 0-100
    cost: float
    scalability: float
    reliability: float
    security: float
    maintainability: float
    simplicity: float
    breakdown: dict
    grade: str              # A+ | A | B | C | D | F


_WEIGHTS = {
    "cost": 0.15,
    "scalability": 0.20,
    "reliability": 0.20,
    "security": 0.20,
    "maintainability": 0.15,
    "simplicity": 0.10,
}


class DesignScorer:

    def score(self, blueprint: ArchitectureBlueprint,
              validation: ValidationResult) -> DesignScore:
        breakdown = {}

        cost = self._score_cost(blueprint, breakdown)
        scalability = self._score_scalability(blueprint, breakdown)
        reliability = self._score_reliability(blueprint, validation, breakdown)
        security = self._score_security(blueprint, validation, breakdown)
        maintainability = self._score_maintainability(blueprint, breakdown)
        simplicity = self._score_simplicity(blueprint, breakdown)

        # Penalty for validation errors
        error_penalty = validation.error_count * 10
        warning_penalty = validation.warning_count * 3

        overall = (
            cost * _WEIGHTS["cost"] +
            scalability * _WEIGHTS["scalability"] +
            reliability * _WEIGHTS["reliability"] +
            security * _WEIGHTS["security"] +
            maintainability * _WEIGHTS["maintainability"] +
            simplicity * _WEIGHTS["simplicity"]
        ) * 100 - error_penalty - warning_penalty

        overall = max(0.0, min(100.0, overall))

        grade = self._grade(overall)

        return DesignScore(
            overall=round(overall, 1),
            cost=round(cost * 100, 1),
            scalability=round(scalability * 100, 1),
            reliability=round(reliability * 100, 1),
            security=round(security * 100, 1),
            maintainability=round(maintainability * 100, 1),
            simplicity=round(simplicity * 100, 1),
            breakdown=breakdown,
            grade=grade,
        )

    def _score_cost(self, bp: ArchitectureBlueprint, bd: dict) -> float:
        monthly = bp.cost_estimate.get("estimated_monthly_at_10k_requests", 0)
        # Lower cost = better score
        if monthly == 0:      score = 1.0
        elif monthly < 10:    score = 0.95
        elif monthly < 50:    score = 0.85
        elif monthly < 150:   score = 0.70
        elif monthly < 500:   score = 0.50
        else:                 score = 0.30

        # Bonus for free tools
        free_ratio = len(bp.cost_estimate.get("free_tools", [])) / max(
            len(bp.cost_estimate.get("free_tools", [])) + len(bp.cost_estimate.get("paid_tools", [])), 1)
        score = min(score + free_ratio * 0.1, 1.0)

        # Bonus for local models
        local_count = sum(
            1 for a in bp.model_assignments
            if MODEL_REGISTRY.get(a["primary_model"]) and MODEL_REGISTRY[a["primary_model"]].local
        )
        if local_count > 0: score = min(score + 0.05, 1.0)

        bd["cost"] = {"monthly_est": monthly, "free_tool_ratio": round(free_ratio, 2),
                      "local_models": local_count, "score": round(score, 3)}
        return score

    def _score_scalability(self, bp: ArchitectureBlueprint, bd: dict) -> float:
        scale = bp.scale_estimate
        score = 0.5  # baseline

        # Multi-agent bonus
        if scale.get("agent_count", 1) > 1: score += 0.15
        # Parallel workflows
        if scale.get("parallel_workflows", 0) > 0: score += 0.10
        # Horizontal scale ready
        if scale.get("horizontal_scale_ready"): score += 0.10
        # Memory systems (more = better scaling)
        mem_count = scale.get("memory_systems", 1)
        score += min(mem_count * 0.03, 0.15)
        # Low latency
        latency = scale.get("estimated_p95_latency_ms", 5000)
        if latency < 1000: score += 0.10
        elif latency < 3000: score += 0.05

        score = min(score, 1.0)
        bd["scalability"] = {"agent_count": scale.get("agent_count", 1),
                             "parallel_steps": scale.get("parallel_workflows", 0),
                             "score": round(score, 3)}
        return score

    def _score_reliability(self, bp: ArchitectureBlueprint,
                            val: ValidationResult, bd: dict) -> float:
        score = 0.5
        # Workflow retry
        retry_count = sum(1 for w in bp.workflows if w.get("has_retry"))
        if retry_count == len(bp.workflows) and bp.workflows: score += 0.15
        # Fallback models
        fallback_count = sum(1 for a in bp.model_assignments if a.get("fallback_model"))
        if fallback_count == len(bp.model_assignments): score += 0.15
        # Notifications capability
        if "notifications" in bp.capabilities: score += 0.10
        # Monitoring capability
        if "monitoring" in bp.capabilities: score += 0.10
        # Penalty for reliability validation failures
        rel_findings = [f for f in val.findings if f.category == "reliability"]
        score -= len([f for f in rel_findings if f.severity == "warning"]) * 0.05
        score -= len([f for f in rel_findings if f.severity == "error"]) * 0.15

        score = max(0.0, min(score, 1.0))
        bd["reliability"] = {"retry_workflows": retry_count, "fallback_models": fallback_count,
                             "score": round(score, 3)}
        return score

    def _score_security(self, bp: ArchitectureBlueprint,
                         val: ValidationResult, bd: dict) -> float:
        score = 0.6
        # Audit trail (decision memory)
        has_audit = any(m.get("name") == "decision_memory" for m in bp.memory_architecture)
        if has_audit: score += 0.15
        # Human approval for high-stakes
        has_approval = any(w.get("has_human_approval") for w in bp.workflows)
        if has_approval: score += 0.10
        # Security scanning capability
        if "security_scanning" in bp.capabilities: score += 0.05
        # Tools with high security score
        high_sec_tools = sum(
            1 for t in bp.tools
            if TOOL_REGISTRY.get(t.get("tool", "")) and
               TOOL_REGISTRY[t["tool"]].security_score >= 0.90
        )
        score += min(high_sec_tools * 0.02, 0.10)
        # Penalty for security findings
        sec_findings = [f for f in val.findings if f.category == "security"]
        score -= len([f for f in sec_findings if f.severity == "error"]) * 0.20
        score -= len([f for f in sec_findings if f.severity == "warning"]) * 0.08

        score = max(0.0, min(score, 1.0))
        bd["security"] = {"has_audit_trail": has_audit, "has_human_approval": has_approval,
                          "score": round(score, 3)}
        return score

    def _score_maintainability(self, bp: ArchitectureBlueprint, bd: dict) -> float:
        score = 0.6
        # Open-source tools
        oss_count = sum(
            1 for t in bp.tools
            if TOOL_REGISTRY.get(t.get("tool", "")) and TOOL_REGISTRY[t["tool"]].open_source
        )
        score += min(oss_count * 0.03, 0.15)
        # Local model options
        local_models = sum(
            1 for a in bp.model_assignments
            if MODEL_REGISTRY.get(a["primary_model"]) and MODEL_REGISTRY[a["primary_model"]].local
        )
        if local_models > 0: score += 0.10
        # Simple tool setup
        easy_setup = sum(
            1 for t in bp.tools
            if TOOL_REGISTRY.get(t.get("tool", "")) and
               TOOL_REGISTRY[t["tool"]].setup_complexity in ("trivial", "easy")
        )
        score += min(easy_setup * 0.02, 0.15)

        score = min(score, 1.0)
        bd["maintainability"] = {"oss_tools": oss_count, "local_models": local_models,
                                 "score": round(score, 3)}
        return score

    def _score_simplicity(self, bp: ArchitectureBlueprint, bd: dict) -> float:
        # Fewer components = simpler = higher score
        component_count = (len(bp.capabilities) + len(bp.tools) +
                          len(bp.agents) + len(bp.memory_architecture))
        if component_count <= 5:    score = 1.0
        elif component_count <= 10: score = 0.85
        elif component_count <= 15: score = 0.70
        elif component_count <= 25: score = 0.55
        else:                       score = 0.40

        bd["simplicity"] = {"component_count": component_count, "score": round(score, 3)}
        return score

    def _grade(self, score: float) -> str:
        if score >= 90: return "A+"
        if score >= 80: return "A"
        if score >= 70: return "B"
        if score >= 60: return "C"
        if score >= 50: return "D"
        return "F"
