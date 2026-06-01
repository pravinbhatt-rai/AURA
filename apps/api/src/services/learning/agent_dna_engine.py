"""
Agent DNA Engine
Generates a structured fingerprint for a repository's agent architecture.
Zero LLM calls — pure structural analysis from the knowledge graph.
"""
from __future__ import annotations

import structlog
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

FRAMEWORK_TO_ARCHITECTURE = {
    "langgraph": "graph",
    "crewai": "multi_agent",
    "openai_agents": "pipeline",
    "pydantic_ai": "chain",
}

TOOL_STRATEGY_RULES = {
    "parallel": ["asyncio", "concurrent", "gather", "async_tools"],
    "sequential": ["chain", "pipeline", "step"],
    "conditional": ["if", "condition", "branch", "route"],
}

AGENT_TYPE_CLASSIFIERS = {
    "research": ["search", "web", "browse", "retrieve", "arxiv", "paper"],
    "coding": ["code", "python", "javascript", "debug", "compile", "test"],
    "customer_support": ["support", "customer", "ticket", "help", "faq"],
    "rag": ["rag", "retrieval", "vector", "embed", "document", "chunk"],
    "workflow": ["workflow", "pipeline", "step", "process", "orchestrat"],
    "multi_agent": ["crew", "team", "supervisor", "worker", "agent_network"],
    "data_analysis": ["analyze", "data", "statistics", "visualiz", "pandas", "chart"],
    "seo": ["seo", "keyword", "rank", "serp", "content"],
}


@dataclass
class AgentDNA:
    repository_id: str
    agent_type: str
    framework: str
    architecture_pattern: str
    memory_strategy: str
    tool_strategy: str
    routing_strategy: str
    models: list[str]
    tools: list[str]
    complexity_score: float
    risk_score: float
    agent_count: int
    tool_count: int
    prompt_count: int
    features: dict


