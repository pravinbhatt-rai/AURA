"""
Capability Extraction Engine API

POST   /capabilities/extract                 Trigger extraction (async)
POST   /capabilities/extract/sync            Trigger extraction (sync, returns full result)
GET    /capabilities/repository/{id}         Full capability profile for a repository
GET    /capabilities/repository/{id}/capabilities  List capabilities
GET    /capabilities/repository/{id}/skills   List skills
GET    /capabilities/repository/{id}/workflows List workflows
GET    /capabilities/repository/{id}/roles    List roles
GET    /capabilities/repository/{id}/fingerprint  Fingerprint
GET    /capabilities/repository/{id}/similar  Similar repositories
GET    /capabilities/runs/{run_id}           Extraction run status
GET    /capabilities/taxonomy               Full taxonomy tree
"""
from __future__ import annotations

import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User

from .schemas import (
    ExtractRequest, FullExtractionResponse, ExtractionRunResponse,
    FingerprintResponse, SimilarRepoResponse, SimilarityRequest,
    TaxonomyNodeResponse,
)

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/capabilities", tags=["Capability Extraction"])


# ── Extraction ────────────────────────────────────────────────────────────────


@router.post("/extract", response_model=ExtractionRunResponse, status_code=status.HTTP_202_ACCEPTED)
async def trigger_extraction(
    body: ExtractRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ExtractionRunResponse:
    """
    Trigger capability extraction for a repository.
    Runs asynchronously. Poll /runs/{run_id} for status.
    """
    from src.modules.capabilities.models import CapabilityExtractionRun
    from datetime import datetime, timezone

    run = CapabilityExtractionRun(
        repository_id=body.repository_id,
        triggered_by=current_user.id,
        status="pending",
        repo_path=body.repo_path,
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)

    if body.async_run:
        try:
            from src.workers.capabilities_tasks import extract_capabilities_task
            extract_capabilities_task.delay(str(run.id), str(body.repository_id), body.repo_path)
        except Exception:
            logger.warning("Celery not available — running in background thread")
            background_tasks.add_task(
                _run_extraction_sync,
                run_id=run.id,
                repository_id=body.repository_id,
                repo_path=body.repo_path,
            )
    else:
        background_tasks.add_task(
            _run_extraction_sync,
            run_id=run.id,
            repository_id=body.repository_id,
            repo_path=body.repo_path,
        )

    return ExtractionRunResponse.model_validate(run)


@router.post("/extract/sync", response_model=FullExtractionResponse)
async def extract_sync(
    body: ExtractRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> FullExtractionResponse:
    """
    Run extraction synchronously and return full result immediately.
    Use for small repos or debugging.
    """
    from src.services.capabilities.pipeline import CapabilityPipeline

    pipeline = CapabilityPipeline()
    result = pipeline.run(
        repository_id=str(body.repository_id),
        repo_path=body.repo_path,
    )

    # Persist asynchronously
    from src.modules.capabilities.models import CapabilityExtractionRun
    run = CapabilityExtractionRun(
        repository_id=body.repository_id,
        triggered_by=current_user.id,
        status="completed" if not result.error else "failed",
        repo_path=body.repo_path,
        files_analyzed=result.files_analyzed,
        signals_found=result.signals_found,
        capabilities_found=len(result.capabilities),
        skills_found=len(result.skills),
        duration_ms=result.duration_ms,
        error_message=result.error,
    )
    session.add(run)
    await session.flush()

    await _persist_result(session, run.id, body.repository_id, result)
    await session.commit()

    return FullExtractionResponse(
        run_id=str(run.id),
        repository_id=str(body.repository_id),
        primary_domain=result.primary_domain,
        capabilities=[i.to_dict() for i in result.capabilities],
        skills=[i.to_dict() for i in result.skills],
        workflows=[i.to_dict() for i in result.workflows],
        roles=[i.to_dict() for i in result.roles],
        tools=[i.to_dict() for i in result.tools],
        models=[i.to_dict() for i in result.models],
        memory_systems=[i.to_dict() for i in result.memory_systems],
        fingerprint=result.fingerprint,
        files_analyzed=result.files_analyzed,
        signals_found=result.signals_found,
        duration_ms=result.duration_ms,
        error=result.error,
    )


# ── Repository capability profile ────────────────────────────────────────────


@router.get("/repository/{repository_id}")
async def get_profile(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Full capability profile for a repository."""
    from sqlalchemy import select
    from src.modules.capabilities.models import (
        RepositoryCapability, RepositorySkill, RepositoryWorkflow,
        RepositoryRole, RepositoryFingerprint,
    )

    async def fetch(Model, filter_col):
        stmt = select(Model).where(filter_col == repository_id).order_by(
            Model.confidence.desc()
        ).limit(100)
        r = await session.execute(stmt)
        return r.scalars().all()

    caps = await fetch(RepositoryCapability, RepositoryCapability.repository_id)
    skills = await fetch(RepositorySkill, RepositorySkill.repository_id)
    workflows = await fetch(RepositoryWorkflow, RepositoryWorkflow.repository_id)
    roles = await fetch(RepositoryRole, RepositoryRole.repository_id)

    fp_stmt = select(RepositoryFingerprint).where(RepositoryFingerprint.repository_id == repository_id)
    fp_row = (await session.execute(fp_stmt)).scalar_one_or_none()

    return {
        "repository_id": str(repository_id),
        "primary_domain": fp_row.primary_domain if fp_row else None,
        "capabilities": [
            {"name": c.capability_name, "confidence": c.confidence, "category": c.category}
            for c in caps
        ],
        "skills": [
            {"name": s.skill_name, "parent": s.parent_capability, "confidence": s.confidence}
            for s in skills
        ],
        "workflows": [
            {"name": w.workflow_name, "type": w.workflow_type, "steps": len(w.steps or [])}
            for w in workflows
        ],
        "roles": [
            {"name": r.role_name, "type": r.role_type, "confidence": r.confidence}
            for r in roles
        ],
        "fingerprint": {
            "hash": fp_row.fingerprint_hash,
            "primary_domain": fp_row.primary_domain,
            "coverage_score": fp_row.coverage_score,
            "complexity_score": fp_row.complexity_score,
        } if fp_row else None,
    }


@router.get("/repository/{repository_id}/capabilities")
async def get_capabilities(
    repository_id: uuid.UUID,
    min_confidence: float = Query(0.0, ge=0.0, le=1.0),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    from src.modules.capabilities.models import RepositoryCapability
    stmt = (
        select(RepositoryCapability)
        .where(
            RepositoryCapability.repository_id == repository_id,
            RepositoryCapability.confidence >= min_confidence,
        )
        .order_by(RepositoryCapability.confidence.desc())
        .limit(50)
    )
    rows = (await session.execute(stmt)).scalars().all()
    return [
        {
            "name": r.capability_name,
            "category": r.category,
            "confidence": r.confidence,
            "evidence_count": r.evidence_count,
            "evidence": (r.evidence or [])[:5],
        }
        for r in rows
    ]


@router.get("/repository/{repository_id}/skills")
async def get_skills(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    from src.modules.capabilities.models import RepositorySkill
    stmt = select(RepositorySkill).where(RepositorySkill.repository_id == repository_id).order_by(RepositorySkill.confidence.desc()).limit(50)
    rows = (await session.execute(stmt)).scalars().all()
    return [{"name": r.skill_name, "parent": r.parent_capability, "confidence": r.confidence} for r in rows]


@router.get("/repository/{repository_id}/workflows")
async def get_workflows(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    from src.modules.capabilities.models import RepositoryWorkflow
    stmt = select(RepositoryWorkflow).where(RepositoryWorkflow.repository_id == repository_id).limit(30)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        {"name": r.workflow_name, "type": r.workflow_type, "steps": r.steps or [],
         "agents": r.agents_involved or [], "has_cycles": r.has_cycles, "confidence": r.confidence}
        for r in rows
    ]


@router.get("/repository/{repository_id}/roles")
async def get_roles(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    from src.modules.capabilities.models import RepositoryRole
    stmt = select(RepositoryRole).where(RepositoryRole.repository_id == repository_id).order_by(RepositoryRole.confidence.desc())
    rows = (await session.execute(stmt)).scalars().all()
    return [{"name": r.role_name, "type": r.role_type, "confidence": r.confidence, "class": r.agent_class} for r in rows]


@router.get("/repository/{repository_id}/fingerprint", response_model=FingerprintResponse)
async def get_fingerprint(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> FingerprintResponse:
    from sqlalchemy import select
    from src.modules.capabilities.models import RepositoryFingerprint
    stmt = select(RepositoryFingerprint).where(RepositoryFingerprint.repository_id == repository_id)
    fp = (await session.execute(stmt)).scalar_one_or_none()
    if not fp:
        raise HTTPException(status_code=404, detail="No fingerprint found. Run extraction first.")
    return FingerprintResponse.model_validate(fp)


@router.post("/repository/{repository_id}/similar", response_model=list[SimilarRepoResponse])
async def find_similar(
    repository_id: uuid.UUID,
    body: SimilarityRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[SimilarRepoResponse]:
    """Find repositories with similar capability fingerprints."""
    from sqlalchemy import select
    from src.modules.capabilities.models import RepositoryFingerprint
    from src.services.capabilities.fingerprint import FingerprintGenerator

    stmt = select(RepositoryFingerprint).where(RepositoryFingerprint.repository_id == repository_id)
    source_fp = (await session.execute(stmt)).scalar_one_or_none()
    if not source_fp or not source_fp.capability_vector:
        raise HTTPException(status_code=404, detail="Source fingerprint not found")

    all_stmt = select(RepositoryFingerprint).where(RepositoryFingerprint.repository_id != repository_id).limit(500)
    all_fps = (await session.execute(all_stmt)).scalars().all()

    gen = FingerprintGenerator()
    results: list[SimilarRepoResponse] = []
    for fp in all_fps:
        if not fp.capability_vector:
            continue
        sim = gen.cosine_similarity(source_fp.capability_vector, fp.capability_vector)
        if sim >= body.min_similarity:
            shared = [k for k in source_fp.capability_vector if k in fp.capability_vector]
            results.append(SimilarRepoResponse(
                repository_id=str(fp.repository_id),
                similarity_score=sim,
                primary_domain=fp.primary_domain,
                fingerprint_hash=fp.fingerprint_hash,
                shared_capabilities=shared[:10],
            ))

    results.sort(key=lambda x: x.similarity_score, reverse=True)
    return results[:body.top_k]


# ── Run status ────────────────────────────────────────────────────────────────


@router.get("/runs/{run_id}", response_model=ExtractionRunResponse)
async def get_run(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ExtractionRunResponse:
    from src.modules.capabilities.models import CapabilityExtractionRun
    run = await session.get(CapabilityExtractionRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return ExtractionRunResponse.model_validate(run)


# ── Taxonomy ──────────────────────────────────────────────────────────────────


@router.get("/taxonomy", response_model=list[TaxonomyNodeResponse])
async def get_taxonomy(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[TaxonomyNodeResponse]:
    """Return the full capability taxonomy tree."""
    from src.services.capabilities.taxonomy import TAXONOMY, get_lookups
    lookups = get_lookups()
    results = []
    for entry in TAXONOMY:
        if category and entry.category != category:
            continue
        results.append(TaxonomyNodeResponse(
            name=entry.name,
            display_name=entry.display_name,
            category=entry.category,
            parent=entry.parent,
            description=entry.description,
            occurrence_count=0,
            confidence_base=entry.confidence_base,
        ))
    return results


# ── Private helpers ───────────────────────────────────────────────────────────


async def _run_extraction_sync(
    run_id: uuid.UUID,
    repository_id: uuid.UUID,
    repo_path: str,
) -> None:
    """Background task helper — runs pipeline and persists."""
    from datetime import datetime, timezone
    from src.core.database.session import AsyncSessionFactory
    from src.services.capabilities.pipeline import CapabilityPipeline
    from src.modules.capabilities.models import CapabilityExtractionRun

    async with AsyncSessionFactory() as session:
        run = await session.get(CapabilityExtractionRun, run_id)
        if not run:
            return

        run.status = "running"
        run.started_at = datetime.now(timezone.utc)
        await session.commit()

        try:
            pipeline = CapabilityPipeline()
            result = pipeline.run(repository_id=str(repository_id), repo_path=repo_path)

            run.status = "completed" if not result.error else "failed"
            run.files_analyzed = result.files_analyzed
            run.signals_found = result.signals_found
            run.capabilities_found = len(result.capabilities)
            run.skills_found = len(result.skills)
            run.duration_ms = result.duration_ms
            run.error_message = result.error
            run.completed_at = datetime.now(timezone.utc)

            await _persist_result(session, run_id, repository_id, result)
            await session.commit()

        except Exception as exc:
            run.status = "failed"
            run.error_message = str(exc)
            run.completed_at = datetime.now(timezone.utc)
            await session.commit()
            logger.error("Background extraction failed", error=str(exc))


async def _persist_result(session, run_id, repository_id, result) -> None:
    """Persist all extracted items to DB."""
    from src.modules.capabilities.models import (
        RepositoryCapability, RepositorySkill, RepositoryWorkflow,
        RepositoryRole, RepositoryFingerprint,
    )
    from sqlalchemy import delete

    # Clear old data for this repository
    for Model in (RepositoryCapability, RepositorySkill, RepositoryWorkflow, RepositoryRole):
        await session.execute(delete(Model).where(Model.repository_id == repository_id))

    # Insert capabilities
    for item in result.capabilities:
        session.add(RepositoryCapability(
            repository_id=repository_id,
            extraction_run_id=run_id,
            capability_name=item.name,
            category=item.extra.get("category", "capability"),
            confidence=item.confidence,
            evidence=[e.to_dict() for e in item.evidence],
            evidence_count=len(item.evidence),
        ))

    # Insert skills
    for item in result.skills:
        session.add(RepositorySkill(
            repository_id=repository_id,
            extraction_run_id=run_id,
            skill_name=item.name,
            parent_capability=item.extra.get("parent"),
            confidence=item.confidence,
            evidence=[e.to_dict() for e in item.evidence],
        ))

    # Insert workflows
    for item in result.workflows:
        session.add(RepositoryWorkflow(
            repository_id=repository_id,
            extraction_run_id=run_id,
            workflow_name=item.name,
            workflow_type=item.extra.get("workflow_type", "unknown"),
            entry_point=item.extra.get("entry_point"),
            steps=item.extra.get("steps", []),
            agents_involved=item.extra.get("agents_involved", []),
            has_cycles=item.extra.get("has_cycles", False),
            confidence=item.confidence,
        ))

    # Insert roles
    for item in result.roles:
        session.add(RepositoryRole(
            repository_id=repository_id,
            extraction_run_id=run_id,
            role_name=item.name,
            role_type=item.extra.get("role_type", "unknown"),
            confidence=item.confidence,
            evidence=[e.to_dict() for e in item.evidence],
        ))

    # Upsert fingerprint
    from sqlalchemy import select
    fp_stmt = select(RepositoryFingerprint).where(RepositoryFingerprint.repository_id == repository_id)
    fp = (await session.execute(fp_stmt)).scalar_one_or_none()
    fp_data = result.fingerprint or {}

    if fp:
        for k, v in fp_data.items():
            setattr(fp, k, v)
    else:
        fp = RepositoryFingerprint(
            repository_id=repository_id,
            extraction_run_id=run_id,
            **{k: v for k, v in fp_data.items() if hasattr(RepositoryFingerprint, k)},
        )
        session.add(fp)

    await session.flush()

    # Update co-occurrences for learning
    cap_names = [i.name for i in result.capabilities if i.confidence > 0.5]
    from src.modules.capabilities.models import CapabilityCoOccurrence
    for i, a in enumerate(cap_names):
        for b in cap_names[i+1:]:
            pair = (min(a, b), max(a, b))
            from sqlalchemy import text
            await session.execute(
                text("""
                    INSERT INTO capability_co_occurrences (id, capability_a, capability_b, co_occurrence_count, last_seen_at)
                    VALUES (gen_random_uuid(), :a, :b, 1, now())
                    ON CONFLICT (capability_a, capability_b) DO UPDATE
                    SET co_occurrence_count = capability_co_occurrences.co_occurrence_count + 1,
                        last_seen_at = now()
                """),
                {"a": pair[0], "b": pair[1]},
            )
