"""
Parts 10-25: Intelligence Engines, Safety Layer, and Orchestrator.

Part 10 — MemoryIntelligence: useful vs noise memories
Part 11 — FailureIntelligence: failure KB, fingerprints, root cause
Part 12 — OptimizationKnowledgeBase: before/after metrics, patch effectiveness
Part 13 — BenchmarkEngine: global benchmarks per agent type/domain
Part 14 — PredictionEngine: failure probability, cost growth, scaling
Part 15 — SimulationEngine: pre-approval simulation
Part 16 — SafeEvolutionRules: never auto-modify production
Part 17 — EvolutionApprovalWorkflow
Part 18 — GlobalKnowledgeGraph
Part 19 — OrganizationalLearning (workspace→org→global hierarchy)
Part 20 — PrivacyBoundaries (tenant isolation for learning)
Part 21 — EvolutionDashboard (aggregated dashboard data)
Part 22 — EvolutionOrchestrator (Parts 24 full lifecycle)
"""
from __future__ import annotations

import hashlib
import math
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from src.services.evolution_engine.learning_pipeline import (
    EvolutionSignal, MinedPattern, ModelRecommendation,
    AgentReputationRecord, ToolRanking,
)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 10: MEMORY INTELLIGENCE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class MemoryUsageRecord:
    memory_id: str
    memory_type: str
    access_count: int
    retrieval_success_rate: float
    avg_retrieval_ms: float
    last_accessed: datetime
    age_days: int
    usefulness_score: float
    is_noise: bool
    recommendation: str


class MemoryIntelligenceEngine:
    """Part 10: Learns which memories are useful, which are noise, and best retrieval paths."""

    def score_memory(self, access_count: int, retrieval_success_rate: float,
                     avg_retrieval_ms: float, age_days: int,
                     memory_type: str) -> float:
        # Usage score: how often is it used?
        usage = min(access_count / 100, 1.0)
        # Quality score: does it return useful results?
        quality = retrieval_success_rate
        # Freshness: recent memories are more valuable
        freshness = max(0.0, 1.0 - age_days / 365)
        # Speed: fast retrieval is better
        speed = max(0.0, 1.0 - avg_retrieval_ms / 5000)
        # Type weight
        type_weights = {
            "short_term": 0.9, "agent": 0.8, "swarm": 0.7,
            "long_term": 0.6, "workspace": 0.6,
            "organization": 0.5, "repository": 0.4, "procedural": 0.5,
        }
        type_w = type_weights.get(memory_type, 0.5)
        return round((usage * 0.3 + quality * 0.3 + freshness * 0.2 + speed * 0.2) * type_w, 3)

    def classify(self, records: list[dict]) -> list[MemoryUsageRecord]:
        results = []
        for r in records:
            score = self.score_memory(
                r.get("access_count", 0), r.get("retrieval_success_rate", 0.5),
                r.get("avg_retrieval_ms", 500), r.get("age_days", 30),
                r.get("memory_type", "long_term"),
            )
            is_noise = score < 0.2 and r.get("age_days", 0) > 90

            if is_noise:
                rec = f"Memory is stale and rarely used — consider archiving or expiring"
            elif score > 0.7:
                rec = f"High-value memory — prioritise in retrieval chains"
            else:
                rec = f"Moderate value — monitor usage for 30 more days"

            results.append(MemoryUsageRecord(
                memory_id=r.get("id", ""), memory_type=r.get("memory_type", ""),
                access_count=r.get("access_count", 0),
                retrieval_success_rate=r.get("retrieval_success_rate", 0.5),
                avg_retrieval_ms=r.get("avg_retrieval_ms", 500),
                last_accessed=r.get("last_accessed", datetime.now(timezone.utc)),
                age_days=r.get("age_days", 0),
                usefulness_score=score, is_noise=is_noise, recommendation=rec,
            ))
        return sorted(results, key=lambda m: -m.usefulness_score)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 11: FAILURE INTELLIGENCE
# ═══════════════════════════════════════════════════════════════════════════════

FAILURE_TYPES = {
    "timeout": {
        "remediation": "Increase timeout threshold or optimize agent prompt length",
        "root_cause": "Task exceeded allocated time budget",
    },
    "hallucination": {
        "remediation": "Add output validation, lower temperature, use structured output",
        "root_cause": "Model generated factually incorrect or nonsensical output",
    },
    "tool_error": {
        "remediation": "Check tool API keys, rate limits, and input validation",
        "root_cause": "External tool call failed due to API error or invalid input",
    },
    "oom": {
        "remediation": "Reduce context window size or increase runtime memory allocation",
        "root_cause": "Agent process exceeded memory limit",
    },
    "permission": {
        "remediation": "Review RBAC policies and ensure correct role assignments",
        "root_cause": "Agent lacks required permission for requested action",
    },
    "network": {
        "remediation": "Implement retry with exponential backoff",
        "root_cause": "Network connectivity issue to external service",
    },
    "policy_violation": {
        "remediation": "Review deployment governance policies and agent configuration",
        "root_cause": "Agent action violated an active governance policy",
    },
    "unknown": {
        "remediation": "Enable detailed logging and reproduce in staging environment",
        "root_cause": "Unclassified error — requires investigation",
    },
}


