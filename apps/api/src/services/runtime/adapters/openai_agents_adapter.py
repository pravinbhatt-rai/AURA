"""OpenAI Agents SDK adapter."""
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


class OpenAIAgentsAdapter(AgentAdapter):
    """
    Adapter for OpenAI Agents SDK (openai-agents package).

    Discovers: Agent instances and Runner patterns.
    """

    def __init__(self, config: RuntimeConfig) -> None:
        super().__init__(config)
        self._agent: Optional[object] = None
        self._Runner: Optional[type] = None

    async def load(self) -> None:
        try:
            from agents import Agent, Runner  # type: ignore[import-untyped]
            self._Runner = Runner
        except ImportError:
            try:
                from openai_agents import Agent, Runner  # type: ignore[import-untyped]
                self._Runner = Runner
            except ImportError as exc:
                raise RuntimeError(
                    "openai-agents is not installed. Add 'openai-agents' to requirements.txt."
                ) from exc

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

        # Try to find an Agent
        for attr in ("agent", "assistant", "triage_agent", "main_agent"):
            obj = getattr(module, attr, None)
            if obj is not None and hasattr(obj, "name"):
                self._agent = obj
                break

        if self._agent is None:
            raise RuntimeError(f"No openai-agents Agent found in '{module_path}'.")

        self._started = True

    async def execute(self, input_data: dict, timeout: float = 300.0) -> ExecutionResult:
        if not self._started or self._agent is None or self._Runner is None:
            raise self._not_started_error()

        t0 = time.monotonic()
        prompt = input_data.get("prompt") or input_data.get("message") or str(input_data)
        error = None
        error_tb = None
        output_text = ""
        model_calls: list[ModelCall] = []

        try:
            result = await asyncio.wait_for(
                self._Runner.run(self._agent, prompt),  # type: ignore[union-attr]
                timeout=timeout,
            )
            output_text = str(result.final_output) if hasattr(result, "final_output") else str(result)

            # Extract usage
            if hasattr(result, "raw_responses"):
                for resp in result.raw_responses:
                    usage = getattr(resp, "usage", None)
                    if usage:
                        model_calls.append(ModelCall(
                            model_name=getattr(self._agent, "model", "gpt-4o"),
                            input_tokens=getattr(usage, "input_tokens", 0),
                            output_tokens=getattr(usage, "output_tokens", 0),
                            cost_usd=0.0,
                            latency_ms=0.0,
                        ))
        except asyncio.TimeoutError:
            error = f"Timed out after {timeout}s"
        except Exception as exc:
            error = str(exc)
            error_tb = traceback.format_exc()

        return ExecutionResult(
            output=output_text,
            output_text=output_text,
            model_calls=model_calls,
            latency_ms=(time.monotonic() - t0) * 1000,
            error=error,
            error_traceback=error_tb,
        )

    async def stream(self, input_data: dict) -> AsyncGenerator[StreamEvent, None]:
        if not self._started or self._Runner is None:
            raise self._not_started_error()

        prompt = input_data.get("prompt") or input_data.get("message") or str(input_data)
        try:
            async with self._Runner.run_streamed(self._agent, prompt) as stream:  # type: ignore[union-attr]
                async for event in stream.stream_events():
                    if hasattr(event, "data") and hasattr(event.data, "delta"):
                        yield StreamEvent(event_type="token", content=event.data.delta)
        except AttributeError:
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
            message="OpenAI Agents runtime healthy" if self._started else "Not started",
        )
