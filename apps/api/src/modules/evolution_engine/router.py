"""
Aura Evolution Engine API — Parts 22 (API) + 21 (Dashboard)

POST /evolution/analyze               Run evolution cycle on signals
GET  /evolution/patterns              List mined patterns
GET  /evolution/recommendations       List pending recommendations
GET  /evolution/benchmarks            Get benchmark data
GET  /evolution/predictions           Get predictions
GET  /evolution/failures              Failure knowledge base
GET  /evolution/reputation            Agent/tool/model reputation leaderboard
GET  /evolution/rankings              Tool/model rankings
GET  /evolution/dashboard             Full evolution dashboard
GET  /evolution/simulate              Simulate a proposed change
POST /evolution/approvals             Create approval for a recommendation
POST /evolution/approvals/{id}/approve  Approve
POST /evolution/approvals/{id}/reject   Reject
GET  /evolution/graph                 Knowledge graph visualization
GET  /evolution/safety-rules          List all safety rules
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.evolution_engine.models import (
    EvolutionPattern, EvolutionRecommendation, EvolutionBenchmark,
    EvolutionPrediction, EvolutionSimulation, EvolutionFailure,
    EvolutionReputation, EvolutionRanking, EvolutionApproval, EvolutionGraph,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/evolution", tags=["Aura Evolution Engine"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class SignalItem(BaseModel):
    signal_type: str = "execution"
    source_type: str
    source_id: str
    source_name: str
    org_id: Optional[str] = None
    metrics: dict = Field(default_factory=dict)
    context: dict = Field(default_factory=dict)


class AnalyzeRequest(BaseModel):
    signals: list[SignalItem] = Field(..., min_length=1, max_length=1000)
    org_id: Optional[str] = None
    namespace: str = "default"


class SimulateRequest(BaseModel):
    simulation_type: str = Field(..., pattern="^(model_change|workflow_change|tool_change|swarm_change)$")
    proposed_change: dict
    baseline_metrics: dict
    org_id: Optional[str] = None


class ApprovalRequest(BaseModel):
    recommendation_id: uuid.UUID
    org_id: Optional[uuid.UUID] = None


class ApprovalDecision(BaseModel):
    comment: str = ""


# ── Analyze ───────────────────────────────────────────────────────────────────

@router.post("/analyze")
async def run_evolution_cycle(
    body: AnalyzeRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Part 22: Run a full evolution cycle on a batch of signals."""
    from src.services.evolution_engine.learning_pipeline import EvolutionSignal
    from src.services.evolution_engine.safe_evolution import EvolutionOrchestrator

    signals = [
        EvolutionSignal(
            signal_type=s.signal_type, source_type=s.source_type,
            source_id=s.source_id, source_name=s.source_name,
            org_id=s.org_id, metrics=s.metrics, context=s.context,
        )
        for s in body.signals
    ]

    orchestrator = EvolutionOrchestrator()
    result = orchestrator.run_cycle(signals, org_id=body.org_id)

    # Persist recommendations to DB
    for rec in result.recommendations_generated:
        db_rec = EvolutionRecommendation(
            org_id=uuid.UUID(body.org_id) if body.org_id else None,
            title=rec["title"], description=rec["description"],
            rec_type=rec["type"], priority=rec.get("priority", "medium"),
            evidence=[{"source": "analysis", "detail": rec["description"][:100]}],
            proposed_change=rec,
            status="pending", is_safe=True,
        )
        session.add(db_rec)

    # Persist patterns
    from src.services.evolution_engine.learning_pipeline import PatternMiningSystem
    miner = PatternMiningSystem()
    for signal in signals[:10]:
        for pattern in miner.extract(signal):
            db_pat = EvolutionPattern(
                org_id=uuid.UUID(body.org_id) if body.org_id else None,
                pattern_type=pattern.pattern_type,
                pattern_key=pattern.pattern_key,
                pattern_name=pattern.pattern_name,
                description=pattern.description,
                evidence=pattern.evidence,
                success_rate=pattern.success_rate,
                avg_latency_ms=pattern.avg_latency_ms,
                avg_cost_usd=pattern.avg_cost_usd,
                confidence=pattern.confidence,
                domain=pattern.domain,
                is_global=pattern.is_global,
            )
            session.add(db_pat)

    await session.commit()

    logger.info("Evolution cycle complete", cycle=result.cycle_id,
                signals=result.signals_ingested, recs=len(result.recommendations_generated))

    return {
        "cycle_id": result.cycle_id,
        "signals_ingested": result.signals_ingested,
        "patterns_extracted": result.patterns_extracted,
        "recommendations_generated": len(result.recommendations_generated),
        "recommendations": result.recommendations_generated,
        "failures_recorded": result.failures_recorded,
        "reputations_updated": result.reputations_updated,
        "benchmarks_run": result.benchmarks_run,
        "predictions_made": result.predictions_made,
        "graph_edges_added": result.graph_edges_added,
        "auto_changes_made": 0,  # ALWAYS 0 — enforced
        "summary": result.summary,
        "processing_ms": result.processing_ms,
    }


