"""
Engine 7: Architecture Generator

Assembles all planner outputs into a unified Architecture Blueprint.
Derives agent roles from capabilities + models.
Estimates cost and complexity.
"""
from __future__ import annotations

from dataclasses import dataclass

from .capability_planner import CapabilityPlan
from .domain_classifier import ClassificationResult
from .memory_planner import MemoryPlan
from .model_planner import ModelPlan
from .tool_planner import ToolPlan
from .workflow_planner import WorkflowPlan


@dataclass
class ArchitectureBlueprint:
    # Identity
    title: str
    domain: str
    sub_domains: list[str]
    domain_confidence: float

    # Core components
    capabilities: list[str]
    capability_graph: list[dict]
    tools: list[dict]
    tool_alternatives: dict
    memory_architecture: list[dict]
    model_assignments: list[dict]
    workflows: list[dict]
    agents: list[dict]

    # Cost & scale
    cost_estimate: dict
    scale_estimate: dict
    complexity_score: float   # 0-1

    # Metadata
    evidence_summary: dict
    integration_points: list[dict]


class ArchitectureGenerator:
    """
    Combines all planner outputs into a single coherent blueprint.
    """

    def generate(
        self,
        requirement: str,
        classification: ClassificationResult,
        capability_plan: CapabilityPlan,
        tool_plan: ToolPlan,
        memory_plan: MemoryPlan,
        model_plan: ModelPlan,
        workflow_plan: WorkflowPlan,
    ) -> ArchitectureBlueprint:
        domain = classification.domain

        # Build agent roster from model assignments
        agents = []
        for assignment in model_plan.assignments:
            agents.append({
                "name": assignment.role,
                "role": assignment.role,
                "capabilities": assignment.capabilities,
                "primary_model": assignment.primary_model,
                "fallback_model": assignment.fallback_model,
                "tools": self._tools_for_caps(assignment.capabilities, tool_plan),
                "memory_access": self._memory_for_caps(assignment.capabilities, memory_plan),
                "estimated_cost_per_1k_requests": assignment.estimated_cost_per_1k_requests_usd,
            })

        # Tool summary for blueprint
        tools_list = []
        for a in tool_plan.assignments:
            tools_list.append({
                "capability": a.capability,
                "tool": a.primary_tool,
                "name": a.tool_details.get("name", a.primary_tool),
                "reason": a.primary_reason,
                "cost_tier": a.tool_details.get("cost_tier", "unknown"),
                "requires_api_key": a.tool_details.get("requires_api_key", True),
                "alternatives": a.alternatives,
            })

        # Cost estimation
        cost_estimate = {
            "tools_monthly_usd": tool_plan.estimated_monthly_cost_usd,
            "model_per_1k_requests_usd": model_plan.total_estimated_cost_per_1k_usd,
            "estimated_monthly_at_10k_requests": round(
                tool_plan.estimated_monthly_cost_usd +
                model_plan.total_estimated_cost_per_1k_usd * 10, 2
            ),
            "free_tools": tool_plan.free_tools,
            "paid_tools": tool_plan.paid_tools,
            "cost_tips": model_plan.cost_optimisation_tips,
        }

        # Scale estimate
        num_caps = len(capability_plan.capabilities)
        num_tools = len(tool_plan.all_tools)
        num_agents = len(agents)
        scale_estimate = {
            "agent_count": num_agents,
            "capability_count": num_caps,
            "tool_count": num_tools,
            "memory_systems": len(memory_plan.memory_systems),
            "workflow_count": len(workflow_plan.workflows),
            "parallel_workflows": workflow_plan.parallel_steps_count,
            "max_concurrent_requests_per_agent": 10,
            "estimated_p95_latency_ms": workflow_plan.estimated_latency_ms,
            "horizontal_scale_ready": num_agents > 1,
        }

        # Complexity score (0-1)
        complexity = min(
            (num_caps * 0.03 + num_tools * 0.04 + num_agents * 0.05 +
             (0.2 if workflow_plan.has_human_approval else 0) +
             (0.1 if len(memory_plan.memory_systems) > 3 else 0)),
            1.0
        )

        # Integration points with existing Aura engines
        integration_points = [
            {"engine": "Capability Extraction", "purpose": "Verify extracted capabilities against repository"},
            {"engine": "Agent Studio", "purpose": "Load workflow blueprint into visual canvas"},
            {"engine": "Agent Mesh", "purpose": "Register agent addresses for inter-agent communication"},
            {"engine": "Workspace Memory", "purpose": "Initialise memory systems for agent team"},
            {"engine": "Cloud Runtime", "purpose": "Deploy agents from generated blueprint"},
            {"engine": "Observability", "purpose": "Monitor agent performance against blueprint estimates"},
        ]

        # Title generation
        domain_display = domain.replace("_", " ").title()
        title = f"{domain_display} Agent System"
        if workflow_plan.workflows:
            wf_name = workflow_plan.workflows[0].get("display_name", "")
            if wf_name:
                title = f"{domain_display} — {wf_name}"

        return ArchitectureBlueprint(
            title=title,
            domain=domain,
            sub_domains=classification.sub_domains,
            domain_confidence=classification.confidence,
            capabilities=capability_plan.capabilities,
            capability_graph=capability_plan.capability_graph,
            tools=tools_list,
            tool_alternatives={a.capability: a.alternatives for a in tool_plan.assignments},
            memory_architecture=memory_plan.memory_details,
            model_assignments=[{
                "role": a.role,
                "capabilities": a.capabilities,
                "primary_model": a.primary_model,
                "fallback_model": a.fallback_model,
                "reasoning": a.reasoning,
                "cost_per_1k": a.estimated_cost_per_1k_requests_usd,
            } for a in model_plan.assignments],
            workflows=[{
                "name": w["name"],
                "display_name": w.get("display_name", w["name"]),
                "description": w.get("description", ""),
                "steps": w.get("steps", []),
                "has_human_approval": w.get("has_human_approval", False),
                "estimated_latency_ms": w.get("estimated_latency_ms", 2000),
            } for w in workflow_plan.workflows],
            agents=agents,
            cost_estimate=cost_estimate,
            scale_estimate=scale_estimate,
            complexity_score=round(complexity, 3),
            evidence_summary={
                "domain_evidence": classification.evidence,
                "matched_keywords": classification.matched_keywords[:10],
                "capability_evidence_count": len(capability_plan.evidence),
            },
            integration_points=integration_points,
        )

    def _tools_for_caps(self, capabilities: list[str], tool_plan: ToolPlan) -> list[str]:
        tools = set()
        cap_set = set(capabilities)
        for a in tool_plan.assignments:
            if a.capability in cap_set:
                tools.add(a.primary_tool)
        return list(tools)

    def _memory_for_caps(self, capabilities: list[str], memory_plan: MemoryPlan) -> list[str]:
        return memory_plan.memory_systems[:3]
