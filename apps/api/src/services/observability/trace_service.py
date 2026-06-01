"""
Trace Service — execution graph construction and bottleneck detection.
"""
from __future__ import annotations

import structlog
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


class TraceService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def build_execution_graph(self, trace_db_id: UUID) -> dict:
        """
        Build the execution graph for a trace.
        Returns {nodes, edges, total_duration_ms, bottleneck_span_id}
        """
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)
        spans = await repo.get_spans_for_trace(trace_db_id)

        if not spans:
            return {"nodes": [], "edges": [], "total_duration_ms": None, "bottleneck_span_id": None}

        nodes = []
        edges = []
        span_by_id: dict[str, dict] = {}

        for span in spans:
            node = {
                "id": span.span_id,
                "type": span.kind,
                "label": span.name,
                "duration_ms": span.duration_ms,
                "status": span.status,
                "cost_usd": span.cost_usd,
                "tokens": span.input_tokens + span.output_tokens,
                "model": span.model,
                "tool_name": span.tool_name,
                "started_at": span.started_at.isoformat() if span.started_at else None,
            }
            nodes.append(node)
            span_by_id[span.span_id] = node

            if span.parent_span_id and span.parent_span_id in span_by_id:
                edges.append({
                    "source": span.parent_span_id,
                    "target": span.span_id,
                    "type": "sequential",
                })

        # Bottleneck = span with highest duration
        bottleneck = max(spans, key=lambda s: s.duration_ms or 0, default=None)
        bottleneck_id = bottleneck.span_id if bottleneck and (bottleneck.duration_ms or 0) > 100 else None

        total = sum(s.duration_ms or 0 for s in spans if not s.parent_span_id)

        return {
            "nodes": nodes,
            "edges": edges,
            "total_duration_ms": total or None,
            "bottleneck_span_id": bottleneck_id,
        }

    async def build_replay_sequence(self, trace_db_id: UUID) -> list[dict]:
        """Returns spans sorted by started_at for replay visualization."""
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)
        spans = await repo.get_spans_for_trace(trace_db_id)
        return [
            {
                "span_id": s.span_id,
                "name": s.name,
                "kind": s.kind,
                "started_at": s.started_at.isoformat() if s.started_at else None,
                "duration_ms": s.duration_ms,
                "status": s.status,
            }
            for s in sorted(spans, key=lambda x: x.started_at or datetime.min)
        ]
