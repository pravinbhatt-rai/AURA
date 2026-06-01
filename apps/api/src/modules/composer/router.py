"""
Agent Composer & Factory API

POST   /composer/preview         Map intent → composition preview (Copilot, Part 8)
POST   /composer/create          Compose N agents into a new composite agent
POST   /composer/validate        Validate a composition (without persisting)
GET    /composer/{id}            Get composite agent + full report
GET    /composer/{id}/score      Get composition score breakdown
POST   /composer/{id}/deploy     Mark as deployed (generates deployment config)
POST   /composer/{id}/publish    Publish to Aura marketplace
GET    /composer                 List composite agents for a project
GET    /composer/patterns        List successful composition patterns
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.composer.models import (
    CompositeAgent, AgentComposition, CompositionScore,
    CompositionVersion, CompositionRevenueRule,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/composer", tags=["Agent Composer"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class AgentSpecRequest(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    framework: str = "custom"
    capabilities: list[str] = Field(default_factory=list)
    tools: list[dict] = Field(default_factory=list)
    memory_systems: list[dict] = Field(default_factory=list)
    models: list[dict] = Field(default_factory=list)
    secrets: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    description: str = ""


class CompositionCreateRequest(BaseModel):
    project_id: uuid.UUID
    name: str = Field(..., min_length=2, max_length=200)
    intent: str = Field("", max_length=500)
    agents: list[AgentSpecRequest] = Field(..., min_length=2, max_length=10)


class CompositionPreviewRequest(BaseModel):
    intent: str = Field(..., min_length=5, max_length=500)


class PublishRequest(BaseModel):
    pricing_model: str = Field("free", pattern="^(free|per_call|subscription|revenue_share)$")
    price_per_call_usd: Optional[float] = None
    subscription_price_usd: Optional[float] = None
    revenue_share_pct: Optional[float] = None
    license: str = "proprietary"


# ── Preview (Copilot intent mapping) ─────────────────────────────────────────

@router.post("/preview")
async def preview_composition(
    body: CompositionPreviewRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Part 8: Map natural language intent to a composition preview."""
    from src.services.composer.composition_pipeline import map_intent_to_composition
    preview = map_intent_to_composition(body.intent)
    return {
        "suggested_name": preview.suggested_name,
        "suggested_agents": preview.suggested_agents,
        "suggested_capabilities": preview.suggested_capabilities,
        "suggested_workflow": preview.suggested_workflow,
        "explanation": preview.explanation,
        "confidence": preview.confidence,
    }


# ── Create composition ────────────────────────────────────────────────────────

