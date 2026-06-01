"""
Engine 3: Tool Planner

Maps capabilities → best tools with cost/reliability/security scoring.
Returns primary tool + alternatives for each capability.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .registries import CAPABILITY_REGISTRY, TOOL_REGISTRY, ToolEntry


@dataclass
class ToolAssignment:
    capability: str
    primary_tool: str
    primary_reason: str
    alternatives: list[str]
    tool_details: dict
    is_optional: bool = False


@dataclass
class ToolPlan:
    assignments: list[ToolAssignment]
    all_tools: list[str]           # deduplicated list
    tool_details: list[dict]
    estimated_monthly_cost_usd: float
    free_tools: list[str]
    paid_tools: list[str]
    open_source_options: list[str]


_COST_TIER_USD: dict[str, float] = {
    "free": 0.0, "low": 20.0, "medium": 100.0, "high": 500.0, "enterprise": 2000.0
}


class ToolPlanner:
    """
    Deterministic tool selection.

    Selection criteria:
    1. Capability match (required)
    2. Reliability score (higher = better)
    3. Security score (higher = better)
    4. Cost tier (prefer lower)
    5. Setup complexity (prefer simpler)
    """

    def plan(self, capabilities: list[str], prefer_free: bool = False,
             prefer_open_source: bool = False, prefer_local: bool = False) -> ToolPlan:
        assignments: list[ToolAssignment] = []
        all_tools: set[str] = set()

        for cap in capabilities:
            cap_entry = CAPABILITY_REGISTRY.get(cap)
            if not cap_entry:
                continue

            # Get all tools that support this capability
            candidate_tools = [
                (tid, t) for tid, t in TOOL_REGISTRY.items()
                if cap in t.capabilities
            ]
            if not candidate_tools:
                continue

            # Score tools
            def score(t: ToolEntry) -> float:
                s = t.reliability_score * 0.4 + t.security_score * 0.3
                cost_penalty = {"free": 0, "low": 0.05, "medium": 0.1, "high": 0.2, "enterprise": 0.4}
                s -= cost_penalty.get(t.cost_tier, 0.1)
                complexity_penalty = {"trivial": 0, "easy": 0.02, "medium": 0.05, "complex": 0.1}
                s -= complexity_penalty.get(t.setup_complexity, 0.05)
                if prefer_free and t.cost_tier != "free": s -= 0.15
                if prefer_open_source and not t.open_source: s -= 0.10
                if prefer_local and not t.local_option: s -= 0.05
                return s

            sorted_candidates = sorted(candidate_tools, key=lambda x: score(x[1]), reverse=True)
            primary_id, primary_tool = sorted_candidates[0]
            alternatives = [tid for tid, _ in sorted_candidates[1:3]]

            # Build reason
            reason_parts = []
            if primary_tool.reliability_score >= 0.95: reason_parts.append("high reliability")
            if primary_tool.security_score >= 0.90: reason_parts.append("strong security")
            if primary_tool.cost_tier in ("free", "low"): reason_parts.append("cost effective")
            if primary_tool.open_source: reason_parts.append("open source")

            assignments.append(ToolAssignment(
                capability=cap,
                primary_tool=primary_id,
                primary_reason=", ".join(reason_parts) or "best match",
                alternatives=alternatives,
                tool_details={
                    "id": primary_id,
                    "name": primary_tool.name,
                    "category": primary_tool.category,
                    "description": primary_tool.description,
                    "cost_tier": primary_tool.cost_tier,
                    "reliability_score": primary_tool.reliability_score,
                    "security_score": primary_tool.security_score,
                    "setup_complexity": primary_tool.setup_complexity,
                    "requires_api_key": primary_tool.requires_api_key,
                    "open_source": primary_tool.open_source,
                    "local_option": primary_tool.local_option,
                },
            ))
            all_tools.add(primary_id)

        # Deduplicated tool list
        tool_ids = list(all_tools)
        tool_details = [
            {
                "id": tid,
                "name": TOOL_REGISTRY[tid].name,
                "category": TOOL_REGISTRY[tid].category,
                "cost_tier": TOOL_REGISTRY[tid].cost_tier,
                "open_source": TOOL_REGISTRY[tid].open_source,
                "local_option": TOOL_REGISTRY[tid].local_option,
            }
            for tid in tool_ids if tid in TOOL_REGISTRY
        ]

        # Cost estimation
        monthly_cost = sum(
            _COST_TIER_USD.get(TOOL_REGISTRY[tid].cost_tier, 50.0)
            for tid in tool_ids if tid in TOOL_REGISTRY
        )

        free = [tid for tid in tool_ids if TOOL_REGISTRY.get(tid, None) and TOOL_REGISTRY[tid].cost_tier == "free"]
        paid = [tid for tid in tool_ids if TOOL_REGISTRY.get(tid, None) and TOOL_REGISTRY[tid].cost_tier != "free"]
        oss = [tid for tid in tool_ids if TOOL_REGISTRY.get(tid, None) and TOOL_REGISTRY[tid].open_source]

        return ToolPlan(
            assignments=assignments,
            all_tools=tool_ids,
            tool_details=tool_details,
            estimated_monthly_cost_usd=monthly_cost,
            free_tools=free,
            paid_tools=paid,
            open_source_options=oss,
        )
