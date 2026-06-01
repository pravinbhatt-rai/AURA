"""
Engine 6: Workflow Planner

Selects matching workflow templates + generates DAG steps.
Detects parallelism, human approval needs, retry policies.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .registries import WORKFLOW_TEMPLATES, WorkflowTemplate


@dataclass
class WorkflowPlan:
    workflows: list[dict]
    primary_workflow: str
    parallel_steps_count: int
    has_human_approval: bool
    estimated_latency_ms: int
    retry_enabled: bool


class WorkflowPlanner:
    """
    Selects best-matching workflow templates from registry.
    Augments with detected parallel steps and human approval needs.
    """

    def plan(self, domain: str, capabilities: list[str],
             require_human_approval: bool = False) -> WorkflowPlan:
        cap_set = set(capabilities)
        matched: list[tuple[str, WorkflowTemplate, float]] = []

        for tpl_name, tpl in WORKFLOW_TEMPLATES.items():
            # Domain match
            domain_match = domain in tpl.domains
            # Capability match score
            cap_overlap = len([c for c in tpl.required_capabilities if c in cap_set])
            if cap_overlap == 0 and not domain_match:
                continue
            score = cap_overlap * 2 + (3 if domain_match else 0)
            matched.append((tpl_name, tpl, score))

        matched.sort(key=lambda x: x[2], reverse=True)

        # If no template matches, generate a generic workflow
        if not matched:
            generic = self._generate_generic(capabilities, require_human_approval)
            return WorkflowPlan(
                workflows=[generic], primary_workflow=generic["name"],
                parallel_steps_count=0, has_human_approval=require_human_approval,
                estimated_latency_ms=3000, retry_enabled=True,
            )

        # Take top 3 matched templates
        selected_workflows = []
        total_parallel = 0
        has_approval = require_human_approval
        total_latency = 0

        for tpl_name, tpl, score in matched[:3]:
            wf_dict = {
                "name": tpl.name,
                "display_name": tpl.display_name,
                "description": tpl.description,
                "steps": tpl.dag,
                "step_count": len(tpl.dag),
                "has_human_approval": tpl.has_human_approval or require_human_approval,
                "has_retry": tpl.has_retry,
                "estimated_latency_ms": tpl.estimated_latency_ms,
                "parallel_steps": sum(1 for s in tpl.dag if s.get("parallel")),
                "match_score": score,
            }
            selected_workflows.append(wf_dict)
            total_parallel += wf_dict["parallel_steps"]
            has_approval = has_approval or tpl.has_human_approval
            total_latency = max(total_latency, tpl.estimated_latency_ms)

        return WorkflowPlan(
            workflows=selected_workflows,
            primary_workflow=selected_workflows[0]["name"] if selected_workflows else "generic",
            parallel_steps_count=total_parallel,
            has_human_approval=has_approval,
            estimated_latency_ms=total_latency,
            retry_enabled=True,
        )

    def _generate_generic(self, capabilities: list[str],
                          require_human_approval: bool) -> dict:
        steps = [{"step": "input_processing", "type": "classification", "parallel": False}]
        for i, cap in enumerate(capabilities[:5]):
            steps.append({"step": cap, "type": "action", "parallel": i > 1})
        if require_human_approval:
            steps.append({"step": "human_approval", "type": "human_approval", "parallel": False})
        steps.append({"step": "output_delivery", "type": "action", "parallel": False})
        return {
            "name": "custom_workflow",
            "display_name": "Custom Workflow",
            "description": "Generated workflow for detected capabilities",
            "steps": steps,
            "step_count": len(steps),
            "has_human_approval": require_human_approval,
            "has_retry": True,
            "estimated_latency_ms": len(steps) * 600,
            "parallel_steps": sum(1 for s in steps if s.get("parallel")),
            "match_score": 0,
        }