class AgentDNAEngine:
    """
    Generates Agent DNA from the repository knowledge graph.
    Pure heuristic classification — no LLM, no API calls.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def compute(self, repository_id: UUID) -> AgentDNA:
        from src.repositories.repository_repository import RepositoryRepository
        repo_repo = RepositoryRepository(self.session)

        repo = await repo_repo.get_by_id(repository_id)
        if not repo:
            raise ValueError(f"Repository {repository_id} not found")

        frameworks = repo.detected_frameworks or []
        tools = await repo_repo.get_tools(repository_id)
        models = await repo_repo.get_models(repository_id)
        prompts = await repo_repo.get_prompts(repository_id, skip=0, limit=200)
        nodes = await repo_repo.get_graph_nodes(repository_id, node_type="agent")

        framework = self._primary_framework(frameworks)
        tool_names = [t.name for t in tools]
        model_ids = [m.model_identifier for m in models]

        agent_type = self._classify_agent_type(
            repo.name or "", tool_names, frameworks, nodes
        )
        architecture_pattern = self._classify_architecture(framework, nodes, tools)
        memory_strategy = self._classify_memory_strategy(tool_names, nodes)
        tool_strategy = self._classify_tool_strategy(tool_names, nodes)
        routing_strategy = self._classify_routing_strategy(framework, nodes)

        complexity = self._compute_complexity(
            len(nodes), len(tools), len(models), len(prompts), len(frameworks)
        )
        risk = self._compute_risk_score(
            tool_names, model_ids, [p.content for p in prompts[:20]]
        )

        features = {
            "has_memory": memory_strategy != "none",
            "is_multi_agent": len(nodes) > 1,
            "uses_local_model": any("local" in m.lower() or "ollama" in m.lower() for m in model_ids),
            "has_tool_retry": any(
                any(kw in t.lower() for kw in ["retry", "tenacity"]) for t in tool_names
            ),
        }

        return AgentDNA(
            repository_id=str(repository_id),
            agent_type=agent_type,
            framework=framework,
            architecture_pattern=architecture_pattern,
            memory_strategy=memory_strategy,
            tool_strategy=tool_strategy,
            routing_strategy=routing_strategy,
            models=model_ids[:10],
            tools=tool_names[:20],
            complexity_score=round(complexity, 2),
            risk_score=round(risk, 2),
            agent_count=len(nodes) or 1,
            tool_count=len(tools),
            prompt_count=len(prompts),
            features=features,
        )

    async def compute_and_store(self, repository_id: UUID) -> AgentDNA:
        dna = await self.compute(repository_id)
        from src.repositories.learning_repository import LearningRepository
        learn_repo = LearningRepository(self.session)
        await learn_repo.upsert_agent_dna(repository_id, {
            "agent_type": dna.agent_type,
            "framework": dna.framework,
            "architecture_pattern": dna.architecture_pattern,
            "memory_strategy": dna.memory_strategy,
            "tool_strategy": dna.tool_strategy,
            "routing_strategy": dna.routing_strategy,
            "models": dna.models,
            "tools": dna.tools,
            "complexity_score": dna.complexity_score,
            "risk_score": dna.risk_score,
            "agent_count": dna.agent_count,
            "tool_count": dna.tool_count,
            "prompt_count": dna.prompt_count,
            "features": dna.features,
        })
        return dna

    def _primary_framework(self, frameworks: list[str]) -> str:
        priority = ["langgraph", "crewai", "openai_agents", "pydantic_ai"]
        for fw in priority:
            if fw in frameworks:
                return fw
        return frameworks[0] if frameworks else "unknown"

    def _classify_agent_type(
        self, name: str, tools: list[str], frameworks: list[str], nodes: list
    ) -> str:
        name_lower = name.lower()
        all_text = name_lower + " " + " ".join(t.lower() for t in tools)

        if "crewai" in frameworks or len(nodes) > 2:
            return "multi_agent"

        for agent_type, keywords in AGENT_TYPE_CLASSIFIERS.items():
            if any(kw in all_text for kw in keywords):
                return agent_type

        return "general"

    def _classify_architecture(self, framework: str, nodes: list, tools: list) -> str:
        if framework == "langgraph":
            return "graph"
        if framework == "crewai":
            if len(nodes) > 3:
                return "hierarchical"
            return "multi_agent"
        if len(tools) >= 5:
            return "tool_augmented"
        if len(nodes) == 1:
            return "single_agent"
        return FRAMEWORK_TO_ARCHITECTURE.get(framework, "chain")

    def _classify_memory_strategy(self, tools: list[str], nodes: list) -> str:
        tools_lower = " ".join(t.lower() for t in tools)
        if any(kw in tools_lower for kw in ["vector", "qdrant", "pinecone", "chroma", "embed"]):
            return "rag"
        if any(kw in tools_lower for kw in ["redis", "cache", "memory_saver"]):
            return "conversation"
        if any(kw in tools_lower for kw in ["sqlite", "postgres", "database"]):
            return "episodic"
        return "none"

    def _classify_tool_strategy(self, tools: list[str], nodes: list) -> str:
        tools_lower = " ".join(t.lower() for t in tools)
        if any(kw in tools_lower for kw in ["async", "parallel", "concurrent"]):
            return "parallel"
        if any(kw in tools_lower for kw in ["condition", "route", "branch"]):
            return "conditional"
        if tools:
            return "sequential"
        return "none"

    def _classify_routing_strategy(self, framework: str, nodes: list) -> str:
        if framework == "langgraph":
            return "conditional_edge"
        if len(nodes) > 1:
            return "llm_router"
        return "none"

    def _compute_complexity(
        self, agent_count: int, tool_count: int, model_count: int,
        prompt_count: int, framework_count: int
    ) -> float:
        score = (
            min(agent_count * 1.5, 4.0) +
            min(tool_count * 0.3, 3.0) +
            min(model_count * 0.5, 2.0) +
            min(prompt_count * 0.05, 1.0)
        )
        return min(score, 10.0)

    def _compute_risk_score(
        self, tools: list[str], models: list[str], prompt_samples: list[str]
    ) -> float:
        import re
        risk = 0.0
        tools_lower = " ".join(t.lower() for t in tools)

        # Dangerous tool patterns
        if any(kw in tools_lower for kw in ["subprocess", "exec", "eval", "shell"]):
            risk += 3.0

        # Expensive models without alternatives
        frontier_models = [m for m in models if any(
            kw in m.lower() for kw in ["opus", "o1", "gpt-4-"]
        )]
        if frontier_models and len(models) == 1:
            risk += 1.5

        # Prompt injection risks
        for p in prompt_samples[:10]:
            if p and "{" in p and any(kw in p for kw in ["{user", "{input", "{query"]):
                risk += 0.5
                break

        return min(risk, 10.0)