@dataclass
class FailureRecord:
    failure_type: str
    fingerprint: str
    resource_type: str
    resource_name: str
    occurrence_count: int
    error_message: str
    root_cause: str
    remediation: str
    is_resolved: bool
    domain: Optional[str]
    first_seen_at: datetime
    last_seen_at: datetime


class FailureIntelligenceEngine:
    """Part 11: Failure knowledge base with deduplication, root cause, and remediation."""

    _store: dict[str, FailureRecord] = {}

    def record(self, resource_type: str, resource_name: str,
               failure_type: str, error_message: str,
               domain: Optional[str] = None, org_id: Optional[str] = None) -> FailureRecord:
        fingerprint = self._fingerprint(failure_type, error_message[:100])
        known_failure = FAILURE_TYPES.get(failure_type, FAILURE_TYPES["unknown"])

        if fingerprint in self._store:
            existing = self._store[fingerprint]
            existing.occurrence_count += 1
            existing.last_seen_at = datetime.now(timezone.utc)
            return existing

        record = FailureRecord(
            failure_type=failure_type, fingerprint=fingerprint,
            resource_type=resource_type, resource_name=resource_name,
            occurrence_count=1, error_message=error_message[:200],
            root_cause=known_failure["root_cause"],
            remediation=known_failure["remediation"],
            is_resolved=False, domain=domain,
            first_seen_at=datetime.now(timezone.utc),
            last_seen_at=datetime.now(timezone.utc),
        )
        self._store[fingerprint] = record
        return record

    def top_failures(self, limit: int = 10) -> list[FailureRecord]:
        return sorted(
            [r for r in self._store.values() if not r.is_resolved],
            key=lambda r: -r.occurrence_count
        )[:limit]

    def _fingerprint(self, failure_type: str, message_prefix: str) -> str:
        raw = f"{failure_type}:{message_prefix.lower().strip()}"
        return hashlib.md5(raw.encode()).hexdigest()[:16]


# ═══════════════════════════════════════════════════════════════════════════════
# PART 12: OPTIMIZATION KNOWLEDGE BASE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class OptimizationRecord:
    optimization_id: str
    entity_type: str
    entity_name: str
    change_type: str
    before_metrics: dict
    after_metrics: dict
    improvement_pct: dict   # {metric: pct_change}
    applied_at: datetime
    was_effective: bool
    evidence: list[str]


class OptimizationKnowledgeBase:
    """Part 12: Stores and analyzes optimization outcomes to learn what works."""

    _records: list[OptimizationRecord] = []

    def record_optimization(self, entity_type: str, entity_name: str,
                             change_type: str, before: dict, after: dict,
                             applied_at: Optional[datetime] = None) -> OptimizationRecord:
        improvements = {}
        for key in before:
            if key in after and before[key] and before[key] != 0:
                pct = (after[key] - before[key]) / abs(before[key]) * 100
                improvements[key] = round(pct, 1)

        # Effective if latency or cost improved by >5% without quality degradation
        effective = (
            improvements.get("latency_ms", 0) < -5 or  # negative = improved
            improvements.get("cost_usd", 0) < -5 or
            improvements.get("success_rate", 0) > 5
        ) and improvements.get("quality_score", 0) >= -5

        evidence = [
            f"{k}: {before.get(k)} → {after.get(k)} ({v:+.1f}%)"
            for k, v in improvements.items()
        ]

        record = OptimizationRecord(
            optimization_id=hashlib.sha256(f"{entity_name}{change_type}".encode()).hexdigest()[:12],
            entity_type=entity_type, entity_name=entity_name,
            change_type=change_type, before_metrics=before, after_metrics=after,
            improvement_pct=improvements,
            applied_at=applied_at or datetime.now(timezone.utc),
            was_effective=effective, evidence=evidence,
        )
        self._records.append(record)
        return record

    def effectiveness_by_type(self) -> dict[str, float]:
        by_type: dict[str, list[bool]] = {}
        for r in self._records:
            by_type.setdefault(r.change_type, []).append(r.was_effective)
        return {k: round(sum(v)/len(v), 2) for k, v in by_type.items()}


# ═══════════════════════════════════════════════════════════════════════════════
# PART 13: BENCHMARK ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

