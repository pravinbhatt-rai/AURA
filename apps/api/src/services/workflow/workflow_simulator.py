"""Parts 9 & 12: Workflow Simulator + Quality Scorer"""
from __future__ import annotations

from .workflow_domain import (
    NodeType, WorkflowDAG, SimulationResult, WorkflowQualityScore,
    NodeSimulation,
)

# Model cost table (USD per 1M tokens)
_MODEL_COST: dict[str, tuple[float, float]] = {
    "gpt-4o": (5.0, 15.0), "gpt-4o-mini": (0.15, 0.6),
    "claude-3-5-sonnet": (3.0, 15.0), "claude-3-haiku": (0.25, 1.25),
    "o1-mini": (3.0, 12.0), "gemma3:4b": (0.0, 0.0), "default": (0.15, 0.6),
}
_AVG_TOKENS_PER_AGENT_CALL = 2000
_MONTHLY_RUNS = 1000  # baseline for monthly cost estimate


class WorkflowSimulator:
    """
    Engine 9: Estimate cost, latency, and failure points.
    Deterministic, no LLM calls.
    """

    def simulate(self, dag: WorkflowDAG) -> SimulationResult:
        node_sims: list[NodeSimulation] = []
        critical_path = dag.topological_order()
        model_calls = []
        tool_calls = []
        memory_ops = []
        warnings = []
        total_tokens = 0
        total_cost = 0.0

        # Parallel path detection
        parallel_groups: list[list[str]] = []
        parallel_nids = {n.node_id for n in dag.nodes if n.is_parallel}
        if parallel_nids:
            parallel_groups.append(list(parallel_nids))

        # Critical path latency (sequential nodes only)
        seq_latency = sum(
            n.estimated_latency_ms
            for n in dag.nodes
            if not n.is_parallel and n.node_type not in (NodeType.HUMAN_APPROVAL,)
        )
        # Parallel: add max of parallel group, not sum
        if parallel_nids:
            par_latency = max((n.estimated_latency_ms for n in dag.nodes if n.is_parallel), default=0.0)
            total_latency = seq_latency + par_latency
        else:
            total_latency = seq_latency

        for n in dag.nodes:
            # Cost calculation
            if n.node_type == NodeType.AGENT and n.model:
                model = n.model or "gpt-4o-mini"
                inp_cost, out_cost = _MODEL_COST.get(model, _MODEL_COST["default"])
                cost = (_AVG_TOKENS_PER_AGENT_CALL / 1_000_000) * (inp_cost + out_cost * 0.4)
                tokens = _AVG_TOKENS_PER_AGENT_CALL
                model_calls.append({"node": n.label, "model": model,
                                     "tokens": tokens, "cost_usd": round(cost, 6)})
                total_tokens += tokens
                total_cost += cost
            elif n.node_type == NodeType.TOOL and n.tool:
                tool_calls.append({"node": n.label, "tool": n.tool,
                                   "latency_ms": n.estimated_latency_ms})
            elif n.node_type in (NodeType.MEMORY_READ, NodeType.MEMORY_WRITE):
                memory_ops.append({"node": n.label, "type": n.node_type.value,
                                   "latency_ms": n.estimated_latency_ms})

            on_critical = n.node_id in critical_path
            node_sims.append(NodeSimulation(
                node_id=n.node_id, label=n.label,
                estimated_latency_ms=n.estimated_latency_ms,
                estimated_cost_usd=total_cost / max(len(dag.nodes), 1),
                estimated_tokens=_AVG_TOKENS_PER_AGENT_CALL if n.node_type == NodeType.AGENT else 0,
                is_on_critical_path=on_critical, is_parallel=n.is_parallel,
            ))

        # Bottleneck detection (nodes with >3s latency on critical path)
        bottlenecks = [
            {"node": n.label, "latency_ms": n.estimated_latency_ms, "reason": "High latency on critical path"}
            for n in dag.nodes
            if n.estimated_latency_ms > 3000 and n.node_id in critical_path
        ]

        # Failure points (external tool calls without retry)
        failure_points = [
            {"node": n.label, "risk": "External API failure", "mitigation": "Add retry with exponential backoff"}
            for n in dag.nodes if n.node_type == NodeType.TOOL
        ][:3]  # top 3

        # Warnings
        if total_latency > 15000:
            warnings.append(f"Total estimated latency ({total_latency/1000:.1f}s) may feel slow for users — consider caching or async delivery")
        if total_cost > 0.10:
            warnings.append(f"Cost per run (${total_cost:.4f}) is high — consider using GPT-4o-mini for classification tasks")
        if not any(n.node_type == NodeType.HUMAN_APPROVAL for n in dag.nodes) and dag.domain in ("trading", "healthcare"):
            warnings.append("High-stakes domain without human approval step — consider adding review gate")

        monthly = total_cost * _MONTHLY_RUNS

        return SimulationResult(
            total_latency_ms=round(total_latency, 1),
            cost_per_run_usd=round(total_cost, 6),
            estimated_monthly_usd=round(monthly, 2),
            total_tokens=total_tokens,
            model_calls=model_calls,
            tool_calls=tool_calls,
            memory_ops=memory_ops,
            parallel_paths=parallel_groups,
            critical_path=critical_path[:8],
            bottlenecks=bottlenecks,
            failure_points=failure_points,
            warnings=warnings,
            node_simulations=node_sims,
        )


