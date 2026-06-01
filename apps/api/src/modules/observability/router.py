from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.observability.models import SpanStatus
from src.modules.observability.schemas import (
    CostSummaryResponse,
    ExecutionGraphResponse,
    HallucinationSummaryResponse,
    OTLPSpanBatch,
    SpanIngestRequest,
    SpanResponse,
    TokenSummaryResponse,
    TraceIngestRequest,
    TraceListResponse,
)
from src.modules.users.models import User
from src.repositories.observability_repository import ObservabilityRepository

logger = structlog.get_logger(__name__)

ingest_router = APIRouter(prefix="/obs/ingest", tags=["Observability"])
query_router = APIRouter(prefix="/obs", tags=["Observability"])


# ── Helpers ────────────────────────────────────────────────────────────────────


def _parse_period(period: str) -> datetime:
    """Return the start datetime for a given period string."""
    now = datetime.now(tz=timezone.utc)
    delta_map = {
        "1h": timedelta(hours=1),
        "24h": timedelta(hours=24),
        "7d": timedelta(days=7),
        "30d": timedelta(days=30),
    }
    delta = delta_map.get(period, timedelta(hours=24))
    return now - delta


# ── Ingestion ──────────────────────────────────────────────────────────────────


@ingest_router.post(
    "/trace",
    status_code=status.HTTP_201_CREATED,
    summary="Create a new trace",
)
async def ingest_trace(
    data: TraceIngestRequest,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Create a new trace record. Returns a trace_id for subsequent span ingestion."""
    repo = ObservabilityRepository(session)
    hex_trace_id = uuid.uuid4().hex
    trace = await repo.create_trace(
        {
            "agent_name": data.agent_name,
            "framework": data.framework,
            "deployment_id": data.deployment_id,
            "repository_id": data.repository_id,
            "project_id": data.project_id,
            "user_id": data.user_id,
            "tags": data.tags,
            "input_preview": data.input_preview,
            "trace_id": hex_trace_id,
            "status": SpanStatus.running,
        }
    )
    await session.commit()
    return {"trace_id": trace.trace_id}


@ingest_router.post(
    "/span",
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a single span",
)
async def ingest_span(
    data: SpanIngestRequest,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Ingest a single span and queue async aggregation."""
    repo = ObservabilityRepository(session)
    trace = await repo.get_trace_by_id(data.trace_id)
    if trace is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Trace '{data.trace_id}' not found")

    duration_ms: Optional[float] = None
    if data.ended_at is not None:
        duration_ms = (data.ended_at - data.started_at).total_seconds() * 1000

    span = await repo.create_span(
        {
            "trace_id_ref": trace.id,
            "span_id": data.span_id,
            "parent_span_id": data.parent_span_id,
            "name": data.name,
            "kind": data.kind,
            "status": data.status,
            "started_at": data.started_at,
            "ended_at": data.ended_at,
            "duration_ms": duration_ms,
            "input_tokens": data.input_tokens,
            "output_tokens": data.output_tokens,
            "cost_usd": data.cost_usd,
            "model": data.model,
            "tool_name": data.tool_name,
            "error_message": data.error_message,
            "attributes": data.attributes,
            "events": data.events,
        }
    )
    await session.commit()

    # Queue aggregation task (fire-and-forget)
    try:
        from src.workers.celery_app import celery_app
        celery_app.send_task(
            "observability.aggregate_span",
            args=[str(trace.id)],
            queue="default",
        )
    except Exception:
        pass  # Non-critical; aggregation can be retried

    return {"span_id": span.span_id}


@ingest_router.post(
    "/batch",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Batch ingest spans",
)
async def ingest_batch(
    spans: list[SpanIngestRequest],
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Batch ingest up to 100 spans. Returns count of accepted spans."""
    if len(spans) > 100:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="Maximum 100 spans per batch")

    repo = ObservabilityRepository(session)

    # Group by trace_id to avoid repeated lookups
    trace_ids = {s.trace_id for s in spans}
    trace_map: dict[str, object] = {}
    for tid in trace_ids:
        trace = await repo.get_trace_by_id(tid)
        if trace is not None:
            trace_map[tid] = trace

    span_dicts = []
    for data in spans:
        trace = trace_map.get(data.trace_id)
        if trace is None:
            continue
        duration_ms: Optional[float] = None
        if data.ended_at is not None:
            duration_ms = (data.ended_at - data.started_at).total_seconds() * 1000
        span_dicts.append(
            {
                "trace_id_ref": trace.id,  # type: ignore[attr-defined]
                "span_id": data.span_id,
                "parent_span_id": data.parent_span_id,
                "name": data.name,
                "kind": data.kind,
                "status": data.status,
                "started_at": data.started_at,
                "ended_at": data.ended_at,
                "duration_ms": duration_ms,
                "input_tokens": data.input_tokens,
                "output_tokens": data.output_tokens,
                "cost_usd": data.cost_usd,
                "model": data.model,
                "tool_name": data.tool_name,
                "error_message": data.error_message,
                "attributes": data.attributes,
                "events": data.events,
            }
        )

    accepted = await repo.bulk_create_spans(span_dicts)
    await session.commit()
    return {"accepted": accepted}


@ingest_router.post(
    "/v1/traces",
    status_code=status.HTTP_200_OK,
    summary="OTLP-compatible batch ingest",
)
async def ingest_otlp(
    batch: OTLPSpanBatch,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """
    OTLP-compatible endpoint (accepts raw OTLP JSON).
    Parses resource_spans and stores each span record.
    """
    repo = ObservabilityRepository(session)
    accepted = 0

    for resource_span in batch.resource_spans:
        scope_spans = resource_span.get("scopeSpans") or resource_span.get("scope_spans", [])
        for scope in scope_spans:
            for raw_span in scope.get("spans", []):
                otlp_trace_id: str = raw_span.get("traceId", uuid.uuid4().hex)
                otlp_span_id: str = raw_span.get("spanId", uuid.uuid4().hex)

                trace = await repo.get_trace_by_id(otlp_trace_id)
                if trace is None:
                    # Auto-create a minimal trace for OTLP ingestion
                    trace = await repo.create_trace(
                        {
                            "agent_name": "otlp-agent",
                            "trace_id": otlp_trace_id,
                            "status": SpanStatus.running,
                            "tags": {},
                        }
                    )

                attrs = {
                    a["key"]: a.get("value", {})
                    for a in raw_span.get("attributes", [])
                }
                started_ns = int(raw_span.get("startTimeUnixNano", 0))
                ended_ns = int(raw_span.get("endTimeUnixNano", 0))
                started_at = datetime.fromtimestamp(
                    started_ns / 1e9, tz=timezone.utc
                ) if started_ns else datetime.now(tz=timezone.utc)
                ended_at = datetime.fromtimestamp(
                    ended_ns / 1e9, tz=timezone.utc
                ) if ended_ns else None
                duration_ms = (ended_ns - started_ns) / 1e6 if ended_ns and started_ns else None

                await repo.create_span(
                    {
                        "trace_id_ref": trace.id,  # type: ignore[attr-defined]
                        "span_id": otlp_span_id,
                        "parent_span_id": raw_span.get("parentSpanId"),
                        "name": raw_span.get("name", "unknown"),
                        "kind": SpanStatus.running,  # mapped below if present
                        "status": SpanStatus.running,
                        "started_at": started_at,
                        "ended_at": ended_at,
                        "duration_ms": duration_ms,
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "cost_usd": 0.0,
                        "attributes": attrs,
                        "events": raw_span.get("events", []),
                    }
                )
                accepted += 1

    await session.commit()
    return {"accepted": accepted}


@ingest_router.post(
    "/trace/{trace_id}/finish",
    status_code=status.HTTP_200_OK,
    summary="Mark a trace as complete",
)
async def finish_trace(
    trace_id: str,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Mark a trace as complete and trigger aggregation."""
    repo = ObservabilityRepository(session)
    trace = await repo.get_trace_by_id(trace_id)
    if trace is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found")

    ended_at = datetime.now(tz=timezone.utc)
    duration_ms = (
        (ended_at - trace.started_at).total_seconds() * 1000  # type: ignore[attr-defined]
    )

    await repo.finish_trace(
        trace_id,
        SpanStatus.success,
        {"ended_at": ended_at, "duration_ms": duration_ms},
    )
    await session.commit()
    return {"status": "finished", "trace_id": trace_id}


# ── Traces ─────────────────────────────────────────────────────────────────────


@query_router.get(
    "/traces",
    response_model=list[TraceListResponse],
    summary="List traces",
)
async def list_traces(
    project_id: Optional[uuid.UUID] = Query(None),
    deployment_id: Optional[uuid.UUID] = Query(None),
    status: Optional[SpanStatus] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> list[TraceListResponse]:
    """List traces ordered by started_at DESC."""
    repo = ObservabilityRepository(session)
    traces = await repo.list_traces(project_id, deployment_id, status, limit, offset)
    return [TraceListResponse.model_validate(t) for t in traces]


@query_router.get(
    "/traces/{trace_id}",
    response_model=TraceListResponse,
    summary="Get trace detail",
)
async def get_trace(
    trace_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> TraceListResponse:
    from fastapi import HTTPException
    repo = ObservabilityRepository(session)
    trace = await repo.get_trace_by_id(trace_id)
    if trace is None:
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found")
    return TraceListResponse.model_validate(trace)


@query_router.get(
    "/traces/{trace_id}/spans",
    response_model=list[SpanResponse],
    summary="Get spans for a trace",
)
async def get_spans(
    trace_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> list[SpanResponse]:
    """All spans for a trace, ordered by started_at."""
    from fastapi import HTTPException
    repo = ObservabilityRepository(session)
    trace = await repo.get_trace_by_id(trace_id)
    if trace is None:
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found")
    spans = await repo.get_spans_for_trace(trace.id)  # type: ignore[attr-defined]
    return [SpanResponse.model_validate(s) for s in spans]


@query_router.get(
    "/traces/{trace_id}/graph",
    response_model=ExecutionGraphResponse,
    summary="Get execution graph for a trace",
)
async def get_graph(
    trace_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> ExecutionGraphResponse:
    """Execution graph with bottleneck detection."""
    from fastapi import HTTPException
    repo = ObservabilityRepository(session)
    trace = await repo.get_trace_by_id(trace_id)
    if trace is None:
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found")
    nodes, edges = await repo.get_graph_for_trace(trace.id)  # type: ignore[attr-defined]

    # Detect bottleneck: span with highest duration_ms
    bottleneck_span_id: Optional[str] = None
    if nodes:
        top = max(nodes, key=lambda n: n.get("duration_ms") or 0)
        bottleneck_span_id = top.get("span_id")

    total_duration_ms: Optional[float] = trace.duration_ms  # type: ignore[attr-defined]

    return ExecutionGraphResponse(
        trace_id=trace_id,
        nodes=nodes,
        edges=edges,
        total_duration_ms=total_duration_ms,
        bottleneck_span_id=bottleneck_span_id,
    )


@query_router.get(
    "/traces/{trace_id}/replay",
    summary="Get ordered span sequence for replay",
)
async def get_replay(
    trace_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Returns ordered span sequence for replay visualization."""
    from fastapi import HTTPException
    repo = ObservabilityRepository(session)
    trace = await repo.get_trace_by_id(trace_id)
    if trace is None:
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found")
    spans = await repo.get_spans_for_trace(trace.id)  # type: ignore[attr-defined]
    return {
        "trace_id": trace_id,
        "spans": [SpanResponse.model_validate(s).model_dump() for s in spans],
    }


# ── Dashboard APIs ─────────────────────────────────────────────────────────────


@query_router.get(
    "/dashboard/cost",
    response_model=CostSummaryResponse,
    summary="Cost summary",
)
async def dashboard_cost(
    project_id: Optional[uuid.UUID] = Query(None),
    period: str = Query("24h"),
    deployment_id: Optional[uuid.UUID] = Query(None),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> CostSummaryResponse:
    repo = ObservabilityRepository(session)
    since = _parse_period(period)
    data = await repo.get_cost_summary(project_id, deployment_id, since)
    return CostSummaryResponse(
        period=period,
        total_cost_usd=data.get("total_cost_usd", 0.0),
        cost_by_model=data.get("cost_by_model", {}),
        cost_by_deployment=data.get("cost_by_deployment", {}),
        avg_cost_per_request=data.get("avg_cost_per_request", 0.0),
        trend_percent=data.get("trend_percent", 0.0),
    )


@query_router.get(
    "/dashboard/tokens",
    response_model=TokenSummaryResponse,
    summary="Token summary",
)
async def dashboard_tokens(
    project_id: Optional[uuid.UUID] = Query(None),
    period: str = Query("24h"),
    deployment_id: Optional[uuid.UUID] = Query(None),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> TokenSummaryResponse:
    repo = ObservabilityRepository(session)
    since = _parse_period(period)
    data = await repo.get_token_summary(project_id, deployment_id, since)
    return TokenSummaryResponse(
        period=period,
        total_tokens=data.get("total_tokens", 0),
        input_tokens=data.get("input_tokens", 0),
        output_tokens=data.get("output_tokens", 0),
        cached_tokens=data.get("cached_tokens", 0),
        token_by_model=data.get("token_by_model", {}),
        avg_tokens_per_request=data.get("avg_tokens_per_request", 0.0),
    )


@query_router.get(
    "/dashboard/hallucinations",
    response_model=HallucinationSummaryResponse,
    summary="Hallucination summary",
)
async def dashboard_hallucinations(
    project_id: Optional[uuid.UUID] = Query(None),
    period: str = Query("24h"),
    deployment_id: Optional[uuid.UUID] = Query(None),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> HallucinationSummaryResponse:
    repo = ObservabilityRepository(session)
    since = _parse_period(period)
    data = await repo.get_hallucination_summary(project_id, since)
    return HallucinationSummaryResponse(
        period=period,
        total_incidents=data.get("total_incidents", 0),
        by_severity=data.get("by_severity", {}),
        by_model=data.get("by_model", {}),
        overall_rate=data.get("overall_rate", 0.0),
        trend_percent=data.get("trend_percent", 0.0),
    )


@query_router.get(
    "/dashboard/errors",
    summary="Error stats",
)
async def dashboard_errors(
    project_id: Optional[uuid.UUID] = Query(None),
    period: str = Query("24h"),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    repo = ObservabilityRepository(session)
    since = _parse_period(period)
    return await repo.get_error_stats(project_id, since)


@query_router.get(
    "/dashboard/models",
    summary="Per-model stats",
)
async def dashboard_models(
    project_id: Optional[uuid.UUID] = Query(None),
    period: str = Query("24h"),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    repo = ObservabilityRepository(session)
    since = _parse_period(period)
    stats = await repo.get_model_stats(project_id, since)
    return {"models": stats}


@query_router.get(
    "/dashboard/tools",
    summary="Per-tool stats",
)
async def dashboard_tools(
    project_id: Optional[uuid.UUID] = Query(None),
    period: str = Query("24h"),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    repo = ObservabilityRepository(session)
    since = _parse_period(period)
    stats = await repo.get_tool_stats(project_id, since)
    return {"tools": stats}


@query_router.get(
    "/dashboard/prompts",
    summary="Prompt stats",
)
async def dashboard_prompts(
    project_id: Optional[uuid.UUID] = Query(None),
    period: str = Query("24h"),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Top prompts by cost, hallucination rate, and latency."""
    from sqlalchemy import func, select
    from src.modules.observability.models import ObsPromptRecord, ObsTrace

    since = _parse_period(period)
    result = await session.execute(
        select(
            ObsPromptRecord.prompt_hash,
            ObsPromptRecord.model,
            ObsPromptRecord.prompt_template_id,
            func.count().label("call_count"),
            func.sum(ObsPromptRecord.cost_usd).label("total_cost"),
            func.avg(ObsPromptRecord.latency_ms).label("avg_latency_ms"),
            func.avg(ObsPromptRecord.hallucination_score).label("avg_hallucination_score"),
        )
        .join(ObsTrace, ObsPromptRecord.trace_id_ref == ObsTrace.id)
        .where(ObsTrace.project_id == project_id)
        .where(ObsPromptRecord.created_at >= since)
        .group_by(
            ObsPromptRecord.prompt_hash,
            ObsPromptRecord.model,
            ObsPromptRecord.prompt_template_id,
        )
        .order_by(func.sum(ObsPromptRecord.cost_usd).desc())
        .limit(50)
    )
    rows = result.all()
    return {
        "prompts": [
            {
                "prompt_hash": r.prompt_hash,
                "model": r.model,
                "template_id": r.prompt_template_id,
                "call_count": r.call_count,
                "total_cost_usd": float(r.total_cost or 0),
                "avg_latency_ms": float(r.avg_latency_ms or 0),
                "avg_hallucination_score": float(r.avg_hallucination_score or 0),
            }
            for r in rows
        ]
    }


@query_router.get(
    "/dashboard/overview",
    summary="All key metrics overview (cached 60s)",
)
async def dashboard_overview(
    project_id: Optional[uuid.UUID] = Query(None),
    period: str = Query("24h"),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """All key metrics in one call."""
    repo = ObservabilityRepository(session)
    since = _parse_period(period)
    return await repo.get_overview(project_id, since)
