"""
Mailbox Manager — manages per-agent inbox/outbox lifecycle.

Each agent has exactly one mailbox (one-to-one with agent_mailboxes table).
Mailboxes are registered when an agent starts and deregistered on shutdown.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.mesh.models import AgentMailbox
from .protocol import AgentAddress, AgentMessage, MessageStatus
from .bus.redis_bus import RedisStreamsBus, mailbox_channel

logger = structlog.get_logger(__name__)


class MailboxManager:

    def __init__(self, session: AsyncSession, bus: RedisStreamsBus) -> None:
        self._session = session
        self._bus = bus

    # ── Registration ──────────────────────────────────────────────────────────

    async def register(
        self,
        project_id: uuid.UUID,
        workspace_slug: str,
        agent_name: str,
        *,
        capabilities: list[str] = (),
        skills: list[str] = (),
        tags: list[str] = (),
        display_name: Optional[str] = None,
        description: Optional[str] = None,
        endpoint_url: Optional[str] = None,
        runtime_id: Optional[uuid.UUID] = None,
        owner_id: Optional[uuid.UUID] = None,
    ) -> AgentMailbox:
        """Register an agent in the mesh. Idempotent."""
        from sqlalchemy import select
        address = AgentAddress.make(workspace_slug, agent_name)

        stmt = select(AgentMailbox).where(AgentMailbox.agent_address == address)
        existing = (await self._session.execute(stmt)).scalar_one_or_none()

        if existing:
            existing.status = "active"
            existing.capabilities = list(capabilities)
            existing.skills = list(skills)
            existing.tags = list(tags)
            existing.endpoint_url = endpoint_url
            existing.last_heartbeat = datetime.now(timezone.utc)
            existing.updated_at = datetime.now(timezone.utc)
            await self._session.commit()
            logger.info("Mailbox re-registered", address=address)
            return existing

        mailbox = AgentMailbox(
            project_id=project_id,
            runtime_id=runtime_id,
            owner_id=owner_id,
            agent_address=address,
            agent_name=agent_name,
            workspace_slug=workspace_slug,
            display_name=display_name or agent_name,
            description=description,
            capabilities=list(capabilities),
            skills=list(skills),
            tags=list(tags),
            endpoint_url=endpoint_url,
            status="active",
            is_discoverable=True,
            last_heartbeat=datetime.now(timezone.utc),
        )
        self._session.add(mailbox)
        await self._session.commit()
        await self._session.refresh(mailbox)

        # Ensure Redis stream + consumer group exists
        channel = mailbox_channel(address)
        await self._bus.create_consumer_group(channel, f"cg:{agent_name}")

        logger.info("Mailbox registered", address=address, capabilities=capabilities)
        return mailbox

    async def deregister(self, agent_address: str) -> None:
        from sqlalchemy import select
        stmt = select(AgentMailbox).where(AgentMailbox.agent_address == agent_address)
        mailbox = (await self._session.execute(stmt)).scalar_one_or_none()
        if mailbox:
            mailbox.status = "offline"
            mailbox.updated_at = datetime.now(timezone.utc)
            await self._session.commit()
        logger.info("Mailbox deregistered", address=agent_address)

    # ── Delivery ──────────────────────────────────────────────────────────────

    async def deliver(self, message: AgentMessage) -> str:
        """
        Deliver a message to the receiver's mailbox.
        Returns the Redis stream message ID.
        """
        channel = mailbox_channel(message.receiver)
        redis_id = await self._bus.publish(channel, message.to_dict())

        # Update mailbox stats
        await self._update_stats(message.receiver, pending_delta=1)
        logger.debug("Message delivered", msg_id=message.id, to=message.receiver, redis_id=redis_id)
        return redis_id

    async def consume_inbox(
        self,
        agent_address: str,
        batch_size: int = 10,
        block_ms: int = 2000,
    ):
        """
        Yield messages from an agent's inbox.
        Yields (redis_msg_id, AgentMessage) tuples.
        Caller must call ack() after processing.
        """
        from sqlalchemy import select
        stmt = select(AgentMailbox).where(AgentMailbox.agent_address == agent_address)
        mailbox = (await self._session.execute(stmt)).scalar_one_or_none()
        if not mailbox:
            raise ValueError(f"No mailbox found for {agent_address}")

        channel = mailbox_channel(agent_address)
        group = f"cg:{mailbox.agent_name}"
        consumer = f"consumer:{agent_address}"

        async for redis_id, data in self._bus.consume(channel, group, consumer, batch_size, block_ms):
            try:
                msg = AgentMessage.from_dict(data)
                if msg.is_expired():
                    await self._bus.acknowledge(channel, group, redis_id)
                    continue
                yield redis_id, msg
            except Exception as exc:
                logger.warning("Malformed message", redis_id=redis_id, error=str(exc))
                await self._bus.acknowledge(channel, group, redis_id)

    async def ack(self, agent_address: str, redis_msg_id: str) -> None:
        from sqlalchemy import select
        stmt = select(AgentMailbox).where(AgentMailbox.agent_address == agent_address)
        mailbox = (await self._session.execute(stmt)).scalar_one_or_none()
        if not mailbox:
            return
        channel = mailbox_channel(agent_address)
        group = f"cg:{mailbox.agent_name}"
        await self._bus.acknowledge(channel, group, redis_msg_id)
        await self._update_stats(agent_address, pending_delta=-1)

    async def get_pending_count(self, agent_address: str) -> int:
        return await self._bus.channel_length(mailbox_channel(agent_address))

    # ── Heartbeat ─────────────────────────────────────────────────────────────

    async def heartbeat(self, agent_address: str) -> None:
        from sqlalchemy import select
        stmt = select(AgentMailbox).where(AgentMailbox.agent_address == agent_address)
        mailbox = (await self._session.execute(stmt)).scalar_one_or_none()
        if mailbox:
            mailbox.last_heartbeat = datetime.now(timezone.utc)
            mailbox.status = "active"
            await self._session.commit()

    # ── Private ───────────────────────────────────────────────────────────────

    async def _update_stats(self, agent_address: str, pending_delta: int = 0) -> None:
        from sqlalchemy import select
        stmt = select(AgentMailbox).where(AgentMailbox.agent_address == agent_address)
        mailbox = (await self._session.execute(stmt)).scalar_one_or_none()
        if mailbox:
            mailbox.pending_count = max(0, (mailbox.pending_count or 0) + pending_delta)
            mailbox.total_received = (mailbox.total_received or 0) + (1 if pending_delta > 0 else 0)
            mailbox.last_message_at = datetime.now(timezone.utc)
            await self._session.commit()
