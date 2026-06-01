"""
Autoscaling Engine — rule-based scaling for Phase A.

Evaluates metrics and decides scale direction.
Designed to be called on a schedule (every 60s via Celery beat).

Phase A: Docker container count scaling
Phase B: Kubernetes HPA integration
Phase C: Custom metrics + ML-based scaling
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


class AutoscalingService:

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def evaluate(self, deployment_id: uuid.UUID) -> dict:
        """
        Evaluate autoscaling policy for a deployment.
        Returns scaling decision.
        """
        from src.modules.cloud.models import (
            CloudDeployment, CloudAutoscaling, CloudMetric, CloudReplica
        )

        dep = await self._session.get(CloudDeployment, deployment_id)
        if not dep or dep.status != "running":
            return {"direction": "stable", "reason": "not_running"}

        # Get scaling policy
        stmt = select(CloudAutoscaling).where(CloudAutoscaling.deployment_id == deployment_id)
        policy = (await self._session.execute(stmt)).scalar_one_or_none()
        if not policy or not policy.enabled:
            return {"direction": "stable", "reason": "autoscaling_disabled"}

        # Cooldown check
        if policy.last_scale_event_at:
            elapsed = (datetime.now(timezone.utc) - policy.last_scale_event_at).total_seconds()
            if elapsed < policy.cooldown_seconds:
                return {"direction": "stable", "reason": f"cooldown ({int(elapsed)}s remaining)"}

        # Get recent metrics (last 2 minutes)
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=2)
        stmt2 = select(CloudMetric).where(
            CloudMetric.deployment_id == deployment_id,
            CloudMetric.recorded_at >= cutoff,
        )
        metrics = (await self._session.execute(stmt2)).scalars().all()

        avg_cpu = self._avg_metric(metrics, "cpu_pct")
        avg_mem = self._avg_metric(metrics, "memory_mb")

        current_replicas = dep.replicas_desired
        min_r = dep.min_replicas
        max_r = dep.max_replicas

        direction = "stable"
        reason = "metrics_normal"
        target_replicas = current_replicas

        # Scale UP conditions
        if avg_cpu is not None and avg_cpu > policy.cpu_target_pct:
            direction = "scale_up"
            reason = f"CPU at {avg_cpu:.1f}% (threshold: {policy.cpu_target_pct}%)"
            target_replicas = min(max_r, current_replicas + 1)

        elif avg_mem is not None:
            mem_limit_mb = dep.memory_limit_mb
            if mem_limit_mb > 0 and (avg_mem / mem_limit_mb * 100) > policy.memory_target_pct:
                direction = "scale_up"
                reason = f"Memory at {avg_mem:.0f}MB (threshold: {policy.memory_target_pct}%)"
                target_replicas = min(max_r, current_replicas + 1)

        # Scale DOWN conditions
        elif avg_cpu is not None and avg_cpu < (policy.cpu_target_pct * 0.3) and current_replicas > max(min_r, 1):
            direction = "scale_down"
            reason = f"CPU at {avg_cpu:.1f}% (underutilised)"
            target_replicas = max(min_r, current_replicas - 1)

        # Scale to zero check
        if policy.scale_to_zero and current_replicas > 0:
            idle_cutoff = datetime.now(timezone.utc) - timedelta(seconds=policy.idle_timeout_seconds)
            if dep.last_healthy_at and dep.last_healthy_at < idle_cutoff:
                direction = "scale_to_zero"
                reason = f"Idle for >{policy.idle_timeout_seconds//60}min"
                target_replicas = 0

        result = {
            "direction": direction,
            "reason": reason,
            "current_replicas": current_replicas,
            "target_replicas": target_replicas,
            "avg_cpu_pct": avg_cpu,
        }

        if direction != "stable" and target_replicas != current_replicas:
            await self._apply_scale(dep, policy, target_replicas, direction, reason)

        return result

    async def evaluate_all_deployments(self, project_id: uuid.UUID) -> list[dict]:
        """Evaluate all running deployments in a project."""
        from src.modules.cloud.models import CloudDeployment
        stmt = select(CloudDeployment).where(
            CloudDeployment.project_id == project_id,
            CloudDeployment.status.in_(["running"]),
        )
        deployments = (await self._session.execute(stmt)).scalars().all()
        results = []
        for dep in deployments:
            result = await self.evaluate(dep.id)
            result["deployment_id"] = str(dep.id)
            results.append(result)
        return results

    async def _apply_scale(
        self,
        dep,
        policy,
        target_replicas: int,
        direction: str,
        reason: str,
    ) -> None:
        from src.modules.cloud.models import CloudEvent

        dep.replicas_desired = target_replicas
        policy.last_scale_event_at = datetime.now(timezone.utc)
        policy.last_direction = direction

        ev = CloudEvent(
            deployment_id=dep.id,
            event_type="autoscale",
            severity="info",
            message=f"Autoscaled {direction} to {target_replicas} replicas — {reason}",
            payload={"direction": direction, "target": target_replicas, "reason": reason},
        )
        self._session.add(ev)
        await self._session.flush()

        logger.info(
            "Autoscale applied",
            deployment_id=str(dep.id),
            direction=direction,
            target=target_replicas,
            reason=reason,
        )

    def _avg_metric(self, metrics: list, name: str) -> Optional[float]:
        vals = [m.value for m in metrics if m.metric_name == name]
        return sum(vals) / len(vals) if vals else None
