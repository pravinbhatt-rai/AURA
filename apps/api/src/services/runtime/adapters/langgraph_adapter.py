"""LangGraph adapter — supports StateGraph and CompiledStateGraph agents."""
from __future__ import annotations

import asyncio
import importlib
import sys
import time
import traceback
from typing import AsyncGenerator, Optional

import structlog

from .base import AgentAdapter, ExecutionResult, HealthStatus, ModelCall, RuntimeConfig, StreamEvent, ToolCall

logger = structlog.get_logger(__name__)


class LangGraphAdapter(AgentAdapter):
    """
    Adapter for LangGraph-based agents.

    Expects one of:
    - A module-level variable named 'graph', 'app', or 'agent' that is a CompiledStateGraph
    - A class specified in config.agent_class with a 'graph' attribute
    - An async function 'run_agent(input) -> dict' as fallback
    """

    def __init__(self, config: RuntimeConfig) -> None:
        super().__init__(config)
        self._graph: Optional[object] = None
        self._module: Optional[object] = None

    async def load(self) -> None:
        try:
            import langgraph  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "langgraph is not installed in the agent's environment. "
                "Add 'langgraph' to requirements.txt."
            ) from exc

        # Add repo to sys.path so agent imports resolve
        repo_path = self.config.repo_path
        if repo_path not in sys.path:
            sys.path.insert(0, repo_path)

        logger.info("LangGraphAdapter loaded", repo_path=repo_path)

    async def start(self) -> None:
        if self._started:
            return

        entrypoint = self.config.entrypoint
        module_path = entrypoint.replace("/", ".").removesuffix(".py")

        try:
            self._module = importlib.import_module(module_path)
        except Exception as exc:
            raise RuntimeError(f"Failed to import entrypoint '{module_path}': {exc}") from exc

        # Discover the compiled graph
        self._graph = self._discover_graph()
        if self._graph is None:
            raise RuntimeError(
                f"No LangGraph StateGraph found in '{module_path}'. "
                "Export a compiled graph as 'graph', 'app', or 'agent'."
            )

        self._started = True
        self._start_time = time.monotonic()
        logger.info("LangGraphAdapter started", module=module_path)

    def _discover_graph(self) -> Optional[object]:
        for attr_name in ("graph", "app", "agent", "workflow"):
            obj = getattr(self._module, attr_name, None)
            if obj is not None and hasattr(obj, "invoke"):
                return obj
        return None

    async def execute(self, input_data: dict, timeout: float = 300.0) -> ExecutionResult:
        if not self._started or self._graph is None:
            raise self._not_started_error()

        t0 = time.monotonic()
        tool_calls: list[ToolCall] = []
        model_calls: list[ModelCall] = []
        output = None
        error = None
        error_tb = None

        try:
            # LangGraph graphs are sync by default; run in executor to avoid blocking
            loop = asyncio.get_event_loop()

            def _run_sync():
                return self._graph.invoke(input_data, config={"callbacks": []})  # type: ignore[union-attr]

            output = await asyncio.wait_for(
                loop.run_in_executor(None, _run_sync),
                timeout=timeout,
            )
        except asyncio.TimeoutError:
            error = f"Execution timed out after {timeout}s"
        except Exception as exc:
            error = str(exc)
            error_tb = traceback.format_exc()
            logger.error("LangGraph execution error", error=error)

        latency_ms = (time.monotonic() - t0) * 1000
        output_text = self._extract_text(output)

        return ExecutionResult(
            output=output,
            output_text=output_text,
            tool_calls=tool_calls,
            model_calls=model_calls,
            latency_ms=latency_ms,
            error=error,
            error_traceback=error_tb,
            state=output if isinstance(output, dict) else None,
        )

    async def stream(self, input_data: dict) -> AsyncGenerator[StreamEvent, None]:
        if not self._started or self._graph is None:
            raise self._not_started_error()

        if not hasattr(self._graph, "astream"):
            # Fall back to execute
            result = await self.execute(input_data)
            yield StreamEvent(event_type="token", content=result.output_text)
            yield StreamEvent(event_type="done", state=result.state)
            return

        try:
            async for chunk in self._graph.astream(input_data):  # type: ignore[union-attr]
                if isinstance(chunk, dict):
                    # Each chunk is a node-name → state mapping
                    for node_name, state in chunk.items():
                        content = self._extract_text(state)
                        if content:
                            yield StreamEvent(
                                event_type="token",
                                content=content,
                                metadata={"node": node_name},
                            )
                        yield StreamEvent(
                            event_type="state_update",
                            state=state if isinstance(state, dict) else None,
                            metadata={"node": node_name},
                        )
                else:
                    text = str(chunk) if chunk else ""
                    if text:
                        yield StreamEvent(event_type="token", content=text)
        except Exception as exc:
            yield StreamEvent(event_type="error", error=str(exc))
        finally:
            yield StreamEvent(event_type="done")

    async def stop(self) -> None:
        self._started = False
        self._graph = None
        self._module = None
        logger.info("LangGraphAdapter stopped", runtime_id=self.config.runtime_id)

    async def healthcheck(self) -> HealthStatus:
        t0 = time.monotonic()
        if not self._started:
            return HealthStatus(is_healthy=False, response_time_ms=0.0, message="Not started")
        if self._graph is None:
            return HealthStatus(is_healthy=False, response_time_ms=0.0, message="Graph not loaded")
        return HealthStatus(
            is_healthy=True,
            response_time_ms=(time.monotonic() - t0) * 1000,
            message="LangGraph runtime healthy",
        )

    def _extract_text(self, output: object) -> str:
        if output is None:
            return ""
        if isinstance(output, str):
            return output
        if isinstance(output, dict):
            for key in ("output", "result", "answer", "response", "content", "text", "messages"):
                val = output.get(key)
                if val:
                    if isinstance(val, list) and val:
                        last = val[-1]
                        return getattr(last, "content", str(last))
                    return str(val)
        return str(output)