# ── Patterns ──────────────────────────────────────────────────────────────────

@router.get("/patterns")
async def list_patterns(
    pattern_type: Optional[str] = Query(None),
    min_confidence: float = Query(0.0),
    limit: int = Query(20, ge=1, le=200),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(EvolutionPattern).order_by(
        EvolutionPattern.confidence.desc()
    ).limit(limit)
    if pattern_type:
        stmt = stmt.where(EvolutionPattern.pattern_type == pattern_type)
    if min_confidence > 0:
        stmt = stmt.where(EvolutionPattern.confidence >= min_confidence)

    rows = (await session.execute(stmt)).scalars().all()
    return [
        {"id": str(r.id), "pattern_type": r.pattern_type, "name": r.pattern_name,
         "description": r.description, "success_rate": r.success_rate,
         "confidence": r.confidence, "observations": r.observations_count,
         "domain": r.domain, "is_global": r.is_global,
         "created_at": r.created_at.isoformat()}
        for r in rows
    ]


# ── Recommendations ───────────────────────────────────────────────────────────

@router.get("/recommendations")
async def list_recommendations(
    status_filter: str = Query("pending"),
    rec_type: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = (
        select(EvolutionRecommendation)
        .where(EvolutionRecommendation.status == status_filter)
        .order_by(EvolutionRecommendation.created_at.desc())
        .limit(limit)
    )
    if rec_type:
        stmt = stmt.where(EvolutionRecommendation.rec_type == rec_type)

    rows = (await session.execute(stmt)).scalars().all()
    return [
        {"id": str(r.id), "title": r.title, "description": r.description[:200],
         "rec_type": r.rec_type, "priority": r.priority, "status": r.status,
         "expected_improvement": r.expected_improvement,
         "proposed_change": r.proposed_change,
         "requires_approval": True,  # always
         "auto_apply": False,          # always
         "is_safe": r.is_safe,
         "created_at": r.created_at.isoformat()}
        for r in rows
    ]


# ── Benchmarks ────────────────────────────────────────────────────────────────

@router.get("/benchmarks")
async def get_benchmarks(
    agent_type: Optional[str] = Query(None),
    domain: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from src.services.evolution_engine.safe_evolution import BenchmarkEngine, _BENCHMARK_BASELINES
    engine = BenchmarkEngine()

    # Return DB records if present, else return seeded baselines
    stmt = select(EvolutionBenchmark).order_by(EvolutionBenchmark.updated_at.desc()).limit(50)
    if agent_type:
        stmt = stmt.where(EvolutionBenchmark.agent_type == agent_type)
    if domain:
        stmt = stmt.where(EvolutionBenchmark.domain == domain)
    rows = (await session.execute(stmt)).scalars().all()

    if rows:
        return [
            {"id": str(r.id), "name": r.benchmark_name, "agent_type": r.agent_type,
             "domain": r.domain, "p50_ms": r.p50_latency_ms, "p95_ms": r.p95_latency_ms,
             "success_rate": r.task_success_rate, "avg_tokens": r.avg_tokens_per_task,
             "avg_cost": r.avg_cost_per_task_usd, "sample_size": r.sample_size}
            for r in rows
        ]

    # Return seeded baselines
    return [
        {"name": f"{domain.title()} Agents", "agent_type": "general", "domain": domain,
         "p50_ms": b["p50"], "p95_ms": b["p95"], "p99_ms": b["p99"],
         "avg_tokens": b["tokens"], "avg_cost": b["cost"],
         "success_rate": b["success"], "sample_size": 0, "source": "baseline"}
        for domain, b in _BENCHMARK_BASELINES.items()
        if not agent_type or agent_type == "general"
    ]


# ── Predictions ───────────────────────────────────────────────────────────────

@router.get("/predictions")
async def get_predictions(
    prediction_type: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = (
        select(EvolutionPrediction)
        .where(EvolutionPrediction.outcome_status == "pending")
        .order_by(EvolutionPrediction.probability.desc())
        .limit(limit)
    )
    if prediction_type:
        stmt = stmt.where(EvolutionPrediction.prediction_type == prediction_type)

    rows = (await session.execute(stmt)).scalars().all()
    return [
        {"id": str(r.id), "type": r.prediction_type, "target": r.target_resource_type,
         "probability": r.probability, "confidence": r.confidence,
         "time_horizon": r.time_horizon, "predicted_value": r.predicted_value,
         "current_value": r.current_value, "model_used": r.model_used,
         "created_at": r.created_at.isoformat()}
        for r in rows
    ]


# ── Failures ──────────────────────────────────────────────────────────────────

@router.get("/failures")
async def get_failures(
    failure_type: Optional[str] = Query(None),
    resolved: bool = Query(False),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = (
        select(EvolutionFailure)
        .where(EvolutionFailure.is_resolved == resolved)
        .order_by(EvolutionFailure.occurrence_count.desc())
        .limit(limit)
    )
    if failure_type:
        stmt = stmt.where(EvolutionFailure.failure_type == failure_type)

    rows = (await session.execute(stmt)).scalars().all()
    return [
        {"id": str(r.id), "failure_type": r.failure_type, "resource": r.resource_name,
         "occurrences": r.occurrence_count, "root_cause": r.root_cause,
         "remediation": r.remediation, "domain": r.domain,
         "first_seen": r.first_seen_at.isoformat(), "last_seen": r.last_seen_at.isoformat()}
        for r in rows
    ]


# ── Reputation ────────────────────────────────────────────────────────────────

@router.get("/reputation")
async def get_reputation(
    entity_type: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = (
        select(EvolutionReputation)
        .order_by(EvolutionReputation.overall_score.desc())
        .limit(limit)
    )
    if entity_type:
        stmt = stmt.where(EvolutionReputation.entity_type == entity_type)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        {"id": str(r.id), "entity_type": r.entity_type, "name": r.entity_name,
         "overall_score": r.overall_score, "reliability": r.reliability_score,
         "latency_score": r.latency_score, "cost_efficiency": r.cost_efficiency_score,
         "total_executions": r.total_executions, "success_rate":
             round(r.successful_executions / max(r.total_executions, 1), 3),
         "trend": r.trend, "avg_latency_ms": r.avg_latency_ms}
        for r in rows
    ]


# ── Simulate ──────────────────────────────────────────────────────────────────

@router.post("/simulate")
async def simulate_change(
    body: SimulateRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.evolution_engine.safe_evolution import EvolutionSimulationEngine
    engine = EvolutionSimulationEngine()

    if body.simulation_type == "model_change":
        result = engine.simulate_model_switch(
            current_model=body.proposed_change.get("from", "gpt-4o"),
            proposed_model=body.proposed_change.get("to", "gpt-4o-mini"),
            baseline=body.baseline_metrics,
        )
    else:
        result = engine.simulate_workflow_change(body.proposed_change, body.baseline_metrics)

    # Persist simulation
    sim = EvolutionSimulation(
        org_id=uuid.UUID(body.org_id) if body.org_id else None,
        simulation_type=body.simulation_type,
        proposed_change=body.proposed_change,
        baseline_metrics=body.baseline_metrics,
        simulated_metrics=result.simulated_metrics,
        improvement_pct=result.improvement_pct,
        risk_score=result.risk_score,
        confidence=result.confidence,
        is_safe_to_apply=False,  # always requires approval
        blocking_risks=result.blocking_risks,
    )
    session.add(sim)
    await session.commit()

    return {
        "simulation_id": str(sim.id),
        "simulation_type": result.simulation_type,
        "baseline": result.baseline_metrics,
        "projected": result.simulated_metrics,
        "improvement_pct": result.improvement_pct,
        "risk_score": result.risk_score,
        "confidence": result.confidence,
        "is_safe_to_apply": False,   # always false — requires human approval
        "blocking_risks": result.blocking_risks,
        "recommendation": result.recommendation,
        "requires_approval": True,
    }


# ── Dashboard ─────────────────────────────────────────────────────────────────

@router.get("/dashboard")
async def get_dashboard(
    org_id: Optional[uuid.UUID] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    patterns = (await session.execute(
        select(EvolutionPattern).order_by(EvolutionPattern.confidence.desc()).limit(5)
    )).scalars().all()
    recs = (await session.execute(
        select(EvolutionRecommendation).where(EvolutionRecommendation.status == "pending").limit(5)
    )).scalars().all()
    failures = (await session.execute(
        select(EvolutionFailure).where(EvolutionFailure.is_resolved == False)
        .order_by(EvolutionFailure.occurrence_count.desc()).limit(5)
    )).scalars().all()
    reputations = (await session.execute(
        select(EvolutionReputation).order_by(EvolutionReputation.overall_score.desc()).limit(10)
    )).scalars().all()
    graph_count = (await session.execute(
        select(func.count(EvolutionGraph.id))
    )).scalar() or 0

    counts = (await session.execute(
        select(
            func.count(EvolutionPattern.id).label("patterns"),
            func.count(EvolutionRecommendation.id).label("recs"),
            func.count(EvolutionFailure.id).label("failures"),
        )
    )).one()

    return {
        "summary": {
            "total_patterns": counts.patterns,
            "pending_recommendations": len(recs),
            "active_failures": len(failures),
            "entities_tracked": len(reputations),
            "knowledge_graph_edges": graph_count,
            "auto_changes_made": 0,
        },
        "top_patterns": [
            {"name": p.pattern_name, "type": p.pattern_type,
             "confidence": p.confidence, "success_rate": p.success_rate}
            for p in patterns
        ],
        "top_recommendations": [
            {"title": r.title, "type": r.rec_type, "priority": r.priority,
             "requires_approval": True, "auto_apply": False}
            for r in recs
        ],
        "top_failures": [
            {"type": f.failure_type, "resource": f.resource_name,
             "occurrences": f.occurrence_count, "remediation": f.remediation}
            for f in failures
        ],
        "top_agents": [
            {"name": r.entity_name, "score": r.overall_score, "trend": r.trend}
            for r in reputations if r.entity_type == "agent"
        ][:5],
        "safety_enforced": True,
        "rules_active": 7,
    }


# ── Approvals ─────────────────────────────────────────────────────────────────

@router.post("/approvals", status_code=status.HTTP_201_CREATED)
async def create_approval(
    body: ApprovalRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    rec = await session.get(EvolutionRecommendation, body.recommendation_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found")

    approval = EvolutionApproval(
        recommendation_id=body.recommendation_id,
        org_id=body.org_id,
        requested_by=current_user.id,
        status="pending",
    )
    session.add(approval)
    rec.approval_id = approval.id
    await session.commit()
    return {"approval_id": str(approval.id), "status": "pending",
            "message": "Awaiting review. No changes will be made automatically."}


@router.post("/approvals/{approval_id}/approve")
async def approve_recommendation(
    approval_id: uuid.UUID,
    body: ApprovalDecision,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    approval = await session.get(EvolutionApproval, approval_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    approval.status = "approved"
    approval.approver_id = current_user.id
    approval.comment = body.comment
    approval.decided_at = datetime.now(timezone.utc)

    rec = await session.get(EvolutionRecommendation, approval.recommendation_id)
    if rec: rec.status = "approved"
    await session.commit()
    logger.info("Evolution recommendation approved", approval_id=str(approval_id))
    return {"status": "approved",
            "message": "Recommendation approved. Apply the change manually using the provided instructions. No automatic changes have been made."}


@router.post("/approvals/{approval_id}/reject")
async def reject_recommendation(
    approval_id: uuid.UUID,
    body: ApprovalDecision,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    approval = await session.get(EvolutionApproval, approval_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    approval.status = "rejected"
    approval.approver_id = current_user.id
    approval.comment = body.comment
    approval.decided_at = datetime.now(timezone.utc)
    rec = await session.get(EvolutionRecommendation, approval.recommendation_id)
    if rec: rec.status = "rejected"
    await session.commit()
    return {"status": "rejected", "message": f"Recommendation rejected: {body.comment}"}


# ── Knowledge graph ───────────────────────────────────────────────────────────

@router.get("/graph")
async def get_knowledge_graph(
    entity_type: Optional[str] = Query(None),
    limit: int = Query(100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    stmt = select(EvolutionGraph).order_by(EvolutionGraph.weight.desc()).limit(limit)
    if entity_type:
        stmt = stmt.where(EvolutionGraph.from_entity_type == entity_type)
    rows = (await session.execute(stmt)).scalars().all()

    nodes: dict[str, dict] = {}
    edges = []
    for r in rows:
        nodes[f"{r.from_entity_type}:{r.from_entity_id}"] = {
            "id": r.from_entity_id, "type": r.from_entity_type, "name": r.from_entity_name
        }
        nodes[f"{r.to_entity_type}:{r.to_entity_id}"] = {
            "id": r.to_entity_id, "type": r.to_entity_type, "name": r.to_entity_name
        }
        edges.append({"from": r.from_entity_id, "to": r.to_entity_id,
                       "type": r.edge_type, "weight": r.weight,
                       "evidence": r.evidence_count})

    return {"nodes": list(nodes.values()), "edges": edges,
            "total_nodes": len(nodes), "total_edges": len(edges)}


# ── Safety rules ──────────────────────────────────────────────────────────────

@router.get("/safety-rules")
async def get_safety_rules(
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.evolution_engine.safe_evolution import SAFE_EVOLUTION_RULES
    return SAFE_EVOLUTION_RULES