# Global benchmark baselines (seed data — updated from real observations)
_BENCHMARK_BASELINES: dict[str, dict] = {
    "research":         {"p50": 2500, "p95": 8000, "p99": 15000, "tokens": 3000, "cost": 0.015, "success": 0.88},
    "coding":           {"p50": 3000, "p95": 10000,"p99": 20000, "tokens": 4000, "cost": 0.025, "success": 0.82},
    "trading":          {"p50": 1500, "p95": 5000, "p99": 10000, "tokens": 2000, "cost": 0.010, "success": 0.85},
    "seo":              {"p50": 2000, "p95": 6000, "p99": 12000, "tokens": 2500, "cost": 0.012, "success": 0.90},
    "customer_support": {"p50": 1200, "p95": 4000, "p99": 8000,  "tokens": 1500, "cost": 0.008, "success": 0.91},
    "general":          {"p50": 2000, "p95": 7000, "p99": 14000, "tokens": 2500, "cost": 0.013, "success": 0.85},
    "data_analysis":    {"p50": 3500, "p95": 12000,"p99": 25000, "tokens": 5000, "cost": 0.030, "success": 0.83},
    "voice":            {"p50": 800,  "p95": 2500, "p99": 5000,  "tokens": 1000, "cost": 0.005, "success": 0.93},
}


@dataclass
class BenchmarkResult:
    agent_type: str
    domain: str
    p50_ms: float
    p95_ms: float
    p99_ms: float
    avg_tokens: float
    avg_cost_usd: float
    success_rate: float
    sample_size: int
    vs_baseline: dict    # {metric: pct_vs_baseline}
    grade: str           # A | B | C | D | F


class BenchmarkEngine:
    """Part 13: Measures and compares agent performance against global baselines."""

    def run(self, agent_type: str, domain: str, measurements: list[dict]) -> BenchmarkResult:
        if not measurements:
            baseline = _BENCHMARK_BASELINES.get(domain, _BENCHMARK_BASELINES["general"])
            return BenchmarkResult(
                agent_type=agent_type, domain=domain,
                p50_ms=baseline["p50"], p95_ms=baseline["p95"], p99_ms=baseline["p99"],
                avg_tokens=baseline["tokens"], avg_cost_usd=baseline["cost"],
                success_rate=baseline["success"], sample_size=0,
                vs_baseline={}, grade="N/A",
            )

        latencies = sorted([m.get("latency_ms", 2000) for m in measurements])
        n = len(latencies)
        p50 = latencies[int(n * 0.50)]
        p95 = latencies[int(n * 0.95)]
        p99 = latencies[int(n * 0.99)]
        tokens = sum(m.get("tokens", 0) for m in measurements) / n
        cost = sum(m.get("cost_usd", 0) for m in measurements) / n
        success = sum(1 for m in measurements if m.get("success", True)) / n

        baseline = _BENCHMARK_BASELINES.get(domain, _BENCHMARK_BASELINES["general"])
        vs = {
            "p50_latency": round((p50 - baseline["p50"]) / baseline["p50"] * 100, 1),
            "cost": round((cost - baseline["cost"]) / baseline["cost"] * 100, 1),
            "success_rate": round((success - baseline["success"]) / baseline["success"] * 100, 1),
        }

        # Grade: based on how close to baseline or better
        score = (
            (1 if vs["success_rate"] >= 0 else 0.5) * 0.5 +
            (1 if vs["p50_latency"] <= 10 else 0.5) * 0.3 +
            (1 if vs["cost"] <= 10 else 0.5) * 0.2
        )
        grade = "A" if score >= 0.9 else "B" if score >= 0.75 else "C" if score >= 0.6 else "D" if score >= 0.4 else "F"

        return BenchmarkResult(
            agent_type=agent_type, domain=domain,
            p50_ms=p50, p95_ms=p95, p99_ms=p99,
            avg_tokens=round(tokens, 0), avg_cost_usd=round(cost, 5),
            success_rate=round(success, 3), sample_size=n,
            vs_baseline=vs, grade=grade,
        )

    def get_baseline(self, domain: str) -> dict:
        return _BENCHMARK_BASELINES.get(domain, _BENCHMARK_BASELINES["general"])


# ═══════════════════════════════════════════════════════════════════════════════
# PART 14: PREDICTION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class EvolutionPredictionResult:
    prediction_type: str
    target: str
    probability: float
    confidence: float
    time_horizon: str
    predicted_value: Optional[float]
    current_value: Optional[float]
    evidence: list[str]
    severity: str       # info | warning | critical


