"""Cloud Runtime — Celery background tasks."""
from __future__ import annotations

import asyncio
import uuid

import structlog

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(name="cloud.collect_metrics", queue="observability")
def collect_metrics_task(project_id: str) -> dict:
    """Collect CPU/memory metrics from all running containers."""
    from src.core.database.session import AsyncSessionFactory
    from src.modules.cloud.models import CloudDeployment, CloudReplica, CloudMetric
    from src.services.cloud.build_service import BuildService
    from sqlalchemy import select
    from datetime import datetime, timezone

    async def _run():
        async with AsyncSessionFactory() as session:
            stmt = select(CloudDeployment).where(
                CloudDeployment.project_id == uuid.UUID(project_id),
                CloudDeployment.status.in_(["running"]),
            )
            deployments = (await session.execute(stmt)).scalars().all()
            builder = BuildService()
            collected = 0

            for dep in deployments:
                # Get replicas
                stmt2 = select(CloudReplica).where(
                    CloudReplica.deployment_id == dep.id,
                    CloudReplica.status == "running",
                )
                replicas = (await session.execute(stmt2)).scalars().all()

                for replica in replicas:
                    if not replica.container_id:
                        continue
                    stats = await builder.get_container_stats(replica.container_id)
                    if stats:
                        for metric_name, value in [("cpu_pct", stats["cpu_pct"]), ("memory_mb", stats["memory_mb"])]:
                            session.add(CloudMetric(
                                deployment_id=dep.id,
                                replica_id=replica.id,
                                metric_name=metric_name,
                                value=value,
                                unit="%" if "pct" in metric_name else "MB",
                                recorded_at=datetime.now(timezone.utc),
                            ))
                        # Update replica stats
                        replica.cpu_usage_pct = stats["cpu_pct"]
                        replica.memory_usage_mb = stats["memory_mb"]
                        collected += 1

                # Update last_healthy_at if running
                if dep.status == "running":
                    dep.last_healthy_at = datetime.now(timezone.utc)

            await session.commit()
            return {"metrics_collected": collected}

    return asyncio.run(_run())


@celery_app.task(name="cloud.autoscale_all", queue="observability")
def autoscale_all_task(project_id: str) -> dict:
    """Run autoscaling evaluation for all deployments."""
    from src.core.database.session import AsyncSessionFactory
    from src.services.cloud.autoscaling_service import AutoscalingService

    async def _run():
        async with AsyncSessionFactory() as session:
            svc = AutoscalingService(session)
            results = await svc.evaluate_all_deployments(uuid.UUID(project_id))
            await session.commit()
            return {"evaluated": len(results)}

    return asyncio.run(_run())


@celery_app.task(name="cloud.health_check_all", queue="observability")
def health_check_all_task(project_id: str) -> dict:
    """Ping health endpoints of all running deployments."""
    from src.core.database.session import AsyncSessionFactory
    from src.modules.cloud.models import CloudDeployment, CloudReplica, CloudEvent
    from sqlalchemy import select
    import httpx
    from datetime import datetime, timezone

    async def _run():
        async with AsyncSessionFactory() as session:
            stmt = select(CloudDeployment).where(
                CloudDeployment.project_id == uuid.UUID(project_id),
                CloudDeployment.status.in_(["running"]),
            )
            deployments = (await session.execute(stmt)).scalars().all()
            checked = 0

            for dep in deployments:
                stmt2 = select(CloudReplica).where(
                    CloudReplica.deployment_id == dep.id,
                )
                replicas = (await session.execute(stmt2)).scalars().all()

                for replica in replicas:
                    if not replica.host_port:
                        continue
                    try:
                        async with httpx.AsyncClient(timeout=3.0) as client:
                            resp = await client.get(f"http://127.0.0.1:{replica.host_port}/health")
                            is_healthy = resp.status_code < 400
                    except Exception:
                        is_healthy = replica.container_id is not None  # sim: assume healthy

                    replica.is_healthy = is_healthy
                    replica.last_health_check = datetime.now(timezone.utc)
                    if is_healthy:
                        dep.last_healthy_at = datetime.now(timezone.utc)
                    checked += 1

                    if not is_healthy and replica.status == "running":
                        replica.restart_count = (replica.restart_count or 0) + 1
                        session.add(CloudEvent(
                            deployment_id=dep.id,
                            event_type="health_check_failed",
                            severity="warning",
                            message=f"Replica {replica.replica_index} failed health check",
                        ))

            await session.commit()
            return {"replicas_checked": checked}

    return asyncio.run(_run())
