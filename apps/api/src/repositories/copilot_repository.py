from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import and_, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.copilot.models import (
    CopilotExecutiveReport,
    CopilotMessage,
    CopilotSession,
    CopilotWorkspaceMemory,
)


class CopilotRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ─── Sessions ─────────────────────────────────────────────────────────────

    async def create_session(self, data: dict) -> CopilotSession:
        obj = CopilotSession(**data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_session(self, session_id: uuid.UUID) -> Optional[CopilotSession]:
        result = await self.session.execute(
            select(CopilotSession).where(CopilotSession.id == session_id)
        )
        return result.scalar_one_or_none()

    async def list_sessions(
        self,
        user_id: uuid.UUID,
        project_id: Optional[uuid.UUID] = None,
        limit: int = 20,
    ) -> list[CopilotSession]:
        stmt = (
            select(CopilotSession)
            .where(CopilotSession.user_id == user_id)
        )
        if project_id is not None:
            stmt = stmt.where(CopilotSession.project_id == project_id)
        stmt = stmt.order_by(CopilotSession.created_at.desc()).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_session(self, session_id: uuid.UUID, **kwargs: Any) -> None:
        result = await self.session.execute(
            select(CopilotSession).where(CopilotSession.id == session_id)
        )
        obj = result.scalar_one_or_none()
        if obj:
            for k, v in kwargs.items():
                setattr(obj, k, v)
            self.session.add(obj)
            await self.session.flush()

    async def delete_session(self, session_id: uuid.UUID) -> None:
        await self.session.execute(
            delete(CopilotSession).where(CopilotSession.id == session_id)
        )
        await self.session.flush()

    # ─── Messages ─────────────────────────────────────────────────────────────

    async def create_message(
        self,
        session_id: uuid.UUID,
        role: str,
        content: str,
        **kwargs: Any,
    ) -> CopilotMessage:
        obj = CopilotMessage(
            session_id=session_id,
            role=role,
            content=content,
            **kwargs,
        )
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_messages(
        self, session_id: uuid.UUID, limit: int = 50
    ) -> list[CopilotMessage]:
        result = await self.session.execute(
            select(CopilotMessage)
            .where(CopilotMessage.session_id == session_id)
            .order_by(CopilotMessage.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    # ─── Workspace Memory ─────────────────────────────────────────────────────

    async def upsert_workspace_memory(
        self,
        project_id: Optional[uuid.UUID],
        user_id: Optional[uuid.UUID],
        key: str,
        value: str,
        category: str,
        **kwargs: Any,
    ) -> CopilotWorkspaceMemory:
        stmt = select(CopilotWorkspaceMemory).where(
            and_(
                CopilotWorkspaceMemory.project_id == project_id,
                CopilotWorkspaceMemory.user_id == user_id,
                CopilotWorkspaceMemory.key == key,
            )
        )
        result = await self.session.execute(stmt)
        existing = result.scalar_one_or_none()
        if existing:
            existing.value = value
            existing.category = category
            for k, v in kwargs.items():
                setattr(existing, k, v)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        obj = CopilotWorkspaceMemory(
            project_id=project_id,
            user_id=user_id,
            key=key,
            value=value,
            category=category,
            **kwargs,
        )
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_workspace_memory(
        self,
        project_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
    ) -> list[CopilotWorkspaceMemory]:
        stmt = select(CopilotWorkspaceMemory)
        conditions = []
        if project_id is not None:
            conditions.append(CopilotWorkspaceMemory.project_id == project_id)
        if user_id is not None:
            conditions.append(CopilotWorkspaceMemory.user_id == user_id)
        if conditions:
            stmt = stmt.where(and_(*conditions))
        stmt = stmt.order_by(CopilotWorkspaceMemory.importance.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    # ─── Executive Reports ────────────────────────────────────────────────────

    async def upsert_executive_report(
        self,
        repository_id: uuid.UUID,
        report_type: str,
        data: dict,
    ) -> CopilotExecutiveReport:
        result = await self.session.execute(
            select(CopilotExecutiveReport).where(
                and_(
                    CopilotExecutiveReport.repository_id == repository_id,
                    CopilotExecutiveReport.report_type == report_type,
                )
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            for k, v in data.items():
                setattr(existing, k, v)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing
        obj = CopilotExecutiveReport(
            repository_id=repository_id,
            report_type=report_type,
            **data,
        )
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_executive_report(
        self,
        repository_id: uuid.UUID,
        report_type: str = "full",
    ) -> Optional[CopilotExecutiveReport]:
        result = await self.session.execute(
            select(CopilotExecutiveReport).where(
                and_(
                    CopilotExecutiveReport.repository_id == repository_id,
                    CopilotExecutiveReport.report_type == report_type,
                )
            )
        )
        return result.scalar_one_or_none()
