from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.registry.models import (
    AgentCapability,
    AgentRuntimeProfile,
    RegistryAuditLog,
    RegistryCertification,
    RegistryInstallation,
    RegistryPackage,
    RegistryPermission,
    RegistryVersion,
    WorkspaceAgent,
)


class RegistryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ── Packages ───────────────────────────────────────────────────────────────

    async def create_package(self, data: dict) -> RegistryPackage:
        obj = RegistryPackage(**data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_package_by_name(self, name: str) -> Optional[RegistryPackage]:
        result = await self.session.execute(
            select(RegistryPackage).where(RegistryPackage.name == name)
        )
        return result.scalar_one_or_none()

    async def search_packages(
        self,
        query: Optional[str],
        category: Optional[str],
        cert_level: Optional[str],
        is_official: Optional[bool],
        limit: int,
        offset: int,
    ) -> list[RegistryPackage]:
        stmt = select(RegistryPackage).where(
            RegistryPackage.status == "published"
        )
        if query:
            like = f"%{query}%"
            stmt = stmt.where(
                or_(
                    RegistryPackage.name.ilike(like),
                    RegistryPackage.description.ilike(like),
                )
            )
        if category:
            stmt = stmt.where(RegistryPackage.category == category)
        if cert_level:
            stmt = stmt.where(RegistryPackage.certification_level == cert_level)
        if is_official is not None:
            stmt = stmt.where(RegistryPackage.is_official == is_official)
        stmt = (
            stmt.order_by(RegistryPackage.total_installs.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_package(self, package_id: uuid.UUID, **kwargs: Any) -> None:
        result = await self.session.execute(
            select(RegistryPackage).where(RegistryPackage.id == package_id)
        )
        obj = result.scalar_one_or_none()
        if obj:
            for k, v in kwargs.items():
                setattr(obj, k, v)
            self.session.add(obj)
            await self.session.flush()

    # ── Versions ───────────────────────────────────────────────────────────────

    async def create_version(self, package_id: uuid.UUID, data: dict) -> RegistryVersion:
        obj = RegistryVersion(package_id=package_id, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_version(
        self, package_id: uuid.UUID, version: str
    ) -> Optional[RegistryVersion]:
        result = await self.session.execute(
            select(RegistryVersion).where(
                and_(
                    RegistryVersion.package_id == package_id,
                    RegistryVersion.version == version,
                )
            )
        )
        return result.scalar_one_or_none()

    async def get_latest_version(self, package_id: uuid.UUID) -> Optional[RegistryVersion]:
        result = await self.session.execute(
            select(RegistryVersion)
            .where(RegistryVersion.package_id == package_id)
            .order_by(RegistryVersion.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_versions(self, package_id: uuid.UUID) -> list[RegistryVersion]:
        result = await self.session.execute(
            select(RegistryVersion)
            .where(RegistryVersion.package_id == package_id)
            .order_by(RegistryVersion.created_at.desc())
        )
        return list(result.scalars().all())

    # ── Installations ──────────────────────────────────────────────────────────

    async def create_installation(self, data: dict) -> RegistryInstallation:
        obj = RegistryInstallation(**data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_installation(
        self, installation_id: uuid.UUID
    ) -> Optional[RegistryInstallation]:
        result = await self.session.execute(
            select(RegistryInstallation).where(RegistryInstallation.id == installation_id)
        )
        return result.scalar_one_or_none()

    async def list_installations(self, project_id: uuid.UUID) -> list[RegistryInstallation]:
        result = await self.session.execute(
            select(RegistryInstallation)
            .where(RegistryInstallation.project_id == project_id)
            .order_by(RegistryInstallation.created_at.desc())
        )
        return list(result.scalars().all())

    async def update_installation_status(
        self,
        installation_id: uuid.UUID,
        status: str,
        **kwargs: Any,
    ) -> None:
        result = await self.session.execute(
            select(RegistryInstallation).where(RegistryInstallation.id == installation_id)
        )
        obj = result.scalar_one_or_none()
        if obj:
            obj.status = status  # type: ignore[assignment]
            for k, v in kwargs.items():
                setattr(obj, k, v)
            self.session.add(obj)
            await self.session.flush()

    async def delete_installation(self, installation_id: uuid.UUID) -> None:
        await self.session.execute(
            delete(RegistryInstallation).where(RegistryInstallation.id == installation_id)
        )
        await self.session.flush()

    # ── Certifications ─────────────────────────────────────────────────────────

    async def upsert_certification(
        self, version_id: uuid.UUID, data: dict
    ) -> RegistryCertification:
        result = await self.session.execute(
            select(RegistryCertification).where(
                RegistryCertification.version_id == version_id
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
        obj = RegistryCertification(version_id=version_id, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_certification(
        self, version_id: uuid.UUID
    ) -> Optional[RegistryCertification]:
        result = await self.session.execute(
            select(RegistryCertification).where(
                RegistryCertification.version_id == version_id
            )
        )
        return result.scalar_one_or_none()

    # ── Workspace agents ───────────────────────────────────────────────────────

    async def assign_workspace_agent(self, data: dict) -> WorkspaceAgent:
        obj = WorkspaceAgent(**data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def list_workspace_agents(self, project_id: uuid.UUID) -> list[WorkspaceAgent]:
        result = await self.session.execute(
            select(WorkspaceAgent)
            .where(WorkspaceAgent.project_id == project_id)
            .order_by(WorkspaceAgent.priority.desc())
        )
        return list(result.scalars().all())

    async def deactivate_workspace_agent(self, workspace_agent_id: uuid.UUID) -> None:
        result = await self.session.execute(
            select(WorkspaceAgent).where(WorkspaceAgent.id == workspace_agent_id)
        )
        obj = result.scalar_one_or_none()
        if obj:
            obj.is_active = False  # type: ignore[assignment]
            self.session.add(obj)
            await self.session.flush()

    # ── Audit ──────────────────────────────────────────────────────────────────

    async def log_action(
        self,
        user_id: Optional[uuid.UUID],
        action: str,
        resource_type: str,
        resource_id: str,
        details: dict,
        ip_address: Optional[str] = None,
    ) -> None:
        obj = RegistryAuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address,
        )
        self.session.add(obj)
        await self.session.flush()

    # ── Permissions ────────────────────────────────────────────────────────────

    async def grant_permission(
        self,
        installation_id: uuid.UUID,
        permission: str,
        granted_by: Optional[uuid.UUID],
        reason: Optional[str],
    ) -> RegistryPermission:
        obj = RegistryPermission(
            installation_id=installation_id,
            permission=permission,  # type: ignore[arg-type]
            granted_by=granted_by,
            reason=reason,
        )
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def get_permissions(
        self, installation_id: uuid.UUID
    ) -> list[RegistryPermission]:
        result = await self.session.execute(
            select(RegistryPermission).where(
                RegistryPermission.installation_id == installation_id
            )
        )
        return list(result.scalars().all())

    # ── Capabilities ───────────────────────────────────────────────────────────

    async def bulk_create_capabilities(
        self, version_id: uuid.UUID, capabilities: list[dict]
    ) -> int:
        objects = [
            AgentCapability(version_id=version_id, **cap) for cap in capabilities
        ]
        self.session.add_all(objects)
        await self.session.flush()
        return len(objects)

    async def get_capabilities(self, version_id: uuid.UUID) -> list[AgentCapability]:
        result = await self.session.execute(
            select(AgentCapability).where(AgentCapability.version_id == version_id)
        )
        return list(result.scalars().all())
