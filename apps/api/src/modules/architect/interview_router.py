"""
Requirement Collection Engine API

POST   /architect/start              Start interview (extract facts, plan questions)
POST   /architect/answer             Submit answer to current question
GET    /architect/session/{id}       Get full interview state
GET    /architect/questions/{id}     Get all questions for session
GET    /architect/completeness/{id}  Get completeness score
POST   /architect/finalize/{id}      Generate final architecture
GET    /architect/requirements/{id}  Get collected requirements
GET    /architect/registry/blueprints List all domain blueprints
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/architect", tags=["Architect Interview"])


# ── Request/Response schemas ──────────────────────────────────────────────────

class StartRequest(BaseModel):
    project_id: uuid.UUID
    requirement: str = Field(..., min_length=5, max_length=2000,
                              description="Natural language description of the system to build")
    initial_context: Optional[dict[str, str]] = None


class AnswerRequest(BaseModel):
    interview_id: str
    question_id: Optional[str] = None
    req_key: str
    answer: str = Field(..., min_length=1, max_length=1000)


class FinalizeRequest(BaseModel):
    interview_id: str


# ── Endpoints ─────────────────────────────────────────────────────────────────


@router.post("/start", status_code=status.HTTP_201_CREATED)
async def start_interview(
    body: StartRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """
    Start a requirement collection interview.

    Immediately:
    1. Classifies the domain
    2. Extracts facts from the requirement text
    3. Detects what's missing
    4. Returns the first question (or signals complete if enough info)
    """
    from src.services.architect.interview_service import ArchitectInterviewService
    from src.modules.architect.models import ArchitectSession
    from src.modules.architect.interview_models import ArchitectInterviewState, ArchitectRequirement, ArchitectQuestion

    service = ArchitectInterviewService()

    # Create architect session
    arch_session = ArchitectSession(
        project_id=body.project_id,
        created_by=current_user.id,
        user_requirement=body.requirement,
        status="collecting",
    )
    session.add(arch_session)
    await session.flush()

    # Run start
    result = service.start(body.requirement, body.initial_context)

    # Create interview state
    interview = ArchitectInterviewState(
        session_id=arch_session.id,
        project_id=body.project_id,
        created_by=current_user.id,
        state=result.state,
        domain=result.domain,
        initial_requirement=body.requirement,
        extracted_facts=result.extracted_facts,
        total_questions_planned=result.total_questions,
        completeness_score=result.completeness,
        critical_missing_count=result.critical_missing,
    )
    # Override UUID with the service-generated one
    interview.id = uuid.UUID(result.interview_id)
    session.add(interview)
    await session.flush()

    # Persist extracted facts as requirements
    for key, value in result.extracted_facts.items():
        req = ArchitectRequirement(
            interview_id=interview.id,
            project_id=body.project_id,
            req_key=key,
            req_category="extracted",
            req_value=value,
            raw_value=value,
            source="initial_text",
            confidence=0.85,
        )
        session.add(req)

    # Persist first question
    if result.first_question:
        q = result.first_question
        question_row = ArchitectQuestion(
            interview_id=interview.id,
            question_index=0,
            req_key=q["req_key"],
            req_category=q["category"],
            question_text=q["question"],
            question_type=q.get("type", "single_choice"),
            options=[{"value": c["value"], "label": c["label"]} for c in q.get("choices", [])],
            placeholder=q.get("placeholder"),
            why_asking=q.get("why"),
            example_answer=q.get("example", "").replace("e.g., ", ""),
            is_critical=q.get("is_critical", False),
            blocks=q.get("unblocks", []),
            status="asked",
        )
        session.add(question_row)

    await session.commit()

    logger.info("Interview started", interview_id=result.interview_id, domain=result.domain)

    return {
        "interview_id": result.interview_id,
        "session_id": str(arch_session.id),
        "state": result.state,
        "domain": result.domain,
        "domain_confidence": round(result.domain_confidence * 100, 1),
        "extracted_facts": result.extracted_facts,
        "completeness": result.completeness,
        "critical_missing": result.critical_missing,
        "total_questions": result.total_questions,
        "current_question": result.first_question,
        "message": result.message,
        "ready_to_finalize": result.ready_to_finalize,
    }


@router.post("/answer")
async def submit_answer(
    body: AnswerRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """
    Submit an answer to the current question.
    Returns next question or signals completion.
    """
    from sqlalchemy import select
    from src.services.architect.interview_service import ArchitectInterviewService
    from src.modules.architect.interview_models import (
        ArchitectInterviewState, ArchitectRequirement, ArchitectQuestion, ArchitectAnswer,
    )

    # Load interview
    try:
        iid = uuid.UUID(body.interview_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid interview_id")

    stmt = select(ArchitectInterviewState).where(ArchitectInterviewState.id == iid)
    interview = (await session.execute(stmt)).scalar_one_or_none()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    # Load existing collected requirements
    req_stmt = select(ArchitectRequirement).where(ArchitectRequirement.interview_id == iid)
    req_rows = (await session.execute(req_stmt)).scalars().all()
    collected = {r.req_key: r.req_value for r in req_rows}

    # Load questions queue
    q_stmt = select(ArchitectQuestion).where(
        ArchitectQuestion.interview_id == iid,
        ArchitectQuestion.status == "pending",
    ).order_by(ArchitectQuestion.question_index)
    pending_qs = (await session.execute(q_stmt)).scalars().all()
    questions_queue = [{"req_key": q.req_key} for q in pending_qs]

    service = ArchitectInterviewService()
    result = service.answer(
        interview_id=body.interview_id,
        domain=interview.domain or "generic",
        collected=collected,
        questions_queue=questions_queue,
        current_index=interview.current_question_index,
        answered_key=body.req_key,
        raw_answer=body.answer,
    )

    # Persist answer as requirement
    existing = next((r for r in req_rows if r.req_key == body.req_key), None)
    if existing:
        existing.req_value = result.parsed_value
        existing.raw_value = body.answer
        existing.source = "answer"
        existing.version += 1
        existing.updated_at = datetime.now(timezone.utc)
    else:
        session.add(ArchitectRequirement(
            interview_id=iid,
            project_id=interview.project_id,
            req_key=body.req_key,
            req_category="answered",
            req_value=result.parsed_value,
            raw_value=body.answer,
            source="answer",
            confidence=0.95,
        ))

    # Persist answer record
    if body.question_id:
        try:
            qid = uuid.UUID(body.question_id)
            session.add(ArchitectAnswer(
                question_id=qid,
                interview_id=iid,
                raw_answer=body.answer,
                parsed_value=result.parsed_value,
                confidence=0.95,
            ))
        except ValueError:
            pass

    # Persist next question
    if result.next_question:
        nq = result.next_question
        session.add(ArchitectQuestion(
            interview_id=iid,
            question_index=interview.current_question_index + 1,
            req_key=nq["req_key"],
            req_category=nq["category"],
            question_text=nq["question"],
            question_type=nq.get("type", "single_choice"),
            options=[{"value": c["value"], "label": c["label"]} for c in nq.get("choices", [])],
            placeholder=nq.get("placeholder"),
            why_asking=nq.get("why"),
            is_critical=nq.get("is_critical", False),
            blocks=nq.get("unblocks", []),
            status="asked",
        ))

    # Update interview state
    interview.state = result.state
    interview.questions_asked = interview.questions_asked + 1
    interview.current_question_index = interview.current_question_index + 1
    interview.completeness_score = result.completeness
    interview.critical_missing_count = result.critical_missing
    interview.updated_at = datetime.now(timezone.utc)
    if result.ready_to_finalize:
        interview.completed_at = datetime.now(timezone.utc)

    await session.commit()

    return {
        "interview_id": body.interview_id,
        "state": result.state,
        "answered": {body.req_key: result.parsed_value},
        "completeness": result.completeness,
        "critical_missing": result.critical_missing,
        "questions_remaining": result.questions_remaining,
        "next_question": result.next_question,
        "message": result.message,
        "ready_to_finalize": result.ready_to_finalize,
    }


@router.post("/finalize/{interview_id}")
async def finalize_interview(
    interview_id: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """
    Generate the final architecture blueprint from collected requirements.
    """
    from sqlalchemy import select
    from src.services.architect.interview_service import ArchitectInterviewService
    from src.modules.architect.interview_models import ArchitectInterviewState, ArchitectRequirement

    try:
        iid = uuid.UUID(interview_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid interview_id")

    stmt = select(ArchitectInterviewState).where(ArchitectInterviewState.id == iid)
    interview = (await session.execute(stmt)).scalar_one_or_none()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    req_stmt = select(ArchitectRequirement).where(ArchitectRequirement.interview_id == iid)
    req_rows = (await session.execute(req_stmt)).scalars().all()
    collected = {r.req_key: r.req_value for r in req_rows}

    service = ArchitectInterviewService()
    result = service.finalize(
        interview_id=interview_id,
        domain=interview.domain or "generic",
        initial_requirement=interview.initial_requirement,
        collected=collected,
    )

    interview.state = "finalized"
    interview.completeness_score = result.completeness
    interview.updated_at = datetime.now(timezone.utc)
    await session.commit()

    return {
        "interview_id": interview_id,
        "state": "finalized",
        "blueprint": result.blueprint,
        "completeness": result.completeness,
        "score": result.score,
        "validation": result.validation,
        "message": result.message,
        "collected_requirements": collected,
    }


@router.get("/session/{interview_id}")
async def get_session(
    interview_id: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select
    from src.modules.architect.interview_models import ArchitectInterviewState, ArchitectRequirement

    try:
        iid = uuid.UUID(interview_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid interview_id")

    stmt = select(ArchitectInterviewState).where(ArchitectInterviewState.id == iid)
    interview = (await session.execute(stmt)).scalar_one_or_none()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    req_stmt = select(ArchitectRequirement).where(ArchitectRequirement.interview_id == iid)
    reqs = (await session.execute(req_stmt)).scalars().all()

    return {
        "interview_id": interview_id,
        "state": interview.state,
        "domain": interview.domain,
        "initial_requirement": interview.initial_requirement,
        "extracted_facts": interview.extracted_facts,
        "collected_requirements": {r.req_key: r.req_value for r in reqs},
        "completeness": interview.completeness_score,
        "critical_missing": interview.critical_missing_count,
        "questions_asked": interview.questions_asked,
        "questions_planned": interview.total_questions_planned,
        "started_at": interview.started_at.isoformat(),
    }


@router.get("/completeness/{interview_id}")
async def get_completeness(
    interview_id: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select
    from src.services.architect.missing_detector import (
        MissingRequirementDetector, CompletenessEngine,
    )
    from src.modules.architect.interview_models import ArchitectInterviewState, ArchitectRequirement

    try:
        iid = uuid.UUID(interview_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid interview_id")

    stmt = select(ArchitectInterviewState).where(ArchitectInterviewState.id == iid)
    interview = (await session.execute(stmt)).scalar_one_or_none()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")

    req_stmt = select(ArchitectRequirement).where(ArchitectRequirement.interview_id == iid)
    reqs = (await session.execute(req_stmt)).scalars().all()
    collected = {r.req_key: r.req_value for r in reqs}

    domain = interview.domain or "generic"
    detector = MissingRequirementDetector()
    detection = detector.detect(domain, collected)
    engine = CompletenessEngine()
    score = engine.score(domain, collected, detection)

    return {
        "interview_id": interview_id,
        "overall": score.overall,
        "by_category": score.by_category,
        "critical_missing": score.critical_missing,
        "optional_missing": score.optional_missing,
        "collected_count": score.collected_count,
        "total_fields": score.total_fields,
        "is_sufficient": score.is_sufficient,
        "missing_critical": score.missing_critical_keys,
        "breakdown": score.breakdown,
        "label": f"{score.overall:.0f}% complete",
    }


@router.get("/requirements/{interview_id}")
async def get_requirements(
    interview_id: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select
    from src.modules.architect.interview_models import ArchitectInterviewState, ArchitectRequirement

    try:
        iid = uuid.UUID(interview_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid interview_id")

    req_stmt = select(ArchitectRequirement).where(ArchitectRequirement.interview_id == iid)
    reqs = (await session.execute(req_stmt)).scalars().all()

    return {
        "interview_id": interview_id,
        "requirements": [
            {
                "key": r.req_key, "category": r.req_category,
                "value": r.req_value, "source": r.source,
                "confidence": r.confidence,
            }
            for r in reqs
        ],
        "count": len(reqs),
    }


@router.get("/registry/blueprints")
async def list_blueprints(
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.architect.requirement_taxonomy import DOMAIN_BLUEPRINT_REGISTRY
    result = []
    seen = set()
    for domain, bp in DOMAIN_BLUEPRINT_REGISTRY.items():
        if bp.domain in seen:
            continue
        seen.add(bp.domain)
        result.append({
            "domain": bp.domain,
            "display_name": bp.display_name,
            "required_fields": len([f for f in bp.fields if f.priority == 1]),
            "total_fields": len(bp.fields),
            "common_tools": bp.common_tools,
        })
    return result
