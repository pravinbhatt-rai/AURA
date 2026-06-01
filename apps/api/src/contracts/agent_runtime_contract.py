"""
Agent Runtime Contract — Part 12, 15
--------------------------------------
Abstract interface for agent runtime adapters.
Each supported framework (LangGraph, CrewAI, etc.) implements this.

Future: Pluggable runtime backends — local, Docker, Kubernetes, cloud.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class RuntimeCapability:
    name: str
    framework: str
    supports_streaming: bool = False
    supports_async: bool = True
    max_concurrency: int = 1


class AgentRuntimeContract(ABC):
    """
    Contract for all agent runtime adapters.
    Implement this to add support for a new framework or runtime backend.

    Supported adapters (future):
        LangGraphAdapter, CrewAIAdapter, OpenAIAgentsAdapter,
        PydanticAIAdapter, HermesAdapter, CustomPythonAdapter
    """

    @abstractmethod
    def get_capabilities(self) -> RuntimeCapability:
        """Return what this runtime can do."""
        ...

    @abstractmethod
    async def start(self, installation_id: str, config: dict) -> str:
        """Start the agent. Returns instance_id."""
        ...

    @abstractmethod
    async def stop(self, instance_id: str) -> bool:
        """Stop the agent. Returns True on success."""
        ...

    @abstractmethod
    async def invoke(self, instance_id: str, input_data: dict) -> dict:
        """Invoke the agent with input. Returns output."""
        ...

    @abstractmethod
    async def health_check(self, instance_id: str) -> bool:
        """Check if instance is healthy."""
        ...

    @abstractmethod
    async def get_logs(self, instance_id: str, lines: int = 100) -> list[str]:
        """Get recent log lines."""
        ...
