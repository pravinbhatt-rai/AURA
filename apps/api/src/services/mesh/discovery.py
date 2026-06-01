"""
Agent Discovery Service — find agents by capability, skill, tag, or name.

Integrates with the Capability Extraction Engine to build routes.
"""
from __future__ import annotations

import uuid
from typing import Optional

import structlog
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.mesh.models import AgentMailbox, AgentRoute

logger = structlog.get_logger(__name__)


class AgentDiscovery:

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ── Find by address (exact) ───────────────────────────────────────────────

    async def find_by_address(self, address: str) -> Optional[AgentMailbox]:
        stmt = select(AgentMailbox).where(
            AgentMailbox.agent_address == address,
            AgentMailbox.status.not_in(["suspended"]),
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    # ── Find by capability ────────────────────────────────────────────────────

    async def find_by_capability(
        self,
        workspace_slug: str,
        capability: str,
        limit: int = 5,
    ) -> list[AgentMailbox]:
        """
        Find active agents in workspace that have a given capability.
        Orders by route success_rate × priority_score (best first).
        """
        # Try the route table first (has performance metrics)
        routes_stmt = (
            select(AgentRoute)
            .where(
                AgentRoute.project_id.in_(
                    select(AgentMailbox.project_id)
                    .where(AgentMailbox.workspace_slug == workspace_slug)
                    .scalar_subquery()
                ),
                AgentRoute.route_type == "capability",
                AgentRoute.route_key == capability,
                AgentRoute.is_active == True,
            )
            .order_by(
                (AgentRoute.success_rate * AgentRoute.priority_score).desc()
            )
            .limit(limit)
        )
        routes = (await self._session.execute(routes_stmt)).scalars().all()

        if routes:
            # Resolve routes to mailboxes
            addresses = [r.agent_address for r in routes]
            stmt = select(AgentMailbox).where(
                AgentMailbox.agent_address.in_(addresses),
                AgentMailbox.status.in_(["active"]),
            )
            return list((await self._session.execute(stmt)).scalars().all())

        # Fallback: scan mailbox capabilities JSONB column
        stmt = select(AgentMailbox).where(
            AgentMailbox.workspace_slug == workspace_slug,
            AgentMailbox.status.in_(["active"]),
            AgentMailbox.is_discoverable == True,
            AgentMailbox.capabilities.cast(str).ilike(f'%"{capability}"%'),
        ).limit(limit)
        return list((await self._session.execute(stmt)).scalars().all())

    # ── Find by skill ─────────────────────────────────────────────────────────

    async def find_by_skill(
        self,
        workspace_slug: str,
        skill: str,
        limit: int = 5,
    ) -> list[AgentMailbox]:
        stmt = select(AgentMailbox).where(
            AgentMailbox.workspace_slug == workspace_slug,
            AgentMailbox.status.in_(["active"]),
            AgentMailbox.is_discoverable == True,
            AgentMailbox.skills.cast(str).ilike(f'%"{skill}"%'),
        ).limit(limit)
        return list((await self._session.execute(stmt)).scalars().all())

    # ── Find by tag ───────────────────────────────────────────────────────────

    async def find_by_tag(self, workspace_slug: str, tag: str) -> list[AgentMailbox]:
        stmt = select(AgentMailbox).where(
            AgentMailbox.workspace_slug == workspace_slug,
            AgentMailbox.status.in_(["active"]),
            AgentMailbox.tags.cast(str).ilike(f'%"{tag}"%'),
        )
        return list((await self._session.execute(stmt)).scalars().all())

    # ── List all in workspace ─────────────────────────────────────────────────

    async def list_workspace_agents(
        self,
        workspace_slug: str,
        status: Optional[str] = "active",
        limit: int = 100,
    ) -> list[AgentMailbox]:
        stmt = select(AgentMailbox).where(
            AgentMailbox.workspace_slug == workspace_slug,
        )
        if status:
            stmt = stmt.where(AgentMailbox.status == status)
        stmt = stmt.limit(limit)
        return list((await self._session.execute(stmt)).scalars().all())

    # ── List all in project ───────────────────────────────────────────────────

    async def list_project_agents(
        self,
        project_id: uuid.UUID,
        status: Optional[str] = None,
    ) -> list[AgentMailbox]:
        stmt = select(AgentMailbox).where(AgentMailbox.project_id == project_id)
        if status:
            stmt = stmt.where(AgentMailbox.status == status)
        return list((await self._session.execute(stmt)).scalars().all())

    # ── Route registration ────────────────────────────────────────────────────

    async def register_route(
        self,
        project_id: uuid.UUID,
        mailbox_id: uuid.UUID,
        agent_address: str,
        route_type: str,       # capability | skill | tag | address
        route_key: str,
        priority_score: float = 1.0,
    ) -> AgentRoute:
        """Register or update a routing entry for an agent."""
        stmt = select(AgentRoute).where(
            AgentRoute.project_id == project_id,
            AgentRoute.route_type == route_type,
            AgentRoute.route_key == route_key,
            AgentRoute.agent_address == agent_address,
        )
        existing = (await self._session.execute(stmt)).scalar_one_or_none()

        if existing:
            existing.is_active = True
            existing.priority_score = priority_score
            await self._session.commit()
            return existing

        route = AgentRoute(
            project_id=project_id,
            mailbox_id=mailbox_id,
            route_type=route_type,
            route_key=route_key,
            agent_address=agent_address,
            priority_score=priority_score,
        )
        self._session.add(route)
        await self._session.commit()
        await self._session.refresh(route)
        return route

    async def update_route_metrics(
        self,
        agent_address: str,
        route_key: str,
        success: bool,
        latency_ms: float,
    ) -> None:
        """Update route success rate and latency after a delivery."""
        stmt = select(AgentRoute).where(
            AgentRoute.agent_address == agent_address,
            AgentRoute.route_key == route_key,
        )
        routes = (await self._session.execute(stmt)).scalars().all()
        for route in routes:
            route.total_routed = (route.total_routed or 0) + 1
            # Exponential moving average
            alpha = 0.1
            old_sr = route.success_rate or 1.0
            route.success_rate = alpha * (1.0 if success else 0.0) + (1 - alpha) * old_sr
            old_lat = route.avg_latency_ms or latency_ms
            route.avg_latency_ms = alpha * latency_ms + (1 - alpha) * old_lat
        await self._session.commit()