class WorkflowQualityScorer:
    """Engine 12: Score the workflow 0-100 across 6 dimensions."""

    def score(self, dag: WorkflowDAG, sim: SimulationResult) -> WorkflowQualityScore:
        breakdown = {}

        # Reliability (0-1): retries, fallbacks, human approval in high-stakes
        has_approval = any(n.node_type == NodeType.HUMAN_APPROVAL for n in dag.nodes)
        has_condition = any(n.node_type == NodeType.CONDITION for n in dag.nodes)
        reliability = 0.6
        if has_approval and dag.domain in ("trading", "healthcare", "legal"): reliability += 0.25
        if has_condition: reliability += 0.10
        if len(sim.failure_points) == 0: reliability += 0.05
        reliability = min(reliability, 1.0)
        breakdown["reliability"] = {"value": reliability, "notes": "Based on approval gates and conditions"}

        # Scalability (0-1): parallel execution, memory, agent count
        has_parallel = len(sim.parallel_paths) > 0
        agent_count = len(dag.agents)
        scalability = 0.5 + (0.20 if has_parallel else 0) + min(agent_count * 0.05, 0.20) + (0.10 if dag.memory_systems else 0)
        scalability = min(scalability, 1.0)
        breakdown["scalability"] = {"value": scalability, "parallel": has_parallel}

        # Cost efficiency (0-1): lower cost = higher score
        c = sim.cost_per_run_usd
        cost_eff = 1.0 if c == 0 else (0.95 if c < 0.005 else 0.85 if c < 0.02 else 0.65 if c < 0.10 else 0.40)
        breakdown["cost"] = {"value": cost_eff, "cost_per_run": c}

        # Latency (0-1): lower = better
        l = sim.total_latency_ms
        latency = 1.0 if l < 1000 else (0.90 if l < 3000 else 0.75 if l < 8000 else 0.55 if l < 20000 else 0.30)
        breakdown["latency"] = {"value": latency, "total_ms": l}

        # Maintainability (0-1): memory, templates, clear structure
        has_memory = bool(dag.memory_systems)
        used_template = dag.generation_strategy == "template"
        node_count = len(dag.nodes)
        maintainability = 0.6 + (0.15 if has_memory else 0) + (0.10 if used_template else 0) + (0.10 if node_count <= 10 else -0.05)
        maintainability = min(max(maintainability, 0.1), 1.0)
        breakdown["maintainability"] = {"value": maintainability}

        # Agent reuse (0-1): multiple agents with mesh addresses
        has_mesh = any(a.mesh_address for a in dag.agents)
        agent_reuse = 0.5 + (0.30 if has_mesh else 0) + (0.20 if agent_count > 1 else 0)
        agent_reuse = min(agent_reuse, 1.0)
        breakdown["agent_reuse"] = {"value": agent_reuse, "agents": agent_count}

        # Weighted overall
        weights = {
            "reliability": 0.25, "scalability": 0.20, "cost": 0.20,
            "latency": 0.15, "maintainability": 0.10, "agent_reuse": 0.10,
        }
        overall = (
            reliability * weights["reliability"] +
            scalability * weights["scalability"] +
            cost_eff * weights["cost"] +
            latency * weights["latency"] +
            maintainability * weights["maintainability"] +
            agent_reuse * weights["agent_reuse"]
        ) * 100
        overall = round(overall, 1)

        # Suggestions
        suggestions = []
        if reliability < 0.7: suggestions.append("Add human approval for high-stakes actions")
        if cost_eff < 0.7: suggestions.append("Replace GPT-4o with GPT-4o-mini for simple classification nodes")
        if latency < 0.7: suggestions.append("Parallelise independent search/fetch nodes to reduce total latency")
        if not has_parallel: suggestions.append("Consider parallel execution for independent data-fetch nodes")
        if not has_memory: suggestions.append("Add workspace memory to enable context persistence across runs")

        grade = ("A+" if overall >= 90 else "A" if overall >= 80 else "B" if overall >= 70 else "C" if overall >= 60 else "D")

        return WorkflowQualityScore(
            overall=overall, reliability=round(reliability * 100, 1),
            scalability=round(scalability * 100, 1), cost_efficiency=round(cost_eff * 100, 1),
            latency=round(latency * 100, 1), maintainability=round(maintainability * 100, 1),
            agent_reuse=round(agent_reuse * 100, 1), grade=grade,
            breakdown=breakdown, suggestions=suggestions,
        )
