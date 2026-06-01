"""
Architecture Intelligence Service
Detects and classifies architecture patterns, identifies anti-patterns.
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

KNOWN_PATTERNS = {
    "planner_worker": {
        "description": "Planner agent delegates tasks to specialized workers",
        "scalability": "good",
        "use_cases": ["research", "workflow", "data_analysis"],
        "bottlenecks": ["planner_becomes_bottleneck_at_scale"],
    },
    "supervisor_hierarchy": {
        "description": "Supervisor coordinates multiple specialized agents",
        "scalability": "excellent",
        "use_cases": ["multi_agent", "customer_support"],
        "bottlenecks": ["coordination_overhead"],
    },
    "rag_chain": {
        "description": "Retrieval augmented generation pipeline",
        "scalability": "good",
        "use_cases": ["rag", "research", "customer_support"],
        "bottlenecks": ["retrieval_latency", "context_overflow"],
    },
    "tool_augmented_single": {
        "description": "Single agent with multiple tools",
        "scalability": "fair",
        "use_cases": ["general", "coding", "seo"],
        "bottlenecks": ["sequential_tool_execution"],
    },
    "graph_workflow": {
        "description": "LangGraph-style stateful graph execution",
        "scalability": "good",
        "use_cases": ["workflow", "coding"],
        "bottlenecks": ["state_explosion"],
    },
}

ANTIPATTERNS = [
    {
        "name": "god_agent",
        "description": "Single agent does everything — no specialization",
        "detection": lambda agents, tools: len(tools) > 15 and len(agents) <= 1,
        "recommendation": "Split into specialized agents with clear responsibilities",
    },
    {
        "name": "unbounded_tool_calls",
        "description": "No limit on tool call loops",
        "detection": lambda agents, tools: len(tools) > 10,
        "recommendation": "Add max_iterations limit to prevent infinite loops",
    },
]


class ArchitectureIntelligenceService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def analyze_and_store(self, repository_id: UUID) -> dict:
        """
        Detect architecture patterns in a repository and store them.
        Returns detected patterns and anti-patterns.
        """
        from src.repositories.repository_repository import RepositoryRepository
        from src.repositories.learning_repository import LearningRepository

        repo_repo = RepositoryRepository(self.session)
        learn_repo = LearningRepository(self.session)

        frameworks = []
        repo = await repo_repo.get_by_id(repository_id)
        if repo:
            frameworks = repo.detected_frameworks or []

        nodes = await repo_repo.get_graph_nodes(repository_id)
        tools = await repo_repo.get_tools(repository_id)

        agent_nodes = [n for n in nodes if n.node_type == "agent"]
        tool_names = [t.name for t in tools]

        detected_pattern = self._detect_primary_pattern(frameworks, agent_nodes, tool_names)
        detected_antipatterns = self._detect_antipatterns(agent_nodes, tool_names)

        # Store detected patterns
        if detected_pattern:
            pattern_info = KNOWN_PATTERNS.get(detected_pattern, {})
            await learn_repo.upsert_architecture_pattern(detected_pattern, {
                "pattern_type": detected_pattern,
                "description": pattern_info.get("description", ""),
                "scalability_rating": pattern_info.get("scalability", "unknown"),
                "common_frameworks": frameworks,
                "typical_use_cases": pattern_info.get("use_cases", []),
                "known_bottlenecks": pattern_info.get("bottlenecks", []),
                "is_antipattern": False,
            })

        for ap in detected_antipatterns:
            await learn_repo.upsert_architecture_pattern(ap["name"], {
                "pattern_type": "antipattern",
                "description": ap["description"],
                "scalability_rating": "poor",
                "common_frameworks": frameworks,
                "typical_use_cases": [],
                "known_bottlenecks": [ap["description"]],
                "recommended_improvements": [ap["recommendation"]],
                "is_antipattern": True,
            })

        return {
            "detected_pattern": detected_pattern,
            "antipatterns": [ap["name"] for ap in detected_antipatterns],
        }

    def _detect_primary_pattern(self, frameworks, agents, tools) -> str:
        if "crewai" in frameworks:
            return "supervisor_hierarchy" if len(agents) > 3 else "planner_worker"
        if "langgraph" in frameworks:
            return "graph_workflow"
        if any(kw in " ".join(t.lower() for t in tools) for kw in ["vector", "embed", "qdrant"]):
            return "rag_chain"
        if len(agents) > 1:
            return "planner_worker"
        return "tool_augmented_single"

    def _detect_antipatterns(self, agents, tools) -> list[dict]:
        detected = []
        for ap in ANTIPATTERNS:
            try:
                if ap["detection"](agents, tools):
                    detected.append(ap)
            except Exception:
                pass
        return detected
