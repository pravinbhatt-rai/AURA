"""
Universal Agent Importer API

POST   /imports/github              Start import from GitHub URL
GET    /imports/{id}                Get import job status
GET    /imports/{id}/stream         SSE stream of import progress
GET    /imports/{id}/report         Full quality report
GET    /imports/{id}/package        Download aura_package.yaml
GET    /imports/{id}/adapter        Download adapter code
POST   /imports/{id}/deploy         Deploy the imported agent
GET    /imports                     List all import jobs for a project
"""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.importer.models import ImportJob, ImportReport, ImportVersion
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/imports", tags=["Universal Agent Importer"])

# In-memory SSE queues keyed by job_id (cleared after job completes)
_sse_queues: dict[str, asyncio.Queue] = {}


# ── Schemas ───────────────────────────────────────────────────────────────────

class ImportRequest(BaseModel):
    project_id: uuid.UUID
    github_url: str = Field(..., description="Public GitHub repository URL")
    branch: str = Field("main", description="Branch to import from")


class ImportJobResponse(BaseModel):
    id: str
    project_id: str
    github_url: str
    repo_name: Optional[str]
    repo_owner: Optional[str]
    branch: str
    status: str
    current_stage: Optional[str]
    progress_pct: float
    error_message: Optional[str]
    processing_ms: Optional[float]
    created_at: str
    updated_at: str


# ── Start import ──────────────────────────────────────────────────────────────

