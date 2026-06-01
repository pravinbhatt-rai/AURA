from __future__ import annotations

import structlog
from collections import defaultdict

from .schema import GraphNode, GraphEdge

logger = structlog.get_logger(__name__)


class RepositoryGraphQuery:
    """
    In-memory graph query engine built on adjacency list representation.
    Designed for fast traversal of repository knowledge graphs.
    """

    def __init__(self, nodes: list[GraphNode], edges: list[GraphEdge]) -> None:
        self._nodes: dict[str, GraphNode] = {n.node_id: n for n in nodes}
        self._outgoing: dict[str, list[GraphEdge]] = defaultdict(list)
        self._incoming: dict[str, list[GraphEdge]] = defaultdict(list)
        for edge in edges:
            self._outgoing[edge.source_node_id].append(edge)
            self._incoming[edge.target_node_id].append(edge)

    def get_node(self, node_id: str) -> GraphNode | None:
        return self._nodes.get(node_id)

    def find_nodes_by_type(self, node_type: str) -> list[GraphNode]:
        return [n for n in self._nodes.values() if n.node_type.value == node_type]

    def find_nodes_by_label(self, label: str, partial: bool = False) -> list[GraphNode]:
        if partial:
            label_lower = label.lower()
            return [n for n in self._nodes.values() if label_lower in n.label.lower()]
        return [n for n in self._nodes.values() if n.label == label]

    def get_neighbors(self, node_id: str, direction: str = "out") -> list[GraphNode]:
        """Get neighboring nodes. direction: 'out', 'in', or 'both'."""
        neighbors = []
        if direction in ("out", "both"):
            for edge in self._outgoing.get(node_id, []):
                n = self._nodes.get(edge.target_node_id)
                if n:
                    neighbors.append(n)
        if direction in ("in", "both"):
            for edge in self._incoming.get(node_id, []):
                n = self._nodes.get(edge.source_node_id)
                if n:
                    neighbors.append(n)
        return neighbors

    def get_node_context(self, node_id: str, radius: int = 1) -> dict:
        """Get a node and its surrounding subgraph within `radius` hops."""
        visited = {node_id}
        frontier = {node_id}
        for _ in range(radius):
            next_frontier: set[str] = set()
            for nid in frontier:
                for n in self.get_neighbors(nid, "both"):
                    if n.node_id not in visited:
                        next_frontier.add(n.node_id)
                        visited.add(n.node_id)
            frontier = next_frontier

        context_nodes = [self._nodes[nid] for nid in visited if nid in self._nodes]
        context_edges = [
            e for nid in visited
            for e in self._outgoing.get(nid, [])
            if e.target_node_id in visited
        ]
        return {
            "center": self._nodes.get(node_id),
            "nodes": [n.to_dict() for n in context_nodes],
            "edges": [e.to_dict() for e in context_edges],
        }

    def find_dependencies(self, file_path: str) -> list[str]:
        """Return paths of all files this file imports from."""
        node_id = f"file:{file_path}"
        return [
            e.target_node_id.split(":", 1)[-1]
            for e in self._outgoing.get(node_id, [])
            if e.edge_type.value == "imports"
        ]

    def find_dependents(self, file_path: str) -> list[str]:
        """Return paths of all files that import this file."""
        node_id = f"file:{file_path}"
        return [
            e.source_node_id.split(":", 1)[-1]
            for e in self._incoming.get(node_id, [])
            if e.edge_type.value == "imports"
        ]

    def find_agent_subgraph(self, agent_name: str) -> dict:
        """Return subgraph for a specific agent (tools, models, prompts it uses)."""
        agent_id = f"agent:{agent_name}"
        return self.get_node_context(agent_id, radius=2)

    def get_high_centrality_nodes(self, top_n: int = 10) -> list[dict]:
        """Return the most referenced nodes (highest in-degree)."""
        in_degree: dict[str, int] = defaultdict(int)
        for edges in self._outgoing.values():
            for edge in edges:
                in_degree[edge.target_node_id] += 1

        ranked = sorted(in_degree.items(), key=lambda x: x[1], reverse=True)
        result = []
        for node_id, degree in ranked[:top_n]:
            node = self._nodes.get(node_id)
            if node:
                result.append({"node": node.to_dict(), "in_degree": degree})
        return result

    def get_stats(self) -> dict:
        node_type_counts: dict[str, int] = defaultdict(int)
        for node in self._nodes.values():
            node_type_counts[node.node_type.value] += 1
        return {
            "total_nodes": len(self._nodes),
            "total_edges": sum(len(v) for v in self._outgoing.values()),
            "node_types": dict(node_type_counts),
        }
