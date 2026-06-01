"""
Universal Agent Runtime API

POST   /runtime/                           Create & provision a new runtime
GET    /runtime/                           List runtimes
GET    /runtime/{id}                       Get runtime detail
PATCH  /runtime/{id}                       Update runtime config
DELETE /runtime/{id}                       Delete runtime

POST   /runtime/{id}/start                 Start runtime (load adapter / start container)
POST   /runtime/{id}/stop                  Stop runtime
POST   /runtime/{id}/restart              Restart runtime
POST   /runtime/{id}/analyze               Detect framework + capabilities
POST   /runtime/{id}/build                 Build container package

POST   /runtime/{id}/execute               Execute agent (sync)
POST   /runtime/{id}/stream                Execute agent (SSE stream)

GET    /runtime/{id}/status                Current status
GET    /runtime/{id}/health                Live health check
GET    /runtime/{id}/logs                  Build + runtime logs

GET    /runtime/{id}/sessions              List sessions
GET    /runtime/{id}/sessions/{sid}        Session detail
GET    /runtime/{id}/sessions/{sid}/executions  Executions in session
GET    /runtime/{id}/sessions/{sid}/events  Events in session

GET    /runtime/{id}/artifacts             Build artifacts (Dockerfile, shim, etc.)
GET    /runtime/{id}/artifacts/{type}      Specific artifact content
"""
from __future__ import annotations

import json
import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User
from src.repositories.runtime_repository import RuntimeRepository
from src.services.runtime.runtime_service import RuntimeService

from .schemas import (
    AnalyzeResponse, ArtifactResponse, CreateRuntimeRequest,
    ExecuteRequest, ExecuteResponse, ExecutionResponse, EventResponse,
    HealthResponse, RuntimeResponse, SessionResponse, StreamExecuteRequest,
    UpdateRuntimeRequest,
)

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/runtime", tags=["Agent Runtime"])


# ── CRUD ──────────────────────────────────────────────────────────────────────


@router.post("", response_model=RuntimeResponse, status_code=status.HTTP_201_CREATED)
async def create_runtime(
    body: CreateRuntimeRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RuntimeResponse:
    """Create a new agent runtime. Provision via /analyze then /build then /start."""
    repo = RuntimeRepository(session)

    if not body.github_url and not body.repository_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either github_url or repository_id",
        )

    runtime = await repo.create_runtime({
        "project_id": body.project_id,
        "repository_id": body.repository_id,
        "created_by": current_user.id,
        "name": body.name,
        "description": body.description,
        "github_url": body.github_url,
        "entrypoint": body.entrypoint,
        "agent_class": body.agent_class,
        "environment_vars": body.environment_vars or {},
        "runtime_config": body.runtime_config or {},
        "status": "pending",
    })

    # If a repository_id is given, kick off auto-provisioning as a background task
    if body.repository_id:
        try:
            from src.workers.runtime_tasks import provision_runtime_task
            provision_runtime_task.delay(str(runtime.id), str(body.repository_id))
        except Exception:
            logger.warning("Could not enqueue provision task — Celery may be offline")

    await session.commit()
    await session.refresh(runtime)
    return RuntimeResponse.model_validate(runtime)


