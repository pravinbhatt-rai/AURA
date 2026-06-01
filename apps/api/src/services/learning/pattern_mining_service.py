"""
Pattern Mining Service
Discovers and accumulates patterns across repositories.
Runs after every analysis/evaluation completion.
"""
from __future__ import annotations

import hashlib
import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


def _pattern_hash(category: str, canonical: str) -> str:
    return hashlib.sha256(f"{category}:{canonical.strip().lower()}".encode()).hexdigest()[:64]


class PatternMiningService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def mine_from_repository(self, repository_id: UUID) -> int:
        """
        Extract and store patterns from a repository.
        Returns count of patterns updated.
        """
        from src.repositories.repository_repository import RepositoryRepository
        from src.repositories.learning_repository import LearningRepository

        repo_repo = RepositoryRepository(self.session)
        learn_repo = LearningRepository(self.session)

        repo = await repo_repo.get_by_id(repository_id)
        if not repo:
            return 0

        frameworks = repo.detected_frameworks or []
        tools = await repo_repo.get_tools(repository_id)
        models = await repo_repo.get_models(repository_id)
        prompts = await repo_repo.get_prompts(repository_id, skip=0, limit=100)
        nodes = await repo_repo.get_graph_nodes(repository_id)

        patterns_updated = 0
        tool_names = [t.name for t in tools]
        model_ids = [m.model_identifier for m in models]

        # Architecture patterns
        for fw in frameworks:
            canonical = f"framework:{fw}"
            h = _pattern_hash("architecture", canonical)
            await learn_repo.upsert_pattern("architecture", h, {
                "name": f"{fw.upper()} Framework Usage",
                "description": f"Repository uses {fw} as the primary agent framework",
                "canonical_form": canonical,
                "frameworks": [fw],
                "agent_types": [],
            })
            patterns_updated += 1

        # Tool patterns
        if len(tool_names) >= 3:
            canonical = "multi_tool_agent"
            h = _pattern_hash("tool", canonical)
            await learn_repo.upsert_pattern("tool", h, {
                "name": "Multi-Tool Agent",
                "description": f"Agent uses {len(tool_names)}+ tools",
                "canonical_form": canonical,
                "frameworks": frameworks,
                "agent_types": [],
            })
            patterns_updated += 1

        # Model selection patterns
        for model_id in model_ids[:3]:
            canonical = f"uses_model:{model_id}"
            h = _pattern_hash("model_selection", canonical)
            await learn_repo.upsert_pattern("model_selection", h, {
                "name": f"Uses {model_id}",
                "description": f"Repository uses {model_id}",
                "canonical_form": canonical,
                "frameworks": frameworks,
                "agent_types": [],
            })
            patterns_updated += 1

        # Routing patterns
        if len(nodes) > 0:
            agent_node_labels = [n.label for n in nodes if n.node_type == "agent"]
            if len(agent_node_labels) > 1:
                canonical = "multi_agent_coordination"
                h = _pattern_hash("routing", canonical)
                await learn_repo.upsert_pattern("routing", h, {
                    "name": "Multi-Agent Coordination",
                    "description": f"{len(agent_node_labels)} agents coordinate tasks",
                    "canonical_form": canonical,
                    "frameworks": frameworks,
                    "agent_types": ["multi_agent"],
                })
                patterns_updated += 1

        # Memory patterns
        has_rag = any(
            any(kw in t.lower() for kw in ["vector", "embed", "qdrant", "chroma"])
            for t in tool_names
        )
        if has_rag:
            canonical = "rag_memory_pattern"
            h = _pattern_hash("memory", canonical)
            await learn_repo.upsert_pattern("memory", h, {
                "name": "RAG Memory Pattern",
                "description": "Uses vector-based retrieval augmented generation",
                "canonical_form": canonical,
                "frameworks": frameworks,
                "agent_types": ["rag"],
            })
            patterns_updated += 1

        return patterns_updated

    async def compute_repository_similarity(self, repo_a_id: UUID, repo_b_id: UUID) -> float:
        """
        Compute similarity between two repositories based on shared patterns.
        Returns 0-1 similarity score.
        """
        from src.repositories.learning_repository import LearningRepository

        learn_repo = LearningRepository(self.session)

        dna_a = await learn_repo.get_agent_dna(repo_a_id)
        dna_b = await learn_repo.get_agent_dna(repo_b_id)

        if not dna_a or not dna_b:
            return 0.0

        score = 0.0
        shared_frameworks = set(dna_a.framework or []) & set([dna_b.framework or ""])
        shared_tools = set(dna_a.tools or []) & set(dna_b.tools or [])

        if dna_a.agent_type == dna_b.agent_type:
            score += 0.3
        if dna_a.framework == dna_b.framework:
            score += 0.3
        if dna_a.architecture_pattern == dna_b.architecture_pattern:
            score += 0.2
        if shared_tools:
            score += min(len(shared_tools) / max(len(dna_a.tools or []), 1) * 0.2, 0.2)

        score = min(score, 1.0)

        if score > 0.3:
            await learn_repo.upsert_repository_similarity(
                repo_a_id, repo_b_id, score,
                {
                    "shared_frameworks": list(shared_frameworks),
                    "shared_tools": list(shared_tools)[:10],
                }
            )

        return score