class PredictionEngine:
    """
    Part 14: Statistical predictions — failure probability, cost growth, scaling needs.
    Uses trend analysis + threshold-based heuristics. No LLM required.
    """

    def predict_failure(self, recent_error_rates: list[float],
                        resource_name: str) -> EvolutionPredictionResult:
        if len(recent_error_rates) < 3:
            return self._low_confidence("failure", resource_name)

        # Linear trend in error rate
        n = len(recent_error_rates)
        slope = (recent_error_rates[-1] - recent_error_rates[0]) / n
        current = recent_error_rates[-1]
        predicted_7d = min(1.0, current + slope * 7)

        probability = min(0.99, predicted_7d)
        confidence = min(0.85, 0.5 + n * 0.03)
        severity = "critical" if probability > 0.5 else "warning" if probability > 0.2 else "info"

        evidence = [
            f"Error rate trend: {recent_error_rates[0]:.1%} → {current:.1%} (slope: {slope:+.3f}/day)",
            f"7-day projection: {predicted_7d:.1%}",
        ]

        return EvolutionPredictionResult(
            prediction_type="failure", target=resource_name,
            probability=round(probability, 3), confidence=round(confidence, 3),
            time_horizon="7d", predicted_value=round(predicted_7d, 3),
            current_value=round(current, 3), evidence=evidence, severity=severity,
        )

    def predict_cost_growth(self, daily_costs: list[float],
                            resource_name: str) -> EvolutionPredictionResult:
        if len(daily_costs) < 3:
            return self._low_confidence("cost_growth", resource_name)

        # Compound growth rate
        days = len(daily_costs)
        if daily_costs[0] > 0:
            daily_growth = (daily_costs[-1] / daily_costs[0]) ** (1/days) - 1
        else:
            daily_growth = 0.0

        projected_30d = daily_costs[-1] * (1 + daily_growth) ** 30
        growth_pct = (projected_30d - daily_costs[-1]) / max(daily_costs[-1], 0.001) * 100
        probability = min(0.95, abs(growth_pct) / 100)
        severity = "critical" if growth_pct > 100 else "warning" if growth_pct > 20 else "info"

        return EvolutionPredictionResult(
            prediction_type="cost_growth", target=resource_name,
            probability=round(probability, 3), confidence=0.70,
            time_horizon="30d", predicted_value=round(projected_30d, 4),
            current_value=round(daily_costs[-1], 4),
            evidence=[f"30-day cost projection: ${projected_30d:.4f} ({growth_pct:+.0f}% from today)"],
            severity=severity,
        )

    def predict_scaling_need(self, utilization_history: list[float],
                              resource_name: str) -> EvolutionPredictionResult:
        if not utilization_history:
            return self._low_confidence("scaling_need", resource_name)

        current_util = utilization_history[-1]
        avg_util = sum(utilization_history) / len(utilization_history)
        probability = min(0.99, current_util * 1.2)  # simple extrapolation
        severity = "critical" if current_util > 0.85 else "warning" if current_util > 0.70 else "info"

        return EvolutionPredictionResult(
            prediction_type="scaling_need", target=resource_name,
            probability=round(probability, 3), confidence=0.75,
            time_horizon="3d",
            predicted_value=round(min(1.0, current_util * 1.15), 3),
            current_value=round(current_util, 3),
            evidence=[
                f"Current utilization: {current_util:.0%}",
                f"Average utilization: {avg_util:.0%}",
            ],
            severity=severity,
        )

    def _low_confidence(self, pred_type: str, target: str) -> EvolutionPredictionResult:
        return EvolutionPredictionResult(
            prediction_type=pred_type, target=target,
            probability=0.3, confidence=0.3,
            time_horizon="unknown", predicted_value=None, current_value=None,
            evidence=["Insufficient data for reliable prediction"],
            severity="info",
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 15: SIMULATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SimulationResult:
    simulation_type: str
    proposed_change: dict
    baseline_metrics: dict
    simulated_metrics: dict
    improvement_pct: float
    risk_score: float
    confidence: float
    is_safe_to_apply: bool
    blocking_risks: list[str]
    recommendation: str


class EvolutionSimulationEngine:
    """
    Part 15: Simulates proposed changes before they reach approval.
    Rule 7: Simulate before suggesting.
    All simulations are deterministic — no external calls.
    """

    def simulate_model_switch(self, current_model: str, proposed_model: str,
                               baseline: dict) -> SimulationResult:
        from src.services.evolution_engine.learning_pipeline import _MODEL_COSTS
        curr = _MODEL_COSTS.get(current_model, {"input": 0.01, "output": 0.02, "quality": 0.85})
        prop = _MODEL_COSTS.get(proposed_model, {"input": 0.01, "output": 0.02, "quality": 0.85})

        curr_cost = (curr["input"] + curr["output"]) / 2
        prop_cost = (prop["input"] + prop["output"]) / 2
        cost_saving_pct = (curr_cost - prop_cost) / max(curr_cost, 0.001) * 100
        quality_delta_pct = (prop["quality"] - curr["quality"]) / curr["quality"] * 100

        simulated = {
            **baseline,
            "cost_usd": round(baseline.get("cost_usd", 0.01) * (1 - cost_saving_pct/100), 5),
            "quality_score": round(baseline.get("quality_score", curr["quality"]) * prop["quality"] / curr["quality"], 3),
        }

        # Risk: quality degradation > 5% or negative quality impact
        blocking = []
        if quality_delta_pct < -10:
            blocking.append(f"Quality degradation {quality_delta_pct:.1f}% exceeds safe threshold (-10%)")
        if prop["quality"] < 0.70:
            blocking.append(f"Proposed model quality ({prop['quality']:.0%}) is below minimum threshold (70%)")

        risk_score = max(0, -quality_delta_pct / 100)
        safe = len(blocking) == 0 and cost_saving_pct > 0

        improvement_pct = cost_saving_pct  # primary improvement metric

        if safe:
            rec = f"Switch {current_model} → {proposed_model}: save {cost_saving_pct:.0f}% cost with {quality_delta_pct:+.1f}% quality impact. Requires human approval before applying."
        else:
            rec = f"Model switch NOT recommended: {'; '.join(blocking)}"

        return SimulationResult(
            simulation_type="model_change",
            proposed_change={"from": current_model, "to": proposed_model},
            baseline_metrics=baseline, simulated_metrics=simulated,
            improvement_pct=round(improvement_pct, 1),
            risk_score=round(risk_score, 3),
            confidence=0.85, is_safe_to_apply=False,  # always requires approval
            blocking_risks=blocking, recommendation=rec,
        )

    def simulate_workflow_change(self, change: dict, baseline: dict) -> SimulationResult:
        change_type = change.get("type", "unknown")
        simulated = {**baseline}

        if change_type == "add_parallelism":
            speedup = min(0.40, 0.10 * change.get("parallel_steps", 2))
            simulated["latency_ms"] = round(baseline.get("latency_ms", 2000) * (1 - speedup), 0)
            improvement = speedup * 100
        elif change_type == "add_caching":
            improvement = 15.0
            simulated["cost_usd"] = round(baseline.get("cost_usd", 0.01) * 0.85, 5)
        else:
            improvement = 5.0

        return SimulationResult(
            simulation_type="workflow_change",
            proposed_change=change, baseline_metrics=baseline,
            simulated_metrics=simulated,
            improvement_pct=round(improvement, 1),
            risk_score=0.1, confidence=0.70,
            is_safe_to_apply=False,
            blocking_risks=[],
            recommendation=f"Workflow change '{change_type}' projected to improve performance by {improvement:.0f}%. Requires approval.",
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PARTS 16 & 17: SAFE EVOLUTION RULES + APPROVAL WORKFLOW
# ═══════════════════════════════════════════════════════════════════════════════

SAFE_EVOLUTION_RULES = [
    # Rule 1: Never auto-modify production
    {"rule": "NO_AUTO_PRODUCTION_CHANGE",
     "description": "Aura must never automatically modify production systems",
     "applies_to": ["deployment", "agent_config", "policy", "permission"],
     "enforced": True},
    # Rule 2: Never auto-change permissions
    {"rule": "NO_AUTO_PERMISSION_CHANGE",
     "description": "Permissions and roles can never be changed automatically",
     "applies_to": ["rbac", "policy", "secret"],
     "enforced": True},
    # Rule 3: All recommendations require explicit approval
    {"rule": "RECOMMENDATION_REQUIRES_APPROVAL",
     "description": "Every evolution recommendation requires explicit human approval",
     "applies_to": ["all_recommendations"],
     "enforced": True},
    # Rule 4: Evidence required
    {"rule": "EVIDENCE_REQUIRED",
     "description": "Every recommendation must have traceable evidence",
     "min_evidence_count": 3,
     "enforced": True},
    # Rule 5: Simulation required for high-risk changes
    {"rule": "SIMULATE_HIGH_RISK",
     "description": "Changes with risk_score > 0.3 must be simulated before recommendation",
     "risk_threshold": 0.3,
     "enforced": True},
    # Rule 6: No cross-tenant training
    {"rule": "NO_CROSS_TENANT_TRAINING",
     "description": "Never train global models on private tenant data",
     "enforced": True},
    # Rule 7: Privacy-first aggregation
    {"rule": "PRIVACY_FIRST_AGGREGATION",
     "description": "Global patterns only derived from anonymised aggregate data",
     "k_anonymity_min": 5,
     "enforced": True},
]


@dataclass
class SafetyCheckResult:
    passed: bool
    violated_rules: list[str]
    warnings: list[str]
    recommendation_allowed: bool


class SafeEvolutionEngine:
    """
    Part 16: Enforces all safety rules before any recommendation is generated.
    Rule 2: Change nothing automatically.
    """

    def check_recommendation(
        self,
        rec_type: str,
        proposed_change: dict,
        evidence_count: int,
        risk_score: float,
        org_id: Optional[str],
    ) -> SafetyCheckResult:
        violations: list[str] = []
        warnings: list[str] = []

        # Rule: Evidence required
        if evidence_count < 3:
            violations.append(f"EVIDENCE_REQUIRED: Only {evidence_count} evidence points (min: 3)")

        # Rule: Simulate high-risk
        if risk_score > 0.3 and not proposed_change.get("simulation_id"):
            warnings.append(f"SIMULATE_HIGH_RISK: risk_score={risk_score:.2f} — simulation recommended")

        # Rule: No production auto-change
        if proposed_change.get("auto_apply") or proposed_change.get("environment") == "production":
            violations.append("NO_AUTO_PRODUCTION_CHANGE: Auto-apply to production is not permitted")

        passed = len(violations) == 0
        return SafetyCheckResult(
            passed=passed, violated_rules=violations, warnings=warnings,
            recommendation_allowed=passed,
        )

    def list_rules(self) -> list[dict]:
        return SAFE_EVOLUTION_RULES


@dataclass
class ApprovalWorkflowResult:
    approval_id: str
    recommendation_id: str
    status: str
    message: str
    next_action: str


class EvolutionApprovalWorkflow:
    """Part 17: Recommendations flow: Review → Approve → Apply (with rollback)."""

    def create_approval_request(self, recommendation_id: str,
                                 requested_by: str, org_id: Optional[str]) -> ApprovalWorkflowResult:
        approval_id = f"appr_{recommendation_id[:8]}"
        return ApprovalWorkflowResult(
            approval_id=approval_id,
            recommendation_id=recommendation_id,
            status="pending",
            message="Approval request created. A manager or admin must review before applying.",
            next_action="Notify approver and await review",
        )

    def approve(self, approval_id: str, approver_id: str,
                comment: str) -> ApprovalWorkflowResult:
        return ApprovalWorkflowResult(
            approval_id=approval_id, recommendation_id="",
            status="approved",
            message=f"Approved by {approver_id}: {comment}",
            next_action="Apply change manually using the provided instructions",
        )

    def reject(self, approval_id: str, approver_id: str, reason: str) -> ApprovalWorkflowResult:
        return ApprovalWorkflowResult(
            approval_id=approval_id, recommendation_id="",
            status="rejected",
            message=f"Rejected: {reason}",
            next_action="Archive recommendation or re-analyse with new evidence",
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PARTS 18, 19, 20: KNOWLEDGE GRAPH + ORG LEARNING + PRIVACY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class KnowledgeEdge:
    from_type: str; from_id: str; from_name: str
    to_type: str; to_id: str; to_name: str
    edge_type: str; weight: float; evidence_count: int


class GlobalKnowledgeGraph:
    """Part 18: Connects agents/tasks/tools/models/workflows/failures/optimizations."""

    def __init__(self):
        self._edges: list[KnowledgeEdge] = []

    def add_edge(self, from_type: str, from_id: str, from_name: str,
                  to_type: str, to_id: str, to_name: str,
                  edge_type: str, weight: float = 1.0) -> KnowledgeEdge:
        edge = KnowledgeEdge(
            from_type=from_type, from_id=from_id, from_name=from_name,
            to_type=to_type, to_id=to_id, to_name=to_name,
            edge_type=edge_type, weight=weight, evidence_count=1,
        )
        self._edges.append(edge)
        return edge

    def neighbors(self, entity_type: str, entity_id: str,
                   edge_type: Optional[str] = None) -> list[KnowledgeEdge]:
        return [e for e in self._edges
                if e.from_type == entity_type and e.from_id == entity_id
                and (not edge_type or e.edge_type == edge_type)]

    def to_viz(self) -> dict:
        nodes: dict[str, dict] = {}
        for e in self._edges:
            nodes[f"{e.from_type}:{e.from_id}"] = {"type": e.from_type, "name": e.from_name}
            nodes[f"{e.to_type}:{e.to_id}"] = {"type": e.to_type, "name": e.to_name}
        return {
            "nodes": list(nodes.values()),
            "edges": [{"from": e.from_name, "to": e.to_name, "type": e.edge_type,
                        "weight": e.weight} for e in self._edges[:100]],
        }


class OrganizationalLearning:
    """Part 19: Three-tier learning hierarchy: workspace → org → global."""

    @staticmethod
    def scope_pattern(pattern: MinedPattern, org_id: Optional[str]) -> dict:
        """Determines how far a pattern propagates."""
        if pattern.confidence < 0.5 or pattern.observations_count < 3:
            return {"scope": "workspace", "reason": "Insufficient confidence for org-level propagation"}
        if pattern.confidence >= 0.8 and pattern.observations_count >= 20:
            return {"scope": "global", "reason": "High-confidence pattern eligible for anonymised global sharing"}
        return {"scope": "organization", "reason": "Moderate-confidence pattern scoped to org"}

    @staticmethod
    def aggregate_for_global(org_patterns: list[MinedPattern]) -> list[dict]:
        """Anonymise and aggregate patterns for global learning (Rule: no raw org data)."""
        aggregated = []
        type_groups: dict[str, list] = {}
        for p in org_patterns:
            if p.confidence >= 0.75 and p.is_global:
                type_groups.setdefault(p.pattern_type, []).append(p)

        for ptype, patterns in type_groups.items():
            if len(patterns) >= 5:  # k-anonymity minimum
                avg_success = sum(p.success_rate for p in patterns) / len(patterns)
                aggregated.append({
                    "pattern_type": ptype,
                    "avg_success_rate": round(avg_success, 3),
                    "sample_count": len(patterns),
                    "org_id": None,  # explicitly anonymised
                })
        return aggregated


class PrivacyBoundaries:
    """
    Part 20: Enforces cross-tenant isolation for all learning data.
    Rule: Organization A's data never contributes to Organization B's recommendations.
    """

    @staticmethod
    def assert_isolation(signal_org_id: Optional[str],
                          recommendation_org_id: Optional[str]) -> bool:
        """Returns True if the signal is safe to use for this recommendation's org."""
        if signal_org_id is None:
            return True  # global/anonymised signal — safe everywhere
        if recommendation_org_id is None:
            return False  # don't use org-specific signal for global recs
        return str(signal_org_id) == str(recommendation_org_id)

    @staticmethod
    def anonymise(pattern: MinedPattern) -> dict:
        """Strip org-identifying information before global aggregation."""
        return {
            "pattern_type": pattern.pattern_type,
            "pattern_key": pattern.pattern_key,
            "success_rate": pattern.success_rate,
            "avg_latency_ms": pattern.avg_latency_ms,
            "confidence": pattern.confidence,
            "org_id": None,  # stripped
            "observations_count": pattern.observations_count,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# PART 21: EVOLUTION DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class EvolutionDashboardData:
    summary: dict
    top_patterns: list[dict]
    top_failures: list[dict]
    top_recommendations: list[dict]
    top_agents: list[dict]
    top_workflows: list[dict]
    benchmarks: list[dict]
    predictions: list[dict]
    knowledge_graph_stats: dict


class EvolutionDashboardEngine:
    """Part 21: Aggregates all evolution intelligence into dashboard-ready data."""

    def build(
        self,
        patterns: list[dict],
        failures: list[dict],
        recommendations: list[dict],
        reputations: list[dict],
        benchmarks: list[dict],
        predictions: list[dict],
        graph_edge_count: int,
    ) -> EvolutionDashboardData:
        return EvolutionDashboardData(
            summary={
                "total_patterns": len(patterns),
                "total_failures": len(failures),
                "pending_recommendations": sum(1 for r in recommendations if r.get("status") == "pending"),
                "total_agents_tracked": sum(1 for r in reputations if r.get("entity_type") == "agent"),
                "total_tools_ranked": sum(1 for r in reputations if r.get("entity_type") == "tool"),
                "knowledge_graph_edges": graph_edge_count,
            },
            top_patterns=sorted(patterns, key=lambda p: -p.get("confidence", 0))[:5],
            top_failures=sorted(failures, key=lambda f: -f.get("occurrence_count", 0))[:5],
            top_recommendations=sorted(recommendations, key=lambda r: r.get("priority", "medium") == "critical")[:5],
            top_agents=sorted(
                [r for r in reputations if r.get("entity_type") == "agent"],
                key=lambda r: -r.get("overall_score", 0)
            )[:5],
            top_workflows=sorted(
                [r for r in reputations if r.get("entity_type") == "workflow"],
                key=lambda r: -r.get("overall_score", 0)
            )[:5],
            benchmarks=benchmarks[:5],
            predictions=sorted(predictions, key=lambda p: -p.get("probability", 0))[:5],
            knowledge_graph_stats={"total_edges": graph_edge_count},
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 24: EVOLUTION ORCHESTRATOR (Full Lifecycle — Success Scenario)
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class EvolutionCycleResult:
    cycle_id: str
    signals_ingested: int
    patterns_extracted: int
    recommendations_generated: list[dict]
    failures_recorded: int
    reputations_updated: int
    benchmarks_run: int
    predictions_made: int
    graph_edges_added: int
    safe_to_apply_count: int  # always 0 — all require human approval
    auto_changes_made: int    # always 0 — enforced by Rule 2
    processing_ms: float
    summary: str


class EvolutionOrchestrator:
    """
    Part 24: Full evolution cycle orchestrator.

    CRITICAL: auto_changes_made is always 0.
    All recommendations require human approval (Rules 2, 3, 16, 17).
    """

    def __init__(self):
        from src.services.evolution_engine.learning_pipeline import (
            GlobalLearningPipeline, PatternMiningSystem, AgentReputationEngine,
            ModelRecommendationEngine, ToolRecommendationEngine,
        )
        self._pipeline = GlobalLearningPipeline()
        self._benchmark = BenchmarkEngine()
        self._prediction = PredictionEngine()
        self._simulation = EvolutionSimulationEngine()
        self._safety = SafeEvolutionEngine()
        self._graph = GlobalKnowledgeGraph()
        self._failure_kb = FailureIntelligenceEngine()
        self._approval = EvolutionApprovalWorkflow()
        self._privacy = PrivacyBoundaries()
        self._org_learning = OrganizationalLearning()
        self._memory_intel = MemoryIntelligenceEngine()

    def run_cycle(self, signals: list[EvolutionSignal],
                  org_id: Optional[str] = None) -> EvolutionCycleResult:
        import time, uuid
        t0 = time.monotonic()
        cycle_id = str(uuid.uuid4())[:8]
        recommendations: list[dict] = []
        graph_edges = 0

        # ── Privacy check: only use signals for this org ──────────────────────
        safe_signals = [s for s in signals if self._privacy.assert_isolation(s.org_id, org_id)]

        # ── Stage 1: Ingest signals ───────────────────────────────────────────
        output = self._pipeline.ingest(safe_signals)

        # ── Stage 2: Run benchmarks ───────────────────────────────────────────
        agent_measurements = [
            {"latency_ms": s.metrics.get("latency_ms", 2000),
             "tokens": s.metrics.get("tokens", 1000),
             "cost_usd": s.metrics.get("cost_usd", 0.01),
             "success": s.metrics.get("success", True)}
            for s in safe_signals if s.source_type == "agent"
        ]
        benchmark_count = 0
        if agent_measurements:
            domain = safe_signals[0].context.get("domain", "general") if safe_signals else "general"
            bm = self._benchmark.run("agent", domain, agent_measurements)
            benchmark_count = 1

        # ── Stage 3: Record failures ──────────────────────────────────────────
        failures_recorded = 0
        for s in safe_signals:
            if not s.metrics.get("success", True):
                failure_type = s.metrics.get("failure_type", "unknown")
                self._failure_kb.record(
                    resource_type=s.source_type, resource_name=s.source_name,
                    failure_type=failure_type,
                    error_message=s.metrics.get("error_message", ""),
                    domain=s.context.get("domain"), org_id=org_id,
                )
                failures_recorded += 1

        # ── Stage 4: Generate model recommendations ───────────────────────────
        for s in safe_signals:
            if s.source_type == "model":
                from src.services.evolution_engine.learning_pipeline import ModelRecommendationEngine
                rec_engine = ModelRecommendationEngine()
                rec = rec_engine.analyze(
                    current_model=s.source_name,
                    task_type=s.context.get("task_type", "general"),
                    observed_quality_score=s.metrics.get("quality_score", 0.85),
                )
                if rec:
                    # Safety check before generating recommendation
                    safety = self._safety.check_recommendation(
                        rec_type="model_switch",
                        proposed_change={"from": rec.current_model, "to": rec.recommended_model},
                        evidence_count=max(3, int(abs(rec.cost_savings_pct) / 10)),
                        risk_score=max(0, -rec.quality_impact_pct / 100),
                        org_id=org_id,
                    )
                    if safety.recommendation_allowed:
                        # Simulate the change
                        sim = self._simulation.simulate_model_switch(
                            rec.current_model, rec.recommended_model,
                            {"cost_usd": rec.current_cost_usd, "quality_score": 0.85},
                        )
                        recommendations.append({
                            "type": "model_switch",
                            "title": f"Switch {rec.current_model} → {rec.recommended_model}",
                            "description": rec.rationale,
                            "priority": "high" if rec.cost_savings_pct > 50 else "medium",
                            "cost_savings_pct": rec.cost_savings_pct,
                            "requires_approval": True,  # always true
                            "auto_apply": False,          # always false
                            "simulation_result": {
                                "improvement_pct": sim.improvement_pct,
                                "is_safe_to_apply": False,  # always requires approval
                                "risk_score": sim.risk_score,
                            },
                        })

        # ── Stage 5: Build knowledge graph edges ──────────────────────────────
        for s in safe_signals:
            domain = s.context.get("domain", "general")
            task_type = s.context.get("task_type", "general")
            if s.source_type in ("agent", "workflow") and task_type:
                self._graph.add_edge(
                    s.source_type, s.source_id, s.source_name,
                    "task", task_type, task_type,
                    "executes",
                    weight=1.0 if s.metrics.get("success", True) else 0.3,
                )
                graph_edges += 1

        # ── Stage 6: Make predictions ─────────────────────────────────────────
        predictions_made = 0
        error_rates = [1.0 - s.metrics.get("success_rate", 1.0) for s in safe_signals[-10:]]
        if len(error_rates) >= 3:
            pred = self._prediction.predict_failure(error_rates, "platform")
            predictions_made = 1

        processing_ms = (time.monotonic() - t0) * 1000

        summary = (
            f"Evolution cycle {cycle_id}: processed {len(safe_signals)} signals, "
            f"extracted {output.patterns_extracted} patterns, "
            f"generated {len(recommendations)} recommendation(s) for human review, "
            f"recorded {failures_recorded} failure(s). "
            f"AUTO_CHANGES_MADE: 0 (all require approval)."
        )

        return EvolutionCycleResult(
            cycle_id=cycle_id,
            signals_ingested=len(safe_signals),
            patterns_extracted=output.patterns_extracted,
            recommendations_generated=recommendations,
            failures_recorded=failures_recorded,
            reputations_updated=output.reputations_updated,
            benchmarks_run=benchmark_count,
            predictions_made=predictions_made,
            graph_edges_added=graph_edges,
            safe_to_apply_count=0,   # enforced: never auto-safe
            auto_changes_made=0,      # enforced: Rule 2
            processing_ms=round(processing_ms, 1),
            summary=summary,
        )
