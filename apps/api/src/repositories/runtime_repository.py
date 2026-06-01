from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.modules.runtime.models import (
    AgentRuntime, RuntimeSession, RuntimeExecution,
    RuntimeEvent, RuntimeHealth, RuntimeCapability, RuntimeArtifact,
)


class RuntimeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ── AgentRuntime ──────────────────────────────────────────────────────────

    async def create_runtime(self, data: dict) -> AgentRuntime:
        runtime = AgentRuntime(**data)
        self._session.add(runtime)
        await self._session.flush()
        await self._session.refresh(runtime)
        return runtime

    async def get_runtime(self, runtime_id: uuid.UUID) -> Optional[AgentRuntime]:
        return await self._session.get(AgentRuntime, runtime_id)

    async def get_runtime_with_capabilities(self, runtime_id: uuid.UUID) -> Optional[AgentRuntime]:
        stmt = (
            select(AgentRuntime)
            .where(AgentRuntime.id == runtime_id)
            .options(selectinload(AgentRuntime.capabilities))
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_runtimes(
        self,
        project_id: uuid.UUID,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AgentRuntime]:
        stmt = select(AgentRuntime).where(AgentRuntime.project_id == project_id)
        if status:
            stmt = stmt.where(AgentRuntime.status == status)
        stmt = stmt.order_by(AgentRuntime.created_at.desc()).limit(limit).offset(offset)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def update_runtime(self, runtime_id: uuid.UUID, data: dict) -> Optional[AgentRuntime]:
        data["updated_at"] = datetime.now(timezone.utc)
        await self._session.execute(
            update(AgentRuntime).where(AgentRuntime.id == runtime_id).values(**data)
        )
        await self._session.flush()
        return await self.get_runtime(runtime_id)

    async def delete_runtime(self, runtime_id: uuid.UUID) -> None:
        runtime = await self.get_runtime(runtime_id)
        if runtime:
            await self._session.delete(runtime)
            await self._session.flush()

    # ── Sessions ──────────────────────────────────────────────────────────────

    async def get_sessions(self, runtime_id: uuid.UUID, limit: int = 50) -> list[RuntimeSession]:
        stmt = (
            select(RuntimeSession)
            .where(RuntimeSession.runtime_id == runtime_id)
            .order_by(RuntimeSession.created_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_session(self, session_id: uuid.UUID) -> Optional[RuntimeSession]:
        return await self._session.get(RuntimeSession, session_id)

    # ── Executions ────────────────────────────────────────────────────────────

    async def get_executions(self, session_id: uuid.UUID, limit: int = 100) -> list[RuntimeExecution]:
        stmt = (
            select(RuntimeExecution)
            .where(RuntimeExecution.session_id == session_id)
            .order_by(RuntimeExecution.created_at.asc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_execution(self, execution_id: uuid.UUID) -> Optional[RuntimeExecution]:
        return await self._session.get(RuntimeExecution, execution_id)

    # ── Events ────────────────────────────────────────────────────────────────

    async def get_events(self, execution_id: uuid.UUID) -> list[RuntimeEvent]:
        stmt = (
            select(RuntimeEvent)
            .where(RuntimeEvent.execution_id == execution_id)
            .order_by(RuntimeEvent.occurred_at.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ── Health ────────────────────────────────────────────────────────────────

    async def get_recent_health(self, runtime_id: uuid.UUID, limit: int = 20) -> list[RuntimeHealth]:
        stmt = (
            select(RuntimeHealth)
            .where(RuntimeHealth.runtime_id == runtime_id)
            .order_by(RuntimeHealth.checked_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    # ── Artifacts ─────────────────────────────────────────────────────────────

    async def get_artifact(self, runtime_id: uuid.UUID, artifact_type: str) -> Optional[RuntimeArtifact]:
        stmt = (
            select(RuntimeArtifact)
            .where(
                RuntimeArtifact.runtime_id == runtime_id,
                RuntimeArtifact.artifact_type == artifact_type,
            )
            .order_by(RuntimeArtifact.created_at.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all_artifacts(self, runtime_id: uuid.UUID) -> list[RuntimeArtifact]:
        stmt = select(RuntimeArtifact).where(RuntimeArtifact.runtime_id == runtime_id)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