@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def start_import(
    body: ImportRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    # Validate GitHub URL
    if "github.com" not in body.github_url:
        raise HTTPException(status_code=400, detail="Only GitHub URLs are supported")

    job = ImportJob(
        project_id=body.project_id,
        created_by=current_user.id,
        github_url=body.github_url.strip(),
        branch=body.branch,
        status="pending",
        progress_pct=0.0,
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)

    job_id = str(job.id)
    _sse_queues[job_id] = asyncio.Queue(maxsize=200)

    background_tasks.add_task(_run_import, job_id, body.github_url, body.branch)

    logger.info("Import job created", job_id=job_id, url=body.github_url)
    return {"job_id": job_id, "status": "pending", "stream_url": f"/api/v1/imports/{job_id}/stream"}


# ── SSE Stream ────────────────────────────────────────────────────────────────

@router.get("/{job_id}/stream")
async def stream_import(
    job_id: str,
    current_user: User = Depends(get_current_active_user),
) -> StreamingResponse:
    queue = _sse_queues.get(job_id)

    async def event_generator():
        if not queue:
            yield _sse_event({"type": "error", "message": "Job not found or already completed"})
            return

        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                yield _sse_event(event)
                if event.get("type") in ("complete", "error"):
                    break
            except asyncio.TimeoutError:
                yield _sse_event({"type": "ping"})

    return StreamingResponse(event_generator(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _sse_event(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


# ── Job status ────────────────────────────────────────────────────────────────

@router.get("/{job_id}", response_model=ImportJobResponse)
async def get_import_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ImportJobResponse:
    job = await session.get(ImportJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")
    return _job_to_response(job)


# ── Report ────────────────────────────────────────────────────────────────────

@router.get("/{job_id}/report")
async def get_import_report(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select
    stmt = select(ImportReport).where(ImportReport.job_id == job_id)
    report = (await session.execute(stmt)).scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not available — import may still be in progress")

    return {
        "job_id": str(job_id),
        "framework": {
            "primary": report.primary_framework,
            "confidence": report.framework_confidence,
            "all": report.all_frameworks or [],
        },
        "capabilities": report.capabilities or [],
        "tools": report.tools or [],
        "models": report.models or [],
        "memory_systems": report.memory_systems or [],
        "runtime_profile": report.runtime_profile or {},
        "secrets_required": report.secrets_required or [],
        "validation": {
            "passed": report.validation_passed,
            "score": report.validation_score,
            "issues": report.validation_issues or [],
        },
        "compatibility_score": report.compatibility_score,
        "deployment_readiness": report.deployment_readiness,
        "risk_factors": report.risk_factors or [],
        "recommendations": report.recommendations or [],
        "adapter": {
            "type": report.adapter_type,
        },
        "files_analyzed": report.files_analyzed,
        "lines_analyzed": report.lines_analyzed,
        "evidence_summary": report.evidence_summary or {},
        "quality_report": report.quality_report or {},
    }


# ── Package download ──────────────────────────────────────────────────────────

@router.get("/{job_id}/package")
async def get_package_yaml(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> PlainTextResponse:
    from sqlalchemy import select
    stmt = select(ImportReport).where(ImportReport.job_id == job_id)
    report = (await session.execute(stmt)).scalar_one_or_none()
    if not report or not report.aura_package_yaml:
        raise HTTPException(status_code=404, detail="Package not available")
    return PlainTextResponse(report.aura_package_yaml, media_type="application/x-yaml",
                              headers={"Content-Disposition": "attachment; filename=aura_package.yaml"})


# ── Adapter download ──────────────────────────────────────────────────────────

@router.get("/{job_id}/adapter")
async def get_adapter_code(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> PlainTextResponse:
    from sqlalchemy import select
    stmt = select(ImportReport).where(ImportReport.job_id == job_id)
    report = (await session.execute(stmt)).scalar_one_or_none()
    if not report or not report.adapter_code:
        raise HTTPException(status_code=404, detail="Adapter not available")
    filename = f"aura_adapter_{report.adapter_type}.py"
    return PlainTextResponse(report.adapter_code, media_type="text/x-python",
                              headers={"Content-Disposition": f"attachment; filename={filename}"})


# ── List jobs ─────────────────────────────────────────────────────────────────

@router.get("")
async def list_imports(
    project_id: uuid.UUID = Query(...),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    stmt = (
        select(ImportJob)
        .where(ImportJob.project_id == project_id)
        .order_by(ImportJob.created_at.desc())
        .limit(limit)
    )
    jobs = (await session.execute(stmt)).scalars().all()
    return [_job_to_dict(j) for j in jobs]


# ── Background runner ─────────────────────────────────────────────────────────

async def _run_import(job_id: str, github_url: str, branch: str) -> None:
    """
    Runs the full import pipeline in a background task.
    Updates the DB job row and pushes SSE events throughout.
    """
    from src.core.database.session import AsyncSessionFactory as AsyncSessionLocal
    from src.services.importer.import_pipeline import ImportPipeline, ImportProgress

    queue = _sse_queues.get(job_id)

    def on_progress(p: ImportProgress) -> None:
        if queue:
            try:
                queue.put_nowait({
                    "type": "progress",
                    "stage": p.stage,
                    "progress_pct": p.progress_pct,
                    "message": p.message,
                })
            except asyncio.QueueFull:
                pass

    async with AsyncSessionLocal() as db:
        try:
            # Mark running
            job = await db.get(ImportJob, uuid.UUID(job_id))
            if not job:
                return
            job.status = "cloning"
            job.current_stage = "cloning"
            await db.commit()

            pipeline = ImportPipeline(on_progress=on_progress)
            result = await pipeline.run(job_id=job_id, github_url=github_url, branch=branch)

            # Persist results
            job = await db.get(ImportJob, uuid.UUID(job_id))
            if job:
                job.status = "complete"
                job.current_stage = "complete"
                job.progress_pct = 100.0
                job.commit_sha = result.commit_sha
                job.branch = result.branch
                job.repo_name = result.repo_name
                job.repo_owner = result.repo_owner
                job.processing_ms = result.processing_ms
                job.updated_at = datetime.now(timezone.utc)

            report = ImportReport(
                job_id=uuid.UUID(job_id),
                primary_framework=result.primary_framework,
                framework_confidence=result.framework_confidence,
                all_frameworks=result.all_frameworks,
                capabilities=result.capabilities,
                tools=result.tools,
                models=result.models,
                memory_systems=result.memory_systems,
                runtime_profile=result.runtime_profile,
                secrets_required=result.secrets_required,
                compatibility_score=result.compatibility_score,
                deployment_readiness=result.deployment_readiness,
                risk_factors=result.report.get("risks", []),
                recommendations=result.report.get("recommendations", []),
                validation_passed=result.validation_passed,
                validation_score=result.validation_score,
                validation_issues=result.validation_issues,
                adapter_code=result.adapter_code,
                adapter_type=result.adapter_type,
                aura_package_yaml=result.aura_package_yaml,
                files_analyzed=result.files_analyzed,
                lines_analyzed=result.lines_analyzed,
                evidence_summary=result.evidence_summary,
                quality_report=result.report,
            )
            db.add(report)

            # Record version
            version = ImportVersion(
                job_id=uuid.UUID(job_id),
                commit_sha=result.commit_sha,
                branch=result.branch,
                change_summary={"first_import": True},
            )
            db.add(version)
            await db.commit()

            if queue:
                queue.put_nowait({
                    "type": "complete",
                    "job_id": job_id,
                    "framework": result.primary_framework,
                    "compatibility_score": result.compatibility_score,
                    "deployment_ready": result.compatibility_score >= 60,
                    "processing_ms": result.processing_ms,
                })

            logger.info(
                "Import complete",
                job_id=job_id,
                framework=result.primary_framework,
                score=result.compatibility_score,
                ms=result.processing_ms,
            )

        except Exception as exc:
            logger.error("Import failed", job_id=job_id, error=str(exc))
            async with AsyncSessionLocal() as err_db:
                job = await err_db.get(ImportJob, uuid.UUID(job_id))
                if job:
                    job.status = "failed"
                    job.error_message = str(exc)[:1000]
                    job.updated_at = datetime.now(timezone.utc)
                    await err_db.commit()

            if queue:
                queue.put_nowait({"type": "error", "message": str(exc)[:200]})

        finally:
            # Clean up the SSE queue after a short delay
            await asyncio.sleep(30)
            _sse_queues.pop(job_id, None)


# ── Serialisers ───────────────────────────────────────────────────────────────

def _job_to_response(job: ImportJob) -> ImportJobResponse:
    return ImportJobResponse(
        id=str(job.id),
        project_id=str(job.project_id),
        github_url=job.github_url,
        repo_name=job.repo_name,
        repo_owner=job.repo_owner,
        branch=job.branch,
        status=job.status,
        current_stage=job.current_stage,
        progress_pct=job.progress_pct,
        error_message=job.error_message,
        processing_ms=job.processing_ms,
        created_at=job.created_at.isoformat(),
        updated_at=job.updated_at.isoformat(),
    )


def _job_to_dict(job: ImportJob) -> dict:
    return {
        "id": str(job.id),
        "github_url": job.github_url,
        "repo_name": job.repo_name,
        "repo_owner": job.repo_owner,
        "branch": job.branch,
        "status": job.status,
        "progress_pct": job.progress_pct,
        "processing_ms": job.processing_ms,
        "created_at": job.created_at.isoformat(),
    }
