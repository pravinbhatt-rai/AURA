"""
Workflow Simulation Engine — statically estimates cost, latency, and execution path
without running any agents.

Estimates based on:
- Node type and count
- Agent capabilities and known model costs
- Tool call frequencies
- Memory access patterns
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import structlog

logger = structlog.get_logger(__name__)

# Cost estimates per model call (USD per 1k tokens)
MODEL_COST_PER_1K: dict[str, float] = {
    "gpt-4o": 0.005, "gpt-4o-mini": 0.000150, "gpt-4": 0.030,
    "claude-3-5-sonnet": 0.003, "claude-3-opus": 0.015,
    "gemini-1.5-pro": 0.00125, "gemma3:4b": 0.0, "qwen2.5:3b": 0.0,
    "default": 0.002,
}

# Average latency per node type (ms)
NODE_LATENCY_MS: dict[str, float] = {
    "agent": 2500.0, "tool": 800.0, "memory": 50.0,
    "condition": 5.0, "loop": 10.0, "parallel": 0.0,
    "human_approval": 0.0, "input": 1.0, "output": 1.0,
    "default": 100.0,
}

# Tokens per agent call estimate
AVG_TOKENS_PER_AGENT_CALL = 2000


@dataclass
class SimulationResult:
    estimated_cost_usd: float
    estimated_latency_ms: float
    execution_path: list[dict] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)
    memory_accesses: list[dict] = field(default_factory=list)
    model_calls: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    status: str = "completed"

    def to_dict(self) -> dict:
        return {
            "estimated_cost_usd": round(self.estimated_cost_usd, 6),
            "estimated_latency_ms": round(self.estimated_latency_ms, 1),
            "execution_path": self.execution_path,
            "tool_calls": self.tool_calls,
            "memory_accesses": self.memory_accesses,
            "model_calls": self.model_calls,
            "warnings": self.warnings,
            "status": self.status,
        }


class SimulationService:

    def simulate(self, canvas_state: dict) -> SimulationResult:
        """
        Estimate execution cost and latency for a workflow canvas.
        Pure static analysis — no agent calls.
        """
        nodes = canvas_state.get("nodes", [])
        edges = canvas_state.get("edges", [])

        if not nodes:
            return SimulationResult(
                estimated_cost_usd=0.0,
                estimated_latency_ms=0.0,
                warnings=["Workflow has no nodes"],
            )

        # Build adjacency list for topological ordering
        adjacency: dict[str, list[str]] = {n["id"]: [] for n in nodes}
        for edge in edges:
            src = edge.get("source", "")
            tgt = edge.get("target", "")
            if src in adjacency:
                adjacency[src].append(tgt)

        # Topological sort (Kahn's algorithm)
        ordered = self._topo_sort(nodes, edges)
        if not ordered:
            ordered = nodes  # fallback: process in list order

        total_cost = 0.0
        total_latency = 0.0
        parallel_groups: list[list[dict]] = []
        current_group: list[dict] = []
        execution_path = []
        tool_calls = []
        memory_accesses = []
        model_calls = []
        warnings = []

        parallel_mode = False

        for node in ordered:
            node_type = node.get("type", "default")
            data = node.get("data", {})
            label = data.get("label", node.get("id", "?"))
            config = data.get("config", {})

            if node_type == "parallel":
                parallel_mode = True
                continue
            elif node_type == "merge":
                parallel_mode = False
                # Parallel group cost = sum of all; latency = max
                if current_group:
                    g_costs = [s["estimated_cost"] for s in current_group]
                    g_lats = [s["estimated_latency"] for s in current_group]
                    total_cost += sum(g_costs)
                    total_latency += max(g_lats) if g_lats else 0
                    current_group = []
                continue

            step_cost, step_latency = self._estimate_node(node_type, data, config)
            total_cost += step_cost
            if parallel_mode:
                current_group.append({"id": node["id"], "estimated_cost": step_cost, "estimated_latency": step_latency})
            else:
                total_latency += step_latency

            step_info = {
                "node_id": node["id"],
                "node_type": node_type,
                "label": label,
                "estimated_cost_usd": round(step_cost, 6),
                "estimated_latency_ms": round(step_latency, 1),
            }
            execution_path.append(step_info)

            # Track tool calls
            if node_type == "tool":
                tool_calls.append({"tool": data.get("toolName", label), "count": 1, "avg_latency_ms": step_latency})

            # Track memory accesses
            if node_type == "memory":
                memory_accesses.append({"memory_type": config.get("memoryType", "workspace"), "operation": "read+write"})

            # Track model calls
            if node_type == "agent":
                model = config.get("model", "default")
                model_calls.append({"model": model, "estimated_tokens": AVG_TOKENS_PER_AGENT_CALL, "estimated_cost": step_cost})

        # Detect cycles / large graphs
        if len(nodes) > 50:
            warnings.append(f"Large workflow ({len(nodes)} nodes). Consider splitting into sub-workflows.")

        human_approvals = [n for n in nodes if n.get("type") == "human_approval"]
        if human_approvals:
            warnings.append(f"{len(human_approvals)} human approval step(s) will pause execution until approved.")

        # Detect missing connections
        connected_ids = set()
        for e in edges:
            connected_ids.add(e.get("source", ""))
            connected_ids.add(e.get("target", ""))
        isolated = [n for n in nodes if n["id"] not in connected_ids and n.get("type") not in ("input", "output", "note")]
        if isolated:
            warnings.append(f"{len(isolated)} node(s) are not connected: {[n.get('data', {}).get('label', n['id']) for n in isolated[:3]]}")

        return SimulationResult(
            estimated_cost_usd=total_cost,
            estimated_latency_ms=total_latency,
            execution_path=execution_path,
            tool_calls=tool_calls,
            memory_accesses=memory_accesses,
            model_calls=model_calls,
            warnings=warnings,
        )

    def _estimate_node(self, node_type: str, data: dict, config: dict) -> tuple[float, float]:
        latency = NODE_LATENCY_MS.get(node_type, NODE_LATENCY_MS["default"])
        cost = 0.0

        if node_type == "agent":
            model = config.get("model", "default")
            cost_per_1k = MODEL_COST_PER_1K.get(model, MODEL_COST_PER_1K["default"])
            cost = (AVG_TOKENS_PER_AGENT_CALL / 1000) * cost_per_1k

        elif node_type == "tool":
            tool_name = data.get("toolName", "")
            # Some tools have API costs
            paid_tools = {"tavily": 0.001, "serper": 0.001, "exa": 0.001, "stripe": 0.0}
            cost = paid_tools.get(tool_name.lower() if tool_name else "", 0.0)

        elif node_type == "loop":
            iterations = config.get("maxIterations", 3)
            latency *= iterations
            cost *= iterations

        return cost, latency

    def _topo_sort(self, nodes: list[dict], edges: list[dict]) -> list[dict]:
        """Kahn's topological sort for determining execution order."""
        node_map = {n["id"]: n for n in nodes}
        in_degree: dict[str, int] = {n["id"]: 0 for n in nodes}
        adj: dict[str, list[str]] = {n["id"]: [] for n in nodes}

        for e in edges:
            src, tgt = e.get("source", ""), e.get("target", "")
            if src in adj and tgt in in_degree:
                adj[src].append(tgt)
                in_degree[tgt] += 1

        queue = [nid for nid, deg in in_degree.items() if deg == 0]
        result = []
        while queue:
            nid = queue.pop(0)
            if nid in node_map:
                result.append(node_map[nid])
            for neighbor in adj.get(nid, []):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        return result if len(result) == len(nodes) else []
