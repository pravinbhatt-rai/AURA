"""
Redis Streams message bus backend.

Uses Redis Streams (XADD/XREADGROUP/XACK) for:
- Durable, ordered delivery
- Consumer group semantics
- At-least-once guarantees
- Pending entry list (PEL) for crash recovery

Channel naming:
  mesh:mailbox:{agent_address_hash}   ← per-agent inbox
  mesh:broadcast:{workspace}          ← workspace-wide fanout
  mesh:dlq:{workspace}                ← dead letter queue
  mesh:heartbeat:{workspace}          ← heartbeats
"""
from __future__ import annotations

import json
import logging
from typing import AsyncGenerator, Optional

import structlog

from .base import MessageBusBackend

logger = structlog.get_logger(__name__)

# Redis Streams max length (approximate trim)
STREAM_MAX_LEN = 100_000
# Claim messages idle for more than this (ms) during recovery
XCLAIM_IDLE_MS = 30_000


class RedisStreamsBus(MessageBusBackend):
    """
    Redis Streams implementation of MessageBusBackend.

    Thread-safe: uses a single async redis.asyncio.Redis client.
    Channels are Redis Stream keys.
    """

    def __init__(self, redis_url: str, key_prefix: str = "mesh") -> None:
        self._url = redis_url
        self._prefix = key_prefix
        self._client: Optional[object] = None

    def _key(self, channel: str) -> str:
        return f"{self._prefix}:{channel}"

    async def connect(self) -> None:
        if self._client is not None:
            return
        try:
            import redis.asyncio as aioredis
            self._client = aioredis.from_url(
                self._url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
            await self._client.ping()  # type: ignore[union-attr]
            logger.info("Redis Streams bus connected", url=self._url[:30])
        except Exception as exc:
            logger.error("Redis Streams bus connection failed", error=str(exc))
            raise

    async def disconnect(self) -> None:
        if self._client:
            await self._client.aclose()  # type: ignore[union-attr]
            self._client = None

    async def publish(self, channel: str, message: dict) -> str:
        await self._ensure_connected()
        key = self._key(channel)
        # Serialize payload as flat string fields (Redis Streams requirement)
        fields = {"__json__": json.dumps(message, default=str)}
        msg_id = await self._client.xadd(  # type: ignore[union-attr]
            key,
            fields,
            maxlen=STREAM_MAX_LEN,
            approximate=True,
        )
        return msg_id

    async def consume(
        self,
        channel: str,
        consumer_group: str,
        consumer_id: str,
        batch_size: int = 10,
        block_ms: int = 2000,
    ) -> AsyncGenerator[tuple[str, dict], None]:
        await self._ensure_connected()
        key = self._key(channel)
        await self.create_consumer_group(channel, consumer_group)

        while True:
            try:
                entries = await self._client.xreadgroup(  # type: ignore[union-attr]
                    groupname=consumer_group,
                    consumername=consumer_id,
                    streams={key: ">"},
                    count=batch_size,
                    block=block_ms,
                )
                if not entries:
                    break
                for _stream, messages in entries:
                    for msg_id, fields in messages:
                        try:
                            data = json.loads(fields.get("__json__", "{}"))
                        except json.JSONDecodeError:
                            data = dict(fields)
                        yield msg_id, data
            except Exception as exc:
                if "NOGROUP" in str(exc):
                    await self.create_consumer_group(channel, consumer_group)
                    continue
                logger.warning("Redis consume error", channel=channel, error=str(exc))
                break

    async def acknowledge(self, channel: str, consumer_group: str, message_id: str) -> None:
        await self._ensure_connected()
        await self._client.xack(self._key(channel), consumer_group, message_id)  # type: ignore[union-attr]

    async def get_pending(
        self,
        channel: str,
        consumer_group: str,
        count: int = 50,
    ) -> list[tuple[str, dict]]:
        await self._ensure_connected()
        key = self._key(channel)
        try:
            pending = await self._client.xpending_range(  # type: ignore[union-attr]
                key, consumer_group, min="-", max="+", count=count
            )
            results = []
            for entry in pending:
                msg_id = entry["message_id"]
                raw = await self._client.xrange(key, min=msg_id, max=msg_id, count=1)  # type: ignore[union-attr]
                if raw:
                    _, fields = raw[0]
                    try:
                        data = json.loads(fields.get("__json__", "{}"))
                    except json.JSONDecodeError:
                        data = dict(fields)
                    results.append((msg_id, data))
            return results
        except Exception:
            return []

    async def channel_length(self, channel: str) -> int:
        await self._ensure_connected()
        try:
            return await self._client.xlen(self._key(channel))  # type: ignore[union-attr]
        except Exception:
            return 0

    async def create_consumer_group(self, channel: str, group: str) -> None:
        await self._ensure_connected()
        try:
            await self._client.xgroup_create(  # type: ignore[union-attr]
                self._key(channel), group, id="0", mkstream=True
            )
        except Exception as exc:
            if "BUSYGROUP" not in str(exc):
                logger.debug("Consumer group create ignored", error=str(exc))

    async def health(self) -> bool:
        if not self._client:
            return False
        try:
            await self._client.ping()  # type: ignore[union-attr]
            return True
        except Exception:
            return False

    async def _ensure_connected(self) -> None:
        if not self._client:
            await self.connect()


# ── Channel naming helpers ────────────────────────────────────────────────────

def mailbox_channel(agent_address: str) -> str:
    """Stream key for a specific agent's inbox."""
    import hashlib
    addr_hash = hashlib.sha256(agent_address.encode()).hexdigest()[:16]
    return f"mailbox:{addr_hash}"


def broadcast_channel(workspace: str) -> str:
    return f"broadcast:{workspace}"


def dlq_channel(workspace: str) -> str:
    return f"dlq:{workspace}"


def heartbeat_channel(workspace: str) -> str:
    return f"heartbeat:{workspace}"
