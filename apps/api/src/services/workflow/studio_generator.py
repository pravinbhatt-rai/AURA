"""
Part 10: Studio Generator — React Flow Canvas Output

Converts WorkflowDAG into React Flow-compatible JSON.
Plugs directly into the existing Aura Studio canvas.
"""
from __future__ import annotations

from .workflow_domain import NodeType, EdgeType, WorkflowDAG, WorkflowNode

# Node colors matching the existing Aura Studio node types
_NODE_COLORS: dict[NodeType, str] = {
    NodeType.START: "#10b981",
    NodeType.END: "#10b981",
    NodeType.AGENT: "#8b5cf6",
    NodeType.TOOL: "#3b82f6",
    NodeType.MEMORY_READ: "#06b6d4",
    NodeType.MEMORY_WRITE: "#06b6d4",
    NodeType.CONDITION: "#f59e0b",
    NodeType.PARALLEL_SPLIT: "#6366f1",
    NodeType.PARALLEL_MERGE: "#6366f1",
    NodeType.HUMAN_APPROVAL: "#f97316",
    NodeType.LOOP: "#a855f7",
    NodeType.NOTE: "#64748b",
}

_NODE_TYPE_MAP: dict[NodeType, str] = {
    NodeType.START: "input",
    NodeType.END: "output",
    NodeType.AGENT: "agent",
    NodeType.TOOL: "tool",
    NodeType.MEMORY_READ: "memory",
    NodeType.MEMORY_WRITE: "memory",
    NodeType.CONDITION: "condition",
    NodeType.PARALLEL_SPLIT: "parallel",
    NodeType.PARALLEL_MERGE: "merge",
    NodeType.HUMAN_APPROVAL: "humanApproval",
    NodeType.LOOP: "loop",
    NodeType.NOTE: "note",
}

# Layout constants
_X_SPACING = 300
_Y_SPACING = 140
_CANVAS_START_X = 100
_CANVAS_START_Y = 100


class StudioGenerator:
    """
    Generates React Flow canvas JSON from a WorkflowDAG.
    Output is immediately loadable by the existing Agent Studio.
    """

    def generate(self, dag: WorkflowDAG) -> dict:
        """Generate React Flow {nodes, edges, viewport} JSON."""
        rf_nodes = []
        rf_edges = []

        # Sort nodes by step index for layout
        sorted_nodes = sorted(dag.nodes, key=lambda n: n.step_index)

        # Assign positions using auto-layout
        positions = self._compute_layout(sorted_nodes)

        for node in sorted_nodes:
            pos = positions.get(node.node_id, {"x": 100, "y": 100})
            rf_node = self._node_to_rf(node, pos)
            rf_nodes.append(rf_node)

        for edge in dag.edges:
            rf_edge = self._edge_to_rf(edge)
            rf_edges.append(rf_edge)

        # Viewport centres the workflow
        viewport = {"x": 0, "y": 0, "zoom": 0.8}

        return {
            "nodes": rf_nodes,
            "edges": rf_edges,
            "viewport": viewport,
        }

    def _compute_layout(self, nodes: list[WorkflowNode]) -> dict[str, dict]:
        """
        Auto-layout: sequential nodes down the centre,
        parallel nodes branch left/right.
        """
        positions: dict[str, dict] = {}
        y = _CANVAS_START_Y
        x_centre = _CANVAS_START_X + 400

        parallel_nodes = [n for n in nodes if n.is_parallel]
        sequential_nodes = [n for n in nodes if not n.is_parallel]

        # Layout sequential nodes
        for node in sequential_nodes:
            positions[node.node_id] = {"x": x_centre, "y": y}
            y += _Y_SPACING

        # Layout parallel nodes in a fan
        if parallel_nodes:
            # Find where to insert them (between their split and merge steps)
            par_steps = sorted(set(n.step_index for n in parallel_nodes))
            mid_step = par_steps[len(par_steps) // 2] if par_steps else 0
            base_y = _CANVAS_START_Y + mid_step * _Y_SPACING
            fan_count = len(parallel_nodes)
            fan_width = min(fan_count * 280, 1200)
            fan_start_x = x_centre - fan_width // 2

            for i, node in enumerate(parallel_nodes):
                px = fan_start_x + (i * (fan_width // max(fan_count - 1, 1)))
                positions[node.node_id] = {"x": px, "y": base_y}

        return positions

    def _node_to_rf(self, node: WorkflowNode, pos: dict) -> dict:
        rf_type = _NODE_TYPE_MAP.get(node.node_type, "agent")
        color = _NODE_COLORS.get(node.node_type, "#8b5cf6")

        data = {
            "label": node.label,
            "nodeType": node.node_type.value,
            "description": node.description,
            "capability": node.capability,
            "toolName": node.tool,
            "model": node.model,
            "agentRole": node.agent_role,
            "config": node.config,
            "evidence": node.evidence,
            "estimatedLatencyMs": node.estimated_latency_ms,
            "estimatedCostUsd": node.estimated_cost_usd,
            "isParallel": node.is_parallel,
            "isCritical": node.is_critical,
            "color": color,
            "generated": True,
        }

        return {
            "id": node.node_id,
            "type": rf_type,
            "position": pos,
            "data": data,
            "style": {
                "borderColor": color,
            },
        }

    def _edge_to_rf(self, edge) -> dict:
        _EDGE_COLORS: dict[EdgeType, str] = {
            EdgeType.TASK_FLOW: "#8b5cf6",
            EdgeType.CONDITION_TRUE: "#10b981",
            EdgeType.CONDITION_FALSE: "#f87171",
            EdgeType.PARALLEL: "#6366f1",
            EdgeType.MERGE: "#6366f1",
            EdgeType.LOOP_BACK: "#a855f7",
            EdgeType.MEMORY_FLOW: "#06b6d4",
        }
        color = _EDGE_COLORS.get(edge.edge_type, "#8b5cf6")

        return {
            "id": edge.edge_id,
            "source": edge.source_node_id,
            "target": edge.target_node_id,
            "type": "default",
            "animated": edge.edge_type in (EdgeType.TASK_FLOW, EdgeType.MEMORY_FLOW),
            "label": edge.label,
            "style": {"stroke": color, "strokeWidth": 2},
            "data": {
                "edgeType": edge.edge_type.value,
                "condition": edge.condition,
                "evidence": edge.evidence,
            },
        }
