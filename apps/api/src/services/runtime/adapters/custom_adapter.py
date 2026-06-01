"""
Custom/Generic Python agent adapter.

Fallback for any Python agent that doesn't match a known framework.
Supports:
- FastAPI app (starts subprocess, proxies requests)
- CLI agents (runs as subprocess, captures stdout)
- Generic callable: run_agent(input) -> str
- Generic async callable: async run_agent(input) -> str
"""
from __future__ import annotations

import asyncio
import importlib
import subprocess
import sys
import time
import traceback
from typing import AsyncGenerator, Optional

import structlog

from .base import AgentAdapter, ExecutionResult, HealthStatus, RuntimeConfig, StreamEvent

logger = structlog.get_logger(__name__)


class CustomAdapter(AgentAdapter):
    """Generic adapter. Tries in order: async_run → sync_run → subprocess."""

    def __init__(self, config: RuntimeConfig) -> None:
        super().__init__(config)
        self._run_fn: Optional[object] = None
        self._subprocess: Optional[asyncio.subprocess.Process] = None
        self._mode: str = "function"  # function | fastapi | cli

    async def load(self) -> None:
        if self.config.repo_path not in sys.path:
            sys.path.insert(0, self.config.repo_path)

    async def start(self) -> None:
        if self._started:
            return

        entrypoint = self.config.entrypoint
        module_path = entrypoint.replace("/", ".").removesuffix(".py")

        try:
            module = importlib.import_module(module_path)
        except Exception as exc:
            logger.warning("Cannot import module, will use subprocess mode", error=str(exc))
            self._mode = "cli"
            self._started = True
            return

        # Try to find a callable run function
        for fn_name in ("run", "run_agent", "execute", "main", "invoke", "process"):
            fn = getattr(module, fn_name, None)
            if callable(fn):
                self._run_fn = fn
                self._mode = "function"
                break

        # If it's a FastAPI app, start subprocess
        if self._run_fn is None and getattr(module, "app", None) is not None:
            self._mode = "fastapi"
            await self._start_fastapi_subprocess(entrypoint)
        elif self._run_fn is None:
            self._mode = "cli"

        self._started = True

    async def _start_fastapi_subprocess(self, entrypoint: str) -> None:
        module_path = entrypoint.replace("/", ".").removesuffix(".py")
        port = self.config.extra_config.get("port", 8080)
        cmd = [sys.executable, "-m", "uvicorn", f"{module_path}:app", "--port", str(port), "--host", "0.0.0.0"]
        self._subprocess = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=self.config.repo_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        # Wait briefly for startup
        await asyncio.sleep(2.0)
        logger.info("FastAPI subprocess started", pid=self._subprocess.pid, port=port)

    async def execute(self, input_data: dict, timeout: float = 300.0) -> ExecutionResult:
        if not self._started:
            raise self._not_started_error()

        t0 = time.monotonic()
        output_text = ""
        error = None
        error_tb = None

        if self._mode == "fastapi":
            output_text, error = await self._execute_via_http(input_data, timeout)
        elif self._mode == "function" and self._run_fn is not None:
            try:
                if asyncio.iscoroutinefunction(self._run_fn):
                    result = await asyncio.wait_for(self._run_fn(input_data), timeout=timeout)  # type: ignore[operator]
                else:
                    loop = asyncio.get_event_loop()
                    result = await asyncio.wait_for(
                        loop.run_in_executor(None, lambda: self._run_fn(input_data)),  # type: ignore[operator]
                        timeout=timeout,
                    )
                output_text = str(result) if result is not None else ""
            except asyncio.TimeoutError:
                error = f"Timed out after {timeout}s"
            except Exception as exc:
                error = str(exc)
                error_tb = traceback.format_exc()
        else:
            output_text, error = await self._execute_via_subprocess(input_data, timeout)

        return ExecutionResult(
            output=output_text,
            output_text=output_text,
            latency_ms=(time.monotonic() - t0) * 1000,
            error=error,
            error_traceback=error_tb,
        )

    async def _execute_via_http(self, input_data: dict, timeout: float) -> tuple[str, Optional[str]]:
        try:
            import httpx
            port = self.config.extra_config.get("port", 8080)
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(f"http://localhost:{port}/run", json=input_data)
                return resp.text, None
        except Exception as exc:
            return "", str(exc)

    async def _execute_via_subprocess(self, input_data: dict, timeout: float) -> tuple[str, Optional[str]]:
        import json
        cmd = [sys.executable, self.config.entrypoint, json.dumps(input_data)]
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=self.config.repo_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            if proc.returncode != 0:
                return stdout.decode(), stderr.decode()
            return stdout.decode(), None
        except asyncio.TimeoutError:
            return "", f"Timed out after {timeout}s"
        except Exception as exc:
            return "", str(exc)

    async def stream(self, input_data: dict) -> AsyncGenerator[StreamEvent, None]:
        result = await self.execute(input_data)
        if result.error:
            yield StreamEvent(event_type="error", error=result.error)
        else:
            words = result.output_text.split()
            for i in range(0, len(words), 10):
                yield StreamEvent(event_type="token", content=" ".join(words[i:i+10]) + " ")
                await asyncio.sleep(0)
        yield StreamEvent(event_type="done")

    async def stop(self) -> None:
        if self._subprocess and self._subprocess.returncode is None:
            self._subprocess.terminate()
            try:
                await asyncio.wait_for(self._subprocess.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                self._subprocess.kill()
        self._started = False

    async def healthcheck(self) -> HealthStatus:
        if not self._started:
            return HealthStatus(is_healthy=False, response_time_ms=0.0, message="Not started")

        if self._mode == "fastapi":
            t0 = time.monotonic()
            try:
                import httpx
                port = self.config.extra_config.get("port", 8080)
                async with httpx.AsyncClient(timeout=3.0) as client:
                    resp = await client.get(f"http://localhost:{port}/health")
                    return HealthStatus(
                        is_healthy=resp.status_code < 400,
                        response_time_ms=(time.monotonic() - t0) * 1000,
                        status_code=resp.status_code,
                    )
            except Exception as exc:
                return HealthStatus(is_healthy=False, response_time_ms=0.0, message=str(exc))

        return HealthStatus(is_healthy=True, response_time_ms=0.0, message=f"Custom ({self._mode}) runtime healthy")
