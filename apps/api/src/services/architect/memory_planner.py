"""
Engine 4: Memory Planner

Recommends memory architecture based on domain + capabilities.
Estimates sizing and retrieval strategy.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .registries import CAPABILITY_REGISTRY, MEMORY_REGISTRY, MemoryEntry


@dataclass
class MemoryPlan:
    memory_systems: list[str]
    memory_details: list[dict]
    retrieval_strategies: dict[str, str]
    sizing_estimate: dict
    dependency_graph: list[dict]
    primary_memory: str
    reasoning: dict[str, str]


# Domain-specific memory overrides
_DOMAIN_MEMORY_MAP: dict[str, list[str]] = {
    "healthcare":       ["workspace_memory", "patient_records", "decision_memory", "document_memory"],
    "trading":          ["workspace_memory", "market_data_cache", "decision_memory"],
    "finance":          ["workspace_memory", "decision_memory", "document_memory"],
    "research":         ["workspace_memory", "research_memory", "semantic_memory", "graph_memory"],
    "legal":            ["workspace_memory", "document_memory", "research_memory", "decision_memory"],
    "coding":           ["workspace_memory", "code_context", "semantic_memory"],
    "customer_support": ["workspace_memory", "conversation_memory", "semantic_memory"],
    "analytics":        ["workspace_memory", "semantic_memory"],
    "devops":           ["workspace_memory", "code_context"],
    "education":        ["workspace_memory", "conversation_memory", "research_memory"],
}

# Capability → memory hints
_CAPABILITY_MEMORY_MAP: dict[str, list[str]] = {
    "document_processing":  ["document_memory"],
    "information_retrieval": ["semantic_memory"],
    "knowledge_retrieval":   ["semantic_memory", "graph_memory"],
    "customer_support":      ["conversation_memory", "semantic_memory"],
    "question_answering":    ["workspace_memory", "semantic_memory"],
    "code_review":           ["code_context"],
    "code_generation":       ["code_context"],
    "market_analysis":       ["market_data_cache"],
    "signal_generation":     ["market_data_cache", "decision_memory"],
    "research_pipeline":     ["research_memory", "semantic_memory"],
    "scheduling":            ["workspace_memory"],
    "patient_management":    ["patient_records"],
    "data_analysis":         ["workspace_memory", "semantic_memory"],
    "risk_management":       ["decision_memory"],
}


class MemoryPlanner:

    def plan(self, domain: str, capabilities: list[str]) -> MemoryPlan:
        selected: dict[str, str] = {}   # memory → reason

        # 1. Domain defaults
        for mem in _DOMAIN_MEMORY_MAP.get(domain, ["workspace_memory"]):
            selected[mem] = f"domain:{domain}"

        # 2. Capability hints
        for cap in capabilities:
            for mem in _CAPABILITY_MEMORY_MAP.get(cap, []):
                if mem not in selected:
                    selected[mem] = f"capability:{cap}"

        # 3. Always include workspace_memory
        selected.setdefault("workspace_memory", "baseline")

        # Filter to known
        final = {k: v for k, v in selected.items() if k in MEMORY_REGISTRY}

        # 4. Dependency graph
        graph: list[dict] = []
        mem_list = list(final.keys())
        if "semantic_memory" in mem_list and "document_memory" in mem_list:
            graph.append({"from": "document_memory", "to": "semantic_memory", "type": "feeds_into"})
        if "graph_memory" in mem_list and "semantic_memory" in mem_list:
            graph.append({"from": "semantic_memory", "to": "graph_memory", "type": "enriches"})

        # 5. Build details
        details = []
        retrieval = {}
        for mem_name in mem_list:
            entry = MEMORY_REGISTRY[mem_name]
            details.append({
                "name": mem_name,
                "display_name": entry.display_name,
                "memory_type": entry.memory_type,
                "description": entry.description,
                "storage_backend": entry.storage_backend,
                "retrieval_strategy": entry.retrieval_strategy,
                "latency_tier": entry.latency_tier,
                "reason": final[mem_name],
            })
            retrieval[mem_name] = entry.retrieval_strategy

        # 6. Sizing estimate
        total_factor = sum(MEMORY_REGISTRY[m].sizing_factor for m in mem_list)
        sizing = {
            "relative_size_factor": round(total_factor, 1),
            "estimated_storage_gb_per_1k_agents": round(total_factor * 0.5, 2),
            "primary_backends": list({MEMORY_REGISTRY[m].storage_backend for m in mem_list}),
        }

        primary = "workspace_memory" if "workspace_memory" in mem_list else mem_list[0]

        return MemoryPlan(
            memory_systems=mem_list,
            memory_details=details,
            retrieval_strategies=retrieval,
            sizing_estimate=sizing,
            dependency_graph=graph,
            primary_memory=primary,
            reasoning=final,
        )
