"""
Part 1: Workflow Domain Model

All Pydantic schemas and dataclasses for the Workflow Generation Engine.
These are the canonical data structures — everything else is built on top of them.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


# ═══════════════════════════════════════════════════════════════════════════════
# ENUMS
# ═══════════════════════════════════════════════════════════════════════════════

class NodeType(str, Enum):
    START = "start"
    END = "end"
    AGENT = "agent"
    TOOL = "tool"
    MEMORY_READ = "memory_read"
    MEMORY_WRITE = "memory_write"
    CONDITION = "condition"
    PARALLEL_SPLIT = "parallel_split"
    PARALLEL_MERGE = "parallel_merge"
    HUMAN_APPROVAL = "human_approval"
    LOOP = "loop"
    NOTE = "note"


class EdgeType(str, Enum):
    TASK_FLOW = "task_flow"
    CONDITION_TRUE = "condition_true"
    CONDITION_FALSE = "condition_false"
    PARALLEL = "parallel"
    MERGE = "merge"
    LOOP_BACK = "loop_back"
    ERROR = "error"
    MEMORY_FLOW = "memory_flow"


class WorkflowStatus(str, Enum):
    GENERATING = "generating"
    COMPLETE = "complete"
    FAILED = "failed"
    PUBLISHED = "published"


class TargetRuntime(str, Enum):
    LANGGRAPH = "langgraph"
    CREWAI = "crewai"
    OPENAI_AGENTS = "openai_agents"
    PYDANTIC_AI = "pydantic_ai"
    AURA_RUNTIME = "aura_runtime"


# ═══════════════════════════════════════════════════════════════════════════════
# CORE DOMAIN OBJECTS
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowNode:
    """An atomic unit in the workflow graph."""
    node_id: str
    node_type: NodeType
    label: str
    description: str = ""
    capability: Optional[str] = None       # which capability this implements
    tool: Optional[str] = None             # which tool is called
    model: Optional[str] = None            # which LLM model
    agent_role: Optional[str] = None       # agent role name
    config: dict = field(default_factory=dict)
    position_x: float = 0.0
    position_y: float = 0.0
    is_parallel: bool = False
    is_critical: bool = False              # on the critical path
    step_index: int = 0
    estimated_latency_ms: float = 500.0
    estimated_cost_usd: float = 0.0
    evidence: str = ""                     # WHY this node is here
    tags: list[str] = field(default_factory=list)

    @classmethod
    def make_id(cls, label: str, index: int = 0) -> str:
        slug = label.lower().replace(" ", "_").replace("/", "_")[:30]
        return f"{slug}_{index}"


@dataclass
class WorkflowEdge:
    """A directed connection between two nodes."""
    edge_id: str
    source_node_id: str
    target_node_id: str
    edge_type: EdgeType = EdgeType.TASK_FLOW
    label: Optional[str] = None
    condition: Optional[str] = None       # for conditional edges
    evidence: str = ""

    @classmethod
    def make_id(cls, src: str, tgt: str) -> str:
        return f"e_{src}__{tgt}"


@dataclass
class AgentDefinition:
    """An agent in the workflow's agent team."""
    agent_id: str
    name: str
    role: str
    capabilities: list[str]
    model: str
    tools: list[str]
    memory_access: list[str]
    mesh_address: Optional[str] = None
    description: str = ""


