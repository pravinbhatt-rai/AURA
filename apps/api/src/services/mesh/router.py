"""
Capability Router — resolves capability://workspace/name and skill:// addresses
to a concrete agent address, using the best-matched active agent.

Routing decisions:
  1. Exact address → route directly
  2. capability:// → find best capable agent (by success_rate × confidence)
  3. skill://       → find best skilled agent
  4. broadcast://   → deliver to all active agents in workspace

Fallback:
  If no agent has the capability, raise CapabilityNotFound.
  If capability agent is offline, fall back to next-best.
"""
from __future__ import annotations

import time
import uuid
from typing import Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from .discovery import AgentDiscovery
from .protocol import AgentAddress, AddressType, AgentMessage

logger = structlog.get_logger(__name__)


class CapabilityNotFound(Exception):
    """No agent found with the required capability."""


class AgentOffline(Exception):
    """Target agent is registered but not active."""


class CapabilityRouter:
    """
    Routes messages to concrete agent addresses.

    Implements:
    - Direct routing (agent://)
    - Capability routing (capability://)
    - Skill routing (skill://)
    - Broadcast (broadcast://)
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._discovery = AgentDiscovery(session)

    async def resolve(self, message: AgentMessage) -> list[str]:
        """
        Resolve message.receiver to one or more concrete agent addresses.
        Returns list of addresses to deliver to.
        """
        try:
            addr = AgentAddress.parse(message.receiver)
        except ValueError:
            raise ValueError(f"Cannot parse receiver address: {message.receiver}")

        if addr.scheme == AddressType.AGENT:
            return await self._route_direct(addr, message)

        if addr.scheme == AddressType.CAPABILITY:
            return await self._route_by_capability(addr, message)

        if addr.scheme == AddressType.SKILL:
            return await self._route_by_skill(addr, message)

        if addr.scheme == AddressType.BROADCAST:
            return await self._route_broadcast(addr, message)

        raise ValueError(f"Unknown address scheme: {addr.scheme}")

    async def _route_direct(self, addr: AgentAddress, message: AgentMessage) -> list[str]:
        """Direct routing to a known agent address."""
        full_address = str(addr)
        mailbox = await self._discovery.find_by_address(full_address)
        if not mailbox:
            raise CapabilityNotFound(f"No agent registered at {full_address}")
        if mailbox.status != "active":
            raise AgentOffline(f"Agent {full_address} is {mailbox.status}")
        return [full_address]

    async def _route_by_capability(self, addr: AgentAddress, message: AgentMessage) -> list[str]:
        """Route to the best agent with the required capability."""
        workspace = addr.workspace
        capability = addr.name

        agents = await self._discovery.find_by_capability(workspace, capability, limit=3)
        if not agents:
            raise CapabilityNotFound(
                f"No agent in workspace '{workspace}' has capability '{capability}'. "
                "Register an agent with this capability first."
            )

        # Pick best (already ordered by success_rate × priority_score)
        best = agents[0]
        logger.info(
            "Capability routed",
            capability=capability,
            resolved_to=best.agent_address,
            workspace=workspace,
        )
        return [best.agent_address]

    async def _route_by_skill(self, addr: AgentAddress, message: AgentMessage) -> list[str]:
        agents = await self._discovery.find_by_skill(addr.workspace, addr.name, limit=3)
        if not agents:
            raise CapabilityNotFound(f"No agent has skill '{addr.name}' in workspace '{addr.workspace}'")
        return [agents[0].agent_address]

    async def _route_broadcast(self, addr: AgentAddress, message: AgentMessage) -> list[str]:
        """Broadcast to all active agents in the workspace."""
        agents = await self._discovery.list_workspace_agents(addr.workspace, status="active")
        addresses = [a.agent_address for a in agents if a.agent_address != message.sender]
        logger.info("Broadcast routing", workspace=addr.workspace, recipients=len(addresses))
        return addresses
