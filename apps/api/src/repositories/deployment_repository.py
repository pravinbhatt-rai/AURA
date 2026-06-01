from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.modules.deployments.models import (
    BuildStatus,
    Deployment,
    DeploymentBuild,
    DeploymentLog,
    DeploymentStatus,
    DeploymentVersion,
    RuntimeInstance,
    RuntimeMetric,
    RuntimeRequest,
    RuntimeSecret,
    ScalingEvent,
)
from src.repositories.base import BaseRepository


class DeploymentRepository(BaseRepository[Deployment]):
    """Repository for all deployment-related database operations."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Deployment, session)

    # ── Deployment ────────────────────────────────────────────────────────────

    async def get_by_project(
        self,
        project_id: uuid.UUID,
        status: Optional[DeploymentStatus] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Deployment]:
        stmt = (
            select(Deployment)
            .where(Deployment.project_id == project_id)
        )
        if status is not None:
            stmt = stmt.where(Deployment.status == status)
        stmt = stmt.order_by(Deployment.created_at.desc()).offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_slug(self, slug: str) -> Optional[Deployment]:
        result = await self.session.execute(
            select(Deployment).where(Deployment.slug == slug)
        )
        return result.scalar_one_or_none()

    async def get_with_details(self, deployment_id: uuid.UUID) -> Optional[Deployment]:
        """Eager-load builds, versions, and metrics alongside the deployment."""
        result = await self.session.execute(
            select(Deployment)
            .options(
                selectinload(Deployment.builds),
                selectinload(Deployment.versions),
                selectinload(Deployment.metrics),
            )
            .where(Deployment.id == deployment_id)
        )
        return result.scalar_one_or_none()

    async def create_deployment(self, data: dict[str, Any]) -> Deployment:
        return await self.create(data)

    async def update_status(
        self,
        deployment_id: uuid.UUID,
        status: DeploymentStatus,
        **kwargs: Any,
    ) -> Deployment:
        values: dict[str, Any] = {"status": status, **kwargs}
        await self.session.execute(
            update(Deployment)
            .where(Deployment.id == deployment_id)
            .values(**values)
        )
        await self.session.flush()
        deployment = await self.get_by_id_or_404(deployment_id)
        await self.session.refresh(deployment)
        return deployment

    # ── Build ─────────────────────────────────────────────────────────────────

    async def create_build(
        self,
        deployment_id: uuid.UUID,
        data: dict[str, Any],
    ) -> DeploymentBuild:
        build = DeploymentBuild(deployment_id=deployment_id, **data)
        self.session.add(build)
        await self.session.flush()
        await self.session.refresh(build)
        return build

    async def get_build(self, build_id: uuid.UUID) -> Optional[DeploymentBuild]:
        result = await self.session.execute(
            select(DeploymentBuild).where(DeploymentBuild.id == build_id)
        )
        return result.scalar_one_or_none()

    async def get_builds(
        self,
        deployment_id: uuid.UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[DeploymentBuild]:
        result = await self.session.execute(
            select(DeploymentBuild)
            .where(DeploymentBuild.deployment_id == deployment_id)
            .order_by(DeploymentBuild.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def update_build(
        self,
        build_id: uuid.UUID,
        status: BuildStatus,
        **kwargs: Any,
    ) -> DeploymentBuild:
        values: dict[str, Any] = {"status": status, **kwargs}
        await self.session.execute(
            update(DeploymentBuild)
            .where(DeploymentBuild.id == build_id)
            .values(**values)
        )
        await self.session.flush()
        build = await self.get_build(build_id)
        assert build is not None
        await self.session.refresh(build)
        return build

    async def append_build_log(self, build_id: uuid.UUID, text: str) -> None:
        """Append text to the build log (string concatenation — Phase A simplicity)."""
        build = await self.get_build(build_id)
        if build is None:
            return
        existing = build.build_log or ""
        await self.session.execute(
            update(DeploymentBuild)
            .where(DeploymentBuild.id == build_id)
            .values(build_log=existing + text)
        )
        await self.session.flush()

    # ── Version ───────────────────────────────────────────────────────────────

    async def create_version(
        self,
        deployment_id: uuid.UUID,
        build_id: Optional[uuid.UUID],
        version: str,
        manifest: dict,
        deployed_by: Optional[uuid.UUID] = None,
    ) -> DeploymentVersion:
        record = DeploymentVersion(
            deployment_id=deployment_id,
            build_id=build_id,
            version=version,
            is_current=True,
            is_rollback_target=True,
            deployed_at=datetime.now(timezone.utc),
            deployed_by=deployed_by,
            agent_manifest_snapshot=manifest,
        )
        self.session.add(record)
        await self.session.flush()
        await self.session.refresh(record)
        return record

    async def get_version(
        self,
        deployment_id: uuid.UUID,
        version: str,
    ) -> Optional[DeploymentVersion]:
        result = await self.session.execute(
            select(DeploymentVersion).where(
                DeploymentVersion.deployment_id == deployment_id,
                DeploymentVersion.version == version,
            )
        )
        return result.scalar_one_or_none()

    async def get_versions(
        self,
        deployment_id: uuid.UUID,
    ) -> list[DeploymentVersion]:
        result = await self.session.execute(
            select(DeploymentVersion)
            .where(DeploymentVersion.deployment_id == deployment_id)
            .order_by(DeploymentVersion.deployed_at.desc())
        )
        return list(result.scalars().all())

    async def set_current_version(
        self,
        deployment_id: uuid.UUID,
        version: str,
    ) -> None:
        """Mark one version as current; clear flag on all others for this deployment."""
        await self.session.execute(
            update(DeploymentVersion)
            .where(DeploymentVersion.deployment_id == deployment_id)
            .values(is_current=False)
        )
        await self.session.execute(
            update(DeploymentVersion)
            .where(
                DeploymentVersion.deployment_id == deployment_id,
                DeploymentVersion.version == version,
            )
            .values(is_current=True)
        )
        await self.session.flush()

    # ── Logs ──────────────────────────────────────────────────────────────────

    async def add_log(
        self,
        deployment_id: uuid.UUID,
        level: str,
        source: str,
        message: str,
        build_id: Optional[uuid.UUID] = None,
        metadata: Optional[dict] = None,
    ) -> DeploymentLog:
        log = DeploymentLog(
            deployment_id=deployment_id,
            build_id=build_id,
            level=level,
            source=source,
            message=message,
            metadata_=metadata or {},
        )
        self.session.add(log)
        await self.session.flush()
        return log

    async def get_logs(
        self,
        deployment_id: uuid.UUID,
        limit: int = 100,
        level: Optional[str] = None,
        source: Optional[str] = None,
    ) -> list[DeploymentLog]:
        q = select(DeploymentLog).where(DeploymentLog.deployment_id == deployment_id)
        if level is not None:
            q = q.where(DeploymentLog.level == level)
        if source is not None:
            q = q.where(DeploymentLog.source == source)
        q = q.order_by(DeploymentLog.created_at.desc()).limit(limit)
        result = await self.session.execute(q)
        return list(result.scalars().all())

    # ── Metrics ───────────────────────────────────────────────────────────────

    async def upsert_metrics(
        self, deployment_id: uuid.UUID, data: dict[str, Any]
    ) -> RuntimeMetric:
        """Insert a new metric record (immutable time-series — always inserts)."""
        metric = RuntimeMetric(deployment_id=deployment_id, **data)
        self.session.add(metric)
        await self.session.flush()
        await self.session.refresh(metric)
        return metric

    async def get_metrics_summary(
        self, deployment_id: uuid.UUID
    ) -> Optional[RuntimeMetric]:
        """Return the most recent metric record as the aggregated summary."""
        result = await self.session.execute(
            select(RuntimeMetric)
            .where(RuntimeMetric.deployment_id == deployment_id)
            .order_by(RuntimeMetric.timestamp.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    # ── Requests ──────────────────────────────────────────────────────────────

    async def record_request(
        self, deployment_id: uuid.UUID, data: dict[str, Any]
    ) -> RuntimeRequest:
        req = RuntimeRequest(deployment_id=deployment_id, **data)
        self.session.add(req)
        await self.session.flush()
        await self.session.refresh(req)
        return req

    # ── Runtime Instance ──────────────────────────────────────────────────────

    async def upsert_instance(
        self,
        deployment_id: uuid.UUID,
        instance_id: str,
        data: dict[str, Any],
    ) -> RuntimeInstance:
        result = await self.session.execute(
            select(RuntimeInstance).where(RuntimeInstance.instance_id == instance_id)
        )
        existing = result.scalar_one_or_none()
        if existing:
            for k, v in data.items():
                setattr(existing, k, v)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        instance = RuntimeInstance(
            deployment_id=deployment_id,
            instance_id=instance_id,
            **data,
        )
        self.session.add(instance)
        await self.session.flush()
        await self.session.refresh(instance)
        return instance

    async def get_active_instances(self, deployment_id: uuid.UUID) -> list[RuntimeInstance]:
        result = await self.session.execute(
            select(RuntimeInstance).where(
                RuntimeInstance.deployment_id == deployment_id,
                RuntimeInstance.stopped_at.is_(None),
            )
        )
        return list(result.scalars().all())

    # ── Secrets ───────────────────────────────────────────────────────────────

    async def create_secret(
        self,
        deployment_id: uuid.UUID,
        key_name: str,
        encrypted_value: str,
        description: Optional[str] = None,
    ) -> RuntimeSecret:
        secret = RuntimeSecret(
            deployment_id=deployment_id,
            key_name=key_name,
            encrypted_value=encrypted_value,
            description=description,
        )
        self.session.add(secret)
        await self.session.flush()
        await self.session.refresh(secret)
        return secret

    async def get_secret_by_key(
        self,
        deployment_id: uuid.UUID,
        key_name: str,
    ) -> Optional[RuntimeSecret]:
        result = await self.session.execute(
            select(RuntimeSecret).where(
                RuntimeSecret.deployment_id == deployment_id,
                RuntimeSecret.key_name == key_name,
            )
        )
        return result.scalar_one_or_none()

    async def get_secrets(self, deployment_id: uuid.UUID) -> list[RuntimeSecret]:
        result = await self.session.execute(
            select(RuntimeSecret).where(
                RuntimeSecret.deployment_id == deployment_id
            )
        )
        return list(result.scalars().all())

    async def delete_secret(self, secret_id: uuid.UUID) -> bool:
        """Delete a secret by its primary key UUID."""
        result = await self.session.execute(
            select(RuntimeSecret).where(RuntimeSecret.id == secret_id)
        )
        secret = result.scalar_one_or_none()
        if secret is None:
            return False
        await self.session.delete(secret)
        await self.session.flush()
        return True

    # ── Scaling Events ────────────────────────────────────────────────────────

    async def add_scaling_event(
        self,
        deployment_id: uuid.UUID,
        from_replicas: int,
        to_replicas: int,
        reason: str,
        triggered_by: Optional[uuid.UUID] = None,
    ) -> ScalingEvent:
        event = ScalingEvent(
            deployment_id=deployment_id,
            from_replicas=from_replicas,
            to_replicas=to_replicas,
            reason=reason,
            triggered_by=triggered_by,
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def get_scaling_events(
        self,
        deployment_id: uuid.UUID,
        limit: int = 50,
    ) -> list[ScalingEvent]:
        result = await self.session.execute(
            select(ScalingEvent)
            .where(ScalingEvent.deployment_id == deployment_id)
            .order_by(ScalingEvent.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
