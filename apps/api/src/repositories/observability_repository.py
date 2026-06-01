from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.observability.models import (
    ObsErrorEvent,
    ObsExecutionGraphEdge,
    ObsExecutionGraphNode,
    ObsHallucinationEvent,
    ObsMemoryRetrieval,
    ObsMetricsHourly,
    ObsModelInvocation,
    ObsOptimizationSignal,
    ObsPromptRecord,
    ObsSpan,
    ObsTokenRecord,
    ObsToolExecution,
    ObsTrace,
    SpanStatus,
)


class ObservabilityRepository:
    """
    Repository for observability data.

    Not inheriting BaseRepository — query patterns differ significantly
    from standard CRUD (time-series aggregations, batch writes, etc.).
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ── Writes (hot path) ──────────────────────────────────────────────────────

    async def create_trace(self, data: dict) -> ObsTrace:
        trace = ObsTrace(**data)
        self.session.add(trace)
        await self.session.flush()
        await self.session.refresh(trace)
        return trace

    async def create_span(self, data: dict) -> ObsSpan:
        span = ObsSpan(**data)
        self.session.add(span)
        await self.session.flush()
        await self.session.refresh(span)
        return span

    async def create_prompt_record(self, data: dict) -> ObsPromptRecord:
        record = ObsPromptRecord(**data)
        self.session.add(record)
        await self.session.flush()
        await self.session.refresh(record)
        return record

    async def create_model_invocation(self, data: dict) -> ObsModelInvocation:
        invocation = ObsModelInvocation(**data)
        self.session.add(invocation)
        await self.session.flush()
        await self.session.refresh(invocation)
        return invocation

    async def create_tool_execution(self, data: dict) -> ObsToolExecution:
        execution = ObsToolExecution(**data)
        self.session.add(execution)
        await self.session.flush()
        await self.session.refresh(execution)
        return execution

    async def create_memory_retrieval(self, data: dict) -> ObsMemoryRetrieval:
        retrieval = ObsMemoryRetrieval(**data)
        self.session.add(retrieval)
        await self.session.flush()
        await self.session.refresh(retrieval)
        return retrieval

    async def create_hallucination_event(self, data: dict) -> ObsHallucinationEvent:
        event = ObsHallucinationEvent(**data)
        self.session.add(event)
        await self.session.flush()
        await self.session.refresh(event)
        return event

    async def create_error_event(self, data: dict) -> ObsErrorEvent:
        event = ObsErrorEvent(**data)
        self.session.add(event)
        await self.session.flush()
        await self.session.refresh(event)
        return event

    async def create_optimization_signal(self, data: dict) -> ObsOptimizationSignal:
        signal = ObsOptimizationSignal(**data)
        self.session.add(signal)
        await self.session.flush()
        await self.session.refresh(signal)
        return signal

    async def bulk_create_spans(self, spans: list[dict]) -> int:
        """Insert spans in bulk. Returns count of inserted rows."""
        if not spans:
            return 0
        objects = [ObsSpan(**s) for s in spans]
        self.session.add_all(objects)
        await self.session.flush()
        return len(objects)

    async def finish_trace(
        self,
        trace_id: str,
        status: SpanStatus,
        aggregates: dict,
    ) -> None:
        """Mark a trace complete and update aggregate counters."""
        payload = {"status": status, **aggregates}
        await self.session.execute(
            update(ObsTrace).where(ObsTrace.trace_id == trace_id).values(**payload)
        )

    # ── Reads ─────────────────────────────────────────────────────────────────

    async def get_trace_by_id(self, trace_id: str) -> Optional[ObsTrace]:
        result = await self.session.execute(
            select(ObsTrace).where(ObsTrace.trace_id == trace_id)
        )
        return result.scalar_one_or_none()

    async def list_traces(
        self,
        project_id: uuid.UUID,
        deployment_id: Optional[uuid.UUID],
        status: Optional[SpanStatus],
        limit: int,
        offset: int,
    ) -> list[ObsTrace]:
        q = select(ObsTrace).where(ObsTrace.project_id == project_id)
        if deployment_id is not None:
            q = q.where(ObsTrace.deployment_id == deployment_id)
        if status is not None:
            q = q.where(ObsTrace.status == status)
        q = q.order_by(ObsTrace.started_at.desc()).limit(limit).offset(offset)
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def get_spans_for_trace(self, trace_db_id: uuid.UUID) -> list[ObsSpan]:
        result = await self.session.execute(
            select(ObsSpan)
            .where(ObsSpan.trace_id_ref == trace_db_id)
            .order_by(ObsSpan.started_at)
        )
        return list(result.scalars().all())

    async def get_graph_for_trace(
        self, trace_db_id: uuid.UUID
    ) -> tuple[list[dict], list[dict]]:
        nodes_result = await self.session.execute(
            select(ObsExecutionGraphNode)
            .where(ObsExecutionGraphNode.trace_id_ref == trace_db_id)
            .order_by(ObsExecutionGraphNode.sequence_order)
        )
        nodes = [
            {
                "id": str(n.id),
                "span_id": n.span_id,
                "node_type": n.node_type,
                "label": n.label,
                "sequence_order": n.sequence_order,
                "started_at": n.started_at.isoformat() if n.started_at else None,
                "duration_ms": n.duration_ms,
                "status": n.status,
            }
            for n in nodes_result.scalars().all()
        ]

        edges_result = await self.session.execute(
            select(ObsExecutionGraphEdge).where(
                ObsExecutionGraphEdge.trace_id_ref == trace_db_id
            )
        )
        edges = [
            {
                "id": str(e.id),
                "source": e.source_span_id,
                "target": e.target_span_id,
                "edge_type": e.edge_type,
                "latency_contribution_ms": e.latency_contribution_ms,
            }
            for e in edges_result.scalars().all()
        ]

        return nodes, edges

    async def get_cost_summary(
        self,
        project_id: uuid.UUID,
        deployment_id: Optional[uuid.UUID],
        since: datetime,
    ) -> dict:
        # Total cost and per-model breakdown from model invocations
        q = (
            select(
                ObsModelInvocation.model,
                func.sum(ObsModelInvocation.cost_usd).label("model_cost"),
                func.count().label("call_count"),
            )
            .join(ObsTrace, ObsModelInvocation.trace_id_ref == ObsTrace.id)
            .where(ObsTrace.project_id == project_id)
            .where(ObsModelInvocation.created_at >= since)
        )
        if deployment_id is not None:
            q = q.where(ObsTrace.deployment_id == deployment_id)
        q = q.group_by(ObsModelInvocation.model)

        result = await self.session.execute(q)
        rows = result.all()

        total_cost = sum(float(r.model_cost or 0) for r in rows)
        total_calls = sum(int(r.call_count or 0) for r in rows)
        cost_by_model = {r.model: float(r.model_cost or 0) for r in rows}
        avg_cost = total_cost / total_calls if total_calls > 0 else 0.0

        return {
            "total_cost_usd": total_cost,
            "cost_by_model": cost_by_model,
            "cost_by_deployment": {},  # Populated by hourly metrics in production
            "avg_cost_per_request": avg_cost,
            "trend_percent": 0.0,
        }

    async def get_token_summary(
        self,
        project_id: uuid.UUID,
        deployment_id: Optional[uuid.UUID],
        since: datetime,
    ) -> dict:
        q = (
            select(
                ObsTokenRecord.input_tokens,
                ObsTokenRecord.output_tokens,
                ObsTokenRecord.cached_tokens,
                ObsTokenRecord.total_tokens,
                ObsTokenRecord.model_breakdown,
            )
            .where(ObsTokenRecord.project_id == project_id)
            .where(ObsTokenRecord.created_at >= since)
        )
        if deployment_id is not None:
            q = q.where(ObsTokenRecord.deployment_id == deployment_id)

        result = await self.session.execute(q)
        rows = result.all()

        total_input = sum(int(r.input_tokens or 0) for r in rows)
        total_output = sum(int(r.output_tokens or 0) for r in rows)
        total_cached = sum(int(r.cached_tokens or 0) for r in rows)
        total_tokens = sum(int(r.total_tokens or 0) for r in rows)

        # Merge model_breakdown dicts
        token_by_model: dict[str, int] = {}
        for r in rows:
            for model, counts in (r.model_breakdown or {}).items():
                token_by_model[model] = token_by_model.get(model, 0) + int(
                    counts.get("total", 0) if isinstance(counts, dict) else counts
                )

        avg_tokens = total_tokens / len(rows) if rows else 0.0

        return {
            "total_tokens": total_tokens,
            "input_tokens": total_input,
            "output_tokens": total_output,
            "cached_tokens": total_cached,
            "token_by_model": token_by_model,
            "avg_tokens_per_request": avg_tokens,
        }

    async def get_hallucination_summary(
        self,
        project_id: uuid.UUID,
        since: datetime,
    ) -> dict:
        q = (
            select(
                ObsHallucinationEvent.severity,
                ObsHallucinationEvent.affected_model,
                func.count().label("cnt"),
            )
            .join(ObsTrace, ObsHallucinationEvent.trace_id_ref == ObsTrace.id)
            .where(ObsTrace.project_id == project_id)
            .where(ObsHallucinationEvent.created_at >= since)
            .group_by(ObsHallucinationEvent.severity, ObsHallucinationEvent.affected_model)
        )
        result = await self.session.execute(q)
        rows = result.all()

        total = sum(int(r.cnt) for r in rows)
        by_severity: dict[str, int] = {}
        by_model: dict[str, int] = {}
        for r in rows:
            by_severity[r.severity] = by_severity.get(r.severity, 0) + int(r.cnt)
            model_key = r.affected_model or "unknown"
            by_model[model_key] = by_model.get(model_key, 0) + int(r.cnt)

        # Compute rate against total traces in period
        traces_result = await self.session.execute(
            select(func.count())
            .select_from(ObsTrace)
            .where(ObsTrace.project_id == project_id)
            .where(ObsTrace.started_at >= since)
        )
        total_traces = traces_result.scalar_one() or 1
        rate = total / total_traces

        return {
            "total_incidents": total,
            "by_severity": by_severity,
            "by_model": by_model,
            "overall_rate": rate,
            "trend_percent": 0.0,
        }

    async def get_model_stats(
        self,
        project_id: uuid.UUID,
        since: datetime,
    ) -> list[dict]:
        q = (
            select(
                ObsModelInvocation.model,
                ObsModelInvocation.provider,
                func.count().label("call_count"),
                func.avg(ObsModelInvocation.latency_ms).label("avg_latency_ms"),
                func.sum(ObsModelInvocation.cost_usd).label("total_cost"),
                func.sum(
                    func.cast(~ObsModelInvocation.success, type_=None)
                ).label("error_count"),
            )
            .join(ObsTrace, ObsModelInvocation.trace_id_ref == ObsTrace.id)
            .where(ObsTrace.project_id == project_id)
            .where(ObsModelInvocation.created_at >= since)
            .group_by(ObsModelInvocation.model, ObsModelInvocation.provider)
            .order_by(func.sum(ObsModelInvocation.cost_usd).desc())
        )
        result = await self.session.execute(q)
        rows = result.all()
        return [
            {
                "model": r.model,
                "provider": r.provider,
                "call_count": int(r.call_count or 0),
                "avg_latency_ms": float(r.avg_latency_ms or 0),
                "total_cost_usd": float(r.total_cost or 0),
                "error_rate": (
                    float(r.error_count or 0) / int(r.call_count or 1)
                ),
            }
            for r in rows
        ]

    async def get_tool_stats(
        self,
        project_id: uuid.UUID,
        since: datetime,
    ) -> list[dict]:
        q = (
            select(
                ObsToolExecution.tool_name,
                ObsToolExecution.tool_type,
                func.count().label("call_count"),
                func.avg(ObsToolExecution.latency_ms).label("avg_latency_ms"),
                func.avg(
                    func.cast(ObsToolExecution.success, type_=None)
                ).label("success_rate"),
                func.avg(
                    func.cast(ObsToolExecution.timed_out, type_=None)
                ).label("timeout_rate"),
            )
            .join(ObsTrace, ObsToolExecution.trace_id_ref == ObsTrace.id)
            .where(ObsTrace.project_id == project_id)
            .where(ObsToolExecution.created_at >= since)
            .group_by(ObsToolExecution.tool_name, ObsToolExecution.tool_type)
            .order_by(func.count().desc())
        )
        result = await self.session.execute(q)
        rows = result.all()
        return [
            {
                "tool_name": r.tool_name,
                "tool_type": r.tool_type,
                "call_count": int(r.call_count or 0),
                "avg_latency_ms": float(r.avg_latency_ms or 0),
                "success_rate": float(r.success_rate or 0),
                "timeout_rate": float(r.timeout_rate or 0),
            }
            for r in rows
        ]

    async def get_error_stats(
        self,
        project_id: uuid.UUID,
        since: datetime,
    ) -> dict:
        q = (
            select(
                ObsErrorEvent.error_type,
                ObsErrorEvent.component,
                func.count().label("cnt"),
            )
            .join(ObsTrace, ObsErrorEvent.trace_id_ref == ObsTrace.id)
            .where(ObsTrace.project_id == project_id)
            .where(ObsErrorEvent.created_at >= since)
            .group_by(ObsErrorEvent.error_type, ObsErrorEvent.component)
            .order_by(func.count().desc())
        )
        result = await self.session.execute(q)
        rows = result.all()

        total = sum(int(r.cnt) for r in rows)
        by_type: dict[str, int] = {}
        by_component: dict[str, int] = {}
        for r in rows:
            by_type[r.error_type] = by_type.get(r.error_type, 0) + int(r.cnt)
            by_component[r.component] = by_component.get(r.component, 0) + int(r.cnt)

        traces_result = await self.session.execute(
            select(func.count())
            .select_from(ObsTrace)
            .where(ObsTrace.project_id == project_id)
            .where(ObsTrace.started_at >= since)
        )
        total_traces = traces_result.scalar_one() or 1

        return {
            "total_errors": total,
            "error_rate": total / total_traces,
            "by_type": by_type,
            "top_failing_components": dict(
                sorted(by_component.items(), key=lambda x: x[1], reverse=True)[:10]
            ),
        }

    async def get_overview(
        self,
        project_id: uuid.UUID,
        since: datetime,
    ) -> dict:
        """All key metrics in a single pass."""
        # Trace counts and status breakdown
        traces_result = await self.session.execute(
            select(ObsTrace.status, func.count().label("cnt"))
            .where(ObsTrace.project_id == project_id)
            .where(ObsTrace.started_at >= since)
            .group_by(ObsTrace.status)
        )
        trace_rows = traces_result.all()
        total_traces = sum(int(r.cnt) for r in trace_rows)
        by_status = {r.status: int(r.cnt) for r in trace_rows}

        # Cost and tokens
        agg_result = await self.session.execute(
            select(
                func.sum(ObsTrace.total_cost_usd).label("total_cost"),
                func.sum(ObsTrace.total_input_tokens).label("total_input"),
                func.sum(ObsTrace.total_output_tokens).label("total_output"),
                func.avg(ObsTrace.duration_ms).label("avg_duration"),
                func.sum(ObsTrace.total_tool_calls).label("total_tools"),
                func.sum(ObsTrace.total_model_calls).label("total_models"),
            )
            .where(ObsTrace.project_id == project_id)
            .where(ObsTrace.started_at >= since)
        )
        agg = agg_result.one()

        # Error count
        error_result = await self.session.execute(
            select(func.count())
            .select_from(ObsErrorEvent)
            .join(ObsTrace, ObsErrorEvent.trace_id_ref == ObsTrace.id)
            .where(ObsTrace.project_id == project_id)
            .where(ObsErrorEvent.created_at >= since)
        )
        total_errors = error_result.scalar_one() or 0

        return {
            "total_traces": total_traces,
            "by_status": by_status,
            "total_cost_usd": float(agg.total_cost or 0),
            "total_input_tokens": int(agg.total_input or 0),
            "total_output_tokens": int(agg.total_output or 0),
            "avg_duration_ms": float(agg.avg_duration or 0),
            "total_tool_calls": int(agg.total_tools or 0),
            "total_model_calls": int(agg.total_models or 0),
            "total_errors": total_errors,
            "error_rate": total_errors / total_traces if total_traces > 0 else 0.0,
        }

    async def upsert_hourly_metric(self, data: dict) -> None:
        """Insert or update an hourly metric bucket."""
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        stmt = pg_insert(ObsMetricsHourly).values(**data)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_obs_metrics_hourly",
            set_={
                "value": stmt.excluded.value,
                "count": stmt.excluded.count,
                "metadata": stmt.excluded.metadata_,
            },
        )
        await self.session.execute(stmt)
