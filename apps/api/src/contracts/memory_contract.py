"""
Shared Memory Contract — Part 8
---------------------------------
Abstract interface for agent memory access.
Implementations: WorkspaceMemory, AgentMemory, RepositoryMemory, SkillMemory

Future: When the Agent OS is built, all memory access goes through this contract.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class MemoryContract(ABC):
    """
    Contract for agent memory operations.
    Every memory implementation must satisfy this interface.

    Usage (future):
        memory = WorkspaceMemoryImpl(project_id)
        await memory.write("user_preference", "prefers GPT-4o-mini")
        result = await memory.read("user_preference")
        results = await memory.search("GPT model preferences")
    """

    @abstractmethod
    async def read(self, key: str) -> Any | None:
        """Read a value by key."""
        ...

    @abstractmethod
    async def write(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        """Write a value. Optional TTL for expiry."""
        ...

    @abstractmethod
    async def delete(self, key: str) -> bool:
        """Delete a key. Returns True if deleted."""
        ...

    @abstractmethod
    async def search(self, query: str, limit: int = 10) -> list[dict]:
        """
        Semantic/keyword search over memory contents.
        Returns [{key, value, relevance_score}]
        """
        ...

    @abstractmethod
    async def list_keys(self, prefix: str | None = None) -> list[str]:
        """List all keys, optionally filtered by prefix."""
        ...

    @abstractmethod
    async def clear(self) -> None:
        """Clear all memory in this scope."""
        ...
