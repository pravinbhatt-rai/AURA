"""
Swarm Intelligence API

POST /swarms/form                   Auto-form a swarm from a goal (Part 2)
POST /swarms/create                 Persist a swarm to DB
GET  /swarms/{id}                   Get swarm + members
POST /swarms/{id}/session           Run observe→debate→vote→consensus (Parts 4-7)
POST /swarms/{id}/task              Add task and get decomposition (Part 13)
POST /swarms/{id}/predict           Submit a prediction (Part 8)
POST /swarms/{id}/vote              Cast a vote in active session
GET  /swarms/{id}/consensus         Latest consensus for swarm
GET  /swarms/{id}/analytics         Swarm performance analytics (Part 18)
GET  /swarms/{id}/simulate          Pre-run simulation (Part 15)
GET  /swarms/copilot/plan           Copilot → swarm plan (Part 19)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.swarm.models import (
    Swarm, SwarmMember, SwarmSession, SwarmTask,
    SwarmObservation, SwarmDebate, SwarmVote, SwarmConsensus,
    SwarmPrediction, SwarmReputation, SwarmLearning, SwarmLeadership,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/swarms", tags=["Swarm Intelligence"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class FormSwarmRequest(BaseModel):
    project_id: uuid.UUID
    goal: str = Field(..., min_length=5, max_length=500)
    name: str = Field("", max_length=200)
    org_id: Optional[str] = None
    department: Optional[str] = None


class CreateSwarmRequest(BaseModel):
    project_id: uuid.UUID
    name: str = Field(..., min_length=3, max_length=200)
    goal: str = Field(..., min_length=5)
    domain: Optional[str] = None
    consensus_threshold: float = Field(0.67, ge=0.5, le=1.0)
    voting_strategy: str = "weighted"
    members: list[dict] = Field(default_factory=list)
    is_enterprise: bool = False
    org_id: Optional[str] = None
    department: Optional[str] = None


class RunSessionRequest(BaseModel):
    trigger: str = Field(..., min_length=3, max_length=500)
    observations: list[dict] = Field(default_factory=list)
    votes: list[dict] = Field(default_factory=list)
    predictions: list[dict] = Field(default_factory=list)


class PredictRequest(BaseModel):
    claim: str = Field(..., min_length=5)
    probability: float = Field(..., ge=0.01, le=0.99)
    confidence: float = Field(0.6, ge=0.1, le=1.0)
    time_horizon: str = "1d"
    domain: Optional[str] = None
    evidence: list[dict] = Field(default_factory=list)


class VoteRequest(BaseModel):
    session_id: uuid.UUID
    vote: str = Field(..., pattern="^(approve|reject|abstain|need_more_evidence)$")
    confidence: float = Field(0.5, ge=0.0, le=1.0)
    rationale: str = ""


# ── Form (dry-run, no DB write) ────────────────────────────────────────────────

@router.post("/form")
async def form_swarm(
    body: FormSwarmRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Parts 2, 13, 15, 19: Auto-form a swarm from a goal description."""
    from src.services.swarm.swarm_pipeline import SwarmPipeline
    pipeline = SwarmPipeline()
    result = pipeline.form(goal=body.goal, name=body.name,
                           org_id=body.org_id, department=body.department)
    bp = result.blueprint
    sim = result.simulation

    return {
        "swarm_name": bp.name,
        "domain": bp.domain,
        "goal": bp.goal,
        "rationale": bp.rationale,
        "members": [
            {"role": r.role, "agent_name": r.agent_name,
             "capabilities": r.capabilities, "framework": r.framework,
             "voting_weight": r.voting_weight, "description": r.description}
            for r in bp.roles
        ],
        "consensus_threshold": bp.consensus_threshold,
        "voting_strategy": bp.voting_strategy,
        "tags": bp.tags,
        "tasks": [
            {"title": t.title, "preferred_role": t.preferred_role,
             "priority": t.priority, "order_index": t.order_index,
             "depends_on": t.depends_on_indices, "estimated_ms": t.estimated_ms}
            for t in result.tasks
        ],
        "simulation": {
            "consensus_probability": sim.consensus_probability,
            "estimated_latency_ms": sim.estimated_latency_ms,
            "estimated_cost_usd": sim.estimated_cost_usd,
            "predicted_accuracy": sim.predicted_accuracy,
            "bottleneck_role": sim.bottleneck_role,
            "optimization_suggestions": sim.optimization_suggestions,
            "risk_factors": sim.risk_factors,
            "stages": {"observe_ms": sim.observe_ms, "debate_ms": sim.debate_ms,
                       "vote_ms": sim.vote_ms, "execute_ms": sim.execute_ms},
        },
        "learned_patterns": [
            {"type": p.pattern_type, "description": p.description,
             "success_rate": p.success_rate, "recommendation": p.recommendation}
            for p in result.learned_patterns
        ],
        "studio_nodes": result.studio_nodes,
        "enterprise_config": result.enterprise_config,
        "processing_ms": result.processing_ms,
    }


