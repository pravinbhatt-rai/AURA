"""
Deployment Engine
Manages the full deployment lifecycle after a build succeeds.
Phase A: Simulated deployment (tracks state, generates endpoint URL, creates runtime instance).
"""
from __future__ import annotations

import secrets
import structlog
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.deployments.models import Deployment, DeploymentStatus
from src.repositories.deployment_repository import DeploymentRepository

logger = structlog.get_logger(__name__)

# In production this comes from settings
AURA_RUNTIME_BASE_URL = "https://api.aura.run"


class DeploymentEngine:
    """
    Manages deployment lifecycle: build artifact → running instance → endpoint URL.

    Phase A: Simulates container start. Updates status and generates endpoint.
    Phase B+: Calls actual orchestration backend (Docker Swarm / Kubernetes / Fly.io).
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.deploy_repo = DeploymentRepository(session)

    async def deploy(
        self,
        deployment_id: UUID,
        build_result: dict,
        deployed_by: UUID | None = None,
    ) -> None:
        """
        Deploy a successfully built agent.

        1. Validate build result
        2. Create/update runtime instance
        3. Generate public endpoint URL
        4. Create deployment version record
        5. Update deployment to running
        """
        deployment = await self.deploy_repo.get_by_id(deployment_id)
        if not deployment:
            raise ValueError(f"Deployment {deployment_id} not found")

        version = build_result["version"]
        image_tag = build_result["image_tag"]
        slug = deployment.slug

        await self.deploy_repo.add_log(
            deployment_id, "info", "runtime",
            f"Deploying {version} ({image_tag})...",
        )

        try:
            # Simulate container start — generate a stable instance identifier
            instance_id = f"aura-{slug}-{secrets.token_hex(4)}"
            await self.deploy_repo.upsert_instance(
                deployment_id,
                instance_id,
                {
                    "status": "running",
                    "host": f"runtime-{slug}.internal.aura.run",
                    "port": 8080,
                    "replica_index": 0,
                    "started_at": datetime.now(timezone.utc),
                    "health_check_url": (
                        f"http://runtime-{slug}.internal.aura.run:8080/health"
                    ),
                    "last_health_check": datetime.now(timezone.utc),
                    "is_healthy": True,
                },
            )

            # Generate public endpoint URL
            endpoint_url = f"{AURA_RUNTIME_BASE_URL}/{slug}"

            # Persist the version snapshot
            await self.deploy_repo.create_version(
                deployment_id=deployment_id,
                build_id=UUID(build_result["build_id"]),
                version=version,
                manifest=build_result.get("manifest", {}),
                deployed_by=deployed_by,
            )
            await self.deploy_repo.set_current_version(deployment_id, version)

            # Mark deployment as running
            await self.deploy_repo.update_status(
                deployment_id,
                DeploymentStatus.running,
                current_version=version,
                endpoint_url=endpoint_url,
                last_deployed_at=datetime.now(timezone.utc),
                last_healthy_at=datetime.now(timezone.utc),
                error_message=None,
            )

            await self.deploy_repo.add_log(
                deployment_id, "info", "runtime",
                f"Agent deployed successfully. Endpoint: {endpoint_url}",
            )

            logger.info(
                "Deployment successful",
                deployment_id=str(deployment_id),
                version=version,
                endpoint=endpoint_url,
            )

        except Exception as exc:
            await self.deploy_repo.update_status(
                deployment_id,
                DeploymentStatus.failed,
                error_message=str(exc)[:1000],
            )
            await self.deploy_repo.add_log(
                deployment_id, "error", "runtime",
                f"Deployment failed: {exc}",
            )
            raise

    async def stop(self, deployment_id: UUID) -> None:
        """Stop a running deployment."""
        await self.deploy_repo.update_status(
            deployment_id, DeploymentStatus.stopped
        )
        await self.deploy_repo.add_log(
            deployment_id, "info", "system", "Deployment stopped"
        )
        logger.info("Deployment stopped", deployment_id=str(deployment_id))

    async def rollback(self, deployment_id: UUID, target_version: str) -> None:
        """Roll back to a previous version."""
        deployment = await self.deploy_repo.get_by_id(deployment_id)
        if not deployment:
            raise ValueError("Deployment not found")

        version_record = await self.deploy_repo.get_version(deployment_id, target_version)
        if not version_record:
            raise ValueError(f"Version {target_version} not found")
        if not version_record.is_rollback_target:
            raise ValueError(f"Version {target_version} is not a rollback target")

        await self.deploy_repo.add_log(
            deployment_id, "info", "system",
            f"Rolling back from {deployment.current_version} to {target_version}",
        )

        await self.deploy_repo.set_current_version(deployment_id, target_version)
        await self.deploy_repo.update_status(
            deployment_id,
            DeploymentStatus.running,
            current_version=target_version,
            last_deployed_at=datetime.now(timezone.utc),
            error_message=None,
        )

        await self.deploy_repo.add_log(
            deployment_id, "info", "system",
            f"Rollback to {target_version} complete",
        )

        logger.info(
            "Rollback complete",
            deployment_id=str(deployment_id),
            target_version=target_version,
        )

    async def scale(
        self,
        deployment_id: UUID,
        target_replicas: int,
        triggered_by: UUID | None = None,
        reason: str = "manual",
    ) -> None:
        """Scale a deployment to target_replicas."""
        deployment = await self.deploy_repo.get_by_id(deployment_id)
        if not deployment:
            raise ValueError("Deployment not found")

        from_replicas = deployment.replicas
        if from_replicas == target_replicas:
            return

        await self.deploy_repo.add_scaling_event(
            deployment_id, from_replicas, target_replicas, reason, triggered_by
        )

        await self.session.execute(
            update(Deployment)
            .where(Deployment.id == deployment_id)
            .values(replicas=target_replicas)
        )
        await self.session.commit()

        await self.deploy_repo.add_log(
            deployment_id, "info", "system",
            f"Scaled from {from_replicas} to {target_replicas} replicas ({reason})",
        )

        logger.info(
            "Deployment scaled",
            deployment_id=str(deployment_id),
            from_replicas=from_replicas,
            to_replicas=target_replicas,
            reason=reason,
        )
