"""
Agent Build Service — Phase A: Docker-based image building.

Generates Dockerfiles (via existing ContainerBuilder),
then builds images via Docker SDK.

Falls back to 'simulation mode' if Docker daemon is not available.
"""
from __future__ import annotations

import asyncio
import io
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncGenerator, Optional

import structlog

logger = structlog.get_logger(__name__)

# Port range for agent containers
PORT_RANGE_START = 8100
PORT_RANGE_END = 9900


class BuildService:

    def __init__(self) -> None:
        self._docker = None
        self._docker_available: Optional[bool] = None

    async def _get_docker(self):
        if self._docker_available is False:
            return None
        if self._docker is not None:
            return self._docker
        try:
            import docker as docker_sdk
            client = docker_sdk.from_env(timeout=5)
            client.ping()
            self._docker = client
            self._docker_available = True
            logger.info("Docker daemon connected")
            return client
        except Exception as exc:
            self._docker_available = False
            logger.warning("Docker daemon not available — using simulation mode", error=str(exc))
            return None

    async def build_image(
        self,
        image_name: str,
        tag: str,
        repo_path: str,
        dockerfile_content: str,
        build_args: Optional[dict] = None,
    ) -> AsyncGenerator[str, None]:
        """
        Build a Docker image from a Dockerfile.
        Yields log lines as they arrive.
        Phase A: real Docker build.
        Simulation mode: yields simulated log lines after 2s.
        """
        client = await self._get_docker()

        if client is None:
            yield "Simulation mode: Docker daemon not available\n"
            await asyncio.sleep(0.5)
            yield f"[SIM] Building image {image_name}:{tag}...\n"
            await asyncio.sleep(0.5)
            yield f"[SIM] Step 1/8 : FROM python:3.11-slim\n"
            await asyncio.sleep(0.3)
            yield f"[SIM] Step 2/8 : RUN pip install fastapi uvicorn\n"
            await asyncio.sleep(0.3)
            yield f"[SIM] Step 3/8 : COPY . /app\n"
            yield f"[SIM] Successfully built {image_name[:12]}abc\n"
            yield f"[SIM] Successfully tagged {image_name}:{tag}\n"
            return

        # Write Dockerfile to repo path
        dockerfile_path = Path(repo_path) / "Dockerfile.aura"
        try:
            dockerfile_path.write_text(dockerfile_content)
        except Exception as exc:
            yield f"Error writing Dockerfile: {exc}\n"
            return

        try:
            loop = asyncio.get_event_loop()
            build_result = await loop.run_in_executor(
                None,
                lambda: client.api.build(
                    path=repo_path,
                    dockerfile="Dockerfile.aura",
                    tag=f"{image_name}:{tag}",
                    buildargs=build_args or {},
                    rm=True,
                    decode=True,
                ),
            )
            for chunk in build_result:
                if "stream" in chunk:
                    yield chunk["stream"]
                elif "error" in chunk:
                    yield f"ERROR: {chunk['error']}\n"
                    return
        except Exception as exc:
            yield f"Build failed: {exc}\n"
        finally:
            dockerfile_path.unlink(missing_ok=True)

    async def push_image(self, image_name: str, tag: str, registry: Optional[str] = None) -> str:
        """Push image to registry. Returns full image reference."""
        client = await self._get_docker()
        if client is None:
            return f"localhost/{image_name}:{tag}"

        full_name = f"{registry}/{image_name}:{tag}" if registry else f"{image_name}:{tag}"
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, lambda: client.images.push(image_name, tag=tag))
            return full_name
        except Exception as exc:
            logger.warning("Image push failed (local mode — push not required)", error=str(exc))
            return f"local/{image_name}:{tag}"

    async def get_image_size(self, image_name: str, tag: str) -> Optional[int]:
        """Return image size in bytes."""
        client = await self._get_docker()
        if client is None:
            return 512 * 1024 * 1024  # 512 MB simulated
        try:
            img = client.images.get(f"{image_name}:{tag}")
            return img.attrs.get("Size", None)
        except Exception:
            return None

    async def run_container(
        self,
        image_name: str,
        tag: str,
        container_name: str,
        port: int,
        env_vars: Optional[dict] = None,
        memory_limit_mb: int = 512,
        cpu_quota: float = 1.0,
    ) -> Optional[dict]:
        """
        Start a container and return its info.
        Returns dict with container_id, host_port, host_ip.
        """
        client = await self._get_docker()
        if client is None:
            return {
                "container_id": f"sim_{uuid.uuid4().hex[:12]}",
                "host_port": port,
                "host_ip": "127.0.0.1",
                "container_name": container_name,
                "simulated": True,
            }

        try:
            loop = asyncio.get_event_loop()
            container = await loop.run_in_executor(
                None,
                lambda: client.containers.run(
                    f"{image_name}:{tag}",
                    name=container_name,
                    detach=True,
                    ports={"8080/tcp": port},
                    environment=env_vars or {},
                    mem_limit=f"{memory_limit_mb}m",
                    nano_cpus=int(cpu_quota * 1e9),
                    restart_policy={"Name": "on-failure", "MaximumRetryCount": 3},
                    labels={
                        "aura.managed": "true",
                        "aura.container": container_name,
                    },
                )
            )
            return {
                "container_id": container.id[:12],
                "host_port": port,
                "host_ip": "127.0.0.1",
                "container_name": container_name,
                "simulated": False,
            }
        except Exception as exc:
            logger.error("Container start failed", error=str(exc))
            return None

    async def stop_container(self, container_id: str, timeout: int = 10) -> bool:
        client = await self._get_docker()
        if client is None or container_id.startswith("sim_"):
            return True
        try:
            loop = asyncio.get_event_loop()
            container = await loop.run_in_executor(None, lambda: client.containers.get(container_id))
            await loop.run_in_executor(None, lambda: container.stop(timeout=timeout))
            return True
        except Exception as exc:
            logger.warning("Container stop failed", error=str(exc))
            return False

    async def get_container_stats(self, container_id: str) -> Optional[dict]:
        """Get CPU and memory usage for a container."""
        client = await self._get_docker()
        if client is None or container_id.startswith("sim_"):
            import random
            return {"cpu_pct": random.uniform(5, 40), "memory_mb": random.uniform(50, 200)}
        try:
            loop = asyncio.get_event_loop()
            container = await loop.run_in_executor(None, lambda: client.containers.get(container_id))
            stats = await loop.run_in_executor(None, lambda: container.stats(stream=False))

            # Parse CPU
            cpu_delta = stats["cpu_stats"]["cpu_usage"]["total_usage"] - stats["precpu_stats"]["cpu_usage"]["total_usage"]
            system_delta = stats["cpu_stats"]["system_cpu_usage"] - stats["precpu_stats"]["system_cpu_usage"]
            num_cpus = stats["cpu_stats"].get("online_cpus", 1)
            cpu_pct = (cpu_delta / system_delta) * num_cpus * 100 if system_delta > 0 else 0

            # Parse memory
            mem_usage = stats["memory_stats"].get("usage", 0)
            memory_mb = mem_usage / (1024 * 1024)

            return {"cpu_pct": round(cpu_pct, 2), "memory_mb": round(memory_mb, 1)}
        except Exception:
            return None

    async def get_container_logs(self, container_id: str, tail: int = 100) -> list[str]:
        client = await self._get_docker()
        if client is None or container_id.startswith("sim_"):
            return [f"[SIM] Container {container_id} is running in simulation mode"]
        try:
            loop = asyncio.get_event_loop()
            container = await loop.run_in_executor(None, lambda: client.containers.get(container_id))
            raw = await loop.run_in_executor(None, lambda: container.logs(tail=tail, timestamps=True).decode("utf-8", errors="ignore"))
            return raw.splitlines()
        except Exception as exc:
            return [f"Error fetching logs: {exc}"]

    async def find_available_port(self) -> int:
        """Find an unused port in the agent port range."""
        import socket
        for port in range(PORT_RANGE_START, PORT_RANGE_END):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                try:
                    s.bind(("", port))
                    return port
                except OSError:
                    continue
        return PORT_RANGE_START  # fallback