@router.post("", status_code=status.HTTP_201_CREATED)
async def create_composition(
    body: CompositionCreateRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Compose N agents into a new deployable composite agent."""
    from src.services.composer.composition_pipeline import CompositionPipeline
    from src.services.composer.composition_engine import AgentSpec

    agent_specs = [
        AgentSpec(
            id=a.id, name=a.name, framework=a.framework,
            capabilities=a.capabilities, tools=a.tools,
            memory_systems=a.memory_systems, models=a.models,
            secrets=a.secrets, tags=a.tags, description=a.description,
        )
        for a in body.agents
    ]

    pipeline = CompositionPipeline()
    result = pipeline.compose(name=body.name, intent=body.intent, agents=agent_specs)

    v = result.validation
    pkg = result.package

    # Persist composite agent
    composite = CompositeAgent(
        project_id=body.project_id,
        created_by=current_user.id,
        name=pkg.name,
        slug=pkg.slug,
        description=pkg.description,
        intent=pkg.intent,
        status="ready" if v.passed else "draft",
        version=pkg.version,
        source_agent_ids=pkg.source_agent_ids,
        source_agent_names=pkg.source_agent_names,
        merged_capabilities=pkg.merged_capabilities,
        merged_tools=pkg.merged_tools,
        merged_memory=pkg.merged_memory,
        workflow_dag=pkg.workflow_dag,
        runtime_config=pkg.runtime_config,
        deployment_config=pkg.deployment_config,
        aura_package_yaml=pkg.aura_package_yaml,
        compatibility_score=v.overall_score,
        deployment_readiness=v.deployment_readiness,
        tags=pkg.tags,
        category=pkg.category,
    )
    session.add(composite)
    await session.flush()

    # Composition graph
    graph = result.graph
    composition = AgentComposition(
        composite_agent_id=composite.id,
        nodes=[{"id": n.id, "type": n.node_type, "name": n.name, "config": n.config}
               for n in graph.nodes],
        edges=[{"source": e.source, "target": e.target, "label": e.label}
               for e in graph.edges],
        execution_order=graph.execution_order,
        parallel_groups=graph.parallel_groups,
        entry_point=graph.entry_point,
        exit_points=graph.exit_points,
    )
    session.add(composition)

    # Score
    score_row = CompositionScore(
        composite_agent_id=composite.id,
        overall_score=v.overall_score,
        capability_coverage=v.capability_coverage,
        tool_efficiency=v.tool_efficiency,
        memory_coherence=v.memory_coherence,
        workflow_quality=v.workflow_quality,
        security_score=v.security_score,
        deployment_readiness=v.deployment_readiness,
        grade=v.grade,
        breakdown={
            "capability_coverage": v.capability_coverage,
            "tool_efficiency": v.tool_efficiency,
            "memory_coherence": v.memory_coherence,
            "workflow_quality": v.workflow_quality,
            "security_score": v.security_score,
            "deployment_readiness": v.deployment_readiness,
        },
        risks=v.risks,
        recommendations=v.recommendations,
    )
    session.add(score_row)

    # Version snapshot
    version_row = CompositionVersion(
        composite_agent_id=composite.id,
        version="1.0.0",
        changelog="Initial composition",
        snapshot={
            "agent_count": len(body.agents),
            "capability_count": len(pkg.merged_capabilities),
            "tool_count": len(pkg.merged_tools),
        },
        created_by=current_user.id,
    )
    session.add(version_row)

    # Revenue rules (default free)
    rev = result.revenue_rules
    revenue_row = CompositionRevenueRule(
        composite_agent_id=composite.id,
        creator_id=current_user.id,
        pricing_model=rev.pricing_model,
        contributor_splits=rev.contributor_splits,
        platform_fee_pct=rev.platform_fee_pct,
        license=rev.license,
    )
    session.add(revenue_row)

    await session.commit()

    logger.info(
        "Composite agent created",
        composite_id=str(composite.id),
        name=pkg.name,
        agents=len(body.agents),
        score=v.overall_score,
        grade=v.grade,
        ms=result.processing_ms,
    )

    return {
        "id": str(composite.id),
        "name": pkg.name,
        "slug": pkg.slug,
        "status": composite.status,
        "score": {
            "overall": v.overall_score,
            "grade": v.grade,
            "deployment_readiness": v.deployment_readiness,
        },
        "capabilities": pkg.merged_capabilities,
        "tools": pkg.merged_tools,
        "memory": pkg.merged_memory,
        "workflow": {
            "name": result.workflow.name,
            "steps": len(result.workflow.dag),
            "estimated_latency_ms": result.workflow.estimated_latency_ms,
            "has_parallelism": result.workflow.has_parallelism,
        },
        "validation": {
            "passed": v.passed,
            "findings": [{"level": f.level, "code": f.code, "message": f.message,
                          "suggestion": f.suggestion} for f in v.findings],
            "recommendations": v.recommendations,
        },
        "studio_nodes": result.studio_nodes,
        "deployment": {
            "estimated_monthly_cost_usd": result.deployment_plan.estimated_monthly_cost_usd,
            "scaling": result.deployment_plan.scaling,
        },
        "similar_patterns": [
            {"pattern_id": p.pattern_id, "success_rate": p.success_rate,
             "capabilities": p.capability_combination, "domain": p.top_domains}
            for p in result.similar_patterns
        ],
        "processing_ms": result.processing_ms,
        "aura_package_yaml": pkg.aura_package_yaml,
    }


# ── Validate (dry-run) ────────────────────────────────────────────────────────

@router.post("/validate")
async def validate_composition(
    body: CompositionCreateRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Run validation without persisting — dry-run for the UI."""
    from src.services.composer.composition_pipeline import CompositionPipeline
    from src.services.composer.composition_engine import AgentSpec

    agent_specs = [
        AgentSpec(
            id=a.id, name=a.name, framework=a.framework,
            capabilities=a.capabilities, tools=a.tools,
            memory_systems=a.memory_systems, models=a.models,
            secrets=a.secrets, tags=a.tags, description=a.description,
        )
        for a in body.agents
    ]

    pipeline = CompositionPipeline()
    result = pipeline.compose(name=body.name, intent=body.intent, agents=agent_specs)
    v = result.validation

    return {
        "passed": v.passed,
        "overall_score": v.overall_score,
        "grade": v.grade,
        "capability_coverage": v.capability_coverage,
        "tool_efficiency": v.tool_efficiency,
        "memory_coherence": v.memory_coherence,
        "workflow_quality": v.workflow_quality,
        "security_score": v.security_score,
        "deployment_readiness": v.deployment_readiness,
        "findings": [{"level": f.level, "code": f.code, "message": f.message,
                      "suggestion": f.suggestion} for f in v.findings],
        "risks": v.risks,
        "recommendations": v.recommendations,
        "capabilities": result.package.merged_capabilities,
        "workflow_steps": len(result.workflow.dag),
        "processing_ms": result.processing_ms,
    }


# ── Get composite agent ───────────────────────────────────────────────────────

@router.get("/{composite_id}")
async def get_composite_agent(
    composite_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    composite = await session.get(CompositeAgent, composite_id)
    if not composite:
        raise HTTPException(status_code=404, detail="Composite agent not found")
    return _composite_to_dict(composite)


# ── Score ─────────────────────────────────────────────────────────────────────

@router.get("/{composite_id}/score")
async def get_composition_score(
    composite_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select
    stmt = select(CompositionScore).where(CompositionScore.composite_agent_id == composite_id)
    score = (await session.execute(stmt)).scalar_one_or_none()
    if not score:
        raise HTTPException(status_code=404, detail="Score not found")
    return {
        "overall": score.overall_score,
        "grade": score.grade,
        "capability_coverage": score.capability_coverage,
        "tool_efficiency": score.tool_efficiency,
        "memory_coherence": score.memory_coherence,
        "workflow_quality": score.workflow_quality,
        "security_score": score.security_score,
        "deployment_readiness": score.deployment_readiness,
        "risks": score.risks or [],
        "recommendations": score.recommendations or [],
    }


# ── Deploy ────────────────────────────────────────────────────────────────────

@router.post("/{composite_id}/deploy")
async def deploy_composite_agent(
    composite_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    composite = await session.get(CompositeAgent, composite_id)
    if not composite:
        raise HTTPException(status_code=404, detail="Composite agent not found")
    if composite.compatibility_score and composite.compatibility_score < 40:
        raise HTTPException(status_code=422,
                            detail=f"Compatibility score too low ({composite.compatibility_score}/100)")

    composite.status = "deployed"
    composite.updated_at = datetime.now(timezone.utc)
    await session.commit()

    return {
        "id": str(composite.id),
        "status": "deployed",
        "deployment_config": composite.deployment_config,
        "message": f"Composite agent '{composite.name}' queued for deployment",
    }


# ── Publish ───────────────────────────────────────────────────────────────────

@router.post("/{composite_id}/publish")
async def publish_composite_agent(
    composite_id: uuid.UUID,
    body: PublishRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import select

    composite = await session.get(CompositeAgent, composite_id)
    if not composite:
        raise HTTPException(status_code=404, detail="Composite agent not found")

    # Update revenue rules
    stmt = select(CompositionRevenueRule).where(
        CompositionRevenueRule.composite_agent_id == composite_id
    )
    rev = (await session.execute(stmt)).scalar_one_or_none()
    if rev:
        rev.pricing_model = body.pricing_model
        rev.price_per_call_usd = body.price_per_call_usd
        rev.subscription_price_usd = body.subscription_price_usd
        rev.revenue_share_pct = body.revenue_share_pct
        rev.license = body.license

    composite.is_published = True
    composite.is_monetized = body.pricing_model != "free"
    composite.status = "published"
    composite.updated_at = datetime.now(timezone.utc)
    await session.commit()

    return {
        "id": str(composite.id),
        "status": "published",
        "pricing_model": body.pricing_model,
        "message": f"'{composite.name}' published to Aura marketplace",
    }


# ── List ──────────────────────────────────────────────────────────────────────

@router.get("")
async def list_composite_agents(
    project_id: uuid.UUID = Query(...),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from sqlalchemy import select
    stmt = (
        select(CompositeAgent)
        .where(CompositeAgent.project_id == project_id)
        .order_by(CompositeAgent.created_at.desc())
        .limit(limit)
    )
    rows = (await session.execute(stmt)).scalars().all()
    return [_composite_to_dict(r) for r in rows]


# ── Patterns ──────────────────────────────────────────────────────────────────

@router.get("/patterns/list")
async def list_composition_patterns(
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    """Part 10: Return known successful composition patterns."""
    from src.services.composer.agent_factory import CompositionLearningEngine
    engine = CompositionLearningEngine()
    patterns = engine.find_similar_patterns([])  # returns all
    return [
        {
            "pattern_id": p.pattern_id,
            "capabilities": p.capability_combination,
            "success_rate": p.success_rate,
            "avg_score": p.avg_compatibility_score,
            "domains": p.top_domains,
        }
        for p in patterns
    ]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _composite_to_dict(c: CompositeAgent) -> dict:
    return {
        "id": str(c.id),
        "name": c.name,
        "slug": c.slug,
        "description": c.description,
        "intent": c.intent,
        "status": c.status,
        "version": c.version,
        "source_agent_ids": c.source_agent_ids or [],
        "source_agent_names": c.source_agent_names or [],
        "merged_capabilities": c.merged_capabilities or [],
        "merged_tools": c.merged_tools or [],
        "merged_memory": c.merged_memory or [],
        "workflow_dag": c.workflow_dag or [],
        "compatibility_score": c.compatibility_score,
        "deployment_readiness": c.deployment_readiness,
        "tags": c.tags or [],
        "category": c.category,
        "is_published": c.is_published,
        "is_monetized": c.is_monetized,
        "created_at": c.created_at.isoformat(),
    }