# ── Create (persist to DB) ────────────────────────────────────────────────────

@router.post("/create", status_code=status.HTTP_201_CREATED)
async def create_swarm(
    body: CreateSwarmRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    swarm = Swarm(
        project_id=body.project_id,
        created_by=current_user.id,
        name=body.name, goal=body.goal,
        domain=body.domain,
        consensus_threshold=body.consensus_threshold,
        voting_strategy=body.voting_strategy,
        is_enterprise=body.is_enterprise,
        org_id=uuid.UUID(body.org_id) if body.org_id else None,
        department=body.department,
        status="forming",
    )
    session.add(swarm)
    await session.flush()

    for m in body.members:
        member = SwarmMember(
            swarm_id=swarm.id,
            role=m.get("role", "executor"),
            agent_name=m.get("agent_name", m.get("name", "Agent")),
            capabilities=m.get("capabilities", []),
            framework=m.get("framework", "custom"),
            voting_weight=m.get("voting_weight", 1.0),
            reputation_score=m.get("reputation_score", 0.5),
        )
        session.add(member)

    swarm.member_count = len(body.members)
    swarm.status = "active" if body.members else "forming"
    await session.commit()
    await session.refresh(swarm)

    logger.info("Swarm created", swarm_id=str(swarm.id), domain=body.domain,
                members=len(body.members))

    return {"swarm_id": str(swarm.id), "status": swarm.status,
            "member_count": swarm.member_count, "name": swarm.name}


# ── Get swarm ─────────────────────────────────────────────────────────────────

@router.get("/{swarm_id}")
async def get_swarm(
    swarm_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    swarm = await session.get(Swarm, swarm_id)
    if not swarm:
        raise HTTPException(status_code=404, detail="Swarm not found")

    members = (await session.execute(
        select(SwarmMember).where(SwarmMember.swarm_id == swarm_id)
    )).scalars().all()

    return {
        "id": str(swarm.id), "name": swarm.name, "goal": swarm.goal,
        "domain": swarm.domain, "status": swarm.status,
        "member_count": swarm.member_count,
        "consensus_threshold": swarm.consensus_threshold,
        "voting_strategy": swarm.voting_strategy,
        "total_decisions": swarm.total_decisions,
        "total_predictions": swarm.total_predictions,
        "accuracy_score": swarm.accuracy_score,
        "created_at": swarm.created_at.isoformat(),
        "members": [
            {"id": str(m.id), "role": m.role, "agent_name": m.agent_name,
             "is_leader": m.is_leader, "voting_weight": m.voting_weight,
             "reputation_score": m.reputation_score, "status": m.status,
             "capabilities": m.capabilities}
            for m in members
        ],
    }


# ── Run session (observe→debate→vote→consensus) ───────────────────────────────

@router.post("/{swarm_id}/session", status_code=status.HTTP_201_CREATED)
async def run_session(
    swarm_id: uuid.UUID,
    body: RunSessionRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.swarm.swarm_pipeline import SwarmPipeline

    swarm = await session.get(Swarm, swarm_id)
    if not swarm:
        raise HTTPException(status_code=404, detail="Swarm not found")

    members = (await session.execute(
        select(SwarmMember).where(SwarmMember.swarm_id == swarm_id)
    )).scalars().all()

    member_dicts = [{"id": str(m.id), "agent_name": m.agent_name, "role": m.role,
                     "voting_weight": m.voting_weight, "reputation_score": m.reputation_score}
                    for m in members]

    # Hydrate default votes from members if not provided
    votes = body.votes
    if not votes and members:
        from src.services.swarm.intelligence_engine import Vote as VoteObj
        votes = [
            {"member_id": str(m.id), "agent_name": m.agent_name,
             "vote": "approve", "weight": m.voting_weight,
             "confidence": m.reputation_score, "rationale": "Default vote"}
            for m in members
        ]

    pipeline = SwarmPipeline()
    result = pipeline.run_session(
        swarm_id=str(swarm_id), trigger=body.trigger,
        member_observations=body.observations,
        member_votes=votes,
        member_predictions=body.predictions,
        members=member_dicts,
        consensus_threshold=swarm.consensus_threshold,
        voting_strategy=swarm.voting_strategy,
    )

    # Persist session record
    sw_session = SwarmSession(
        swarm_id=swarm_id, trigger=body.trigger,
        phase="consensus_reached" if result.consensus.outcome == "approved" else "debating",
        observation_count=result.observation_summary.total,
        debate_round=result.debate_result.rounds_completed,
        votes_cast=result.vote_tally.total_votes,
        consensus_reached=result.consensus.outcome == "approved",
        final_decision=result.consensus.final_decision,
        confidence=result.consensus.confidence,
        leader_id=uuid.UUID(result.leader.leader_member_id) if result.leader.leader_member_id != "unknown" else None,
        processing_ms=result.processing_ms,
        completed_at=datetime.now(timezone.utc),
    )
    session.add(sw_session)
    await session.flush()

    # Persist consensus
    consensus_row = SwarmConsensus(
        swarm_id=swarm_id, session_id=sw_session.id,
        outcome=result.consensus.outcome,
        final_decision=result.consensus.final_decision,
        confidence=result.consensus.confidence,
        approve_pct=result.consensus.approve_pct,
        reject_pct=result.consensus.reject_pct,
        abstain_pct=result.consensus.abstain_pct,
        votes_cast=result.consensus.votes_cast,
        weighted_approve=result.consensus.weighted_approve,
        algorithm=result.consensus.algorithm,
        dissenting_views=result.consensus.dissenting_views,
        rationale=result.consensus.rationale,
        is_binding=result.consensus.is_binding,
    )
    session.add(consensus_row)

    # Update swarm totals
    swarm.total_decisions = (swarm.total_decisions or 0) + 1
    swarm.updated_at = datetime.now(timezone.utc)

    # Persist learning record
    lr = result.learning_record
    learning = SwarmLearning(
        swarm_id=swarm_id,
        pattern_type=lr["pattern_type"],
        pattern_key=lr["pattern_key"],
        pattern_data=lr["pattern_data"],
        success_count=lr["success_count"],
        failure_count=lr["failure_count"],
        success_rate=float(lr["success_count"]),
        domain=lr["domain"],
    )
    session.add(learning)
    await session.commit()

    logger.info("Swarm session complete", swarm_id=str(swarm_id),
                outcome=result.consensus.outcome, ms=result.processing_ms)

    return {
        "session_id": result.session_id,
        "phase": "complete",
        "trigger": body.trigger,
        "observations": {"total": result.observation_summary.total,
                         "by_type": result.observation_summary.by_type,
                         "avg_confidence": result.observation_summary.avg_confidence},
        "debate": {"rounds": result.debate_result.rounds_completed,
                   "recommended_action": result.debate_result.recommended_action,
                   "summary": result.debate_result.debate_summary},
        "votes": {"total": result.vote_tally.total_votes,
                  "approve_pct": result.vote_tally.approve_pct,
                  "weighted_approve": result.vote_tally.weighted_approve,
                  "strategy": result.vote_tally.strategy},
        "consensus": {
            "outcome": result.consensus.outcome,
            "final_decision": result.consensus.final_decision,
            "confidence": result.consensus.confidence,
            "rationale": result.consensus.rationale,
            "is_binding": result.consensus.is_binding,
            "dissenting_views": result.consensus.dissenting_views,
        },
        "leader": {"name": result.leader.leader_name, "role_domain": result.leader.task_domain,
                   "reason": result.leader.reason},
        "tasks": [{"title": t.title, "role": t.preferred_role, "order": t.order_index}
                  for t in result.tasks[:6]],
        "observability": result.observability_payload,
        "processing_ms": result.processing_ms,
        "phase_timings": result.phase_timings,
    }


# ── Submit prediction ─────────────────────────────────────────────────────────

@router.post("/{swarm_id}/predict", status_code=status.HTTP_201_CREATED)
async def submit_prediction(
    swarm_id: uuid.UUID,
    body: PredictRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    swarm = await session.get(Swarm, swarm_id)
    if not swarm:
        raise HTTPException(status_code=404, detail="Swarm not found")

    prediction = SwarmPrediction(
        swarm_id=swarm_id,
        member_id=current_user.id,
        agent_name=str(current_user.id)[:8],
        claim=body.claim, probability=body.probability,
        confidence=body.confidence, time_horizon=body.time_horizon,
        domain=body.domain or swarm.domain,
        evidence=body.evidence,
        outcome_status="pending",
    )
    session.add(prediction)
    swarm.total_predictions = (swarm.total_predictions or 0) + 1
    await session.commit()
    return {"prediction_id": str(prediction.id), "claim": body.claim,
            "probability": body.probability, "status": "pending"}


# ── Consensus ─────────────────────────────────────────────────────────────────

@router.get("/{swarm_id}/consensus")
async def get_consensus(
    swarm_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = (await session.execute(
        select(SwarmConsensus)
        .where(SwarmConsensus.swarm_id == swarm_id)
        .order_by(SwarmConsensus.created_at.desc()).limit(10)
    )).scalars().all()

    return [{"id": str(r.id), "outcome": r.outcome,
             "final_decision": r.final_decision[:200],
             "confidence": r.confidence, "approve_pct": r.approve_pct,
             "votes_cast": r.votes_cast, "algorithm": r.algorithm,
             "is_binding": r.is_binding, "created_at": r.created_at.isoformat()}
            for r in rows]


# ── Analytics ─────────────────────────────────────────────────────────────────

@router.get("/{swarm_id}/analytics")
async def get_swarm_analytics(
    swarm_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    swarm = await session.get(Swarm, swarm_id)
    if not swarm:
        raise HTTPException(status_code=404, detail="Swarm not found")

    sessions = (await session.execute(
        select(SwarmSession).where(SwarmSession.swarm_id == swarm_id)
        .order_by(SwarmSession.created_at.desc()).limit(20)
    )).scalars().all()

    consensus_rows = (await session.execute(
        select(SwarmConsensus).where(SwarmConsensus.swarm_id == swarm_id)
    )).scalars().all()

    total_sessions = len(sessions)
    approved = sum(1 for c in consensus_rows if c.outcome == "approved")
    rejected = sum(1 for c in consensus_rows if c.outcome == "rejected")
    avg_confidence = (sum(c.confidence for c in consensus_rows) / len(consensus_rows)
                      if consensus_rows else 0.0)
    avg_ms = (sum(s.processing_ms or 0 for s in sessions) / total_sessions
              if total_sessions else 0.0)

    return {
        "swarm_id": str(swarm_id),
        "name": swarm.name,
        "domain": swarm.domain,
        "status": swarm.status,
        "total_decisions": swarm.total_decisions,
        "total_predictions": swarm.total_predictions,
        "accuracy_score": swarm.accuracy_score,
        "session_stats": {
            "total_sessions": total_sessions,
            "approved": approved,
            "rejected": rejected,
            "approval_rate": round(approved / max(len(consensus_rows), 1) * 100, 1),
            "avg_confidence": round(avg_confidence, 3),
            "avg_latency_ms": round(avg_ms, 1),
        },
        "recent_decisions": [
            {"outcome": c.outcome, "decision": c.final_decision[:100],
             "confidence": c.confidence, "at": c.created_at.isoformat()}
            for c in consensus_rows[:5]
        ],
    }


# ── Simulation ────────────────────────────────────────────────────────────────

@router.get("/{swarm_id}/simulate")
async def simulate_swarm(
    swarm_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.swarm.simulation_engine import SimulationEngine

    swarm = await session.get(Swarm, swarm_id)
    if not swarm:
        raise HTTPException(status_code=404, detail="Swarm not found")

    members = (await session.execute(
        select(SwarmMember).where(SwarmMember.swarm_id == swarm_id)
    )).scalars().all()

    sim = SimulationEngine().simulate(
        swarm_name=swarm.name, domain=swarm.domain or "general",
        members=[{"id": str(m.id), "agent_name": m.agent_name, "role": m.role,
                  "reputation_score": m.reputation_score}
                 for m in members],
        tasks=[], consensus_threshold=swarm.consensus_threshold,
        voting_strategy=swarm.voting_strategy,
    )

    return {
        "swarm_id": str(swarm_id),
        "consensus_probability": sim.consensus_probability,
        "estimated_latency_ms": sim.estimated_latency_ms,
        "estimated_cost_usd": sim.estimated_cost_usd,
        "predicted_accuracy": sim.predicted_accuracy,
        "bottleneck": {"role": sim.bottleneck_role, "reason": sim.bottleneck_reason},
        "optimization_suggestions": sim.optimization_suggestions,
        "risk_factors": sim.risk_factors,
        "stage_breakdown": {"observe_ms": sim.observe_ms, "debate_ms": sim.debate_ms,
                            "vote_ms": sim.vote_ms, "execute_ms": sim.execute_ms},
    }


# ── Copilot plan ──────────────────────────────────────────────────────────────

@router.get("/copilot/plan")
async def copilot_plan(
    goal: str = Query(..., min_length=5),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Part 19: Maps user intent → complete swarm formation plan."""
    from src.services.swarm.swarm_pipeline import plan_swarm_from_intent
    return plan_swarm_from_intent(goal)


# ── List swarms ───────────────────────────────────────────────────────────────

@router.get("")
async def list_swarms(
    project_id: uuid.UUID = Query(...),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = (await session.execute(
        select(Swarm).where(Swarm.project_id == project_id)
        .order_by(Swarm.created_at.desc()).limit(limit)
    )).scalars().all()
    return [{"id": str(r.id), "name": r.name, "goal": r.goal[:100],
             "domain": r.domain, "status": r.status,
             "member_count": r.member_count, "total_decisions": r.total_decisions,
             "created_at": r.created_at.isoformat()} for r in rows]