@dataclass
class WorkflowDAG:
    """Complete workflow as a directed acyclic graph."""
    workflow_id: str
    title: str
    domain: str
    description: str
    nodes: list[WorkflowNode]
    edges: list[WorkflowEdge]
    agents: list[AgentDefinition]
    capabilities_used: list[str]
    tools_used: list[str]
    memory_systems: list[str]
    generation_strategy: str = "generated"  # template | generated | hybrid
    template_id: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def get_node(self, node_id: str) -> Optional[WorkflowNode]:
        return next((n for n in self.nodes if n.node_id == node_id), None)

    def get_successors(self, node_id: str) -> list[WorkflowNode]:
        edge_targets = [e.target_node_id for e in self.edges if e.source_node_id == node_id]
        return [n for n in self.nodes if n.node_id in edge_targets]

    def get_predecessors(self, node_id: str) -> list[WorkflowNode]:
        edge_sources = [e.source_node_id for e in self.edges if e.target_node_id == node_id]
        return [n for n in self.nodes if n.node_id in edge_sources]

    def topological_order(self) -> list[str]:
        """Return nodes in topological order (Kahn's algorithm)."""
        in_degree: dict[str, int] = {n.node_id: 0 for n in self.nodes}
        adj: dict[str, list[str]] = {n.node_id: [] for n in self.nodes}
        for e in self.edges:
            if e.source_node_id in adj:
                adj[e.source_node_id].append(e.target_node_id)
            if e.target_node_id in in_degree:
                in_degree[e.target_node_id] += 1

        queue = [nid for nid, deg in in_degree.items() if deg == 0]
        result = []
        while queue:
            nid = queue.pop(0)
            result.append(nid)
            for neighbor in adj.get(nid, []):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        return result

    def fingerprint(self) -> str:
        """Compute a stable hash of the node sequence for pattern learning."""
        seq = [n.capability or n.node_type.value for n in sorted(self.nodes, key=lambda n: n.step_index)]
        return hashlib.sha256(json.dumps(seq, sort_keys=True).encode()).hexdigest()[:16]

    def to_dict(self) -> dict:
        return {
            "workflow_id": self.workflow_id,
            "title": self.title,
            "domain": self.domain,
            "description": self.description,
            "nodes": [_node_to_dict(n) for n in self.nodes],
            "edges": [_edge_to_dict(e) for e in self.edges],
            "agents": [_agent_to_dict(a) for a in self.agents],
            "capabilities_used": self.capabilities_used,
            "tools_used": self.tools_used,
            "memory_systems": self.memory_systems,
            "generation_strategy": self.generation_strategy,
            "metadata": self.metadata,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# SIMULATION RESULTS
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class NodeSimulation:
    node_id: str
    label: str
    estimated_latency_ms: float
    estimated_cost_usd: float
    estimated_tokens: int
    is_on_critical_path: bool
    is_parallel: bool


@dataclass
class SimulationResult:
    total_latency_ms: float
    cost_per_run_usd: float
    estimated_monthly_usd: float  # assuming 1000 runs/month
    total_tokens: int
    model_calls: list[dict]
    tool_calls: list[dict]
    memory_ops: list[dict]
    parallel_paths: list[list[str]]
    critical_path: list[str]
    bottlenecks: list[dict]
    failure_points: list[dict]
    warnings: list[str]
    node_simulations: list[NodeSimulation]


# ═══════════════════════════════════════════════════════════════════════════════
# QUALITY SCORE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowQualityScore:
    overall: float
    reliability: float
    scalability: float
    cost_efficiency: float
    latency: float
    maintainability: float
    agent_reuse: float
    grade: str
    breakdown: dict
    suggestions: list[str]


# ═══════════════════════════════════════════════════════════════════════════════
# COMPILED RUNTIME PLAN
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RuntimePlan:
    target_runtime: TargetRuntime
    compiled_plan: dict
    execution_graph: dict
    deployment_metadata: dict
    is_valid: bool
    validation_errors: list[str]


# ═══════════════════════════════════════════════════════════════════════════════
# GENERATION RESULT (combines everything)
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class WorkflowGenerationResult:
    generation_id: str
    dag: WorkflowDAG
    simulation: SimulationResult
    score: WorkflowQualityScore
    studio_canvas: dict           # React Flow JSON
    runtime_plans: list[RuntimePlan]
    processing_ms: float
    engine_timings: dict[str, float]


# ═══════════════════════════════════════════════════════════════════════════════
# SERIALIZATION HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def _node_to_dict(n: WorkflowNode) -> dict:
    return {
        "node_id": n.node_id, "node_type": n.node_type.value,
        "label": n.label, "description": n.description,
        "capability": n.capability, "tool": n.tool, "model": n.model,
        "agent_role": n.agent_role, "config": n.config,
        "position_x": n.position_x, "position_y": n.position_y,
        "is_parallel": n.is_parallel, "is_critical": n.is_critical,
        "step_index": n.step_index,
        "estimated_latency_ms": n.estimated_latency_ms,
        "estimated_cost_usd": n.estimated_cost_usd,
        "evidence": n.evidence,
    }


def _edge_to_dict(e: WorkflowEdge) -> dict:
    return {
        "edge_id": e.edge_id, "source_node_id": e.source_node_id,
        "target_node_id": e.target_node_id, "edge_type": e.edge_type.value,
        "label": e.label, "condition": e.condition, "evidence": e.evidence,
    }


def _agent_to_dict(a: AgentDefinition) -> dict:
    return {
        "agent_id": a.agent_id, "name": a.name, "role": a.role,
        "capabilities": a.capabilities, "model": a.model,
        "tools": a.tools, "memory_access": a.memory_access,
        "mesh_address": a.mesh_address, "description": a.description,
    }
