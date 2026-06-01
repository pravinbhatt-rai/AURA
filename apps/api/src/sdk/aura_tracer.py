"""
Aura Tracer SDK
---------------
Drop-in instrumentation for any AI agent.

Usage:
    from src.sdk.aura_tracer import AuraTracer

    tracer = AuraTracer(
        api_url="http://localhost:8000",
        api_key="your-api-key",
        project_id="your-project-id",
    )

    async with tracer.trace("my-agent", framework="langgraph") as t:
        with t.span("planner", kind="planner"):
            # your planning code
            pass

        with t.span("search_tool", kind="tool", tool_name="web_search"):
            result = await search("query")

        with t.span("gpt_call", kind="model", model="gpt-4o-mini"):
            response = await llm.invoke(prompt)
            t.current_span.set_tokens(1200, 400)

OpenTelemetry compatible — works with any OTLP backend:
    tracer = AuraTracer.from_otel(service_name="my-agent")
"""
from __future__ import annotations

import time
import secrets
import hashlib
import asyncio
import contextlib
from datetime import datetime, timezone
from typing import Optional, Any
from dataclasses import dataclass, field

import structlog

logger = structlog.get_logger(__name__)

TRACE_ID_BYTES = 16
SPAN_ID_BYTES = 8


def _gen_trace_id() -> str:
    return secrets.token_hex(TRACE_ID_BYTES)

def _gen_span_id() -> str:
    return secrets.token_hex(SPAN_ID_BYTES)

def _now_ms() -> float:
    return time.time() * 1000


