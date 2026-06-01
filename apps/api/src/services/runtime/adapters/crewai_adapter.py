"""CrewAI adapter — supports Crew-based multi-agent workflows."""
from __future__ import annotations

import asyncio
import importlib
import sys
import time
import traceback
from typing import AsyncGenerator, Optional

import structlog

from .base import AgentAdapter, ExecutionResult, HealthStatus, RuntimeConfig, StreamEvent, ToolCall

logger = structlog.get_logger(__name__)


class CrewAIAdapter(AgentAdapter):
    """
    Adapter for CrewAI-based agents.

    Discovers a Crew object from the entrypoint module:
    - Module-level 'crew', 'my_crew', or any Crew instance
    - Class method crew() pattern (common in CrewAI projects)
    """

    def __init__(self, config: RuntimeConfig) -> None:
        super().__init__(config)
        self._crew: Optional[object] = None
        self._module: Optional[object] = None

    async def load(self) -> None:
        try:
            import crewai  # noqa: F401
        except ImportError as exc:
            raise RuntimeError("crewai is not installed. Add 'crewai' to requirements.txt.") from exc

        if self.config.repo_path not in sys.path:
            sys.path.insert(0, self.config.repo_path)

    async def start(self) -> None:
        if self._started:
            return

        module_path = self.config.entrypoint.replace("/", ".").removesuffix(".py")
        try:
            self._module = importlib.import_module(module_path)
        except Exception as exc:
            raise RuntimeError(f"Failed to import '{module_path}': {exc}") from exc

        self._crew = self._discover_crew()
        if self._crew is None:
            raise RuntimeError(
                f"No CrewAI Crew found in '{module_path}'. "
                "Export a Crew instance as 'crew' or provide a crew() function."
            )

        self._started = True
        self._start_time = time.monotonic()

    def _discover_crew(self) -> Optional[object]:
        from crewai import Crew  # type: ignore[import-untyped]

        for attr_name in ("crew", "my_crew", "agent_crew", "the_crew"):
            obj = getattr(self._module, attr_name, None)
            if isinstance(obj, Crew):
                return obj

        # Try calling a factory function
        factory = getattr(self._module, "crew", None) or getattr(self._module, "create_crew", None)
        if callable(factory):
            try:
                instance = factory()
                if isinstance(instance, Crew):
                    return instance
            except Exception:
                pass

        # Scan all module attributes
        for name in dir(self._module):
            obj = getattr(self._module, name, None)
            if isinstance(obj, Crew):
                return obj

        return None

    async def execute(self, input_data: dict, timeout: float = 300.0) -> ExecutionResult:
        if not self._started or self._crew is None:
            raise self._not_started_error()

        t0 = time.monotonic()
        output = None
        error = None
        error_tb = None

        try:
            loop = asyncio.get_event_loop()
            output = await asyncio.wait_for(
                loop.run_in_executor(None, lambda: self._crew.kickoff(inputs=input_data)),  # type: ignore[union-attr]
                timeout=timeout,
            )
        except asyncio.TimeoutError:
            error = f"Execution timed out after {timeout}s"
        except Exception as exc:
            error = str(exc)
            error_tb = traceback.format_exc()

        latency_ms = (time.monotonic() - t0) * 1000
        output_text = str(output) if output is not None else ""

        return ExecutionResult(
            output=output,
            output_text=output_text,
            latency_ms=latency_ms,
            error=error,
            error_traceback=error_tb,
        )

    async def stream(self, input_data: dict) -> AsyncGenerator[StreamEvent, None]:
        result = await self.execute(input_data)
        if result.error:
            yield StreamEvent(event_type="error", error=result.error)
        else:
            for chunk in self._chunk_text(result.output_text):
                yield StreamEvent(event_type="token", content=chunk)
                await asyncio.sleep(0)
        yield StreamEvent(event_type="done")

    async def stop(self) -> None:
        self._started = False
        self._crew = None

    async def healthcheck(self) -> HealthStatus:
        return HealthStatus(
            is_healthy=self._started and self._crew is not None,
            response_time_ms=0.0,
            message="CrewAI runtime healthy" if self._started else "Not started",
        )

    def _chunk_text(self, text: str, chunk_size: int = 50) -> list[str]:
        words = text.split()
        chunks = []
        for i in range(0, len(words), chunk_size):
            chunks.append(" ".join(words[i:i + chunk_size]) + " ")
        return chunks
