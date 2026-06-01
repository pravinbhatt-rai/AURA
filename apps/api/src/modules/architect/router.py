"""
Agent Architect API

POST   /architect/design              Design an agent system from natural language
GET    /architect/sessions            List design sessions
GET    /architect/sessions/{id}       Get session + blueprint
GET    /architect/blueprints/{id}     Get full blueprint
GET    /architect/blueprints/{id}/score      Design score
GET    /architect/blueprints/{id}/validate   Validation findings

GET    /architect/registry/domains    All supported domains
GET    /architect/registry/capabilities   All capabilities
GET    /architect/registry/tools      All tools
GET    /architect/registry/models     All models
GET    /architect/registry/workflows  All workflow templates
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/architect", tags=["Agent Architect"])


# ── Request/Response schemas ──────────────────────────────────────────────────

class DesignRequest(BaseModel):
    project_id: uuid.UUID
    requirement: str = Field(..., min_length=10, max_length=2000,
                              description="Natural language description of the agent system to build")
    prefer_local: bool = Field(False, description="Prefer local/Ollama models")
    prefer_open_source: bool = Field(False, description="Prefer open-source tools")
    cost_sensitive: bool = Field(False, description="Optimise for lowest cost")
    require_human_approval: bool = Field(False, description="Require human approval in workflows")


class DesignResponse(BaseModel):
    session_id: str
    blueprint_id: Optional[str]
    requirement: str
    domain: str
    domain_confidence: float
    capabilities: list[str]
    tools: list[dict]
    memory_systems: list[str]
    agents: list[dict]
    workflows: list[dict]
    model_assignments: list[dict]
    cost_estimate: dict
    scale_estimate: dict
    validation_summary: dict
    score: dict
    processing_ms: float
    engine_timings: dict


# ── Design endpoint ───────────────────────────────────────────────────────────


@router.post("/design", response_model=DesignResponse, status_code=status.HTTP_201_CREATED)
async def design_agent_system(
    body: DesignRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> DesignResponse:
    """
    Design an agent system from natural language requirements.

    Runs all 10 engines in < 50ms without any LLM calls.
    Returns a complete architecture blueprint with design score.
    """
    from src.services.architect.pipeline import ArchitectPipeline
    from src.modules.architect.models import (
        ArchitectSession, ArchitectBlueprint, ArchitectScore, ArchitectValidation,
    )

    pipeline = ArchitectPipeline()

    # Create session record
    arch_session = ArchitectSession(
        project_id=body.project_id,
        created_by=current_user.id,
        user_requirement=body.requirement,
        status="processing",
    )
    session.add(arch_session)
    await session.flush()

    try:
        result = pipeline.design(
            requirement=body.requirement,
            prefer_local=body.prefer_local,
            prefer_open_source=body.prefer_open_source,
            cost_sensitive=body.cost_sensitive,
            require_human_approval=body.require_human_approval,
            session_id=str(arch_session.id),
        )

        bp = result.blueprint
        val = result.validation
        sc = result.score

        # Persist blueprint
        blueprint = ArchitectBlueprint(
            session_id=arch_session.id,
            project_id=body.project_id,
            domain=bp.domain,
            sub_domains=bp.sub_domains,
            domain_confidence=bp.domain_confidence,
            capabilities=bp.capabilities,
            capability_graph=bp.capability_graph,
            tools=bp.tools,
            tool_alternatives=bp.tool_alternatives,
            memory_architecture=bp.memory_architecture,
            model_assignments=bp.model_assignments,
            estimated_cost_per_1k_requests=bp.cost_estimate.get("model_per_1k_requests_usd"),
            workflows=bp.workflows,
            agents=bp.agents,
            cost_estimate=bp.cost_estimate,
            scale_estimate=bp.scale_estimate,
        )
        session.add(blueprint)
        await session.flush()

        # Persist score
        score_row = ArchitectScore(
            blueprint_id=blueprint.id,
            overall_score=sc.overall,
            cost_score=sc.cost,
            scalability_score=sc.scalability,
            reliability_score=sc.reliability,
            security_score=sc.security,
            maintainability_score=sc.maintainability,
            simplicity_score=sc.simplicity,
            score_breakdown=sc.breakdown,
        )
        session.add(score_row)

        # Persist validations
        for finding in val.findings:
            session.add(ArchitectValidation(
                blueprint_id=blueprint.id,
                rule_id=finding.rule_id,
                severity=finding.severity,
                category=finding.category,
                message=finding.message,
                suggestion=finding.suggestion,
                affected_component=finding.affected_component,
            ))

        arch_session.status = "completed"
        arch_session.processing_ms = result.processing_ms
        arch_session.updated_at = datetime.now(timezone.utc)
        await session.commit()

        logger.info(
            "Architecture designed",
            session_id=str(arch_session.id),
            domain=bp.domain,
            capabilities=len(bp.capabilities),
            score=sc.overall,
            grade=sc.grade,
            processing_ms=result.processing_ms,
        )

        return DesignResponse(
            session_id=str(arch_session.id),
            blueprint_id=str(blueprint.id),
            requirement=body.requirement,
            domain=bp.domain,
            domain_confidence=bp.domain_confidence,
            capabilities=bp.capabilities,
            tools=bp.tools,
            memory_systems=[m.get("name", "") for m in bp.memory_architecture],
            agents=bp.agents,
            workflows=bp.workflows,
            model_assignments=bp.model_assignments,
            cost_estimate=bp.cost_estimate,
            scale_estimate=bp.scale_estimate,
            validation_summary={
                "passed": val.passed,
                "error_count": val.error_count,
                "warning_count": val.warning_count,
                "info_count": val.info_count,
                "pass_rate": val.pass_rate,
                "findings": [
                    {"rule_id": f.rule_id, "severity": f.severity, "category": f.category,
                     "message": f.message, "suggestion": f.suggestion}
                    for f in val.findings
                ],
            },
            score={
                "overall": sc.overall,
                "grade": sc.grade,
                "cost": sc.cost,
                "scalability": sc.scalability,
                "reliability": sc.reliability,
                "security": sc.security,
                "maintainability": sc.maintainability,
                "simplicity": sc.simplicity,
                "breakdown": sc.breakdown,
            },
            processing_ms=result.processing_ms,
            engine_timings=result.engine_timings,
        )

    except Exception as exc:
        arch_session.status = "failed"
        arch_session.error_message = str(exc)
        await session.commit()
        logger.error("Architecture design failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


# ── Session queries ───────────────────────────────────────────────────────────


@router.get("/sessions")
async def list_sessions(
    project_id: uuid.UUID = Query(...),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    from src.modules.architect.models import ArchitectSession
    stmt = select(ArchitectSession).where(
        ArchitectSession.project_id == project_id,
    ).order_by(ArchitectSession.created_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        {
            "id": str(r.id), "requirement": r.user_requirement[:100],
            "status": r.status, "processing_ms": r.processing_ms,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/blueprints/{blueprint_id}")
async def get_blueprint(
    blueprint_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.modules.architect.models import ArchitectBlueprint
    bp = await session.get(ArchitectBlueprint, blueprint_id)
    if not bp:
        raise HTTPException(status_code=404, detail="Blueprint not found")
    return {
        "id": str(bp.id),
        "domain": bp.domain,
        "sub_domains": bp.sub_domains,
        "domain_confidence": bp.domain_confidence,
        "capabilities": bp.capabilities,
        "capability_graph": bp.capability_graph,
        "tools": bp.tools,
        "memory_architecture": bp.memory_architecture,
        "model_assignments": bp.model_assignments,
        "workflows": bp.workflows,
        "agents": bp.agents,
        "cost_estimate": bp.cost_estimate,
        "scale_estimate": bp.scale_estimate,
        "created_at": bp.created_at.isoformat(),
    }


@router.get("/blueprints/{blueprint_id}/score")
async def get_score(
    blueprint_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select
    from src.modules.architect.models import ArchitectScore
    stmt = select(ArchitectScore).where(ArchitectScore.blueprint_id == blueprint_id)
    score = (await session.execute(stmt)).scalar_one_or_none()
    if not score:
        raise HTTPException(status_code=404, detail="Score not found")
    return {
        "overall": score.overall_score,
        "cost": score.cost_score,
        "scalability": score.scalability_score,
        "reliability": score.reliability_score,
        "security": score.security_score,
        "maintainability": score.maintainability_score,
        "simplicity": score.simplicity_score,
        "breakdown": score.score_breakdown,
    }


@router.get("/blueprints/{blueprint_id}/validate")
async def get_validations(
    blueprint_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    from src.modules.architect.models import ArchitectValidation
    stmt = select(ArchitectValidation).where(ArchitectValidation.blueprint_id == blueprint_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        {"rule_id": r.rule_id, "severity": r.severity, "category": r.category,
         "message": r.message, "suggestion": r.suggestion,
         "affected_component": r.affected_component}
        for r in rows
    ]


# ── Registry endpoints ────────────────────────────────────────────────────────


@router.get("/registry/domains")
async def get_domains(current_user: User = Depends(get_current_active_user)) -> list[dict]:
    from src.services.architect.registries import DOMAIN_REGISTRY
    return [
        {"name": d.name, "display_name": d.display_name,
         "sub_domains": d.sub_domains, "default_capabilities": d.default_capabilities}
        for d in DOMAIN_REGISTRY.values()
    ]


@router.get("/registry/capabilities")
async def get_capabilities(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.architect.registries import CAPABILITY_REGISTRY
    results = []
    for c in CAPABILITY_REGISTRY.values():
        if category and c.category != category:
            continue
        results.append({
            "name": c.name, "display_name": c.display_name,
            "category": c.category, "description": c.description,
            "complexity": c.complexity, "cost_tier": c.cost_tier,
            "recommended_models": c.recommended_models,
            "required_tools": c.required_tools,
        })
    return results


@router.get("/registry/tools")
async def get_tools(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.architect.registries import TOOL_REGISTRY
    results = []
    for t in TOOL_REGISTRY.values():
        if category and t.category != category:
            continue
        results.append({
            "id": t.id, "name": t.name, "category": t.category,
            "description": t.description, "capabilities": t.capabilities,
            "cost_tier": t.cost_tier, "reliability_score": t.reliability_score,
            "open_source": t.open_source, "local_option": t.local_option,
        })
    return results


@router.get("/registry/models")
async def get_models(current_user: User = Depends(get_current_active_user)) -> list[dict]:
    from src.services.architect.registries import MODEL_REGISTRY
    return [
        {"id": m.id, "name": m.name, "provider": m.provider,
         "context_window": m.context_window,
         "cost_per_1m_input": m.cost_per_1m_input,
         "quality_tier": m.quality_tier, "latency_tier": m.latency_tier,
         "local": m.local, "best_for": m.best_for}
        for m in MODEL_REGISTRY.values()
    ]


@router.get("/registry/workflows")
async def get_workflows(current_user: User = Depends(get_current_active_user)) -> list[dict]:
    from src.services.architect.registries import WORKFLOW_TEMPLATES
    return [
        {"name": w.name, "display_name": w.display_name,
         "description": w.description, "domains": w.domains,
         "required_capabilities": w.required_capabilities,
         "step_count": len(w.dag),
         "has_human_approval": w.has_human_approval,
         "estimated_latency_ms": w.estimated_latency_ms}
        for w in WORKFLOW_TEMPLATES.values()
    ]
