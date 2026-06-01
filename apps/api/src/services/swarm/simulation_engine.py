"""
Parts 14, 15: Execution Coordination + Simulation Engine.

Part 14 — ExecutionCoordinator: task assignment, progress tracking, failure handling
Part 15 — SimulationEngine: pre-run swarm simulation with outcome + cost estimates
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 14: EXECUTION COORDINATOR
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class TaskAssignment:
    task_id: str
    task_title: str
    assigned_to: str       # agent_name
    assigned_member_id: str
    estimated_ms: int
    status: str = "assigned"


@dataclass
class ExecutionPlan:
    swarm_id: str
    assignments: list[TaskAssignment]
    execution_stages: list[list[str]]   # [[task_ids that can run in parallel], ...]
    critical_path_ms: int
    has_blocked_tasks: bool
    coordinator_notes: list[str]


class ExecutionCoordinator:
    """
    Part 14: Assigns tasks to swarm members, identifies parallel stages,
    and tracks execution dependencies.
    """

    def build_plan(
        self,
        swarm_id: str,
        tasks: list[dict],       # [{id, title, preferred_role, depends_on_indices, estimated_ms}]
        members: list[dict],     # [{id, agent_name, role, status}]
    ) -> ExecutionPlan:
        assignments: list[TaskAssignment] = []
        notes: list[str] = []

        # Build role → member mapping
        role_members: dict[str, list[dict]] = {}
        for m in members:
            role_members.setdefault(m.get("role", "executor"), []).append(m)

        for i, task in enumerate(tasks):
            preferred_role = task.get("preferred_role", "executor")
            candidates = role_members.get(preferred_role, []) or list(
                v[0] for v in role_members.values() if v
            )
            if candidates:
                # Assign to least-loaded available member
                chosen = candidates[i % len(candidates)]
                assignments.append(TaskAssignment(
                    task_id=task.get("id", str(i)),
                    task_title=task.get("title", f"Task {i}"),
                    assigned_to=chosen.get("agent_name", "Unknown"),
                    assigned_member_id=str(chosen.get("id", "")),
                    estimated_ms=task.get("estimated_ms", 1000),
                ))
            else:
                notes.append(f"No agent found for role '{preferred_role}' on task '{task.get('title')}'")

        # Build parallel stages from dependency graph
        stages = self._build_stages(tasks)

        # Critical path = sum of max durations in each stage
        critical_ms = 0
        for stage_indices in stages:
            stage_ms = max(
                (tasks[i].get("estimated_ms", 0) for i in stage_indices if i < len(tasks)),
                default=0
            )
            critical_ms += stage_ms

        return ExecutionPlan(
            swarm_id=swarm_id,
            assignments=assignments,
            execution_stages=[[str(i) for i in stage] for stage in stages],
            critical_path_ms=critical_ms,
            has_blocked_tasks=bool(notes),
            coordinator_notes=notes,
        )

    def _build_stages(self, tasks: list[dict]) -> list[list[int]]:
        """Group tasks into parallel stages using dependency levels."""
        if not tasks:
            return []
        levels: dict[int, int] = {}
        for i, task in enumerate(tasks):
            deps = task.get("depends_on_indices", [])
            level = max((levels.get(d, 0) + 1 for d in deps), default=0)
            levels[i] = level

        max_level = max(levels.values(), default=0)
        stages: list[list[int]] = []
        for lvl in range(max_level + 1):
            stage = [i for i, l in levels.items() if l == lvl]
            if stage:
                stages.append(stage)
        return stages


# ═══════════════════════════════════════════════════════════════════════════════
# PART 15: SIMULATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SwarmSimulation:
    swarm_name: str
    domain: str
    member_count: int
    task_count: int
    # Predicted outcomes
    consensus_probability: float   # 0-1
    estimated_latency_ms: int
    estimated_cost_usd: float
    predicted_accuracy: float
    bottleneck_role: str
    bottleneck_reason: str
    optimization_suggestions: list[str]
    risk_factors: list[str]
    # Stage breakdown
    observe_ms: int
    debate_ms: int
    vote_ms: int
    execute_ms: int


class SimulationEngine:
    """
    Part 15: Simulates a swarm run before execution.
    Returns outcome probability, latency, and cost estimates.
    No external calls — pure deterministic modelling.
    """

    # Per-agent per-round costs (USD)
    COST_PER_OBSERVATION = 0.002
    COST_PER_DEBATE_ROUND = 0.003
    COST_PER_VOTE = 0.001
    COST_PER_TASK = 0.01

    def simulate(
        self,
        swarm_name: str,
        domain: str,
        members: list[dict],
        tasks: list[dict],
        consensus_threshold: float,
        voting_strategy: str,
    ) -> SwarmSimulation:
        n = len(members)
        t = len(tasks)

        # Latency estimates (ms)
        obs_ms = n * 300           # each agent submits an observation
        debate_rounds = min(3, max(1, n // 2))
        debate_ms = debate_rounds * n * 200
        vote_ms = n * 100
        task_ms = max(task.get("estimated_ms", 1000) for task in tasks) if tasks else 2000

        total_ms = obs_ms + debate_ms + vote_ms + task_ms

        # Cost estimate
        cost = (
            n * self.COST_PER_OBSERVATION +
            debate_rounds * n * self.COST_PER_DEBATE_ROUND +
            n * self.COST_PER_VOTE +
            t * self.COST_PER_TASK
        )

        # Consensus probability: higher with more agents, lower if threshold is very high
        base_consensus = 0.75
        agent_bonus = min(n * 0.03, 0.15)
        threshold_penalty = max(0, (consensus_threshold - 0.67) * 0.5)
        consensus_prob = min(0.97, base_consensus + agent_bonus - threshold_penalty)

        # Predicted accuracy: ensemble effect
        avg_rep = sum(m.get("reputation_score", 0.5) for m in members) / max(n, 1)
        predicted_accuracy = min(0.95, avg_rep + (n - 1) * 0.02)

        # Bottleneck detection
        role_counts: dict[str, int] = {}
        for m in members:
            role_counts[m.get("role", "executor")] = role_counts.get(m.get("role", "executor"), 0) + 1

        rarest_role = min(role_counts, key=lambda r: role_counts[r]) if role_counts else "executor"
        bottleneck_reasons = {
            "researcher": "Data gathering is often the critical path",
            "risk_analyst": "Risk review can block execution if understaffed",
            "qa": "QA bottleneck can delay final output",
            "executor": "Execution agent is the last step — single point of failure",
        }
        bottleneck_reason = bottleneck_reasons.get(rarest_role, "Role capacity may be limited")

        # Optimisation suggestions
        suggestions: list[str] = []
        if n < 3:
            suggestions.append("Add at least 3 agents for meaningful collective intelligence")
        if voting_strategy == "majority" and consensus_threshold > 0.75:
            suggestions.append("High threshold with majority voting may cause frequent deadlocks — use weighted voting")
        if not any(m.get("role") == "risk_analyst" for m in members):
            suggestions.append("Consider adding a Risk Agent to improve decision quality")
        if total_ms > 30_000:
            suggestions.append("Estimated latency >30s — enable parallel task execution")
        if predicted_accuracy < 0.70:
            suggestions.append("Low predicted accuracy — agents need higher reputation scores")

        risk_factors: list[str] = []
        if consensus_prob < 0.70:
            risk_factors.append(f"Consensus risk: only {consensus_prob:.0%} probability of reaching decision")
        if any(role_counts.get(r, 0) == 0 for r in ["researcher", "executor"]):
            risk_factors.append("Critical roles missing from swarm composition")

        return SwarmSimulation(
            swarm_name=swarm_name, domain=domain,
            member_count=n, task_count=t,
            consensus_probability=round(consensus_prob, 3),
            estimated_latency_ms=total_ms,
            estimated_cost_usd=round(cost, 4),
            predicted_accuracy=round(predicted_accuracy, 3),
            bottleneck_role=rarest_role,
            bottleneck_reason=bottleneck_reason,
            optimization_suggestions=suggestions,
            risk_factors=risk_factors,
            observe_ms=obs_ms, debate_ms=debate_ms,
            vote_ms=vote_ms, execute_ms=task_ms,
        )
