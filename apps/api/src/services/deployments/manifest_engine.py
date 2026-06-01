"""
Manifest Engine
Analyzes repository artifacts and generates an agent.yaml manifest.
The manifest is the contract between the agent code and the Aura runtime.
"""
from __future__ import annotations

import re
import structlog
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

MANIFEST_VERSION = "1.0"


@dataclass
class AgentEndpoint:
    path: str      # e.g. "/invoke"
    method: str    # "POST"
    description: str


@dataclass
class AgentManifest:
    name: str
    version: str
    runtime: str          # "python3.12"
    framework: str        # "langgraph", "crewai", etc.
    description: str
    author: str
    models: list[str]
    tools: list[str]
    endpoints: list[AgentEndpoint]
    env_vars_required: list[str]   # required env var names (no values)
    resources: dict                # {memory_mb: 512, cpu_millicores: 500}
    health_check_path: str         # "/health"
    entrypoint: str                # "uvicorn aura_runtime.server:app --host 0.0.0.0 --port 8080"
    python_version: str

    def to_dict(self) -> dict:
        return {
            "manifest_version": MANIFEST_VERSION,
            "name": self.name,
            "version": self.version,
            "runtime": self.runtime,
            "framework": self.framework,
            "description": self.description,
            "author": self.author,
            "models": self.models,
            "tools": self.tools,
            "endpoints": [
                {
                    "path": ep.path,
                    "method": ep.method,
                    "description": ep.description,
                }
                for ep in self.endpoints
            ],
            "env_vars_required": self.env_vars_required,
            "resources": self.resources,
            "health_check_path": self.health_check_path,
            "entrypoint": self.entrypoint,
            "python_version": self.python_version,
        }

    def to_yaml(self) -> str:
        """Serialize to YAML string for agent.yaml file."""
        import yaml  # PyYAML

        return yaml.dump(
            self.to_dict(),
            default_flow_style=False,
            sort_keys=False,
            allow_unicode=True,
        )


# Required env vars per model provider
MODEL_ENV_VARS: dict[str, list[str]] = {
    "openai":    ["OPENAI_API_KEY"],
    "anthropic": ["ANTHROPIC_API_KEY"],
    "google":    ["GOOGLE_API_KEY"],
    "mistral":   ["MISTRAL_API_KEY"],
    "groq":      ["GROQ_API_KEY"],
    "local":     [],
}

# Default endpoints for each framework
FRAMEWORK_ENDPOINTS: dict[str, list[AgentEndpoint]] = {
    "langgraph": [
        AgentEndpoint("/invoke", "POST", "Invoke the agent with a message"),
        AgentEndpoint("/stream", "POST", "Stream the agent response"),
        AgentEndpoint("/health", "GET", "Health check"),
    ],
    "crewai": [
        AgentEndpoint("/invoke", "POST", "Run the crew"),
        AgentEndpoint("/health", "GET", "Health check"),
    ],
    "openai_agents": [
        AgentEndpoint("/invoke", "POST", "Invoke the agent"),
        AgentEndpoint("/chat", "POST", "Chat with the agent"),
        AgentEndpoint("/health", "GET", "Health check"),
    ],
    "pydantic_ai": [
        AgentEndpoint("/invoke", "POST", "Run the agent"),
        AgentEndpoint("/health", "GET", "Health check"),
    ],
    "generic": [
        AgentEndpoint("/invoke", "POST", "Invoke the agent"),
        AgentEndpoint("/health", "GET", "Health check"),
    ],
}

# Resources per tier
TIER_RESOURCES: dict[str, dict] = {
    "free":     {"memory_mb": 512,  "cpu_millicores": 250},
    "standard": {"memory_mb": 1024, "cpu_millicores": 500},
    "pro":      {"memory_mb": 2048, "cpu_millicores": 1000},
}


class ManifestEngine:
    """
    Generates agent.yaml manifest from repository knowledge graph.
    Zero LLM calls — pure heuristic generation.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def generate(
        self,
        repository_id: UUID,
        deployment_name: str,
        tier: str = "free",
    ) -> AgentManifest:
        from src.repositories.repository_repository import RepositoryRepository

        repo_repo = RepositoryRepository(self.session)

        repo = await repo_repo.get_by_id(repository_id)
        if not repo:
            raise ValueError(f"Repository {repository_id} not found")

        framework = self._detect_primary_framework(repo.detected_frameworks or [])
        models = await self._get_models(repo_repo, repository_id)
        tools = await self._get_tools(repo_repo, repository_id)
        env_vars = self._required_env_vars(models)
        python_version = "3.12"

        manifest = AgentManifest(
            name=deployment_name,
            version="v1.0.0",
            runtime=f"python{python_version}",
            framework=framework,
            description=repo.description or f"{deployment_name} AI agent",
            author="aura",
            models=models,
            tools=tools,
            endpoints=FRAMEWORK_ENDPOINTS.get(framework, FRAMEWORK_ENDPOINTS["generic"]),
            env_vars_required=env_vars,
            resources=TIER_RESOURCES.get(tier, TIER_RESOURCES["free"]),
            health_check_path="/health",
            entrypoint=self._detect_entrypoint(framework),
            python_version=python_version,
        )

        logger.info(
            "Manifest generated",
            deployment=deployment_name,
            framework=framework,
            models=models,
            tool_count=len(tools),
        )
        return manifest

    def _detect_primary_framework(self, frameworks: list[str]) -> str:
        priority = ["langgraph", "crewai", "openai_agents", "pydantic_ai"]
        for fw in priority:
            if fw in frameworks:
                return fw
        return frameworks[0] if frameworks else "generic"

    async def _get_models(self, repo_repo, repository_id: UUID) -> list[str]:
        records = await repo_repo.get_models(repository_id)
        return list({r.model_identifier for r in records})[:5]

    async def _get_tools(self, repo_repo, repository_id: UUID) -> list[str]:
        records = await repo_repo.get_tools(repository_id)
        return [r.name for r in records][:10]

    def _required_env_vars(self, models: list[str]) -> list[str]:
        needed: set[str] = set()
        for model in models:
            for provider, vars_list in MODEL_ENV_VARS.items():
                if provider in model.lower():
                    needed.update(vars_list)
        return sorted(needed)

    def _detect_entrypoint(self, framework: str) -> str:
        # All frameworks use the Aura runtime wrapper server in Phase A
        return "uvicorn aura_runtime.server:app --host 0.0.0.0 --port 8080"
