"""
Main composition pipeline — orchestrates all 12 engines.

Input:  list of AgentSpec + optional intent string
Output: CompositionResult (all data needed to persist + respond)
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

from src.services.composer.composition_engine import (
    AgentSpec,
    CompositionModelBuilder,
    CapabilityMerger,
    ToolMerger,
    MemoryUnifier,
    WorkflowComposer,
)
from src.services.composer.agent_factory import (
    AgentFactory,
    CompositePackage,
    CompositionValidator,
    CompositionValidationResult,
    CopilotCompositionEngine,
    CompositionPreview,
    StudioIntegrationBuilder,
    CompositionLearningEngine,
    DeploymentPlanner,
    DeploymentPlan,
    MonetizationBuilder,
    RevenueRule,
)


@dataclass
class CompositionResult:
    # Package
    package: CompositePackage

    # Raw merged data
    capabilities: list
    tools: list
    memories: list
    workflow: object

    # Composition graph
    graph: object

    # Validation
    validation: CompositionValidationResult

    # Integrations
    studio_nodes: dict
    deployment_plan: DeploymentPlan
    revenue_rules: RevenueRule
    similar_patterns: list

    # Metadata
    processing_ms: float
    conflict_count: int


class CompositionPipeline:
    """
    Runs the full 12-part composition in <100ms (no LLM calls).
    """

    def __init__(self):
        self._model_builder = CompositionModelBuilder()
        self._cap_merger = CapabilityMerger()
        self._tool_merger = ToolMerger()
        self._mem_unifier = MemoryUnifier()
        self._wf_composer = WorkflowComposer()
        self._factory = AgentFactory()
        self._validator = CompositionValidator()
        self._studio = StudioIntegrationBuilder()
        self._learning = CompositionLearningEngine()
        self._deployment = DeploymentPlanner()
        self._monetization = MonetizationBuilder()

    def compose(self, name: str, intent: str, agents: list[AgentSpec]) -> CompositionResult:
        t0 = time.monotonic()

        # Part 1: Build composition graph + detect conflicts
        graph, conflicts = self._model_builder.build(agents, intent)

        # Part 2: Merge capabilities
        capabilities = self._cap_merger.merge(agents)
        cap_score = self._cap_merger.score(capabilities)

        # Part 3: Merge tools
        tools = self._tool_merger.merge(agents)
        tool_score = self._tool_merger.efficiency_score(tools, agents)

        # Part 4: Unify memory
        memories = self._mem_unifier.unify(agents)
        mem_score = self._mem_unifier.coherence_score(memories)

        # Part 5: Compose workflow
        workflow = self._wf_composer.compose(agents, intent, graph.parallel_groups)

        # Part 6: Build package
        package = self._factory.create(
            name=name, intent=intent, agents=agents,
            capabilities=capabilities, tools=tools,
            memories=memories, workflow=workflow,
            compatibility_score=0,  # filled after validation
        )

        # Part 7: Validate
        validation = self._validator.validate(
            agents=agents, capabilities=capabilities, tools=tools,
            memories=memories, workflow=workflow, conflicts=conflicts,
            cap_score=cap_score, tool_score=tool_score, mem_score=mem_score,
        )

        # Update package with validated score
        package.runtime_config["compatibility_score"] = validation.overall_score

        # Part 9: Studio nodes
        studio_nodes = self._studio.build_studio_nodes(package)

        # Part 10: Learning patterns
        similar_patterns = self._learning.find_similar_patterns(
            [c.name for c in capabilities]
        )

        # Part 11: Deployment plan
        deployment_plan = self._deployment.plan(package)

        # Part 12: Revenue rules
        revenue_rules = self._monetization.build_revenue_rules(
            agents=agents, capabilities=capabilities,
        )

        processing_ms = (time.monotonic() - t0) * 1000

        return CompositionResult(
            package=package,
            capabilities=capabilities,
            tools=tools,
            memories=memories,
            workflow=workflow,
            graph=graph,
            validation=validation,
            studio_nodes=studio_nodes,
            deployment_plan=deployment_plan,
            revenue_rules=revenue_rules,
            similar_patterns=similar_patterns,
            processing_ms=round(processing_ms, 1),
            conflict_count=len(conflicts),
        )


# ── Copilot intent helper (Part 8, stateless) ─────────────────────────────────

_copilot_engine = CopilotCompositionEngine()


def map_intent_to_composition(intent: str) -> CompositionPreview:
    return _copilot_engine.map_intent(intent)
