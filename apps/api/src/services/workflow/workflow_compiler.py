"""
Part 11: Workflow Compiler

Converts WorkflowDAG into runtime-specific execution plans.
Supports: LangGraph, CrewAI, OpenAI Agents, PydanticAI, Aura Runtime.
"""
from __future__ import annotations

from .workflow_domain import NodeType, EdgeType, TargetRuntime, WorkflowDAG, RuntimePlan


class WorkflowCompiler:
    """
    Compiles WorkflowDAG → runtime-specific execution plan.
    Each runtime gets a JSON plan that its executor understands.
    """

    def compile(self, dag: WorkflowDAG, target: TargetRuntime) -> RuntimePlan:
        errors: list[str] = []

        if target == TargetRuntime.LANGGRAPH:
            plan = self._compile_langgraph(dag)
        elif target == TargetRuntime.CREWAI:
            plan = self._compile_crewai(dag)
        elif target == TargetRuntime.OPENAI_AGENTS:
            plan = self._compile_openai_agents(dag)
        elif target == TargetRuntime.AURA_RUNTIME:
            plan = self._compile_aura_runtime(dag)
        else:
            plan = self._compile_aura_runtime(dag)  # default

        # Validate
        errors = self._validate(plan, target)

        return RuntimePlan(
            target_runtime=target,
            compiled_plan=plan,
            execution_graph=self._build_execution_graph(dag),
            deployment_metadata=self._build_deployment_metadata(dag, target),
            is_valid=len(errors) == 0,
            validation_errors=errors,
        )

    def compile_all(self, dag: WorkflowDAG) -> list[RuntimePlan]:
        """Compile for all supported runtimes."""
        return [self.compile(dag, rt) for rt in TargetRuntime]

    # ── LangGraph ─────────────────────────────────────────────────────────────

    def _compile_langgraph(self, dag: WorkflowDAG) -> dict:
        """
        LangGraph plan: StateGraph with nodes and edges.
        The executor calls .add_node() and .add_edge() from this spec.
        """
        nodes_spec = []
        for n in dag.nodes:
            spec = {
                "name": n.node_id,
                "display_name": n.label,
                "type": n.node_type.value,
                "function": self._node_function_name(n),
                "capability": n.capability,
                "tool": n.tool,
                "model": n.model,
                "config": n.config,
            }
            nodes_spec.append(spec)

        edges_spec = []
        for e in dag.edges:
            spec = {
                "source": e.source_node_id,
                "target": e.target_node_id,
                "type": e.edge_type.value,
                "condition": e.condition,
            }
            edges_spec.append(spec)

        # State schema
        state_keys = ["messages", "context", "result"] + [f"{n.capability}_output" for n in dag.nodes if n.capability]

        return {
            "runtime": "langgraph",
            "state_schema": {k: "Any" for k in set(state_keys)},
            "nodes": nodes_spec,
            "edges": edges_spec,
            "entry_point": "start",
            "finish_point": "end",
            "checkpointer": "memory",
            "agents": [
                {"id": a.agent_id, "name": a.name, "model": a.model,
                 "tools": a.tools, "capabilities": a.capabilities}
                for a in dag.agents
            ],
        }

    # ── CrewAI ────────────────────────────────────────────────────────────────

    def _compile_crewai(self, dag: WorkflowDAG) -> dict:
        """CrewAI plan: Crew with agents and tasks."""
        tasks = []
        for n in dag.nodes:
            if n.node_type in (NodeType.AGENT, NodeType.TOOL):
                agent = next(
                    (a for a in dag.agents if n.capability in a.capabilities), None
                ) if dag.agents else None

                tasks.append({
                    "id": n.node_id,
                    "description": n.description or n.label,
                    "expected_output": f"Result of {n.label}",
                    "agent": agent.name if agent else "general_agent",
                    "tool": n.tool,
                    "context": [e.source_node_id for e in dag.edges if e.target_node_id == n.node_id],
                })

        return {
            "runtime": "crewai",
            "process": "sequential",
            "agents": [
                {
                    "role": a.role, "goal": f"Execute {a.role} tasks for {dag.domain} system",
                    "backstory": f"Expert {a.role} agent with capabilities: {', '.join(a.capabilities)}",
                    "model": a.model, "tools": a.tools, "allow_delegation": False,
                }
                for a in dag.agents
            ],
            "tasks": tasks,
            "memory": bool(dag.memory_systems),
            "verbose": False,
        }

    # ── OpenAI Agents SDK ─────────────────────────────────────────────────────

    def _compile_openai_agents(self, dag: WorkflowDAG) -> dict:
        """OpenAI Agents SDK: Agent with tools and handoffs."""
        triage_agent_tools = [n.tool for n in dag.nodes if n.tool][:5]

        handoffs = []
        for a in dag.agents[1:]:  # sub-agents after triage
            handoffs.append({
                "agent_name": a.name,
                "description": f"Transfer to {a.name} for {', '.join(a.capabilities)}",
                "capabilities": a.capabilities,
            })

        return {
            "runtime": "openai_agents",
            "triage_agent": {
                "name": f"{dag.title} Orchestrator",
                "model": dag.agents[0].model if dag.agents else "gpt-4o-mini",
                "instructions": f"You orchestrate the {dag.domain} workflow. Route tasks to appropriate sub-agents.",
                "tools": list(set(triage_agent_tools)),
                "handoffs": handoffs,
            },
            "sub_agents": [
                {
                    "name": a.name,
                    "model": a.model,
                    "instructions": f"You are the {a.role} agent. Handle: {', '.join(a.capabilities)}.",
                    "tools": a.tools,
                }
                for a in dag.agents[1:]
            ],
        }

    # ── Aura Native Runtime ───────────────────────────────────────────────────

    def _compile_aura_runtime(self, dag: WorkflowDAG) -> dict:
        """Aura's own execution format — universal and framework-agnostic."""
        execution_steps = []
        topo_order = dag.topological_order()

        for nid in topo_order:
            node = dag.get_node(nid)
            if not node:
                continue
            successors = dag.get_successors(nid)
            step = {
                "step_id": nid,
                "label": node.label,
                "node_type": node.node_type.value,
                "capability": node.capability,
                "tool": node.tool,
                "model": node.model,
                "config": node.config,
                "is_parallel": node.is_parallel,
                "next_steps": [s.node_id for s in successors],
                "estimated_latency_ms": node.estimated_latency_ms,
            }
            # Conditional routing
            cond_edges = [e for e in dag.edges if e.source_node_id == nid and e.condition]
            if cond_edges:
                step["routing"] = [
                    {"condition": e.condition, "target": e.target_node_id, "edge_type": e.edge_type.value}
                    for e in cond_edges
                ]
            execution_steps.append(step)

        return {
            "runtime": "aura_runtime",
            "workflow_id": dag.workflow_id,
            "title": dag.title,
            "domain": dag.domain,
            "execution_steps": execution_steps,
            "agents": [
                {"id": a.agent_id, "name": a.name, "role": a.role,
                 "model": a.model, "mesh_address": a.mesh_address,
                 "capabilities": a.capabilities, "tools": a.tools}
                for a in dag.agents
            ],
            "memory_systems": dag.memory_systems,
            "entry_point": "start",
            "exit_point": "end",
        }

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _node_function_name(self, n) -> str:
        return f"execute_{n.node_id.replace('-', '_')}"

    def _validate(self, plan: dict, target: TargetRuntime) -> list[str]:
        errors = []
        if not plan.get("runtime"):
            errors.append("Missing runtime field")
        if target == TargetRuntime.LANGGRAPH and not plan.get("nodes"):
            errors.append("LangGraph plan missing nodes")
        if target == TargetRuntime.CREWAI and not plan.get("tasks"):
            errors.append("CrewAI plan missing tasks")
        return errors

    def _build_execution_graph(self, dag: WorkflowDAG) -> dict:
        return {
            "nodes": [{"id": n.node_id, "label": n.label, "type": n.node_type.value} for n in dag.nodes],
            "edges": [{"from": e.source_node_id, "to": e.target_node_id, "type": e.edge_type.value} for e in dag.edges],
            "topological_order": dag.topological_order(),
        }

    def _build_deployment_metadata(self, dag: WorkflowDAG, target: TargetRuntime) -> dict:
        return {
            "workflow_id": dag.workflow_id,
            "target_runtime": target.value,
            "domain": dag.domain,
            "agent_count": len(dag.agents),
            "node_count": len(dag.nodes),
            "requires_human_approval": any(n.node_type == NodeType.HUMAN_APPROVAL for n in dag.nodes),
            "requires_memory": bool(dag.memory_systems),
            "required_tools": dag.tools_used,
            "required_models": list({a.model for a in dag.agents}),
        }
