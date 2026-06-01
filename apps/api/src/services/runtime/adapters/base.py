"""
Agent Adapter Interface — the contract every framework adapter must implement.

Aura never imports framework libraries directly. Each adapter handles
framework-specific imports, config parsing, and execution translation.
"""
from __future__ import annotations

import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Optional


@dataclass
class RuntimeConfig:
    """Resolved configuration for a single runtime instance."""
    runtime_id: str
    framework: str
    repo_path: str                     # local filesystem path after clone
    entrypoint: str                    # e.g. "agents/research.py"
    agent_class: Optional[str] = None  # e.g. "ResearchAgent"
    environment_vars: dict = field(default_factory=dict)
    extra_config: dict = field(default_factory=dict)


@dataclass
class ToolCall:
    tool_name: str
    input: dict
    output: Any
    latency_ms: float
    is_error: bool = False
    error_message: Optional[str] = None


@dataclass
class ModelCall:
    model_name: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: float
    is_error: bool = False


@dataclass
class ExecutionResult:
    output: Any
    output_text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    model_calls: list[ModelCall] = field(default_factory=list)
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    latency_ms: float = 0.0
    error: Optional[str] = None
    error_traceback: Optional[str] = None
    state: Optional[dict] = None
    trace_id: str = field(default_factory=lambda: str(uuid.uuid4()))


@dataclass
class StreamEvent:
    event_type: str   # token | tool_start | tool_end | model_call | state | done | error
    content: Optional[str] = None
    tool_name: Optional[str] = None
    tool_input: Optional[dict] = None
    tool_output: Optional[Any] = None
    model_name: Optional[str] = None
    tokens: Optional[int] = None
    cost_usd: Optional[float] = None
    state: Optional[dict] = None
    error: Optional[str] = None
    metadata: Optional[dict] = None


@dataclass
class HealthStatus:
    is_healthy: bool
    response_time_ms: float
    message: str = "OK"
    extra_data: dict = field(default_factory=dict)


class AgentAdapter(ABC):
    """
    Abstract base for all agent runtime adapters.

    Lifecycle:
        load() → start() → execute()/stream() [repeated] → stop()

    Implementations must be stateful (track whether started/stopped).
    """

    def __init__(self, config: RuntimeConfig) -> None:
        self.config = config
        self._started = False
        self._start_time: Optional[float] = None

    @abstractmethod
    async def load(self) -> None:
        """
        Import framework dependencies and validate configuration.
        Raise RuntimeError if framework is not installed or config is invalid.
        """

    @abstractmethod
    async def start(self) -> None:
        """Initialize the agent runtime. Called once before execute/stream."""

    @abstractmethod
    async def execute(self, input_data: dict, timeout: float = 300.0) -> ExecutionResult:
        """
        Run the agent synchronously and return full results.
        Should capture all tool calls and model calls.
        """

    @abstractmethod
    async def stream(self, input_data: dict) -> AsyncGenerator[StreamEvent, None]:
        """
        Stream agent execution as a sequence of StreamEvents.
        Must yield at minimum: token events + a done event.
        """

    @abstractmethod
    async def stop(self) -> None:
        """Gracefully shut down the agent runtime."""

    @abstractmethod
    async def healthcheck(self) -> HealthStatus:
        """Return current health of the adapter."""

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _elapsed_ms(self) -> float:
        if self._start_time is None:
            return 0.0
        return (time.monotonic() - self._start_time) * 1000

    @property
    def is_running(self) -> bool:
        return self._started

    def _not_started_error(self) -> RuntimeError:
        return RuntimeError(f"{self.__class__.__name__}: call start() before execute()")
