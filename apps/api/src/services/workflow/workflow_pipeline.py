"""
Workflow Generation Pipeline — orchestrates all 14 engines.

Entry point: WorkflowPipeline.generate(capabilities, tools, domain)

Processing time: < 10ms for template-matched, < 25ms for generated
No LLM calls required.
"""
from __future__ import annotations

import time
import uuid
from typing import Optional

import structlog

from .node_generator import (
    AgentTeamGenerator, EdgeGenerator, HumanApprovalPlanner,
    MemoryInjector, NodeGenerator, ParallelizationEngine,
)
from .studio_generator import StudioGenerator
from .template_registry import TemplateMatcher, WorkflowTemplate
from .workflow_compiler import WorkflowCompiler
from .workflow_domain import (
    AgentDefinition, EdgeType, NodeType, TargetRuntime,
    WorkflowDAG, WorkflowEdge, WorkflowGenerationResult, WorkflowNode,
)
from .workflow_simulator import WorkflowQualityScorer, WorkflowSimulator

logger = structlog.get_logger(__name__)


class WorkflowPipeline:
    """
    Orchestrates all 14 workflow generation engines.
    Selects template vs. generation strategy automatically.
    """

    def __init__(self) -> None:
        self._matcher = TemplateMatcher()
        self._node_gen = NodeGenerator()
        self._edge_gen = EdgeGenerator()
        self._parallel_engine = ParallelizationEngine()
        self._approval_planner = HumanApprovalPlanner()
        self._memory_injector = MemoryInjector()
        self._agent_team_gen = AgentTeamGenerator()
        self._simulator = WorkflowSimulator()
        self._studio_gen = StudioGenerator()
        self._compiler = WorkflowCompiler()
        self._scorer = WorkflowQualityScorer()

    def generate(
        self,
        domain: str,
        capabilities: list[str],
        tools: list[str],
        memory_systems: list[str] = None,
        workspace_slug: str = "default",
        target_runtimes: Optional[list[TargetRuntime]] = None,
        require_human_approval: bool = False,
        generation_id: Optional[str] = None,
    ) -> WorkflowGenerationResult:
        t0 = time.monotonic()
        timings: dict[str, float] = {}
        wid = generation_id or str(uuid.uuid4())
        memory_systems = memory_systems or ["workspace_memory"]
        target_runtimes = target_runtimes or [TargetRuntime.AURA_RUNTIME, TargetRuntime.LANGGRAPH]

        def _t(name: str, fn):
            ts = time.monotonic()
            r = fn()
            timings[name] = round((time.monotonic() - ts) * 1000, 2)
            return r

        # ── Engine 2: Template Matching ───────────────────────────────────────
        matches = _t("template_matching", lambda: self._matcher.find_best(domain, capabilities, top_k=1))
        best_match = matches[0] if matches and matches[0][2] >= 0.60 else None

        if best_match:
            strategy = "template"
            tpl_name, tpl, match_score = best_match
            dag = _t("template_instantiation", lambda: self._instantiate_template(
                tpl, wid, domain, capabilities, tools, memory_systems
            ))
        else:
            strategy = "generated"

            # ── Engines 3-8: Full Generation ──────────────────────────────────
            nodes = _t("node_generation", lambda: self._node_gen.generate(capabilities, tools, domain))
            edges = _t("edge_generation", lambda: self._edge_gen.generate(nodes))
            nodes, edges = _t("parallelization", lambda: self._parallel_engine.optimize(nodes, edges))
            nodes, edges = _t("memory_injection", lambda: self._memory_injector.inject(nodes, edges, memory_systems))
            nodes, edges = _t("approval_planning", lambda: self._approval_planner.inject(nodes, edges, domain, capabilities))
            agents = _t("agent_team_gen", lambda: self._agent_team_gen.generate(capabilities, tools, domain, workspace_slug))

            # Domain title
            cap_summary = ", ".join(capabilities[:3]).replace("_", " ").title()
            title = f"{domain.replace('_', ' ').title()} — {cap_summary}"

            dag = WorkflowDAG(
                workflow_id=wid,
                title=title,
                domain=domain,
                description=f"Generated workflow for {domain} system with {len(capabilities)} capabilities",
                nodes=nodes,
                edges=edges,
                agents=agents,
                capabilities_used=capabilities,
                tools_used=tools,
                memory_systems=memory_systems,
                generation_strategy=strategy,
            )

        # ── Engine 9: Simulation ──────────────────────────────────────────────
        simulation = _t("simulation", lambda: self._simulator.simulate(dag))

        # ── Engine 10: Studio Canvas ──────────────────────────────────────────
        studio_canvas = _t("studio_generation", lambda: self._studio_gen.generate(dag))

        # ── Engine 11: Runtime Compilation ────────────────────────────────────
        runtime_plans = _t("compilation", lambda: [
            self._compiler.compile(dag, rt) for rt in target_runtimes
        ])

        # ── Engine 12: Quality Scoring ────────────────────────────────────────
        score = _t("quality_scoring", lambda: self._scorer.score(dag, simulation))

        total_ms = round((time.monotonic() - t0) * 1000, 2)

        logger.info(
            "Workflow generated",
            workflow_id=wid,
            domain=domain,
            strategy=strategy,
            nodes=len(dag.nodes),
            agents=len(dag.agents),
            score=score.overall,
            grade=score.grade,
            latency_ms=round(simulation.total_latency_ms, 0),
            cost_per_run=simulation.cost_per_run_usd,
            processing_ms=total_ms,
        )

        return WorkflowGenerationResult(
            generation_id=wid,
            dag=dag,
            simulation=simulation,
            score=score,
            studio_canvas=studio_canvas,
            runtime_plans=runtime_plans,
            processing_ms=total_ms,
            engine_timings=timings,
        )

    def _instantiate_template(
        self,
        tpl: WorkflowTemplate,
        wid: str,
        domain: str,
        capabilities: list[str],
        tools: list[str],
        memory_systems: list[str],
    ) -> WorkflowDAG:
        """Instantiate a template into a WorkflowDAG."""
        nodes: list[WorkflowNode] = []
        edges: list[WorkflowEdge] = []

        # Build nodes from template
        for i, nd in enumerate(tpl.node_sequence):
            node_type_str = nd.get("node_type", "agent")
            try:
                nt = NodeType(node_type_str)
            except ValueError:
                nt = NodeType.AGENT

            node = WorkflowNode(
                node_id=WorkflowNode.make_id(nd["label"], i),
                node_type=nt,
                label=nd["label"],
                description=nd.get("description", ""),
                capability=nd.get("capability"),
                tool=nd.get("tool"),
                is_parallel=nd.get("is_parallel", False),
                step_index=i,
                estimated_latency_ms=float(nd.get("estimated_latency_ms", 500)),
                evidence=f"Template: {tpl.name}",
                is_critical=nd.get("is_critical", False),
            )
            # Substitute actual tools
            if node.tool == "calendar_api" and "google_calendar" in tools:
                node.tool = "google_calendar"
            nodes.append(node)

        # Build edges
        node_ids = [n.node_id for n in nodes]
        for ed in tpl.edge_sequence:
            src_idx = ed.get("src", 0)
            tgt_idx = ed.get("tgt", 1)
            if src_idx < len(node_ids) and tgt_idx < len(node_ids):
                et_str = ed.get("type", "task_flow")
                try:
                    et = EdgeType(et_str)
                except ValueError:
                    et = EdgeType.TASK_FLOW
                edges.append(WorkflowEdge(
                    edge_id=WorkflowEdge.make_id(node_ids[src_idx], node_ids[tgt_idx]),
                    source_node_id=node_ids[src_idx],
                    target_node_id=node_ids[tgt_idx],
                    edge_type=et,
                    label=ed.get("label"),
                    evidence=f"Template edge: {tpl.name}",
                ))

        # Generate agents
        agents = self._agent_team_gen.generate(capabilities, tools, domain)

        return WorkflowDAG(
            workflow_id=wid,
            title=tpl.display_name,
            domain=domain,
            description=tpl.description,
            nodes=nodes,
            edges=edges,
            agents=agents,
            capabilities_used=capabilities,
            tools_used=tools,
            memory_systems=memory_systems,
            generation_strategy="template",
            template_id=tpl.name,
        )
