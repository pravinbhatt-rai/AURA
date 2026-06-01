"""
AgentMesh — top-level orchestrator for the Agent Communication Layer.

This is the single entry point. All mesh operations go through here.

Usage:
    mesh = AgentMesh.from_settings()
    await mesh.connect()

    # Register an agent
    mailbox = await mesh.register(
        project_id=project_id,
        workspace_slug="doctor-clinic",
        agent_name="scheduler",
        capabilities=["scheduling", "calendar_management"],
    )

    # Send a message
    result = await mesh.send(
        sender="agent://doctor-clinic/voice-agent",
        receiver="capability://doctor-clinic/scheduling",
        payload={"action": "book", "patient": "John"},
        message_type=MessageType.TASK,
    )

    # Broadcast
    await mesh.broadcast(
        sender="agent://doctor-clinic/coordinator",
        workspace="doctor-clinic",
        payload={"event": "shift_started"},
    )
"""
from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from .bus.redis_bus import RedisStreamsBus, broadcast_channel
from .discovery import AgentDiscovery
from .mailbox import MailboxManager
from .protocol import (
    AgentAddress, AgentMessage, AgentTask,
    MessagePriority, MessageStatus, MessageType,
    build_heartbeat,
)
from .router import AgentOffline, CapabilityNotFound, CapabilityRouter

logger = structlog.get_logger(__name__)

# Retry backoff delays (seconds) for failed deliveries
RETRY_BACKOFF = [5, 30, 120, 600]


