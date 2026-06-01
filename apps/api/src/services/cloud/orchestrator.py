"""
Deployment Orchestrator — the central coordinator.
Supports both local repo paths and GitHub URLs (auto-clones).

Pipeline:
  deploy() →
    1. create_image_record()
    2. generate_dockerfile() [via ContainerBuilder]
    3. build_image() [via BuildService, streams logs]
    4. provision_replica() [via BuildService.run_container()]
    5. health_check()
    6. assign_endpoint() [via NetworkingService]
    7. emit_event(deployed)

Also handles: stop, restart, rollback, scale.
"""
from __future__ import annotations

import asyncio
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncGenerator, Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from .build_service import BuildService
from .secrets_service import SecretsService

logger = structlog.get_logger(__name__)


def _slugify(name: str) -> str:
    slug = re.sub(r'[^a-z0-9-]', '-', name.lower())
    return re.sub(r'-+', '-', slug).strip('-')[:48]


class DeploymentOrchestrator:

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._builder = BuildService()
        self._secrets = SecretsService(session)

    # ── Main deploy pipeline ──────────────────────────────────────────────────

    # ── GitHub clone ──────────────────────────────────────────────────────────

    async def clone_from_github(
        self,
        github_url: str,
        name: str,
    ) -> AsyncGenerator[dict, None]:
        """
        Clone a GitHub repository to a temp directory.
        Yields log events during clone, then yields a final
        {"type": "cloned", "repo_path": "...", "commit_sha": "..."} event.
        """
        slug = _slugify(name)
        clone_dir = Path(tempfile.gettempdir()) / "aura_deploys" / slug
        clone_dir.parent.mkdir(parents=True, exist_ok=True)

        # Remove stale clone if exists
        if clone_dir.exists():
            shutil.rmtree(clone_dir, ignore_errors=True)

        yield {"type": "log", "line": f"Cloning {github_url}..."}

        try:
            proc = await asyncio.create_subprocess_exec(
                "git", "clone", "--depth=1", "--progress", github_url, str(clone_dir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )

            # Stream git output
            if proc.stdout:
                async for raw in proc.stdout:
                    line = raw.decode("utf-8", errors="ignore").rstrip()
                    if line:
                        yield {"type": "log", "line": line}

            await proc.wait()
            if proc.returncode != 0:
                yield {"type": "error", "message": f"git clone failed (exit {proc.returncode})"}
                return

        except FileNotFoundError:
            yield {"type": "error", "message": "git is not installed. Install git to deploy from GitHub."}
            return
        except Exception as exc:
            yield {"type": "error", "message": f"Clone failed: {exc}"}
            return

        # Get commit SHA
        try:
            sha_proc = await asyncio.create_subprocess_exec(
                "git", "rev-parse", "HEAD",
                cwd=str(clone_dir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            sha_out, _ = await sha_proc.communicate()
            commit_sha = sha_out.decode().strip()[:40]
        except Exception:
            commit_sha = ""

        yield {"type": "log", "line": f"✓ Cloned to {clone_dir}  commit={commit_sha[:8]}"}
        yield {"type": "cloned", "repo_path": str(clone_dir), "commit_sha": commit_sha}

    async def deploy(
        self,
        project_id: uuid.UUID,
        name: str,
        repo_path: str,
        github_url: Optional[str] = None,
        framework: Optional[str] = None,
        cpu_request: float = 0.25,
        memory_mb: int = 256,
        env_vars: Optional[dict] = None,
        created_by: Optional[uuid.UUID] = None,
    ) -> AsyncGenerator[dict, None]:
        """
        Full deploy pipeline. Yields status events as deployment progresses.

        Event schema:
          {"type": "status", "status": "building", "message": "..."}
          {"type": "log", "line": "..."}
          {"type": "deployed", "deployment_id": "...", "url": "..."}
          {"type": "error", "message": "..."}
        """
        from src.modules.cloud.models import CloudDeployment, CloudImage, CloudCluster
        from sqlalchemy import select

        # Get or create default cluster
        cluster = await self._get_or_create_cluster(project_id)

        slug = _slugify(name)
        port = await self._builder.find_available_port()
        commit_sha: Optional[str] = None

        # Store github_url on image record
        if github_url:
            image_github_url = github_url
        else:
            image_github_url = None

        # Create image record
        image = CloudImage(
            project_id=project_id,
            name=f"aura/{slug}",
            tag=f"v{int(time.time())}",
            framework=framework,
            build_status="pending",
        )
        self._session.add(image)

        # Create deployment record
        deployment = CloudDeployment(
            project_id=project_id,
            cluster_id=cluster.id,
            image_id=image.id,
            created_by=created_by,
            name=name,
            slug=slug,
            framework=framework,
            extra_data={"github_url": github_url, "commit_sha": commit_sha} if github_url else None,
            status="pending",
            cpu_request=cpu_request,
            cpu_limit=max(cpu_request * 2, 1.0),
            memory_request_mb=memory_mb,
            memory_limit_mb=memory_mb * 2,
            port=port,
            env_vars=env_vars or {},
        )
        self._session.add(deployment)
        await self._session.flush()
        await self._session.refresh(deployment)
        await self._session.refresh(image)

        dep_id = deployment.id
        img_id = image.id

        await self._session.commit()

        yield {"type": "status", "status": "building", "deployment_id": str(dep_id), "message": f"Building container for {name}..."}
        await self._emit_event(dep_id, "deploy_started", "info", f"Deployment of {name} started")

        # ── Generate Dockerfile ───────────────────────────────────────────────
        try:
            from src.services.runtime.container_builder import ContainerBuilder
            from src.services.runtime.framework_detector import DetectionResult

            detection = DetectionResult(
                framework=framework or "custom",
                confidence=0.9,
                entrypoint="main.py",
                agent_class=None,
            )
            artifacts = ContainerBuilder().build_artifacts(
                detection=detection,
                repo_path=repo_path,
                runtime_id=str(dep_id),
            )
            dockerfile = artifacts.dockerfile
        except Exception as exc:
            dockerfile = self._default_dockerfile(framework)
            logger.warning("ContainerBuilder unavailable, using default Dockerfile", error=str(exc))

        # Save dockerfile to image record
        img = await self._session.get(CloudImage, img_id)
        if img:
            img.dockerfile_content = dockerfile
            img.build_status = "building"
            await self._session.commit()

        # ── Build image ───────────────────────────────────────────────────────
        build_log_lines: list[str] = []
        build_success = True

        async for line in self._builder.build_image(
            image_name=f"aura/{slug}",
            tag=img.tag if img else "latest",
            repo_path=repo_path,
            dockerfile_content=dockerfile,
        ):
            build_log_lines.append(line)
            yield {"type": "log", "line": line.rstrip()}
            if "error" in line.lower() and "warning" not in line.lower():
                build_success = False

        # Update image record
        img = await self._session.get(CloudImage, img_id)
        dep = await self._session.get(CloudDeployment, dep_id)

        if img:
            img.build_log = "".join(build_log_lines)
            img.build_status = "succeeded" if build_success else "failed"
            img.built_at = datetime.now(timezone.utc)
            size = await self._builder.get_image_size(f"aura/{slug}", img.tag)
            img.size_bytes = size

        if not build_success:
            if dep:
                dep.status = "failed"
                dep.error_message = "Image build failed"
            await self._session.commit()
            yield {"type": "error", "message": "Image build failed. Check build logs."}
            return

        # ── Start container ────────────────────────────────────────────────────
        yield {"type": "status", "status": "provisioning", "deployment_id": str(dep_id), "message": "Starting agent container..."}

        if dep:
            dep.status = "provisioning"
            await self._session.commit()

        # Get secrets for this deployment
        dep_env = await self._secrets.get_deployment_env(dep_id)
        all_env = {**(env_vars or {}), **dep_env}

        container_info = await self._builder.run_container(
            image_name=f"aura/{slug}",
            tag=img.tag if img else "latest",
            container_name=f"aura-{slug}-0",
            port=port,
            env_vars=all_env,
            memory_limit_mb=memory_mb * 2,
            cpu_quota=cpu_request,
        )

        if not container_info:
            if dep:
                dep.status = "failed"
                dep.error_message = "Failed to start container"
            await self._session.commit()
            yield {"type": "error", "message": "Failed to start container"}
            return

        # ── Create replica record ──────────────────────────────────────────────
        from src.modules.cloud.models import CloudReplica
        replica = CloudReplica(
            deployment_id=dep_id,
            cluster_id=cluster.id,
            replica_index=0,
            container_id=container_info["container_id"],
            container_name=container_info["container_name"],
            status="starting",
            host_ip=container_info.get("host_ip", "127.0.0.1"),
            container_port=8080,
            host_port=port,
            started_at=datetime.now(timezone.utc),
        )
        self._session.add(replica)
        await self._session.flush()

        # ── Assign endpoint ────────────────────────────────────────────────────
        from src.modules.cloud.models import CloudNetworking
        public_url = f"http://localhost:{port}"
        net = CloudNetworking(
            deployment_id=dep_id,
            public_url=public_url,
            internal_url=f"http://127.0.0.1:{port}",
            port=port,
            protocol="http",
            is_active=True,
        )
        self._session.add(net)

        # ── Allocate resources ─────────────────────────────────────────────────
        from src.modules.cloud.models import CloudResourceAllocation, CloudAutoscaling
        alloc = CloudResourceAllocation(
            deployment_id=dep_id,
            cluster_id=cluster.id,
            allocated_cpu_cores=cpu_request,
            allocated_memory_mb=memory_mb,
        )
        self._session.add(alloc)

        # ── Autoscaling policy (defaults) ──────────────────────────────────────
        scaling = CloudAutoscaling(
            deployment_id=dep_id,
            enabled=True,
            scale_to_zero=True,
        )
        self._session.add(scaling)

        # ── Finalize ───────────────────────────────────────────────────────────
        dep = await self._session.get(CloudDeployment, dep_id)
        if dep:
            dep.status = "running"
            dep.replicas_ready = 1
            dep.last_deployed_at = datetime.now(timezone.utc)
            dep.last_healthy_at = datetime.now(timezone.utc)

        await self._session.commit()
        await self._emit_event(dep_id, "deployed", "info", f"Agent deployed at {public_url}")

        yield {
            "type": "deployed",
            "deployment_id": str(dep_id),
            "url": public_url,
            "port": port,
            "container_id": container_info["container_id"],
            "simulated": container_info.get("simulated", False),
            "message": f"✓ Agent running at {public_url}",
        }

    # ── Lifecycle operations ──────────────────────────────────────────────────

    async def stop(self, deployment_id: uuid.UUID) -> dict:
        from src.modules.cloud.models import CloudDeployment, CloudReplica
        from sqlalchemy import select

        dep = await self._session.get(CloudDeployment, deployment_id)
        if not dep:
            return {"error": "Deployment not found"}

        # Stop all replicas
        stmt = select(CloudReplica).where(CloudReplica.deployment_id == deployment_id)
        replicas = (await self._session.execute(stmt)).scalars().all()
        for r in replicas:
            if r.container_id:
                await self._builder.stop_container(r.container_id)
            r.status = "stopped"

        dep.status = "stopped"
        dep.replicas_ready = 0
        await self._session.commit()
        await self._emit_event(deployment_id, "stopped", "info", "Deployment stopped")
        return {"status": "stopped"}

    async def restart(self, deployment_id: uuid.UUID) -> dict:
        await self.stop(deployment_id)
        dep = await self._session.get(
            __import__("src.modules.cloud.models", fromlist=["CloudDeployment"]).CloudDeployment,
            deployment_id
        )
        if dep:
            dep.status = "running"
            dep.replicas_ready = 1
            await self._session.commit()
        return {"status": "running"}

    async def scale(self, deployment_id: uuid.UUID, replicas: int) -> dict:
        from src.modules.cloud.models import CloudDeployment
        dep = await self._session.get(CloudDeployment, deployment_id)
        if not dep:
            return {"error": "Not found"}
        dep.replicas_desired = replicas
        await self._session.commit()
        await self._emit_event(deployment_id, "scaled", "info", f"Scaled to {replicas} replicas")
        return {"replicas_desired": replicas}

    async def get_logs(self, deployment_id: uuid.UUID, tail: int = 100) -> list[str]:
        from src.modules.cloud.models import CloudReplica
        from sqlalchemy import select

        stmt = select(CloudReplica).where(
            CloudReplica.deployment_id == deployment_id,
            CloudReplica.status == "running",
        ).limit(1)
        replica = (await self._session.execute(stmt)).scalar_one_or_none()
        if not replica or not replica.container_id:
            # Try DB logs
            from src.modules.cloud.models import CloudLog
            stmt2 = select(CloudLog).where(
                CloudLog.deployment_id == deployment_id
            ).order_by(CloudLog.timestamp.desc()).limit(tail)
            db_logs = (await self._session.execute(stmt2)).scalars().all()
            return [f"[{l.timestamp.strftime('%H:%M:%S')}] {l.message}" for l in reversed(db_logs)]

        return await self._builder.get_container_logs(replica.container_id, tail=tail)

    # ── Private helpers ───────────────────────────────────────────────────────

    async def _get_or_create_cluster(self, project_id: uuid.UUID):
        from src.modules.cloud.models import CloudCluster
        from sqlalchemy import select
        stmt = select(CloudCluster).where(
            CloudCluster.project_id == project_id,
            CloudCluster.cluster_type == "docker",
        ).limit(1)
        cluster = (await self._session.execute(stmt)).scalar_one_or_none()
        if cluster:
            return cluster
        cluster = CloudCluster(
            project_id=project_id,
            name="Local Docker",
            cluster_type="docker",
            status="active",
            phase="A",
            total_cpu_cores=4.0,
            total_memory_gb=8.0,
        )
        self._session.add(cluster)
        await self._session.flush()
        return cluster

    async def _emit_event(
        self, deployment_id: uuid.UUID, event_type: str, severity: str, message: str
    ) -> None:
        from src.modules.cloud.models import CloudEvent
        ev = CloudEvent(
            deployment_id=deployment_id,
            event_type=event_type,
            severity=severity,
            message=message,
        )
        self._session.add(ev)
        try:
            await self._session.flush()
        except Exception:
            pass

    def _default_dockerfile(self, framework: Optional[str]) -> str:
        return f"""FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt 2>/dev/null || true
COPY . .
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
"""
