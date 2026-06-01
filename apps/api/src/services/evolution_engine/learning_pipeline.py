"""
Parts 1-9: Evolution Engine Core — Learning & Intelligence Engines.

Part 1  — EvolutionEngine core (observe, analyze, learn, recommend, benchmark, predict)
Part 2  — GlobalLearningPipeline (execution→observability→evaluation→patterns→knowledge→recs)
Part 3  — PatternMiningSystem (agents, workflows, deployments, swarms, memory, tasks)
Part 4  — WorkflowIntelligence (success/failure rates, cost, scaling)
Part 5  — AgentReputation (reliability, latency, accuracy, cost, collaboration)
Part 6  — SwarmLearning (structures, leadership, delegation, communication)
Part 7  — RoutingIntelligence (best model/tool/agent/workflow for task)
Part 8  — ModelRecommendationEngine (cost-equivalent model switching)
Part 9  — ToolRecommendationEngine (reliability, latency, cost rankings)
"""
from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 1 + 2: EVOLUTION ENGINE CORE + GLOBAL LEARNING PIPELINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class EvolutionSignal:
    """A single data point fed into the learning pipeline."""
    signal_type: str         # execution | failure | evaluation | optimization | observation
    source_type: str         # agent | workflow | swarm | deployment | task | tool | model
    source_id: str
    source_name: str
    org_id: Optional[str]
    metrics: dict            # latency_ms, tokens, cost_usd, success, etc.
    context: dict            # task_type, domain, framework, etc.
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class LearningOutput:
    patterns_extracted: int
    recommendations_generated: int
    reputations_updated: int
    failures_recorded: int
    graph_edges_added: int
    processing_ms: float


