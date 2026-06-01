"""
Ingestion Service — hot path for receiving telemetry events.

Design:
- Minimal processing on ingest (fast write path)
- Async aggregation via Celery
- Redis Streams as event bus for downstream consumers
- All writes go through ObservabilityRepository
"""
from __future__ import annotations

import secrets
import hashlib
import structlog
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

TRACE_ID_BYTES = 16  # 128-bit, OTel compatible
SPAN_ID_BYTES = 8    # 64-bit, OTel compatible


def generate_trace_id() -> str:
    return secrets.token_hex(TRACE_ID_BYTES)

def generate_span_id() -> str:
    return secrets.token_hex(SPAN_ID_BYTES)


class IngestionService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_trace(
        self,
        agent_name: str,
        framework: str | None = None,
        deployment_id: str | None = None,
        repository_id: str | None = None,
        project_id: str | None = None,
        user_id: str | None = None,
        tags: dict | None = None,
        input_preview: str | None = None,
    ) -> dict:
        """Create a new trace. Returns {trace_id, db_id}."""
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)

        trace_id = generate_trace_id()
        trace = await repo.create_trace({
            "trace_id": trace_id,
            "agent_name": agent_name,
            "framework": framework,
            "deployment_id": deployment_id,
            "repository_id": repository_id,
            "project_id": project_id,
            "user_id": user_id,
            "tags": tags or {},
            "input_preview": input_preview[:1000] if input_preview else None,
            "started_at": datetime.now(timezone.utc),
        })
        return {"trace_id": trace_id, "db_id": str(trace.id)}

    async def ingest_span(
        self,
        trace_id: str,
        span_data: dict,
    ) -> dict:
        """
        Ingest a single span. Minimal processing on hot path.
        span_data keys: span_id, parent_span_id, name, kind, started_at,
                        ended_at, status, attributes, events, model,
                        tool_name, input_tokens, output_tokens, cost_usd, error_message
        """
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)

        trace = await repo.get_trace_by_id(trace_id)
        if not trace:
            raise ValueError(f"Trace {trace_id} not found")

        span_id = span_data.get("span_id") or generate_span_id()

        # Auto-calculate cost if not provided but model is known
        cost_usd = span_data.get("cost_usd", 0.0)
        if not cost_usd and span_data.get("model"):
            cost_usd = self._estimate_cost(
                span_data["model"],
                span_data.get("input_tokens", 0),
                span_data.get("output_tokens", 0),
            )

        # Calculate duration if both timestamps present
        duration_ms = None
        started_at = span_data.get("started_at")
        ended_at = span_data.get("ended_at")
        if started_at and ended_at:
            if isinstance(started_at, str):
                started_at = datetime.fromisoformat(started_at)
            if isinstance(ended_at, str):
                ended_at = datetime.fromisoformat(ended_at)
            duration_ms = (ended_at - started_at).total_seconds() * 1000

        span = await repo.create_span({
            "trace_id_ref": trace.id,
            "span_id": span_id,
            "parent_span_id": span_data.get("parent_span_id"),
            "name": span_data.get("name", "unknown"),
            "kind": span_data.get("kind", "agent"),
            "status": span_data.get("status", "running"),
            "started_at": started_at or datetime.now(timezone.utc),
            "ended_at": ended_at,
            "duration_ms": duration_ms,
            "input_tokens": span_data.get("input_tokens", 0),
            "output_tokens": span_data.get("output_tokens", 0),
            "cost_usd": cost_usd,
            "model": span_data.get("model"),
            "tool_name": span_data.get("tool_name"),
            "error_message": span_data.get("error_message"),
            "attributes": span_data.get("attributes", {}),
            "events": span_data.get("events", []),
        })

        # Publish to Redis Streams for async consumers
        await self._publish_event("obs:spans", {
            "trace_id": trace_id,
            "span_id": span_id,
            "kind": span_data.get("kind", "agent"),
        })

        return {"span_id": span_id, "db_id": str(span.id)}

    async def ingest_batch(self, trace_id: str, spans: list[dict]) -> int:
        """Batch ingest up to 100 spans. Returns count accepted."""
        spans = spans[:100]  # hard cap
        accepted = 0
        for span_data in spans:
            try:
                await self.ingest_span(trace_id, span_data)
                accepted += 1
            except Exception as exc:
                logger.warning("Span ingest failed", span=span_data.get("span_id"), error=str(exc))
        return accepted

    async def finish_trace(self, trace_id: str, status: str = "success", output_preview: str | None = None) -> None:
        """Mark trace as complete and trigger async aggregation."""
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)

        trace = await repo.get_trace_by_id(trace_id)
        if not trace:
            return

        now = datetime.now(timezone.utc)
        duration_ms = None
        if trace.started_at:
            duration_ms = (now - trace.started_at).total_seconds() * 1000

        # Aggregate totals from spans
        spans = await repo.get_spans_for_trace(trace.id)
        total_tokens_in = sum(s.input_tokens for s in spans)
        total_tokens_out = sum(s.output_tokens for s in spans)
        total_cost = sum(s.cost_usd for s in spans)
        tool_calls = sum(1 for s in spans if s.kind == "tool")
        model_calls = sum(1 for s in spans if s.kind == "model")

        await repo.finish_trace(trace_id, status, {
            "ended_at": now,
            "duration_ms": duration_ms,
            "total_input_tokens": total_tokens_in,
            "total_output_tokens": total_tokens_out,
            "total_cost_usd": total_cost,
            "total_tool_calls": tool_calls,
            "total_model_calls": model_calls,
            "output_preview": output_preview[:1000] if output_preview else None,
        })

        # Queue background aggregation
        self._queue_aggregation(trace_id, str(trace.id))

    async def parse_otlp(self, otlp_payload: dict, project_id: str | None = None) -> int:
        """
        Parse OTLP JSON format and ingest spans.

        OTLP format: {resourceSpans: [{resource: {}, scopeSpans: [{spans: [...]}]}]}
        """
        accepted = 0
        resource_spans = otlp_payload.get("resourceSpans", [])

        for resource_span in resource_spans:
            resource_attrs = {}
            for attr in resource_span.get("resource", {}).get("attributes", []):
                resource_attrs[attr["key"]] = attr.get("value", {}).get("stringValue", "")

            agent_name = resource_attrs.get("service.name", "unknown-agent")
            framework = resource_attrs.get("agent.framework")

            for scope_span in resource_span.get("scopeSpans", []):
                for raw_span in scope_span.get("spans", []):
                    trace_id = raw_span.get("traceId", generate_trace_id())

                    # Ensure trace exists
                    from src.repositories.observability_repository import ObservabilityRepository
                    repo = ObservabilityRepository(self.session)
                    if not await repo.get_trace_by_id(trace_id):
                        await self.create_trace(
                            agent_name=agent_name,
                            framework=framework,
                            project_id=project_id,
                        )

                    # Parse attributes
                    attrs = {}
                    for attr in raw_span.get("attributes", []):
                        val = attr.get("value", {})
                        attrs[attr["key"]] = (
                            val.get("stringValue") or val.get("intValue") or
                            val.get("doubleValue") or val.get("boolValue")
                        )

                    try:
                        await self.ingest_span(trace_id, {
                            "span_id": raw_span.get("spanId", generate_span_id()),
                            "parent_span_id": raw_span.get("parentSpanId"),
                            "name": raw_span.get("name", "unknown"),
                            "kind": attrs.get("aura.span.kind", "agent"),
                            "status": "success" if raw_span.get("status", {}).get("code") == "STATUS_CODE_OK" else "error",
                            "started_at": datetime.fromtimestamp(int(raw_span.get("startTimeUnixNano", 0)) / 1e9, tz=timezone.utc),
                            "ended_at": datetime.fromtimestamp(int(raw_span.get("endTimeUnixNano", 0)) / 1e9, tz=timezone.utc),
                            "attributes": attrs,
                            "model": attrs.get("gen_ai.request.model") or attrs.get("llm.model"),
                            "input_tokens": int(attrs.get("gen_ai.usage.input_tokens", 0)),
                            "output_tokens": int(attrs.get("gen_ai.usage.output_tokens", 0)),
                            "tool_name": attrs.get("tool.name"),
                        })
                        accepted += 1
                    except Exception as exc:
                        logger.warning("OTLP span parse failed", error=str(exc))

        return accepted

    def _estimate_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        try:
            from src.services.analysis.model_registry import get_model_spec
            spec = get_model_spec(model)
            if spec:
                return (
                    input_tokens / 1_000_000 * spec.cost_input_per_1m_tokens +
                    output_tokens / 1_000_000 * spec.cost_output_per_1m_tokens
                )
        except Exception:
            pass
        return 0.0

    async def _publish_event(self, stream: str, data: dict) -> None:
        """Publish to Redis Streams (Kafka-compatible interface)."""
        try:
            from src.core.config import get_settings
            import redis.asyncio as aioredis
            settings = get_settings()
            r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            await r.xadd(stream, data, maxlen=10000)
            await r.aclose()
        except Exception:
            pass  # Non-critical — observability should not break agent execution

    def _queue_aggregation(self, trace_id: str, db_id: str) -> None:
        try:
            from src.workers.observability_tasks import aggregate_trace_task
            aggregate_trace_task.delay(trace_id, db_id)
        except Exception:
            pass