class AgentMesh:
    """
    Agent Communication Layer.

    Responsibilities:
    - Agent registration + deregistration
    - Message routing (direct + capability + broadcast)
    - Reliable delivery (retry + DLQ)
    - Observability (every message persisted + traced)
    - Learning (collaboration tracking)
    """

    def __init__(self, session: AsyncSession, bus: RedisStreamsBus) -> None:
        self._session = session
        self._bus = bus
        self._mailbox_mgr = MailboxManager(session, bus)
        self._discovery = AgentDiscovery(session)
        self._router = CapabilityRouter(session)

    @classmethod
    def from_settings(cls, session: AsyncSession) -> "AgentMesh":
        from src.core.config import get_settings
        settings = get_settings()
        bus = RedisStreamsBus(settings.REDIS_URL)
        return cls(session=session, bus=bus)

    async def connect(self) -> None:
        await self._bus.connect()

    async def disconnect(self) -> None:
        await self._bus.disconnect()

    # ── Agent lifecycle ───────────────────────────────────────────────────────

    async def register(
        self,
        project_id: uuid.UUID,
        workspace_slug: str,
        agent_name: str,
        **kwargs,
    ):
        """Register an agent in the mesh and set up routing entries."""
        mailbox = await self._mailbox_mgr.register(
            project_id=project_id,
            workspace_slug=workspace_slug,
            agent_name=agent_name,
            **kwargs,
        )

        # Register capability routes
        caps = kwargs.get("capabilities", [])
        for cap in caps:
            await self._discovery.register_route(
                project_id=project_id,
                mailbox_id=mailbox.id,
                agent_address=mailbox.agent_address,
                route_type="capability",
                route_key=cap,
            )

        skills = kwargs.get("skills", [])
        for skill in skills:
            await self._discovery.register_route(
                project_id=project_id,
                mailbox_id=mailbox.id,
                agent_address=mailbox.agent_address,
                route_type="skill",
                route_key=skill,
            )

        return mailbox

    async def deregister(self, agent_address: str) -> None:
        await self._mailbox_mgr.deregister(agent_address)

    # ── Messaging ─────────────────────────────────────────────────────────────

    async def send(
        self,
        sender: str,
        receiver: str,
        payload: dict,
        *,
        message_type: MessageType = MessageType.NOTIFICATION,
        priority: MessagePriority = MessagePriority.NORMAL,
        reply_to: Optional[str] = None,
        correlation_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        ttl_seconds: int = 3600,
        idempotency_key: Optional[str] = None,
        project_id: Optional[uuid.UUID] = None,
    ) -> AgentMessage:
        """
        Send a message from sender to receiver.
        Receiver can be:
          agent://workspace/name           - direct
          capability://workspace/cap_name  - routed to best capable agent
          skill://workspace/skill_name     - routed by skill
          broadcast://workspace/*          - fanout to all
        """
        message = AgentMessage.build(
            message_type=message_type,
            sender=sender,
            receiver=receiver,
            payload=payload,
            priority=priority,
            reply_to=reply_to,
            correlation_id=correlation_id,
            trace_id=trace_id,
            ttl_seconds=ttl_seconds,
            idempotency_key=idempotency_key,
        )

        return await self._deliver(message, project_id=project_id)

    async def submit_task(
        self,
        task: AgentTask,
        project_id: Optional[uuid.UUID] = None,
    ) -> AgentMessage:
        """Submit a long-running task to an agent."""
        message = task.to_message()
        delivered = await self._deliver(message, project_id=project_id)

        # Persist task record
        await self._persist_task(task, message.id, project_id)
        return delivered

    async def broadcast(
        self,
        sender: str,
        workspace: str,
        payload: dict,
        *,
        event_name: Optional[str] = None,
        project_id: Optional[uuid.UUID] = None,
    ) -> list[AgentMessage]:
        """Broadcast a message to all active agents in the workspace."""
        receiver = AgentAddress.broadcast(workspace)
        message = AgentMessage.build(
            message_type=MessageType.BROADCAST,
            sender=sender,
            receiver=receiver,
            payload={"event": event_name, **payload} if event_name else payload,
            ttl_seconds=300,
        )
        return await self._deliver_broadcast(message, workspace, project_id=project_id)

    async def heartbeat(self, agent_address: str, project_id: str) -> None:
        """Send a heartbeat to update agent liveness."""
        await self._mailbox_mgr.heartbeat(agent_address)
        msg = build_heartbeat(agent_address, project_id)
        channel = broadcast_channel(AgentAddress.parse(agent_address).workspace)
        try:
            await self._bus.publish(channel, msg.to_dict())
        except Exception:
            pass  # Heartbeat failure is non-fatal

    # ── Consumption ───────────────────────────────────────────────────────────

    async def consume(
        self,
        agent_address: str,
        batch_size: int = 10,
        block_ms: int = 2000,
    ) -> AsyncGenerator[tuple[str, AgentMessage], None]:
        """Yield messages from an agent's inbox. Caller must call ack()."""
        async for redis_id, message in self._mailbox_mgr.consume_inbox(
            agent_address, batch_size, block_ms
        ):
            yield redis_id, message

    async def ack(self, agent_address: str, redis_msg_id: str) -> None:
        await self._mailbox_mgr.ack(agent_address, redis_msg_id)

    # ── Discovery ─────────────────────────────────────────────────────────────

    async def find_agents(
        self,
        workspace: str,
        capability: Optional[str] = None,
        skill: Optional[str] = None,
        tag: Optional[str] = None,
    ):
        if capability:
            return await self._discovery.find_by_capability(workspace, capability)
        if skill:
            return await self._discovery.find_by_skill(workspace, skill)
        if tag:
            return await self._discovery.find_by_tag(workspace, tag)
        return await self._discovery.list_workspace_agents(workspace)

    # ── Observability ─────────────────────────────────────────────────────────

    async def get_mailbox_stats(self, agent_address: str) -> dict:
        from sqlalchemy import select
        from src.modules.mesh.models import AgentMailbox
        stmt = select(AgentMailbox).where(AgentMailbox.agent_address == agent_address)
        mb = (await self._session.execute(stmt)).scalar_one_or_none()
        if not mb:
            return {}
        return {
            "address": mb.agent_address,
            "status": mb.status,
            "pending_count": mb.pending_count,
            "total_received": mb.total_received,
            "total_sent": mb.total_sent,
            "last_heartbeat": mb.last_heartbeat.isoformat() if mb.last_heartbeat else None,
        }

    # ── Private ───────────────────────────────────────────────────────────────

    async def _deliver(
        self,
        message: AgentMessage,
        project_id: Optional[uuid.UUID] = None,
    ) -> AgentMessage:
        """Resolve receiver and deliver to mailbox(es)."""
        t0 = time.monotonic()

        try:
            resolved = await self._router.resolve(message)
        except CapabilityNotFound as exc:
            await self._persist_message(message, MessageStatus.FAILED, project_id, error=str(exc))
            raise

        delivered_to = resolved[0] if resolved else None
        if delivered_to:
            # Update message receiver to resolved address
            final_message = AgentMessage.build(
                message_type=message.message_type,
                sender=message.sender,
                receiver=delivered_to,
                payload=message.payload,
                priority=message.priority,
                reply_to=message.reply_to,
                correlation_id=message.correlation_id,
                trace_id=message.trace_id,
                idempotency_key=message.idempotency_key,
            )
            final_message.route_key = message.receiver  # preserve original address as route_key

            await self._mailbox_mgr.deliver(final_message)
            latency_ms = (time.monotonic() - t0) * 1000

            await self._persist_message(final_message, MessageStatus.DELIVERED, project_id)
            await self._update_collaboration(message.sender, delivered_to, True, latency_ms, project_id)

            return final_message

        await self._persist_message(message, MessageStatus.FAILED, project_id)
        raise CapabilityNotFound("Could not resolve receiver")

    async def _deliver_broadcast(
        self,
        message: AgentMessage,
        workspace: str,
        project_id: Optional[uuid.UUID] = None,
    ) -> list[AgentMessage]:
        """Deliver to all resolved addresses."""
        try:
            addresses = await self._router.resolve(message)
        except Exception:
            addresses = []

        delivered = []
        for address in addresses:
            try:
                copy = AgentMessage.build(
                    message_type=message.message_type,
                    sender=message.sender,
                    receiver=address,
                    payload=message.payload,
                    trace_id=message.trace_id,
                    ttl_seconds=300,
                )
                await self._mailbox_mgr.deliver(copy)
                await self._persist_message(copy, MessageStatus.DELIVERED, project_id)
                delivered.append(copy)
            except Exception as exc:
                logger.warning("Broadcast delivery failed", to=address, error=str(exc))

        return delivered

    async def _persist_message(
        self,
        message: AgentMessage,
        status: MessageStatus,
        project_id: Optional[uuid.UUID],
        error: Optional[str] = None,
    ) -> None:
        from src.modules.mesh.models import MeshMessage as AgentMessageModel
        try:
            if not project_id:
                return
            row = AgentMessageModel(
                project_id=project_id,
                sender_address=message.sender,
                receiver_address=message.receiver,
                reply_to=message.reply_to,
                correlation_id=message.correlation_id,
                message_type=message.message_type.value,
                payload=message.payload,
                priority=message.priority.value,
                route_key=message.route_key,
                status=status.value,
                trace_id=message.trace_id,
                idempotency_key=message.idempotency_key,
                error_message=error,
                delivered_at=datetime.now(timezone.utc) if status == MessageStatus.DELIVERED else None,
            )
            self._session.add(row)
            await self._session.flush()
        except Exception as exc:
            logger.debug("Message persist failed (non-fatal)", error=str(exc))

    async def _persist_task(
        self,
        task: AgentTask,
        message_id: str,
        project_id: Optional[uuid.UUID],
    ) -> None:
        from src.modules.mesh.models import MeshTask as AgentTaskModel
        try:
            if not project_id:
                return
            row = AgentTaskModel(
                project_id=project_id,
                task_name=task.task_name,
                sender_address=task.sender_address,
                assignee_address=task.assignee_address,
                capability_required=task.capability_required,
                priority=task.priority.value,
                input_data=task.input_data,
                trace_id=task.trace_id,
                idempotency_key=task.idempotency_key,
                context=task.context,
                status="queued",
            )
            self._session.add(row)
            await self._session.flush()
        except Exception:
            pass

    async def _update_collaboration(
        self,
        agent_a: str,
        agent_b: str,
        success: bool,
        latency_ms: float,
        project_id: Optional[uuid.UUID],
    ) -> None:
        """Track agent-to-agent collaboration for learning."""
        if not project_id:
            return
        try:
            from sqlalchemy import text
            a, b = (min(agent_a, agent_b), max(agent_a, agent_b))
            await self._session.execute(
                text("""
                    INSERT INTO agent_collaborations
                        (id, project_id, agent_a, agent_b, interaction_count,
                         success_count, failure_count, avg_latency_ms, last_interacted_at)
                    VALUES
                        (gen_random_uuid(), :pid, :a, :b, 1,
                         :sc, :fc, :lat, now())
                    ON CONFLICT (project_id, agent_a, agent_b) DO UPDATE SET
                        interaction_count = agent_collaborations.interaction_count + 1,
                        success_count = agent_collaborations.success_count + :sc,
                        failure_count = agent_collaborations.failure_count + :fc,
                        avg_latency_ms = (agent_collaborations.avg_latency_ms * 0.9 + :lat * 0.1),
                        last_interacted_at = now()
                """),
                {"pid": project_id, "a": a, "b": b,
                 "sc": 1 if success else 0, "fc": 0 if success else 1,
                 "lat": latency_ms},
            )
        except Exception:
            pass