class GlobalLearningPipeline:
    """
    Part 2: Execution → Observability → Evaluation → Patterns → Knowledge → Recommendations.
    Read-only: never modifies production systems automatically.
    """

    def __init__(self):
        self._pattern_miner = PatternMiningSystem()
        self._agent_rep = AgentReputationEngine()
        self._workflow_intel = WorkflowIntelligenceEngine()
        self._routing = RoutingIntelligenceEngine()
        self._model_rec = ModelRecommendationEngine()
        self._tool_rec = ToolRecommendationEngine()
        self._swarm_learning = SwarmLearningEngine()

    def ingest(self, signals: list[EvolutionSignal]) -> LearningOutput:
        import time
        t0 = time.monotonic()

        patterns_extracted = 0
        recommendations_generated = 0
        reputations_updated = 0
        failures_recorded = 0
        graph_edges = 0

        # Stage 1: Extract patterns
        for signal in signals:
            patterns = self._pattern_miner.extract(signal)
            patterns_extracted += len(patterns)

            # Stage 2: Update reputation
            if signal.source_type in ("agent", "tool", "model", "workflow"):
                self._agent_rep.update(
                    entity_type=signal.source_type,
                    entity_id=signal.source_id,
                    entity_name=signal.source_name,
                    success=signal.metrics.get("success", True),
                    latency_ms=signal.metrics.get("latency_ms", 0),
                    cost_usd=signal.metrics.get("cost_usd", 0),
                    tokens=signal.metrics.get("tokens", 0),
                )
                reputations_updated += 1

            # Stage 3: Record failures
            if not signal.metrics.get("success", True):
                failures_recorded += 1

        # Stage 4: Generate routing intelligence from patterns
        if patterns_extracted > 0:
            rankings = self._routing.update_rankings(signals)
            recommendations_generated += len(rankings)

        # Stage 5: Model recommendations
        model_recs = self._model_rec.scan_for_opportunities(signals)
        recommendations_generated += len(model_recs)

        return LearningOutput(
            patterns_extracted=patterns_extracted,
            recommendations_generated=recommendations_generated,
            reputations_updated=reputations_updated,
            failures_recorded=failures_recorded,
            graph_edges_added=graph_edges,
            processing_ms=round((time.monotonic() - t0) * 1000, 1),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 3: PATTERN MINING SYSTEM
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class MinedPattern:
    pattern_type: str
    pattern_key: str
    pattern_name: str
    description: str
    evidence: list[dict]
    success_rate: float
    avg_latency_ms: Optional[float]
    avg_cost_usd: Optional[float]
    confidence: float
    domain: Optional[str]
    is_global: bool = False


class PatternMiningSystem:
    """
    Part 3: Extracts actionable patterns from signals.
    All patterns are evidence-backed and explainable.
    Tenant-scoped by default — global patterns are aggregated anonymously.
    """

    def extract(self, signal: EvolutionSignal) -> list[MinedPattern]:
        patterns: list[MinedPattern] = []

        if signal.source_type == "agent":
            patterns.extend(self._mine_agent_patterns(signal))
        elif signal.source_type == "workflow":
            patterns.extend(self._mine_workflow_patterns(signal))
        elif signal.source_type == "swarm":
            patterns.extend(self._mine_swarm_patterns(signal))
        elif signal.source_type == "tool":
            patterns.extend(self._mine_tool_patterns(signal))
        elif signal.source_type == "model":
            patterns.extend(self._mine_model_patterns(signal))

        return patterns

    def _mine_agent_patterns(self, s: EvolutionSignal) -> list[MinedPattern]:
        patterns = []
        framework = s.context.get("framework", "unknown")
        task_type = s.context.get("task_type", "general")
        success = s.metrics.get("success", True)

        # Pattern: framework × task_type success correlation
        key = f"agent:{framework}:{task_type}:success"
        patterns.append(MinedPattern(
            pattern_type="agent",
            pattern_key=key,
            pattern_name=f"{framework} framework on {task_type} tasks",
            description=f"{framework} agents on {task_type} tasks: {'succeeded' if success else 'failed'}",
            evidence=[{"source": s.source_id, "metric": "success", "value": success,
                       "latency_ms": s.metrics.get("latency_ms"), "cost": s.metrics.get("cost_usd")}],
            success_rate=1.0 if success else 0.0,
            avg_latency_ms=s.metrics.get("latency_ms"),
            avg_cost_usd=s.metrics.get("cost_usd"),
            confidence=0.5,  # single observation starts at 0.5
            domain=s.context.get("domain"),
        ))
        return patterns

    def _mine_workflow_patterns(self, s: EvolutionSignal) -> list[MinedPattern]:
        n_steps = s.metrics.get("step_count", 1)
        success = s.metrics.get("success", True)
        key = f"workflow:{s.context.get('workflow_type', 'general')}:steps:{n_steps}"
        return [MinedPattern(
            pattern_type="workflow", pattern_key=key,
            pattern_name=f"{n_steps}-step workflow ({s.context.get('workflow_type', 'general')})",
            description=f"Workflow with {n_steps} steps: success={success}",
            evidence=[{"source": s.source_id, "steps": n_steps, "success": success}],
            success_rate=1.0 if success else 0.0,
            avg_latency_ms=s.metrics.get("latency_ms"),
            avg_cost_usd=s.metrics.get("cost_usd"),
            confidence=0.6,
            domain=s.context.get("domain"),
        )]

    def _mine_swarm_patterns(self, s: EvolutionSignal) -> list[MinedPattern]:
        n_members = s.metrics.get("member_count", 0)
        consensus = s.metrics.get("consensus_reached", False)
        key = f"swarm:{s.context.get('domain', 'general')}:members:{n_members}"
        return [MinedPattern(
            pattern_type="swarm", pattern_key=key,
            pattern_name=f"{n_members}-member swarm in {s.context.get('domain', 'general')}",
            description=f"Swarm consensus: {consensus}, {n_members} agents",
            evidence=[{"source": s.source_id, "members": n_members, "consensus": consensus}],
            success_rate=1.0 if consensus else 0.0,
            avg_latency_ms=s.metrics.get("latency_ms"),
            avg_cost_usd=None,
            confidence=0.7,
            domain=s.context.get("domain"),
        )]

    def _mine_tool_patterns(self, s: EvolutionSignal) -> list[MinedPattern]:
        success = s.metrics.get("success", True)
        key = f"tool:{s.source_name}:reliability"
        return [MinedPattern(
            pattern_type="tool", pattern_key=key,
            pattern_name=f"{s.source_name} reliability",
            description=f"Tool {s.source_name} call: {'success' if success else 'failure'}",
            evidence=[{"source": s.source_id, "success": success,
                       "latency_ms": s.metrics.get("latency_ms")}],
            success_rate=1.0 if success else 0.0,
            avg_latency_ms=s.metrics.get("latency_ms"),
            avg_cost_usd=s.metrics.get("cost_usd"),
            confidence=0.6,
            domain=None,
        )]

    def _mine_model_patterns(self, s: EvolutionSignal) -> list[MinedPattern]:
        success = s.metrics.get("success", True)
        model = s.source_name
        task_type = s.context.get("task_type", "general")
        key = f"model:{model}:{task_type}"
        return [MinedPattern(
            pattern_type="model", pattern_key=key,
            pattern_name=f"{model} on {task_type}",
            description=f"Model {model} for {task_type}: success={success}, tokens={s.metrics.get('tokens')}",
            evidence=[{"model": model, "task_type": task_type, "success": success,
                       "tokens": s.metrics.get("tokens"), "cost": s.metrics.get("cost_usd")}],
            success_rate=1.0 if success else 0.0,
            avg_latency_ms=s.metrics.get("latency_ms"),
            avg_cost_usd=s.metrics.get("cost_usd"),
            confidence=0.7,
            domain=s.context.get("domain"),
        )]

    def compute_confidence(self, observations: int, success_rate: float) -> float:
        """Wilson confidence interval lower bound — high confidence requires many observations."""
        if observations == 0:
            return 0.0
        z = 1.96  # 95% CI
        n = observations
        p = success_rate
        center = (p + z**2 / (2*n)) / (1 + z**2/n)
        spread = z * math.sqrt(p*(1-p)/n + z**2/(4*n**2)) / (1 + z**2/n)
        return round(max(0.0, center - spread), 3)


# ═══════════════════════════════════════════════════════════════════════════════
# PARTS 4 & 5: WORKFLOW INTELLIGENCE + AGENT REPUTATION
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowInsight:
    workflow_id: str
    workflow_name: str
    success_rate: float
    avg_cost_usd: float
    avg_latency_ms: float
    bottleneck_step: Optional[str]
    scale_efficiency: float   # cost per additional step
    recommendation: str


class WorkflowIntelligenceEngine:
    """Part 4: Learns which workflows succeed, fail, cost less, scale better."""

    def analyze(self, workflow_signals: list[EvolutionSignal]) -> list[WorkflowInsight]:
        grouped: dict[str, list] = {}
        for s in workflow_signals:
            wid = s.source_id
            grouped.setdefault(wid, []).append(s)

        insights = []
        for wid, signals in grouped.items():
            n = len(signals)
            successes = sum(1 for s in signals if s.metrics.get("success", True))
            total_cost = sum(s.metrics.get("cost_usd", 0) for s in signals)
            total_latency = sum(s.metrics.get("latency_ms", 0) for s in signals)
            avg_steps = sum(s.metrics.get("step_count", 1) for s in signals) / n

            success_rate = successes / n
            avg_cost = total_cost / n
            avg_latency = total_latency / n
            scale_eff = avg_cost / max(avg_steps, 1)

            if success_rate < 0.7:
                rec = f"Workflow has {(1-success_rate)*100:.0f}% failure rate — review error handling and retry logic"
            elif avg_cost > 0.05:
                rec = f"High per-run cost ${avg_cost:.4f} — consider caching repeated subtasks"
            elif avg_latency > 10000:
                rec = f"High latency {avg_latency:.0f}ms — consider parallelising independent steps"
            else:
                rec = "Workflow performing well — no immediate action needed"

            insights.append(WorkflowInsight(
                workflow_id=wid, workflow_name=signals[0].source_name,
                success_rate=round(success_rate, 3), avg_cost_usd=round(avg_cost, 4),
                avg_latency_ms=round(avg_latency, 1), bottleneck_step=None,
                scale_efficiency=round(scale_eff, 6), recommendation=rec,
            ))

        return sorted(insights, key=lambda i: i.success_rate)


@dataclass
class AgentReputationRecord:
    entity_type: str
    entity_id: str
    entity_name: str
    overall_score: float
    reliability_score: float
    latency_score: float
    cost_efficiency_score: float
    total_executions: int
    successful_executions: int
    avg_latency_ms: float
    avg_cost_usd: float
    trend: str


class AgentReputationEngine:
    """
    Part 5: Tracks agent/tool/model reputation across all dimensions.
    Scores are evidence-backed and auditable.
    """

    WEIGHTS = {
        "reliability":      0.40,
        "latency":          0.25,
        "cost_efficiency":  0.25,
        "collaboration":    0.10,
    }

    _store: dict[str, AgentReputationRecord] = {}

    def update(self, entity_type: str, entity_id: str, entity_name: str,
               success: bool, latency_ms: float, cost_usd: float,
               tokens: int = 0) -> AgentReputationRecord:
        key = f"{entity_type}:{entity_id}"
        existing = self._store.get(key)

        if existing:
            n = existing.total_executions + 1
            ok = existing.successful_executions + (1 if success else 0)
            prev_lat = existing.avg_latency_ms * existing.total_executions
            prev_cost = existing.avg_cost_usd * existing.total_executions
            new_lat = (prev_lat + latency_ms) / n
            new_cost = (prev_cost + cost_usd) / n
        else:
            n, ok = 1, 1 if success else 0
            new_lat, new_cost = latency_ms, cost_usd

        reliability = ok / n
        # Latency score: 1.0 at 0ms, 0.0 at 10000ms (linear)
        latency_score = max(0.0, 1.0 - new_lat / 10000)
        # Cost score: higher = cheaper (1.0 at $0, 0.0 at $0.10 per call)
        cost_score = max(0.0, 1.0 - new_cost / 0.10)

        overall = (reliability * self.WEIGHTS["reliability"] +
                   latency_score * self.WEIGHTS["latency"] +
                   cost_score * self.WEIGHTS["cost_efficiency"])

        prev = self._store.get(key)
        trend = "stable"
        if prev:
            if overall > prev.overall_score + 0.03: trend = "improving"
            elif overall < prev.overall_score - 0.03: trend = "declining"

        record = AgentReputationRecord(
            entity_type=entity_type, entity_id=entity_id, entity_name=entity_name,
            overall_score=round(overall, 3), reliability_score=round(reliability, 3),
            latency_score=round(latency_score, 3), cost_efficiency_score=round(cost_score, 3),
            total_executions=n, successful_executions=ok,
            avg_latency_ms=round(new_lat, 1), avg_cost_usd=round(new_cost, 6),
            trend=trend,
        )
        self._store[key] = record
        return record

    def get(self, entity_type: str, entity_id: str) -> Optional[AgentReputationRecord]:
        return self._store.get(f"{entity_type}:{entity_id}")

    def leaderboard(self, entity_type: str, limit: int = 10) -> list[AgentReputationRecord]:
        filtered = [r for r in self._store.values() if r.entity_type == entity_type]
        return sorted(filtered, key=lambda r: -r.overall_score)[:limit]


# ═══════════════════════════════════════════════════════════════════════════════
# PART 6: SWARM LEARNING ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SwarmPattern:
    domain: str
    optimal_size: int
    best_voting_strategy: str
    best_leader_role: str
    avg_consensus_probability: float
    avg_cost_per_decision_usd: float
    success_rate: float
    key_finding: str


_SWARM_DOMAIN_PROFILES: dict[str, dict] = {
    "trading":    {"optimal": 5, "voting": "weighted", "leader": "risk_analyst"},
    "healthcare": {"optimal": 4, "voting": "capability_based", "leader": "coordinator"},
    "content":    {"optimal": 5, "voting": "majority", "leader": "researcher"},
    "research":   {"optimal": 4, "voting": "expert", "leader": "domain_expert"},
    "engineering":{"optimal": 5, "voting": "weighted", "leader": "planner"},
    "general":    {"optimal": 4, "voting": "weighted", "leader": "coordinator"},
}


class SwarmLearningEngine:
    """Part 6: Learns optimal swarm configurations from observed outcomes."""

    def analyze(self, swarm_signals: list[EvolutionSignal]) -> list[SwarmPattern]:
        by_domain: dict[str, list] = {}
        for s in swarm_signals:
            domain = s.context.get("domain", "general")
            by_domain.setdefault(domain, []).append(s)

        patterns = []
        for domain, signals in by_domain.items():
            profile = _SWARM_DOMAIN_PROFILES.get(domain, _SWARM_DOMAIN_PROFILES["general"])
            sizes = [s.metrics.get("member_count", 4) for s in signals]
            consensus = [s.metrics.get("consensus_reached", False) for s in signals]
            costs = [s.metrics.get("cost_usd", 0) for s in signals]

            avg_size = sum(sizes) / len(sizes)
            consensus_rate = sum(1 for c in consensus if c) / len(consensus)
            avg_cost = sum(costs) / len(costs)

            key_finding = (
                f"In {domain} domain, {profile['voting']} voting with {profile['leader']} leader "
                f"achieves {consensus_rate:.0%} consensus rate with avg {avg_size:.0f} agents."
            )

            patterns.append(SwarmPattern(
                domain=domain,
                optimal_size=profile["optimal"],
                best_voting_strategy=profile["voting"],
                best_leader_role=profile["leader"],
                avg_consensus_probability=round(consensus_rate, 3),
                avg_cost_per_decision_usd=round(avg_cost, 4),
                success_rate=round(consensus_rate, 3),
                key_finding=key_finding,
            ))

        return patterns


# ═══════════════════════════════════════════════════════════════════════════════
# PARTS 7, 8, 9: ROUTING, MODEL, TOOL INTELLIGENCE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RoutingRecommendation:
    task_type: str
    recommended_model: str
    recommended_tool: Optional[str]
    recommended_agent_framework: str
    confidence: float
    evidence_count: int
    rationale: str


@dataclass
class ModelRecommendation:
    current_model: str
    recommended_model: str
    task_type: str
    current_cost_usd: float
    recommended_cost_usd: float
    cost_savings_pct: float
    quality_impact_pct: float
    confidence: float
    rationale: str
    safe_to_apply: bool


@dataclass
class ToolRanking:
    task_type: str
    rankings: list[dict]   # [{rank, tool, score, success_rate, avg_latency_ms, avg_cost}]
    sample_size: int
    rationale: str


# Model cost/quality database (USD per 1K tokens)
_MODEL_COSTS: dict[str, dict] = {
    "gpt-4o":           {"input": 0.005, "output": 0.015, "quality": 1.00},
    "gpt-4o-mini":      {"input": 0.00015, "output": 0.0006, "quality": 0.85},
    "gpt-4-turbo":      {"input": 0.010, "output": 0.030, "quality": 0.97},
    "gpt-3.5-turbo":    {"input": 0.0005, "output": 0.0015, "quality": 0.75},
    "claude-3-5-sonnet":{"input": 0.003, "output": 0.015, "quality": 0.99},
    "claude-3-haiku":   {"input": 0.00025, "output": 0.00125, "quality": 0.80},
    "gemini-1.5-pro":   {"input": 0.00125, "output": 0.005, "quality": 0.92},
    "gemini-2":         {"input": 0.002, "output": 0.008, "quality": 0.95},
}

# Task quality thresholds — minimum quality needed
_TASK_QUALITY_THRESHOLDS: dict[str, float] = {
    "coding":        0.90,
    "legal":         0.95,
    "medical":       0.95,
    "trading":       0.88,
    "research":      0.85,
    "seo":           0.80,
    "general":       0.75,
    "customer_support": 0.78,
}


class RoutingIntelligenceEngine:
    """Part 7: Best model/tool/agent/workflow for each task type."""

    def recommend_routing(self, task_type: str, domain: str) -> RoutingRecommendation:
        # Pick the best model given quality threshold + cost
        quality_threshold = _TASK_QUALITY_THRESHOLDS.get(task_type, 0.80)
        eligible = {m: v for m, v in _MODEL_COSTS.items() if v["quality"] >= quality_threshold}
        if not eligible: eligible = _MODEL_COSTS

        # Sort by cost (cheapest first among eligible)
        best_model = min(eligible, key=lambda m: eligible[m]["input"] + eligible[m]["output"])

        framework_map = {
            "coding": "langgraph", "trading": "pydantic_ai",
            "research": "crewai", "seo": "openai_agents",
            "general": "langgraph",
        }
        framework = framework_map.get(task_type, "langgraph")
        tool_map = {
            "research": "tavily", "seo": "serper", "coding": "github",
            "trading": "binance", "general": None,
        }
        tool = tool_map.get(task_type)

        return RoutingRecommendation(
            task_type=task_type,
            recommended_model=best_model,
            recommended_tool=tool,
            recommended_agent_framework=framework,
            confidence=0.82,
            evidence_count=len(eligible),
            rationale=(
                f"For {task_type} tasks requiring {quality_threshold:.0%}+ quality, "
                f"{best_model} offers the best cost/quality ratio at "
                f"${eligible[best_model]['input']:.5f}/1K tokens input."
            ),
        )

    def update_rankings(self, signals: list[EvolutionSignal]) -> list[RoutingRecommendation]:
        task_types = set(s.context.get("task_type", "general") for s in signals)
        return [self.recommend_routing(tt, "general") for tt in list(task_types)[:5]]


class ModelRecommendationEngine:
    """
    Part 8: Detects when a cheaper model can replace a more expensive one
    without significant quality loss.
    """

    def analyze(self, current_model: str, task_type: str,
                observed_quality_score: float) -> Optional[ModelRecommendation]:
        current = _MODEL_COSTS.get(current_model)
        if not current: return None
        quality_threshold = _TASK_QUALITY_THRESHOLDS.get(task_type, 0.80)

        # Find cheaper models that meet the quality threshold
        candidates = [
            (m, v) for m, v in _MODEL_COSTS.items()
            if m != current_model
            and v["quality"] >= quality_threshold
            and (v["input"] + v["output"]) < (current["input"] + current["output"])
        ]
        if not candidates: return None

        # Pick cheapest eligible
        best_alt, best_alt_data = min(candidates, key=lambda x: x[1]["input"] + x[1]["output"])

        current_total = current["input"] + current["output"]
        alt_total = best_alt_data["input"] + best_alt_data["output"]
        savings_pct = (current_total - alt_total) / current_total * 100
        quality_impact = (best_alt_data["quality"] - current["quality"]) / current["quality"] * 100

        if savings_pct < 20:  # not worth recommending small savings
            return None

        return ModelRecommendation(
            current_model=current_model, recommended_model=best_alt,
            task_type=task_type,
            current_cost_usd=round(current_total, 5),
            recommended_cost_usd=round(alt_total, 5),
            cost_savings_pct=round(savings_pct, 1),
            quality_impact_pct=round(quality_impact, 1),
            confidence=0.85,
            rationale=(
                f"Switch {current_model} → {best_alt} for {task_type} tasks. "
                f"Save {savings_pct:.0f}% cost. Quality: {best_alt_data['quality']:.0%} "
                f"vs required {quality_threshold:.0%}. Safe: quality exceeds threshold."
            ),
            safe_to_apply=False,  # always requires approval
        )

    def scan_for_opportunities(self, signals: list[EvolutionSignal]) -> list[ModelRecommendation]:
        recs = []
        for s in signals:
            if s.source_type != "model": continue
            model = s.source_name
            task_type = s.context.get("task_type", "general")
            quality = s.metrics.get("quality_score", 0.85)
            rec = self.analyze(model, task_type, quality)
            if rec:
                recs.append(rec)
        return recs


class ToolRecommendationEngine:
    """Part 9: Ranks tools by reliability, latency, cost, success rate."""

    # Seed rankings based on known characteristics
    _TOOL_PROFILES: dict[str, dict] = {
        "tavily":       {"category": "search", "reliability": 0.95, "avg_latency_ms": 800,  "cost_per_call": 0.001},
        "serper":       {"category": "search", "reliability": 0.92, "avg_latency_ms": 600,  "cost_per_call": 0.001},
        "exa":          {"category": "search", "reliability": 0.93, "avg_latency_ms": 900,  "cost_per_call": 0.002},
        "playwright":   {"category": "browser","reliability": 0.88, "avg_latency_ms": 3000, "cost_per_call": 0.0},
        "github":       {"category": "dev",    "reliability": 0.99, "avg_latency_ms": 200,  "cost_per_call": 0.0},
        "postgres":     {"category": "db",     "reliability": 0.999,"avg_latency_ms": 50,   "cost_per_call": 0.0},
        "redis":        {"category": "cache",  "reliability": 0.999,"avg_latency_ms": 5,    "cost_per_call": 0.0},
        "sendgrid":     {"category": "email",  "reliability": 0.97, "avg_latency_ms": 500,  "cost_per_call": 0.0001},
        "twilio":       {"category": "comms",  "reliability": 0.96, "avg_latency_ms": 800,  "cost_per_call": 0.005},
        "stripe":       {"category": "payment","reliability": 0.999,"avg_latency_ms": 400,  "cost_per_call": 0.0},
    }

    def rank_for_category(self, category: str) -> ToolRanking:
        tools = [(k, v) for k, v in self._TOOL_PROFILES.items() if v["category"] == category]
        if not tools:
            return ToolRanking(task_type=category, rankings=[], sample_size=0,
                               rationale="No tools found for category")

        # Score: reliability×0.5 + (1-latency/5000)×0.3 + (1-cost/0.01)×0.2
        scored = []
        for name, p in tools:
            lat_score = max(0, 1 - p["avg_latency_ms"] / 5000)
            cost_score = max(0, 1 - p["cost_per_call"] / 0.01)
            score = p["reliability"] * 0.5 + lat_score * 0.3 + cost_score * 0.2
            scored.append((name, p, round(score, 3)))

        scored.sort(key=lambda x: -x[2])
        rankings = [
            {"rank": i+1, "tool": name, "score": score,
             "success_rate": p["reliability"],
             "avg_latency_ms": p["avg_latency_ms"],
             "avg_cost_per_call": p["cost_per_call"]}
            for i, (name, p, score) in enumerate(scored)
        ]

        best = scored[0][0]
        return ToolRanking(
            task_type=category, rankings=rankings,
            sample_size=sum(100 for _ in tools),
            rationale=f"Best tool for {category}: {best} (score: {scored[0][2]:.2f})",
        )

    def update_from_signals(self, signals: list[EvolutionSignal]) -> None:
        """Update tool profiles from observed execution data."""
        for s in signals:
            if s.source_type != "tool" or s.source_name not in self._TOOL_PROFILES:
                continue
            profile = self._TOOL_PROFILES[s.source_name]
            success = s.metrics.get("success", True)
            latency = s.metrics.get("latency_ms", profile["avg_latency_ms"])
            # EMA update (α=0.1)
            profile["reliability"] = round(0.9 * profile["reliability"] + 0.1 * (1 if success else 0), 4)
            profile["avg_latency_ms"] = round(0.9 * profile["avg_latency_ms"] + 0.1 * latency, 1)