@router.get("", response_model=list[RuntimeResponse])
async def list_runtimes(
    project_id: uuid.UUID = Query(...),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[RuntimeResponse]:
    repo = RuntimeRepository(session)
    runtimes = await repo.list_runtimes(project_id, status=status_filter, limit=limit, offset=offset)
    return [RuntimeResponse.model_validate(r) for r in runtimes]


@router.get("/{runtime_id}", response_model=RuntimeResponse)
async def get_runtime(
    runtime_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RuntimeResponse:
    repo = RuntimeRepository(session)
    runtime = await repo.get_runtime_with_capabilities(runtime_id)
    if not runtime:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Runtime not found")
    return RuntimeResponse.model_validate(runtime)


@router.patch("/{runtime_id}", response_model=RuntimeResponse)
async def update_runtime(
    runtime_id: uuid.UUID,
    body: UpdateRuntimeRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> RuntimeResponse:
    repo = RuntimeRepository(session)
    data = body.model_dump(exclude_none=True)
    runtime = await repo.update_runtime(runtime_id, data)
    if not runtime:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Runtime not found")
    await session.commit()
    return RuntimeResponse.model_validate(runtime)


@router.delete("/{runtime_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_runtime(
    runtime_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    repo = RuntimeRepository(session)
    await repo.delete_runtime(runtime_id)
    await session.commit()


# ── Lifecycle ─────────────────────────────────────────────────────────────────


@router.post("/{runtime_id}/analyze", response_model=AnalyzeResponse)
async def analyze_runtime(
    runtime_id: uuid.UUID,
    repo_path: str = Query(..., description="Local filesystem path to cloned repo"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> AnalyzeResponse:
    """Detect framework, agents, tools, models, and capabilities."""
    service = RuntimeService(session)
    try:
        detection = await service.analyze_repository(runtime_id, repo_path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return AnalyzeResponse(
        runtime_id=runtime_id,
        framework=detection.framework,
        confidence=detection.confidence,
        entrypoint=detection.entrypoint,
        detected_agents=detection.detected_agents,
        detected_tools=detection.detected_tools,
        detected_models=detection.detected_models,
        capabilities=detection.capabilities,
        signals=detection.signals,
    )


@router.post("/{runtime_id}/build")
async def build_runtime(
    runtime_id: uuid.UUID,
    repo_path: str = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Generate Dockerfile + runtime shim for the agent."""
    from src.repositories.runtime_repository import RuntimeRepository as RR
    from src.services.runtime.framework_detector import FrameworkDetector

    runtime = await RR(session).get_runtime(runtime_id)
    if not runtime:
        raise HTTPException(status_code=404, detail="Runtime not found")

    # Re-detect or use cached
    detector = FrameworkDetector()
    detection = detector.detect(repo_path)

    service = RuntimeService(session)
    try:
        await service.build_package(runtime_id, repo_path, detection)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return {"status": "built", "runtime_id": str(runtime_id)}


@router.post("/{runtime_id}/start")
async def start_runtime(
    runtime_id: uuid.UUID,
    repo_path: str = Query(..., description="Local path to the agent repo"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Start the agent runtime adapter."""
    service = RuntimeService(session)
    try:
        adapter = await service.start_adapter(runtime_id, repo_path)
        return {"status": "running", "runtime_id": str(runtime_id), "framework": service.get_adapter(runtime_id) and adapter.config.framework}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/{runtime_id}/stop")
async def stop_runtime(
    runtime_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    service = RuntimeService(session)
    await service.stop_adapter(runtime_id)
    return {"status": "stopped", "runtime_id": str(runtime_id)}


@router.post("/{runtime_id}/restart")
async def restart_runtime(
    runtime_id: uuid.UUID,
    repo_path: str = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    service = RuntimeService(session)
    await service.stop_adapter(runtime_id)
    await service.start_adapter(runtime_id, repo_path)
    return {"status": "running", "runtime_id": str(runtime_id)}


# ── Execution ─────────────────────────────────────────────────────────────────


@router.post("/{runtime_id}/execute", response_model=ExecuteResponse)
async def execute_agent(
    runtime_id: uuid.UUID,
    body: ExecuteRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ExecuteResponse:
    """Execute the agent synchronously."""
    service = RuntimeService(session)
    try:
        result = await service.execute(
            runtime_id=runtime_id,
            user_id=current_user.id,
            input_data=body.input,
            timeout=body.timeout,
        )
        return ExecuteResponse(**result)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except Exception as exc:
        logger.error("Execute error", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/{runtime_id}/stream", summary="Stream agent execution via SSE")
async def stream_agent(
    runtime_id: uuid.UUID,
    body: StreamExecuteRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> StreamingResponse:
    """Stream agent execution as Server-Sent Events."""
    service = RuntimeService(session)

    async def generate():
        try:
            async for event in service.stream_execute(
                runtime_id=runtime_id,
                user_id=current_user.id,
                input_data=body.input,
            ):
                payload = {
                    "type": event.event_type,
                    "content": event.content,
                    "tool": event.tool_name,
                    "model": event.model_name,
                    "error": event.error,
                    "metadata": event.metadata,
                }
                yield f"data: {json.dumps(payload)}\n\n"
        except RuntimeError as exc:
            yield f"data: {json.dumps({'type': 'error', 'content': str(exc)})}\n\n"
        except Exception as exc:
            logger.error("Stream error", error=str(exc))
            yield f"data: {json.dumps({'type': 'error', 'content': str(exc)})}\n\n"
        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── Status / Health / Logs ────────────────────────────────────────────────────


@router.get("/{runtime_id}/status")
async def get_status(
    runtime_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    repo = RuntimeRepository(session)
    runtime = await repo.get_runtime(runtime_id)
    if not runtime:
        raise HTTPException(status_code=404, detail="Runtime not found")
    return {
        "runtime_id": str(runtime_id),
        "status": runtime.status,
        "framework": runtime.framework,
        "is_healthy": runtime.is_healthy,
        "total_executions": runtime.total_executions,
        "total_cost_usd": runtime.total_cost_usd,
        "last_health_check": runtime.last_health_check.isoformat() if runtime.last_health_check else None,
    }


@router.get("/{runtime_id}/health", response_model=HealthResponse)
async def get_health(
    runtime_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> HealthResponse:
    service = RuntimeService(session)
    result = await service.health_check(runtime_id)
    from datetime import datetime, timezone
    return HealthResponse(
        runtime_id=runtime_id,
        is_healthy=result["is_healthy"],
        response_time_ms=result["response_time_ms"],
        message=result["message"],
        checked_at=datetime.now(timezone.utc),
    )


@router.get("/{runtime_id}/logs")
async def get_logs(
    runtime_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    repo = RuntimeRepository(session)
    runtime = await repo.get_runtime(runtime_id)
    if not runtime:
        raise HTTPException(status_code=404, detail="Runtime not found")
    return {
        "runtime_id": str(runtime_id),
        "build_log": runtime.build_log or "",
        "error_message": runtime.error_message or "",
    }


# ── Sessions & Executions ─────────────────────────────────────────────────────


@router.get("/{runtime_id}/sessions", response_model=list[SessionResponse])
async def list_sessions(
    runtime_id: uuid.UUID,
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[SessionResponse]:
    repo = RuntimeRepository(session)
    sessions = await repo.get_sessions(runtime_id, limit=limit)
    return [SessionResponse.model_validate(s) for s in sessions]


@router.get("/{runtime_id}/sessions/{session_id}", response_model=SessionResponse)
async def get_session_detail(
    runtime_id: uuid.UUID,
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> SessionResponse:
    repo = RuntimeRepository(session)
    sess = await repo.get_session(session_id)
    if not sess or sess.runtime_id != runtime_id:
        raise HTTPException(status_code=404, detail="Session not found")
    return SessionResponse.model_validate(sess)


@router.get("/{runtime_id}/sessions/{session_id}/executions", response_model=list[ExecutionResponse])
async def list_executions(
    runtime_id: uuid.UUID,
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[ExecutionResponse]:
    repo = RuntimeRepository(session)
    execs = await repo.get_executions(session_id)
    return [ExecutionResponse.model_validate(e) for e in execs]


@router.get("/{runtime_id}/sessions/{session_id}/events", response_model=list[EventResponse])
async def list_events(
    runtime_id: uuid.UUID,
    session_id: uuid.UUID,
    execution_id: Optional[uuid.UUID] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[EventResponse]:
    from sqlalchemy import select
    from src.modules.runtime.models import RuntimeEvent

    stmt = select(RuntimeEvent).where(RuntimeEvent.session_id == session_id)
    if execution_id:
        stmt = stmt.where(RuntimeEvent.execution_id == execution_id)
    stmt = stmt.order_by(RuntimeEvent.occurred_at.asc()).limit(500)
    result = await session.execute(stmt)
    events = result.scalars().all()
    return [EventResponse.model_validate(e) for e in events]


# ── Artifacts ─────────────────────────────────────────────────────────────────


@router.get("/{runtime_id}/artifacts", response_model=list[ArtifactResponse])
async def list_artifacts(
    runtime_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[ArtifactResponse]:
    repo = RuntimeRepository(session)
    artifacts = await repo.get_all_artifacts(runtime_id)
    return [ArtifactResponse.model_validate(a) for a in artifacts]


@router.get("/{runtime_id}/artifacts/{artifact_type}", response_model=ArtifactResponse)
async def get_artifact(
    runtime_id: uuid.UUID,
    artifact_type: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ArtifactResponse:
    repo = RuntimeRepository(session)
    artifact = await repo.get_artifact(runtime_id, artifact_type)
    if not artifact:
        raise HTTPException(status_code=404, detail=f"Artifact '{artifact_type}' not found")
    return ArtifactResponse.model_validate(artifact)
