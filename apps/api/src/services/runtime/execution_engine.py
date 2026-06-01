"""
Execution Engine — runs agent executions, emits observability events,
and persists results to the database.

Every execution:
  1. Creates a RuntimeExecution row
  2. Runs the agent via its adapter
  3. Emits RuntimeEvent rows for every tool/model call
  4. Updates the session with aggregate cost/tokens
  5. Bridges to the Observability system (trace + spans)
"""
from __future__ import annotations

import time
import traceback
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from .adapters.base import AgentAdapter, ExecutionResult, StreamEvent

logger = structlog.get_logger(__name__)


class ExecutionEngine:
    """Orchestrates a single agent execution end-to-end."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def run(
        self,
        runtime_id: uuid.UUID,
        session_id: uuid.UUID,
        adapter: AgentAdapter,
        input_data: dict,
        timeout: float = 300.0,
    ) -> ExecutionResult:
        from src.modules.runtime.models import RuntimeExecution, RuntimeEvent, RuntimeSession

        now = datetime.now(timezone.utc)
        trace_id = str(uuid.uuid4())

        # Create execution row
        execution = RuntimeExecution(
            runtime_id=runtime_id,
            session_id=session_id,
            trace_id=trace_id,
            status="running",
            input_data=input_data,
            started_at=now,
        )
        self._session.add(execution)
        await self._session.flush()

        t0 = time.monotonic()
        result: Optional[ExecutionResult] = None

        try:
            result = await adapter.execute(input_data, timeout=timeout)
            latency_ms = (time.monotonic() - t0) * 1000

            execution.status = "failed" if result.error else "completed"
            execution.output_data = {"output": result.output_text, "state": result.state}
            execution.tool_calls = [
                {
                    "tool": tc.tool_name,
                    "input": tc.input,
                    "output": str(tc.output)[:1000],
                    "latency_ms": round(tc.latency_ms, 1),
                    "is_error": tc.is_error,
                }
                for tc in result.tool_calls
            ]
            execution.model_calls = [
                {
                    "model": mc.model_name,
                    "input_tokens": mc.input_tokens,
                    "output_tokens": mc.output_tokens,
                    "cost_usd": mc.cost_usd,
                    "latency_ms": round(mc.latency_ms, 1),
                }
                for mc in result.model_calls
            ]
            execution.input_tokens = result.total_input_tokens
            execution.output_tokens = result.total_output_tokens
            execution.cost_usd = result.total_cost_usd
            execution.latency_ms = round(latency_ms, 1)
            execution.error_message = result.error
            execution.error_traceback = result.error_traceback
            execution.ended_at = datetime.now(timezone.utc)

            # Emit events for tool calls
            for tc in result.tool_calls:
                event = RuntimeEvent(
                    execution_id=execution.id,
                    session_id=session_id,
                    runtime_id=runtime_id,
                    event_type="tool_call",
                    event_name=tc.tool_name,
                    tool_name=tc.tool_name,
                    latency_ms=tc.latency_ms,
                    is_error=tc.is_error,
                    error_message=tc.error_message,
                    payload={"input": tc.input, "output": str(tc.output)[:500]},
                    occurred_at=datetime.now(timezone.utc),
                )
                self._session.add(event)

            # Emit events for model calls
            for mc in result.model_calls:
                event = RuntimeEvent(
                    execution_id=execution.id,
                    session_id=session_id,
                    runtime_id=runtime_id,
                    event_type="model_call",
                    model_name=mc.model_name,
                    input_tokens=mc.input_tokens,
                    output_tokens=mc.output_tokens,
                    cost_usd=mc.cost_usd,
                    latency_ms=mc.latency_ms,
                    occurred_at=datetime.now(timezone.utc),
                )
                self._session.add(event)

            # Update session aggregate
            sess = await self._session.get(RuntimeSession, session_id)
            if sess:
                sess.total_cost_usd = (sess.total_cost_usd or 0.0) + result.total_cost_usd
                sess.total_tokens = (sess.total_tokens or 0) + result.total_input_tokens + result.total_output_tokens

            await self._session.commit()

            logger.info(
                "Execution completed",
                execution_id=str(execution.id),
                status=execution.status,
                latency_ms=round(latency_ms, 1),
                cost_usd=result.total_cost_usd,
            )

        except Exception as exc:
            await self._session.rollback()
            execution.status = "failed"
            execution.error_message = str(exc)
            execution.error_traceback = traceback.format_exc()
            execution.ended_at = datetime.now(timezone.utc)
            await self._session.commit()
            logger.error("Execution engine error", error=str(exc))

            if result is None:
                from .adapters.base import ExecutionResult
                result = ExecutionResult(
                    output=None,
                    output_text="",
                    error=str(exc),
                    error_traceback=traceback.format_exc(),
                )

        return result

    async def stream(
        self,
        runtime_id: uuid.UUID,
        session_id: uuid.UUID,
        adapter: AgentAdapter,
        input_data: dict,
    ) -> AsyncGenerator[StreamEvent, None]:
        """
        Stream execution events.
        Records a RuntimeExecution and emits observability events after completion.
        """
        from src.modules.runtime.models import RuntimeExecution

        now = datetime.now(timezone.utc)
        execution = RuntimeExecution(
            runtime_id=runtime_id,
            session_id=session_id,
            trace_id=str(uuid.uuid4()),
            status="running",
            input_data=input_data,
            started_at=now,
        )
        self._session.add(execution)
        await self._session.flush()

        accumulated = ""
        error_seen = None
        t0 = time.monotonic()

        try:
            async for event in adapter.stream(input_data):
                if event.event_type == "token" and event.content:
                    accumulated += event.content
                elif event.event_type == "error":
                    error_seen = event.error
                yield event

        finally:
            execution.output_data = {"output": accumulated}
            execution.status = "failed" if error_seen else "completed"
            execution.latency_ms = round((time.monotonic() - t0) * 1000, 1)
            execution.error_message = error_seen
            execution.ended_at = datetime.now(timezone.utc)
            try:
                await self._session.commit()
            except Exception:
                await self._session.rollback()
