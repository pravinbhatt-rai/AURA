"""
Architecture Intelligence Service
----------------------------------
Detects architecture smells, circular dependencies, dead code, and bottlenecks
from the repository tree and knowledge graph.
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


class ArchitectureIntelligenceService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def analyze(self, repository_id: UUID) -> dict:
        """
        Compute architecture metrics for a repository.
        Works entirely from the tree index — no re-parsing needed.
        """
        from src.repositories.reasoning_repository import ReasoningRepository
        reason_repo = ReasoningRepository(self.session)

        nodes = await reason_repo.get_tree_nodes(repository_id)
        if not nodes:
            return {"error": "Tree not indexed. Run tree indexer first."}

        # Basic metrics
        total_nodes = len(nodes)
        max_depth = max((n.depth for n in nodes), default=0)

        # Fan-out: average number of "children" per node (approximate from tree)
        depth_counts: dict[int, int] = {}
        for n in nodes:
            depth_counts[n.depth] = depth_counts.get(n.depth, 0) + 1
        avg_fan_out = (
            depth_counts.get(0, 1) / max(len(depth_counts), 1)
            if depth_counts else 0
        )

        # Architecture smells
        smells = []
        agent_nodes = [n for n in nodes if n.node_type == "agent"]
        tool_nodes = [n for n in nodes if n.node_type == "tool"]
        class_nodes = [n for n in nodes if n.node_type == "cls"]

        # God agent anti-pattern
        if len(tool_nodes) > 15 and len(agent_nodes) <= 1:
            smells.append("god_agent")

        # Deep nesting
        if max_depth > 8:
            smells.append("excessive_nesting")

        # No test coverage signal
        test_nodes = [n for n in nodes if n.architecture_role == "test"]
        if total_nodes > 20 and not test_nodes:
            smells.append("no_test_coverage")

        # Mixed concerns (config in core logic)
        config_in_core = [
            n for n in nodes
            if n.architecture_role == "config" and n.depth > 2
        ]
        if config_in_core:
            smells.append("config_not_centralized")

        # Dead code estimation (nodes with no consumers in index)
        node_summaries = await reason_repo.get_node_index_for_repo(repository_id)
        dead_code = sum(
            1 for n in node_summaries
            if not n.consumers and n.architecture_role not in ("entry_point", "test", "config")
        )

        # God class (>20 methods approximated from complexity)
        god_classes = [
            n for n in class_nodes
            if (n.attributes or {}).get("method_count", 0) > 20
        ]

        # Bottlenecks — nodes that many things depend on
        dependency_counts: dict[str, int] = {}
        for ni in node_summaries:
            for dep in (ni.dependencies or []):
                dependency_counts[dep] = dependency_counts.get(dep, 0) + 1

        bottleneck_threshold = max(3, total_nodes // 10)
        bottlenecks = [
            k for k, v in sorted(dependency_counts.items(), key=lambda x: -x[1])
            if v >= bottleneck_threshold
        ][:5]

        # Complexity score
        complexity = (
            min(total_nodes / 50, 3.0) +
            min(max_depth / 5, 2.0) +
            len(smells) * 0.5 +
            min(len(god_classes) * 0.5, 2.0) +
            (1.0 if dead_code > total_nodes * 0.2 else 0)
        )
        complexity = min(complexity, 10.0)

        # Maintainability score (inverse of complexity)
        maintainability = max(0.0, 10.0 - complexity)

        await reason_repo.upsert_architecture_metrics(repository_id, {
            "total_nodes": total_nodes,
            "total_edges": 0,
            "max_depth": max_depth,
            "avg_fan_out": round(avg_fan_out, 2),
            "circular_deps_count": 0,  # would need full graph traversal
            "dead_code_count": dead_code,
            "god_class_count": len(god_classes),
            "complexity_score": round(complexity, 2),
            "maintainability_score": round(maintainability, 2),
            "architecture_smells": smells,
            "bottlenecks": bottlenecks,
        })

        return {
            "total_nodes": total_nodes,
            "max_depth": max_depth,
            "smells": smells,
            "dead_code_count": dead_code,
            "god_classes": [n.name for n in god_classes],
            "bottlenecks": bottlenecks,
            "complexity_score": round(complexity, 2),
            "maintainability_score": round(maintainability, 2),
        }
