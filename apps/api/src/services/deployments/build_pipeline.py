"""
Build Pipeline
Generates Dockerfile, creates build record, tracks build lifecycle.
Does NOT run docker build (use DeploymentBackend for that).
"""
from __future__ import annotations

import re
import structlog
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.deployments.models import BuildStatus, DeploymentStatus
from src.repositories.deployment_repository import DeploymentRepository
from src.repositories.repository_repository import RepositoryRepository
from .manifest_engine import ManifestEngine
from .dockerfile_generator import DockerfileGenerator

logger = structlog.get_logger(__name__)


def _next_version(current_version: str | None) -> str:
    """Increment patch version. None → v1.0.0"""
    if not current_version:
        return "v1.0.0"
    m = re.match(r"v?(\d+)\.(\d+)\.(\d+)", current_version)
    if not m:
        return "v1.0.0"
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return f"v{major}.{minor}.{patch + 1}"


class BuildPipeline:
    """
    Manages the build lifecycle for an agent deployment.

    Phase A flow:
    1. Fetch repository artifacts
    2. Generate AgentManifest
    3. Generate Dockerfile
    4. Create DeploymentBuild record (status=pending)
    5. Simulate build (update status → succeeded)
    6. Return build result dict
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.deploy_repo = DeploymentRepository(session)
        self.repo_repo = RepositoryRepository(session)
        self.manifest_engine = ManifestEngine(session)
        self.dockerfile_gen = DockerfileGenerator()

    async def build(
        self,
        deployment_id: UUID,
        build_id: UUID | None = None,
        commit_sha: str | None = None,
        triggered_by: str = "manual",
    ) -> dict:
        """
        Run the build pipeline for a deployment.
        Returns build result dict with keys:
          build_id, version, image_tag, manifest, dockerfile, dockerignore
        """
        deployment = await self.deploy_repo.get_by_id(deployment_id)
        if not deployment:
            raise ValueError(f"Deployment {deployment_id} not found")

        # Update deployment status to building
        await self.deploy_repo.update_status(deployment_id, DeploymentStatus.building)

        # Create or load the build record
        next_ver = _next_version(deployment.current_version)
        if build_id is None:
            build_record = await self.deploy_repo.create_build(
                deployment_id,
                {
                    "version": next_ver,
                    "status": BuildStatus.pending,
                    "commit_sha": commit_sha,
                    "triggered_by": triggered_by,
                },
            )
            build_id = build_record.id
        else:
            build_record = await self.deploy_repo.get_build(build_id)

        await self.deploy_repo.update_build(
            build_id,
            BuildStatus.running,
            started_at=datetime.now(timezone.utc),
        )
        await self.deploy_repo.add_log(
            deployment_id,
            "info",
            "build",
            f"Build {next_ver} started",
            build_id=build_id,
        )

        try:
            # Step 1: Generate manifest
            await self.deploy_repo.append_build_log(
                build_id, "[aura] Analyzing repository...\n"
            )
            manifest = await self.manifest_engine.generate(
                repository_id=deployment.repository_id,
                deployment_name=deployment.name,
                tier=deployment.tier,
            )

            # Step 2: Generate Dockerfile
            await self.deploy_repo.append_build_log(
                build_id, "[aura] Generating Dockerfile...\n"
            )
            dockerfile_content = self.dockerfile_gen.generate(manifest)
            dockerignore_content = self.dockerfile_gen.generate_dockerignore()

            await self.deploy_repo.append_build_log(
                build_id,
                f"[aura] Framework detected: {manifest.framework}\n"
                f"[aura] Models: {', '.join(manifest.models) or 'none detected'}\n"
                f"[aura] Tools: {len(manifest.tools)} tools detected\n"
                f"[aura] Dockerfile generated ({len(dockerfile_content)} bytes)\n",
            )

            # Step 3: Simulated container build
            # In production: push to actual build service (Kaniko, BuildKit, etc.)
            image_tag = f"aura/{deployment.slug}:{next_ver}"
            await self.deploy_repo.append_build_log(
                build_id,
                f"[aura] Building image: {image_tag}\n"
                "[aura] Simulated build: Step 1/8 - FROM python:3.12-slim\n"
                "[aura] Simulated build: Step 2/8 - RUN groupadd...\n"
                "[aura] Simulated build: Step 3/8 - WORKDIR /app\n"
                "[aura] Simulated build: Step 4/8 - RUN pip install...\n"
                "[aura] Simulated build: Step 5/8 - COPY . .\n"
                "[aura] Simulated build: Step 6/8 - USER aura\n"
                "[aura] Simulated build: Step 7/8 - EXPOSE 8080\n"
                "[aura] Simulated build: Step 8/8 - CMD [...]\n"
                f"[aura] Successfully built image: {image_tag}\n",
            )

            # Build succeeded
            build_duration = 18.4  # simulated seconds
            await self.deploy_repo.update_build(
                build_id,
                BuildStatus.succeeded,
                image_tag=image_tag,
                dockerfile_content=dockerfile_content,
                image_size_mb=245.6,
                build_duration_seconds=build_duration,
                completed_at=datetime.now(timezone.utc),
            )

            # Update deployment with manifest snapshot and move to deploying
            await self.deploy_repo.update_status(
                deployment_id,
                DeploymentStatus.deploying,
                current_build_id=build_id,
                agent_manifest=manifest.to_dict(),
            )

            await self.deploy_repo.add_log(
                deployment_id,
                "info",
                "build",
                f"Build {next_ver} completed in {build_duration:.1f}s",
            )

            logger.info(
                "Build succeeded",
                deployment_id=str(deployment_id),
                version=next_ver,
                image_tag=image_tag,
            )

            return {
                "build_id": str(build_id),
                "version": next_ver,
                "image_tag": image_tag,
                "manifest": manifest.to_dict(),
                "dockerfile": dockerfile_content,
                "dockerignore": dockerignore_content,
            }

        except Exception as exc:
            err_msg = str(exc)[:1000]
            await self.deploy_repo.update_build(
                build_id,
                BuildStatus.failed,
                error_message=err_msg,
                completed_at=datetime.now(timezone.utc),
            )
            await self.deploy_repo.update_status(
                deployment_id,
                DeploymentStatus.failed,
                error_message=f"Build failed: {err_msg}",
            )
            await self.deploy_repo.add_log(
                deployment_id, "error", "build", f"Build failed: {err_msg}"
            )
            logger.error(
                "Build failed",
                deployment_id=str(deployment_id),
                error=err_msg,
            )
            raise
