"""
Message Bus abstraction.

Swap Redis → Kafka → NATS by implementing a new backend.
The Mesh layer never talks to Redis directly — only through this interface.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import AsyncGenerator, Optional


class MessageBusBackend(ABC):
    """
    Abstract transport backend.

    Contract guarantees:
    - At-least-once delivery (consumer ack required)
    - Message ordering within a single channel
    - Consumer group semantics (each group gets every message once)
    """

    @abstractmethod
    async def connect(self) -> None:
        """Establish connection. Idempotent."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Graceful shutdown."""

    @abstractmethod
    async def publish(self, channel: str, message: dict) -> str:
        """
        Publish a message to channel.
        Returns the backend-assigned message ID.
        """

    @abstractmethod
    async def consume(
        self,
        channel: str,
        consumer_group: str,
        consumer_id: str,
        batch_size: int = 10,
        block_ms: int = 2000,
    ) -> AsyncGenerator[tuple[str, dict], None]:
        """
        Yield (backend_msg_id, message_dict) tuples.
        Caller must call acknowledge() after processing.
        """

    @abstractmethod
    async def acknowledge(self, channel: str, consumer_group: str, message_id: str) -> None:
        """Mark message as successfully processed."""

    @abstractmethod
    async def get_pending(
        self,
        channel: str,
        consumer_group: str,
        count: int = 50,
    ) -> list[tuple[str, dict]]:
        """
        Return messages delivered but not yet acknowledged.
        Used for recovery after crash.
        """

    @abstractmethod
    async def channel_length(self, channel: str) -> int:
        """Return approximate number of unprocessed messages."""

    @abstractmethod
    async def create_consumer_group(self, channel: str, group: str) -> None:
        """Create consumer group if it doesn't exist. Idempotent."""

    @abstractmethod
    async def health(self) -> bool:
        """Return True if backend is reachable."""
