"""
Knowledge Graph Service
------------------------
Provides Obsidian-style graph data for repository visualization.
Pre-computes and caches graph views for different perspectives.
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

VIEW_FILTERS = {
    "full":       None,           # all nodes
    "service":    ["service", "module", "package"],
    "agent":      ["agent"],
    "tool":       ["tool"],
    "model":      ["model"],
    "prompt":     ["prompt"],
    "dependency": ["file", "module", "package"],
}

NODE_COLORS = {
    "agent":    "#8B5CF6",  # violet
    "tool":     "#3B82F6",  # blue
    "model":    "#F59E0B",  # amber
    "prompt":   "#10B981",  # emerald
    "file":     "#6B7280",  # gray
    "cls":      "#EC4899",  # pink
    "function": "#14B8A6",  # teal
    "service":  "#F97316",  # orange
    "repository": "#1D4ED8",  # dark blue
    "default":  "#94A3B8",  # slate
}


class KnowledgeGraphService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def build_graph_view(
        self,
        repository_id: UUID,
        view_type: str = "full",
        max_nodes: int = 200,
    ) -> dict:
        """
        Build and cache a graph view for visualization.
        Returns {nodes, edges, node_count, edge_count}.
        """
        from src.repositories.reasoning_repository import ReasoningRepository
        reason_repo = ReasoningRepository(self.session)

        # Check cache first
        cached = await reason_repo.get_graph_view(repository_id, view_type)
        if cached:
            return {
                "view_type": view_type,
                "nodes": cached.nodes,
                "edges": cached.edges,
                "node_count": cached.node_count,
                "edge_count": cached.edge_count,
                "cached": True,
            }

        # Build from tree
        type_filter = VIEW_FILTERS.get(view_type)
        tree_nodes = await reason_repo.get_tree_nodes(
            repository_id,
            node_type=type_filter[0] if type_filter and len(type_filter) == 1 else None,
        )

        # Filter by multiple types if needed
        if type_filter and len(type_filter) > 1:
            tree_nodes = [n for n in tree_nodes if n.node_type in type_filter]

        # Limit nodes
        tree_nodes = tree_nodes[:max_nodes]

        # Build nodes list
        nodes = []
        node_ids = set()
        for n in tree_nodes:
            node_id = str(n.id)
            node_ids.add(node_id)
            nodes.append({
                "id": node_id,
                "label": n.name,
                "type": n.node_type,
                "qualified_name": n.qualified_name,
                "file_path": n.file_path,
                "depth": n.depth,
                "architecture_role": n.architecture_role,
                "color": NODE_COLORS.get(n.node_type, NODE_COLORS["default"]),
                "size": max(5, 20 - n.depth * 2),  # root nodes are larger
            })

        # Build edges from parent-child relationships
        edges = []
        for n in tree_nodes:
            if n.parent_id:
                parent_id = str(n.parent_id)
                if parent_id in node_ids:
                    edges.append({
                        "source": parent_id,
                        "target": str(n.id),
                        "type": "parent_child",
                        "weight": 1.0,
                    })

        # Store in cache
        await reason_repo.upsert_graph_view(
            repository_id, view_type, nodes, edges,
            layout_hints={"layout": "hierarchical", "direction": "LR"},
        )

        return {
            "view_type": view_type,
            "nodes": nodes,
            "edges": edges,
            "node_count": len(nodes),
            "edge_count": len(edges),
            "cached": False,
        }

    async def invalidate_cache(self, repository_id: UUID) -> None:
        """Invalidate all cached graph views for a repository."""
        from src.repositories.reasoning_repository import ReasoningRepository
        reason_repo = ReasoningRepository(self.session)
        for view_type in VIEW_FILTERS:
            try:
                await reason_repo.upsert_graph_view(
                    repository_id, view_type, [], [],
                    layout_hints={},
                )
            except Exception:
                pass
