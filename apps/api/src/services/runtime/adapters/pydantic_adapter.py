"""PydanticAI adapter — supports pydantic-ai Agent objects."""
from __future__ import annotations

import asyncio
import importlib
import sys
import time
import traceback
from typing import AsyncGenerator, Optional

import structlog

from .base import AgentAdapter, ExecutionResult, HealthStatus, ModelCall, RuntimeConfig, StreamEvent

logger = structlog.get_logger(__name__)


class PydanticAIAdapter(AgentAdapter):
    """
    Adapter for PydanticAI agents.

    Discovers Agent instances and calls .run() / .run_stream().
    """

    def __init__(self, config: RuntimeConfig) -> None:
        super().__init__(config)
        self._agent: Optional[object] = None

    async def load(self) -> None:
        try:
            import pydantic_ai  # noqa: F401
        except ImportError as exc:
            raise RuntimeError("pydantic_ai is not installed. Add 'pydantic-ai' to requirements.txt.") from exc

        if self.config.repo_path not in sys.path:
            sys.path.insert(0, self.config.repo_path)

    async def start(self) -> None:
        if self._started:
            return

        module_path = self.config.entrypoint.replace("/", ".").removesuffix(".py")
        try:
            module = importlib.import_module(module_path)
        except Exception as exc:
            raise RuntimeError(f"Failed to import '{module_path}': {exc}") from exc

        self._agent = self._discover_agent(module)
        if self._agent is None:
            raise RuntimeError(f"No pydantic_ai Agent found in '{module_path}'.")

        self._started = True
        self._start_time = time.monotonic()

    def _discover_agent(self, module: object) -> Optional[object]:
        try:
            from pydantic_ai import Agent  # type: ignore[import-untyped]
        except ImportError:
            return None

        for name in ("agent", "my_agent", "assistant"):
            obj = getattr(module, name, None)
            if isinstance(obj, Agent):
                return obj

        for name in dir(module):
            obj = getattr(module, name, None)
            if isinstance(obj, Agent):
                return obj
        return None

    async def execute(self, input_data: dict, timeout: float = 300.0) -> ExecutionResult:
        if not self._started or self._agent is None:
            raise self._not_started_error()

        t0 = time.monotonic()
        prompt = input_data.get("prompt") or input_data.get("message") or str(input_data)
        model_calls: list[ModelCall] = []
        error = None
        error_tb = None
        output_text = ""

        try:
            result = await asyncio.wait_for(
                self._agent.run(prompt),  # type: ignore[union-attr]
                timeout=timeout,
            )
            output_text = str(result.data) if hasattr(result, "data") else str(result)

            # Extract usage if available
            if hasattr(result, "usage") and result.usage:
                u = result.usage()
                model_calls.append(ModelCall(
                    model_name=getattr(self._agent, "model", "unknown"),
                    input_tokens=getattr(u, "request_tokens", 0) or 0,
                    output_tokens=getattr(u, "response_tokens", 0) or 0,
                    cost_usd=0.0,
                    latency_ms=(time.monotonic() - t0) * 1000,
                ))
        except asyncio.TimeoutError:
            error = f"Execution timed out after {timeout}s"
        except Exception as exc:
            error = str(exc)
            error_tb = traceback.format_exc()

        latency_ms = (time.monotonic() - t0) * 1000
        return ExecutionResult(
            output=output_text,
            output_text=output_text,
            model_calls=model_calls,
            latency_ms=latency_ms,
            error=error,
            error_traceback=error_tb,
        )

    async def stream(self, input_data: dict) -> AsyncGenerator[StreamEvent, None]:
        if not self._started or self._agent is None:
            raise self._not_started_error()

        prompt = input_data.get("prompt") or input_data.get("message") or str(input_data)

        try:
            async with self._agent.run_stream(prompt) as stream:  # type: ignore[union-attr]
                async for text in stream.stream():
                    yield StreamEvent(event_type="token", content=text)
        except AttributeError:
            # Fallback to non-streaming execute
            result = await self.execute(input_data)
            yield StreamEvent(event_type="token", content=result.output_text)
        except Exception as exc:
            yield StreamEvent(event_type="error", error=str(exc))
        finally:
            yield StreamEvent(event_type="done")

    async def stop(self) -> None:
        self._started = False
        self._agent = None

    async def healthcheck(self) -> HealthStatus:
        return HealthStatus(
            is_healthy=self._started,
            response_time_ms=0.0,
            message="PydanticAI runtime healthy" if self._started else "Not started",
        )