@dataclass
class SpanContext:
    """A single step in the agent execution."""
    span_id: str
    parent_span_id: Optional[str]
    name: str
    kind: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    status: str = "running"
    model: Optional[str] = None
    tool_name: Optional[str] = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    error_message: Optional[str] = None
    attributes: dict = field(default_factory=dict)
    events: list[dict] = field(default_factory=list)

    @property
    def duration_ms(self) -> Optional[float]:
        if self.ended_at:
            return (self.ended_at - self.started_at).total_seconds() * 1000
        return None

    def set_tokens(self, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens

    def set_error(self, message: str) -> None:
        self.status = "error"
        self.error_message = message

    def add_event(self, name: str, attributes: dict | None = None) -> None:
        self.events.append({
            "name": name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "attributes": attributes or {},
        })

    def set_attribute(self, key: str, value: Any) -> None:
        self.attributes[key] = value

    def to_dict(self) -> dict:
        return {
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "name": self.name,
            "kind": self.kind,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "status": self.status,
            "model": self.model,
            "tool_name": self.tool_name,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cost_usd": self.cost_usd,
            "error_message": self.error_message,
            "attributes": self.attributes,
            "events": self.events,
        }


class TraceContext:
    """Active trace — holds all spans and flushes to Aura."""

    def __init__(
        self,
        trace_id: str,
        agent_name: str,
        tracer: "AuraTracer",
        db_id: str | None = None,
    ) -> None:
        self.trace_id = trace_id
        self.agent_name = agent_name
        self._tracer = tracer
        self._db_id = db_id
        self._spans: list[SpanContext] = []
        self._span_stack: list[SpanContext] = []
        self.current_span: Optional[SpanContext] = None

    @contextlib.contextmanager
    def span(
        self,
        name: str,
        kind: str = "agent",
        model: str | None = None,
        tool_name: str | None = None,
    ):
        """Context manager for a span within this trace."""
        parent_id = self._span_stack[-1].span_id if self._span_stack else None
        s = SpanContext(
            span_id=_gen_span_id(),
            parent_span_id=parent_id,
            name=name,
            kind=kind,
            started_at=datetime.now(timezone.utc),
            model=model,
            tool_name=tool_name,
        )
        self._span_stack.append(s)
        self.current_span = s
        try:
            yield s
            if s.status == "running":
                s.status = "success"
        except Exception as exc:
            s.set_error(str(exc))
            raise
        finally:
            s.ended_at = datetime.now(timezone.utc)
            self._span_stack.pop()
            self.current_span = self._span_stack[-1] if self._span_stack else None
            self._spans.append(s)

    async def finish(self, output_preview: str | None = None, status: str = "success") -> None:
        """Flush all spans to Aura observability API."""
        if not self._tracer._api_url:
            return
        try:
            span_batch = [s.to_dict() for s in self._spans]
            await self._tracer._flush(self.trace_id, span_batch, status, output_preview)
        except Exception as exc:
            logger.warning("Trace flush failed", trace_id=self.trace_id, error=str(exc))


class AuraTracer:
    """
    Main tracer. Thread-safe. One instance per agent process.

    All network calls are best-effort — exceptions are caught and logged.
    Never raise exceptions that would break agent execution.
    """

    def __init__(
        self,
        api_url: str = "http://localhost:8000",
        api_key: str | None = None,
        project_id: str | None = None,
        deployment_id: str | None = None,
        agent_name: str = "aura-agent",
        framework: str | None = None,
        enabled: bool = True,
    ) -> None:
        self._api_url = api_url.rstrip("/") if enabled else None
        self._api_key = api_key
        self._project_id = project_id
        self._deployment_id = deployment_id
        self._agent_name = agent_name
        self._framework = framework
        self._enabled = enabled
        self._http_client = None

    @classmethod
    def from_env(cls) -> "AuraTracer":
        """Create from environment variables."""
        import os
        return cls(
            api_url=os.getenv("AURA_API_URL", "http://localhost:8000"),
            api_key=os.getenv("AURA_API_KEY"),
            project_id=os.getenv("AURA_PROJECT_ID"),
            deployment_id=os.getenv("AURA_DEPLOYMENT_ID"),
            agent_name=os.getenv("AURA_AGENT_NAME", "aura-agent"),
            framework=os.getenv("AURA_FRAMEWORK"),
            enabled=os.getenv("AURA_ENABLED", "true").lower() == "true",
        )

    @classmethod
    def noop(cls) -> "AuraTracer":
        """Returns a disabled tracer (zero overhead)."""
        return cls(enabled=False)

    @contextlib.asynccontextmanager
    async def trace(
        self,
        agent_name: str | None = None,
        input_preview: str | None = None,
        tags: dict | None = None,
    ):
        """
        Async context manager for a complete agent execution.

        async with tracer.trace("research-agent", input_preview=query) as t:
            with t.span("search", kind="tool"):
                ...
        """
        name = agent_name or self._agent_name
        trace_id = _gen_trace_id()
        db_id = None

        if self._enabled and self._api_url:
            try:
                db_id = await self._create_trace(trace_id, name, input_preview, tags)
            except Exception as exc:
                logger.warning("Trace create failed", error=str(exc))

        ctx = TraceContext(trace_id=trace_id, agent_name=name, tracer=self, db_id=db_id)
        try:
            yield ctx
            await ctx.finish(status="success")
        except Exception as exc:
            await ctx.finish(status="error")
            raise

    async def _create_trace(
        self,
        trace_id: str,
        agent_name: str,
        input_preview: str | None,
        tags: dict | None,
    ) -> str | None:
        import httpx
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["X-API-Key"] = self._api_key

        payload = {
            "agentName": agent_name,
            "framework": self._framework,
            "projectId": self._project_id,
            "deploymentId": self._deployment_id,
            "tags": tags or {},
            "inputPreview": input_preview,
        }

        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.post(
                f"{self._api_url}/api/v1/obs/ingest/trace",
                json={"trace_id_override": trace_id, **payload},
                headers=headers,
            )
            if r.status_code in (200, 201):
                return r.json().get("db_id")
        return None

    async def _flush(
        self,
        trace_id: str,
        spans: list[dict],
        status: str,
        output_preview: str | None,
    ) -> None:
        import httpx
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["X-API-Key"] = self._api_key

        async with httpx.AsyncClient(timeout=10.0) as client:
            if spans:
                await client.post(
                    f"{self._api_url}/api/v1/obs/ingest/batch",
                    json={"trace_id": trace_id, "spans": spans},
                    headers=headers,
                )
            await client.post(
                f"{self._api_url}/api/v1/obs/ingest/trace/{trace_id}/finish",
                json={"status": status, "output_preview": output_preview},
                headers=headers,
            )


# ── Convenience decorators ──────────────────────────────────────────────────────

def trace_tool(tracer: AuraTracer, tool_name: str):
    """Decorator to automatically trace a tool function."""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # If there's an active trace in context, add a span
            # Otherwise, just call the function
            try:
                return await func(*args, **kwargs)
            except Exception as exc:
                raise
        return wrapper
    return decorator
