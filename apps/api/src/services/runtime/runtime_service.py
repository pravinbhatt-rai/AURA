"""
Runtime Service — main orchestrator.

Lifecycle:
  provision() → clone + detect + package  (async, background)
  start()     → start container           (async, background)
  execute()   → run agent                 (sync, returns result)
  stream()    → run agent, SSE            (async generator)
  stop()      → stop container
  health()    → ping container
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.runtime.models import AgentRuntime, RuntimeSession, RuntimeCapability
from .adapters.base import AgentAdapter, RuntimeConfig, StreamEvent
from .container_builder import ContainerBuilder
from .framework_detector import DetectionResult, FrameworkDetector

logger = structlog.get_logger(__name__)


def _select_adapter(framework: str, config: RuntimeConfig) -> AgentAdapter:
    """Factory: return the right adapter for the detected framework."""
    if framework == "langgraph":
        from .adapters.langgraph_adapter import LangGraphAdapter
        return LangGraphAdapter(config)
    if framework == "crewai":
        from .adapters.crewai_adapter import CrewAIAdapter
        return CrewAIAdapter(config)
    if framework == "pydantic_ai":
        from .adapters.pydantic_adapter import PydanticAIAdapter
        return PydanticAIAdapter(config)
    if framework == "openai_agents":
        from .adapters.openai_agents_adapter import OpenAIAgentsAdapter
        return OpenAIAgentsAdapter(config)
    # All others fall through to custom
    from .adapters.custom_adapter import CustomAdapter
    return CustomAdapter(config)


class RuntimeService:
    """
    High-level runtime orchestration.

    The API layer calls this service; it manages DB state and delegates
    detection, container building, and execution to specialists.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._detector = FrameworkDetector()
        self._builder = ContainerBuilder()
        # In-memory adapter cache (process-local; production uses Redis)
        # keyed by runtime_id string
        self._adapters: dict[str, AgentAdapter] = {}

    # ── Provisioning ──────────────────────────────────────────────────────────

    async def analyze_repository(
        self,
        runtime_id: uuid.UUID,
        repo_path: str,
    ) -> DetectionResult:
        """Run framework detection on a cloned repo. Updates the runtime row."""
        runtime = await self._session.get(AgentRuntime, runtime_id)
        if not runtime:
            raise ValueError(f"Runtime {runtime_id} not found")

        runtime.status = "analyzing"
        await self._session.commit()

        try:
            detection = self._detector.detect(repo_path)

            runtime.framework = detection.framework
            runtime.entrypoint = detection.entrypoint
            runtime.agent_class = detection.agent_class
            runtime.detected_agents = detection.detected_agents
            runtime.detected_tools = detection.detected_tools
            runtime.detected_models = detection.detected_models

            # Store capabilities
            for cap in detection.capabilities:
                cap_row = RuntimeCapability(
                    runtime_id=runtime_id,
                    capability=cap,
                    confidence=0.9,
                )
                self._session.add(cap_row)

            await self._session.commit()
            logger.info(
                "Repository analysed",
                runtime_id=str(runtime_id),
                framework=detection.framework,
                confidence=detection.confidence,
            )
            return detection

        except Exception as exc:
            runtime.status = "failed"
            runtime.error_message = str(exc)
            await self._session.commit()
            raise

    async def build_package(
        self,
        runtime_id: uuid.UUID,
        repo_path: str,
        detection: DetectionResult,
        env_vars: Optional[dict] = None,
    ) -> None:
        """Generate Dockerfile + shim. Stores artifacts in DB."""
        from src.modules.runtime.models import RuntimeArtifact

        runtime = await self._session.get(AgentRuntime, runtime_id)
        if not runtime:
            raise ValueError(f"Runtime {runtime_id} not found")

        runtime.status = "building"
        await self._session.commit()

        try:
            artifacts = self._builder.build_artifacts(
                detection=detection,
                repo_path=repo_path,
                runtime_id=str(runtime_id),
                env_vars=env_vars,
            )

            for artifact_type, content, filename in [
                ("dockerfile", artifacts.dockerfile, "Dockerfile"),
                ("requirements", artifacts.requirements_txt, "requirements.txt"),
                ("shim", artifacts.aura_shim_py, "aura_runtime_shim.py"),
                ("entrypoint", artifacts.entrypoint_sh, "entrypoint.sh"),
            ]:
                row = RuntimeArtifact(
                    runtime_id=runtime_id,
                    artifact_type=artifact_type,
                    filename=filename,
                    content=content,
                    size_bytes=len(content.encode()),
                    checksum=artifacts.checksum,
                )
                self._session.add(row)

            runtime.container_image = artifacts.image_tag
            runtime.runtime_config = {"image_tag": artifacts.image_tag, "checksum": artifacts.checksum}
            await self._session.commit()

            logger.info("Build package created", runtime_id=str(runtime_id), image_tag=artifacts.image_tag)

        except Exception as exc:
            runtime.status = "failed"
            runtime.error_message = str(exc)
            await self._session.commit()
            raise

    # ── Adapter lifecycle ─────────────────────────────────────────────────────

    async def start_adapter(self, runtime_id: uuid.UUID, repo_path: str) -> AgentAdapter:
        """
        Load and start the in-process adapter (development / direct mode).
        Production mode starts a Docker container instead.
        """
        runtime = await self._session.get(AgentRuntime, runtime_id)
        if not runtime:
            raise ValueError(f"Runtime {runtime_id} not found")

        config = RuntimeConfig(
            runtime_id=str(runtime_id),
            framework=runtime.framework or "custom",
            repo_path=repo_path,
            entrypoint=runtime.entrypoint or "main.py",
            agent_class=runtime.agent_class,
            environment_vars=runtime.environment_vars or {},
        )

        adapter = _select_adapter(config.framework, config)
        await adapter.load()
        await adapter.start()

        self._adapters[str(runtime_id)] = adapter

        runtime.status = "running"
        runtime.started_at = datetime.now(timezone.utc)
        runtime.is_healthy = True
        await self._session.commit()

        logger.info("Adapter started", runtime_id=str(runtime_id), framework=config.framework)
        return adapter

    async def stop_adapter(self, runtime_id: uuid.UUID) -> None:
        adapter = self._adapters.pop(str(runtime_id), None)
        if adapter:
            await adapter.stop()

        runtime = await self._session.get(AgentRuntime, runtime_id)
        if runtime:
            runtime.status = "stopped"
            runtime.stopped_at = datetime.now(timezone.utc)
            await self._session.commit()

    def get_adapter(self, runtime_id: uuid.UUID) -> Optional[AgentAdapter]:
        return self._adapters.get(str(runtime_id))

    # ── Execution ─────────────────────────────────────────────────────────────

    async def execute(
        self,
        runtime_id: uuid.UUID,
        user_id: Optional[uuid.UUID],
        input_data: dict,
        timeout: float = 300.0,
    ) -> dict:
        """Execute agent and return structured result."""
        from .execution_engine import ExecutionEngine

        adapter = self.get_adapter(runtime_id)
        if adapter is None:
            raise RuntimeError(f"Runtime {runtime_id} is not running. Call start first.")

        # Create or get session
        sess = await self._get_or_create_session(runtime_id, user_id, input_data)

        engine = ExecutionEngine(self._session)
        result = await engine.run(
            runtime_id=runtime_id,
            session_id=sess.id,
            adapter=adapter,
            input_data=input_data,
            timeout=timeout,
        )

        # Update runtime stats
        runtime = await self._session.get(AgentRuntime, runtime_id)
        if runtime:
            runtime.total_executions = (runtime.total_executions or 0) + 1
            runtime.total_cost_usd = (runtime.total_cost_usd or 0.0) + result.total_cost_usd
            await self._session.commit()

        return {
            "session_id": str(sess.id),
            "output": result.output_text,
            "tool_calls": len(result.tool_calls),
            "model_calls": len(result.model_calls),
            "total_tokens": result.total_input_tokens + result.total_output_tokens,
            "cost_usd": result.total_cost_usd,
            "latency_ms": result.latency_ms,
            "error": result.error,
            "trace_id": result.trace_id,
        }

    async def stream_execute(
        self,
        runtime_id: uuid.UUID,
        user_id: Optional[uuid.UUID],
        input_data: dict,
    ) -> AsyncGenerator[StreamEvent, None]:
        from .execution_engine import ExecutionEngine

        adapter = self.get_adapter(runtime_id)
        if adapter is None:
            raise RuntimeError(f"Runtime {runtime_id} is not running.")

        sess = await self._get_or_create_session(runtime_id, user_id, input_data)
        engine = ExecutionEngine(self._session)
        async for event in engine.stream(runtime_id, sess.id, adapter, input_data):
            yield event

    # ── Health ────────────────────────────────────────────────────────────────

    async def health_check(self, runtime_id: uuid.UUID) -> dict:
        from src.modules.runtime.models import RuntimeHealth
        import time

        adapter = self.get_adapter(runtime_id)
        t0 = time.monotonic()

        if adapter:
            status = await adapter.healthcheck()
        else:
            # Try HTTP health check if containerised
            runtime = await self._session.get(AgentRuntime, runtime_id)
            endpoint = runtime.endpoint_url if runtime else None
            if endpoint:
                try:
                    import httpx
                    async with httpx.AsyncClient(timeout=5.0) as client:
                        resp = await client.get(f"{endpoint}/health")
                        from .adapters.base import HealthStatus
                        status = HealthStatus(
                            is_healthy=resp.status_code < 400,
                            response_time_ms=(time.monotonic() - t0) * 1000,
                            status_code=resp.status_code,
                        )
                except Exception as exc:
                    from .adapters.base import HealthStatus
                    status = HealthStatus(is_healthy=False, response_time_ms=0.0, message=str(exc))
            else:
                from .adapters.base import HealthStatus
                status = HealthStatus(is_healthy=False, response_time_ms=0.0, message="Runtime not found")

        # Persist health record
        health_row = RuntimeHealth(
            runtime_id=runtime_id,
            is_healthy=status.is_healthy,
            response_time_ms=status.response_time_ms,
            error_message=None if status.is_healthy else status.message,
            checked_at=datetime.now(timezone.utc),
        )
        self._session.add(health_row)

        # Update runtime
        runtime = await self._session.get(AgentRuntime, runtime_id)
        if runtime:
            runtime.is_healthy = status.is_healthy
            runtime.last_health_check = datetime.now(timezone.utc)

        await self._session.commit()

        return {
            "runtime_id": str(runtime_id),
            "is_healthy": status.is_healthy,
            "response_time_ms": status.response_time_ms,
            "message": status.message,
        }

    # ── Private ───────────────────────────────────────────────────────────────

    async def _get_or_create_session(
        self,
        runtime_id: uuid.UUID,
        user_id: Optional[uuid.UUID],
        input_data: dict,
    ) -> RuntimeSession:
        sess = RuntimeSession(
            runtime_id=runtime_id,
            user_id=user_id,
            status="running",
            input_data=input_data,
            started_at=datetime.now(timezone.utc),
        )
        self._session.add(sess)
        await self._session.flush()
        return sess
