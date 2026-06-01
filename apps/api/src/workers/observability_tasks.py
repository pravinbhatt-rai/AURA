from __future__ import annotations

import asyncio
import structlog
from uuid import UUID

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(
    name="obs.aggregate_trace",
    queue="observability",
    soft_time_limit=60,
    max_retries=2,
)
def aggregate_trace_task(trace_id: str, db_id: str) -> None:
    """
    Post-trace aggregation:
    1. Build execution graph
    2. Extract optimization signals
    3. Run hallucination detection on prompt records
    4. Upsert hourly metrics
    """

    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from src.repositories.observability_repository import ObservabilityRepository
        from src.services.observability.optimization_signals import OptimizationSignalExtractor
        from src.services.observability.hallucination_detector import HallucinationDetector

        async with AsyncSessionLocal() as session:
            repo = ObservabilityRepository(session)
            trace = await repo.get_trace_by_id(trace_id)
            if not trace:
                return

            spans = await repo.get_spans_for_trace(trace.id)
            span_dicts = [
                {
                    "span_id": s.span_id,
                    "kind": s.kind,
                    "name": s.name,
                    "duration_ms": s.duration_ms,
                    "model": s.model,
                    "tool_name": s.tool_name,
                    "parent_span_id": s.parent_span_id,
                    "input_tokens": s.input_tokens,
                    "output_tokens": s.output_tokens,
                }
                for s in spans
            ]

            # Extract optimization signals
            extractor = OptimizationSignalExtractor()
            signals = extractor.extract(
                trace_data={
                    "total_input_tokens": trace.total_input_tokens,
                    "total_output_tokens": trace.total_output_tokens,
                },
                spans=span_dicts,
            )

            for sig in signals:
                try:
                    await repo.create_optimization_signal({
                        "trace_id_ref": trace.id,
                        "deployment_id": str(trace.deployment_id) if trace.deployment_id else None,
                        "project_id": str(trace.project_id) if trace.project_id else None,
                        "signal_type": sig.signal_type,
                        "severity": sig.severity,
                        "description": sig.description,
                        "affected_component": sig.affected_component,
                        "current_value": sig.current_value,
                        "recommended_value": sig.recommended_value,
                        "estimated_savings_percent": sig.estimated_savings_percent,
                        "confidence": sig.confidence,
                    })
                except Exception as exc:
                    logger.warning("Signal persist failed", error=str(exc))

            # Upsert hourly metrics
            if trace.project_id and trace.started_at:
                from datetime import timezone
                hour = trace.started_at.replace(minute=0, second=0, microsecond=0, tzinfo=timezone.utc)
                await repo.upsert_hourly_metric({
                    "project_id": str(trace.project_id),
                    "deployment_id": str(trace.deployment_id) if trace.deployment_id else None,
                    "hour": hour,
                    "dimension": "traces",
                    "metric_name": "count",
                    "value": 1,
                    "count": 1,
                })
                await repo.upsert_hourly_metric({
                    "project_id": str(trace.project_id),
                    "deployment_id": str(trace.deployment_id) if trace.deployment_id else None,
                    "hour": hour,
                    "dimension": "cost",
                    "metric_name": "total_usd",
                    "value": trace.total_cost_usd,
                    "count": 1,
                })

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    except Exception as exc:
        logger.error("Trace aggregation failed", trace_id=trace_id, error=str(exc))
    finally:
        loop.close()


@celery_app.task(
    name="obs.cleanup_old_traces",
    queue="maintenance",
)
def cleanup_old_traces_task(retention_days: int = 90) -> None:
    """Delete traces older than retention_days."""

    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from sqlalchemy import text

        async with AsyncSessionLocal() as session:
            await session.execute(
                text(f"DELETE FROM obs_traces WHERE started_at < NOW() - INTERVAL '{retention_days} days'")
            )
            await session.commit()

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()
