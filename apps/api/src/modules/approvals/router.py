"""
Human Approval Engine API — Parts 20-24

POST /approvals/request              Create approval request
GET  /approvals                      List approvals (inbox + sent)
GET  /approvals/{id}                 Get full request + workflow + evidence + simulation
POST /approvals/{id}/approve         Approve a request
POST /approvals/{id}/deny            Deny a request
POST /approvals/{id}/comment         Add comment / request changes
POST /approvals/{id}/cancel          Cancel (requester only)
GET  /approvals/templates            List approval templates
POST /approvals/templates            Create custom template
GET  /approvals/policies             List approval policies
POST /approvals/policies             Create approval policy
POST /approvals/policies/seed        Seed system policies
GET  /approvals/audit                Approval audit trail
GET  /approvals/metrics              Observability metrics
POST /approvals/copilot/plan         Copilot command → approval plan
POST /approvals/marketplace-card     Pre-install approval disclosure
POST /approvals/simulate             Simulate an action
POST /approvals/agent                Create agent approval request
POST /approvals/swarm                Create swarm approval request
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.approvals.models import (
    ApprovalRequest, ApprovalWorkflow, ApprovalStep, ApprovalDecision,
    ApprovalEvidence, ApprovalSimulation, ApprovalEscalation,
    ApprovalNotification, ApprovalAuditLog, ApprovalPolicy, ApprovalTemplate,
    AgentApprovalRequest, SwarmApprovalRequest,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/approvals", tags=["Human Approval Engine"])

# ── Module-level singletons ───────────────────────────────────────────────────
from src.services.approvals.approval_engine import (
    ApprovalOrchestrator, ApprovalRiskEngine, EscalationEngine,
    APPROVAL_CATEGORIES,
    ApprovalRequestSpec, AgentApprovalSpec, SwarmApprovalSpec,
)
from src.services.approvals.approval_services import (
    ApprovalDecisionEngine, ApprovalExecutionEngine, TemplateEngine,
    ApprovalAuditSystem, ApprovalObservability, CopilotApprovalHandler,
    MarketplaceApprovalDisplay, GovernanceIntegration,
    SYSTEM_TEMPLATES,
)

_orchestrator = ApprovalOrchestrator()
_risk_engine = ApprovalRiskEngine()
_decision_engine = ApprovalDecisionEngine()
_execution_engine = ApprovalExecutionEngine()
_template_engine = TemplateEngine()
_audit_system = ApprovalAuditSystem()
_observability = ApprovalObservability()
_copilot = CopilotApprovalHandler()
_marketplace = MarketplaceApprovalDisplay()
_governance = GovernanceIntegration()
_escalation = EscalationEngine()


# ── Schemas ───────────────────────────────────────────────────────────────────

class CreateRequestBody(BaseModel):
    action_type: str = Field(..., min_length=3)
    title: str = Field(..., min_length=5, max_length=255)
    description: Optional[str] = None
    template_name: Optional[str] = None
    org_id: Optional[uuid.UUID] = None
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    resource_name: Optional[str] = None
    context: dict = Field(default_factory=dict)
    requester_type: str = "user"


class DecisionBody(BaseModel):
    comment: str = ""
    conditions: str = ""


class CreatePolicyBody(BaseModel):
    name: str = Field(..., min_length=3)
    description: Optional[str] = None
    category: str
    trigger_type: str = "action_type"
    trigger_value: str
    min_approvers: int = Field(1, ge=1, le=5)
    required_roles: list[str] = Field(default_factory=list)
    approval_timeout_hours: float = Field(24.0, ge=0.5, le=168.0)
    escalation_delay_hours: float = Field(4.0, ge=0.5, le=48.0)
    require_simulation: bool = False
    org_id: Optional[uuid.UUID] = None


class AgentRequestBody(BaseModel):
    action_type: str
    agent_id: str
    agent_name: str
    agent_source: str = "unknown"
    permission_code: Optional[str] = None
    tool_name: Optional[str] = None
    capability: Optional[str] = None
    agent_reasoning: str = ""
    trust_level: str = "medium"
    sandbox_session_id: Optional[str] = None
    org_id: Optional[uuid.UUID] = None
    context: dict = Field(default_factory=dict)


class SwarmRequestBody(BaseModel):
    action_type: str
    swarm_id: str
    swarm_name: str
    swarm_goal: str = ""
    votes: list[dict] = Field(default_factory=list)
    approve_count: int = 0
    reject_count: int = 0
    abstain_count: int = 0
    consensus_pct: float = 0.0
    swarm_confidence: float = 0.0
    swarm_reasoning: str = ""
    org_id: Optional[uuid.UUID] = None
    context: dict = Field(default_factory=dict)


class CopilotPlanBody(BaseModel):
    command: str = Field(..., min_length=3)
    context: dict = Field(default_factory=dict)


class MarketplaceCardBody(BaseModel):
    agent_name: str
    action_types: list[str]


class SimulateBody(BaseModel):
    action_type: str
    context: dict = Field(default_factory=dict)


# ── Create approval request ────────────────────────────────────────────────────

@router.post("/request", status_code=status.HTTP_201_CREATED)
async def create_request(
    body: CreateRequestBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Part 20: Create a new approval request."""
    # Use template if provided
    title = body.title
    description = body.description
    action_type = body.action_type

    if body.template_name:
        rendered = _template_engine.render(body.template_name, body.context)
        title = rendered.get("title", title)
        description = rendered.get("description", description)
        action_type = rendered.get("action_type", action_type)

    spec = ApprovalRequestSpec(
        action_type=action_type,
        title=title,
        description=description,
        requester_user_id=str(current_user.id),
        requester_agent_id=None,
        requester_name=f"{getattr(current_user, 'firstName', '')} {getattr(current_user, 'lastName', '')}".strip() or str(current_user.id)[:8],
        requester_type=body.requester_type,
        org_id=str(body.org_id) if body.org_id else None,
        resource_type=body.resource_type,
        resource_id=body.resource_id,
        resource_name=body.resource_name,
        context=body.context,
    )

    result = _orchestrator.create(spec)
    _observability.record_request(result.category, result.risk_level)

    # Persist to DB
    db_request = ApprovalRequest(
        id=uuid.UUID(result.request_id),
        org_id=body.org_id,
        title=title, description=description,
        requester_user_id=current_user.id,
        requester_name=spec.requester_name,
        requester_type=body.requester_type,
        action_type=action_type, category=result.category,
        resource_type=body.resource_type, resource_id=body.resource_id,
        resource_name=body.resource_name, action_payload=body.context,
        status="pending", risk_score=result.risk_score, risk_level=result.risk_level,
        required_approvers=result.required_approvers,
        expires_at=datetime.fromisoformat(result.expires_at),
    )
    session.add(db_request)
    await session.flush()

    # Persist workflow + steps
    wf = ApprovalWorkflow(
        request_id=db_request.id,
        workflow_type=result.workflow_type,
        total_steps=len(result.steps),
        current_step=1, status="active",
    )
    session.add(wf)
    await session.flush()

    for step in result.steps:
        session.add(ApprovalStep(
            workflow_id=wf.id, request_id=db_request.id,
            step_number=step["step_number"],
            step_name=step["step_name"],
            required_role=step.get("required_role"),
            approver_user_id=uuid.UUID(step["approver_user_id"]) if step.get("approver_user_id") else None,
            approver_name=step.get("approver_name"),
            status=step["status"],
            due_at=datetime.fromisoformat(step["due_at"]) if step.get("due_at") else None,
        ))

    # Persist evidence
    ev_summary = result.evidence_summary
    session.add(ApprovalEvidence(
        request_id=db_request.id,
        agent_reasoning=spec.context.get("agent_reasoning"),
        affected_resources=[{"type": body.resource_type, "name": body.resource_name}] if body.resource_name else None,
        risk_analysis={"risk_score": result.risk_score, "risk_level": result.risk_level,
                        "factors": ev_summary.get("risk_factors", [])},
    ))

    # Persist simulation if ran
    if result.simulation:
        sim = result.simulation
        session.add(ApprovalSimulation(
            request_id=db_request.id,
            simulation_type=sim.get("simulation_type", "custom"),
            success_probability=sim.get("success_probability"),
            estimated_duration_seconds=sim.get("estimated_duration_seconds"),
            downtime_seconds=sim.get("downtime_seconds"),
            cost_impact_usd=sim.get("cost_impact_usd"),
            risk_factors=sim.get("risk_factors"),
            warnings=sim.get("warnings"),
            rollback_feasible=sim.get("rollback_feasible", True),
            rollback_steps=sim.get("rollback_steps"),
            blast_radius=sim.get("blast_radius"),
            confidence=sim.get("confidence", 0.8),
        ))

    # Audit log
    session.add(ApprovalAuditLog(
        request_id=db_request.id, org_id=body.org_id,
        actor_id=str(current_user.id), actor_name=spec.requester_name,
        actor_type="user", event_type="request_created",
        event_data={"action_type": action_type, "risk_level": result.risk_level},
    ))

    await session.commit()
    logger.info("Approval request created", req_id=result.request_id,
                action=action_type, risk=result.risk_level)

    return {
        "request_id": result.request_id,
        "status": "pending",
        "action_type": action_type,
        "category": result.category,
        "risk_level": result.risk_level,
        "risk_score": result.risk_score,
        "required_approvers": result.required_approvers,
        "workflow_type": result.workflow_type,
        "steps": result.steps,
        "expires_at": result.expires_at,
        "simulation": result.simulation,
        "evidence_summary": result.evidence_summary,
        "requires_immediate_attention": result.requires_immediate_attention,
        "message": result.message,
    }


# ── List approvals ────────────────────────────────────────────────────────────

@router.get("")
async def list_approvals(
    view: str = Query("inbox", description="inbox | sent | all"),
    status_filter: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    risk_level: Optional[str] = Query(None),
    org_id: Optional[uuid.UUID] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(ApprovalRequest).order_by(ApprovalRequest.created_at.desc()).limit(limit)

    if view == "inbox":
        # Find steps assigned to current user
        step_req_ids = (await session.execute(
            select(ApprovalStep.request_id)
            .where(ApprovalStep.approver_user_id == current_user.id,
                   ApprovalStep.status == "pending")
        )).scalars().all()
        if not step_req_ids:
            # Fall back to returning all pending (for new users with no assignments)
            stmt = stmt.where(ApprovalRequest.status == "pending")
        else:
            stmt = stmt.where(ApprovalRequest.id.in_(step_req_ids))
    elif view == "sent":
        stmt = stmt.where(ApprovalRequest.requester_user_id == current_user.id)

    if status_filter:
        stmt = stmt.where(ApprovalRequest.status == status_filter)
    if category:
        stmt = stmt.where(ApprovalRequest.category == category)
    if risk_level:
        stmt = stmt.where(ApprovalRequest.risk_level == risk_level)
    if org_id:
        stmt = stmt.where(ApprovalRequest.org_id == org_id)

    rows = (await session.execute(stmt)).scalars().all()
    return [_req_to_dict(r) for r in rows]


# ── Get approval detail ───────────────────────────────────────────────────────

@router.get("/{request_id}")
async def get_approval(
    request_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    req = await session.get(ApprovalRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found")

    # Load related data
    workflow = (await session.execute(
        select(ApprovalWorkflow).where(ApprovalWorkflow.request_id == request_id)
    )).scalar_one_or_none()
    steps = (await session.execute(
        select(ApprovalStep).where(ApprovalStep.request_id == request_id)
        .order_by(ApprovalStep.step_number)
    )).scalars().all()
    decisions = (await session.execute(
        select(ApprovalDecision).where(ApprovalDecision.request_id == request_id)
        .order_by(ApprovalDecision.created_at)
    )).scalars().all()
    evidence = (await session.execute(
        select(ApprovalEvidence).where(ApprovalEvidence.request_id == request_id)
    )).scalar_one_or_none()
    simulation = (await session.execute(
        select(ApprovalSimulation).where(ApprovalSimulation.request_id == request_id)
    )).scalar_one_or_none()

    # Check if current user can approve any pending step
    can_approve = any(
        s.approver_user_id == current_user.id or s.approver_user_id is None
        for s in steps if s.status == "pending"
    )

    return {
        **_req_to_dict(req),
        "workflow": {
            "type": workflow.workflow_type if workflow else "sequential",
            "total_steps": workflow.total_steps if workflow else 1,
            "current_step": workflow.current_step if workflow else 1,
        } if workflow else None,
        "steps": [
            {"step": s.step_number, "name": s.step_name, "role": s.required_role,
             "approver": s.approver_name, "status": s.status,
             "decision": s.decision, "comment": s.comment,
             "due_at": s.due_at.isoformat() if s.due_at else None}
            for s in steps
        ],
        "decisions": [
            {"approver": d.approver_name, "decision": d.decision,
             "comment": d.comment, "conditions": d.conditions,
             "at": d.created_at.isoformat()}
            for d in decisions
        ],
        "evidence": {
            "agent_reasoning": evidence.agent_reasoning,
            "affected_resources": evidence.affected_resources,
            "risk_analysis": evidence.risk_analysis,
            "rollback_plan": evidence.rollback_plan,
            "cost_estimate": evidence.cost_estimate,
            "tool_calls": len(evidence.tool_calls or []),
        } if evidence else None,
        "simulation": {
            "success_probability": simulation.success_probability,
            "downtime_seconds": simulation.downtime_seconds,
            "cost_impact_usd": simulation.cost_impact_usd,
            "warnings": simulation.warnings,
            "rollback_feasible": simulation.rollback_feasible,
            "summary": f"{(simulation.success_probability or 0) * 100:.0f}% success probability",
        } if simulation else None,
        "can_approve": can_approve,
    }


# ── Approve ───────────────────────────────────────────────────────────────────

@router.post("/{request_id}/approve")
async def approve_request(
    request_id: uuid.UUID,
    body: DecisionBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    req = await session.get(ApprovalRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Not found")
    if req.status not in ("pending", "changes_requested"):
        raise HTTPException(status_code=422, detail=f"Cannot approve — status is '{req.status}'")

    # Get approver role from user's membership (simplified: default to manager)
    approver_role = "manager"  # in production: look up from memberships table

    decision_result = _decision_engine.process(
        request_id=str(request_id),
        decision="approve",
        approver_id=str(current_user.id),
        approver_name=str(current_user.id)[:8],
        approver_role=approver_role,
        action_type=req.action_type,
        required_approvers=req.required_approvers,
        approvals_received=req.approvals_received,
        comment=body.comment,
    )

    if decision_result.decision == "blocked":
        raise HTTPException(status_code=403, detail=decision_result.message)

    # Update request
    req.approvals_received += 1
    if decision_result.is_final:
        req.status = "approved"
        req.resolved_at = datetime.now(timezone.utc)
        _observability.record_decision("approve", 0.5)  # simplified latency
    else:
        req.status = "pending"

    # Persist decision
    session.add(ApprovalDecision(
        request_id=request_id, approver_id=current_user.id,
        approver_name=str(current_user.id)[:8],
        approver_role=approver_role, decision="approve",
        comment=body.comment, is_final=decision_result.is_final,
    ))

    # Update workflow current step
    if decision_result.is_final:
        wf = (await session.execute(
            select(ApprovalWorkflow).where(ApprovalWorkflow.request_id == request_id)
        )).scalar_one_or_none()
        if wf:
            wf.status = "completed"
            wf.completed_at = datetime.now(timezone.utc)

    # Audit
    session.add(ApprovalAuditLog(
        request_id=request_id, org_id=req.org_id,
        actor_id=str(current_user.id), actor_name=str(current_user.id)[:8],
        actor_type="user", event_type="decision_made",
        event_data=decision_result.audit_entry,
    ))
    await session.commit()

    logger.info("Approval decision: approve", req_id=str(request_id),
                final=decision_result.is_final)

    return {
        "request_id": str(request_id),
        "decision": "approve",
        "is_final": decision_result.is_final,
        "new_status": decision_result.new_status,
        "message": decision_result.message,
        "should_execute": decision_result.should_execute,
    }


# ── Deny ─────────────────────────────────────────────────────────────────────

@router.post("/{request_id}/deny")
async def deny_request(
    request_id: uuid.UUID,
    body: DecisionBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    req = await session.get(ApprovalRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Not found")
    if req.status != "pending":
        raise HTTPException(status_code=422, detail=f"Cannot deny — status is '{req.status}'")

    req.status = "denied"
    req.denials_received += 1
    req.resolved_at = datetime.now(timezone.utc)

    session.add(ApprovalDecision(
        request_id=request_id, approver_id=current_user.id,
        approver_name=str(current_user.id)[:8],
        decision="deny", comment=body.comment, is_final=True,
    ))
    session.add(ApprovalAuditLog(
        request_id=request_id, org_id=req.org_id,
        actor_id=str(current_user.id), actor_name=str(current_user.id)[:8],
        actor_type="user", event_type="decision_made",
        event_data={"decision": "deny", "comment": body.comment},
    ))
    await session.commit()
    _observability.record_decision("deny", 0.5)

    return {"request_id": str(request_id), "decision": "deny", "status": "denied",
            "message": f"Request denied. Reason: {body.comment or 'No reason given'}"}


# ── Comment / Request changes ─────────────────────────────────────────────────

@router.post("/{request_id}/comment")
async def add_comment(
    request_id: uuid.UUID,
    body: DecisionBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    req = await session.get(ApprovalRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Not found")
    req.status = "changes_requested"
    session.add(ApprovalDecision(
        request_id=request_id, approver_id=current_user.id,
        approver_name=str(current_user.id)[:8],
        decision="request_changes", comment=body.comment,
        conditions=body.conditions, is_final=False,
    ))
    await session.commit()
    return {"request_id": str(request_id), "status": "changes_requested",
            "message": f"Changes requested: {body.comment}"}


# ── Cancel ────────────────────────────────────────────────────────────────────

@router.post("/{request_id}/cancel")
async def cancel_request(
    request_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    req = await session.get(ApprovalRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Not found")
    if req.requester_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only requester can cancel")
    req.status = "cancelled"
    req.resolved_at = datetime.now(timezone.utc)
    await session.commit()
    return {"request_id": str(request_id), "status": "cancelled"}


# ── Templates ─────────────────────────────────────────────────────────────────

@router.get("/templates")
async def list_templates(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    # DB templates first
    stmt = select(ApprovalTemplate).order_by(ApprovalTemplate.category)
    if category:
        stmt = stmt.where(ApprovalTemplate.category == category)
    rows = (await session.execute(stmt)).scalars().all()

    if rows:
        return [{"id": str(r.id), "name": r.name, "display_name": r.display_name,
                  "category": r.category, "action_type": r.action_type,
                  "risk_level": r.risk_level, "description": r.description}
                 for r in rows]

    # Fall back to in-memory
    templates = _template_engine.list_templates()
    if category:
        templates = [t for t in templates if t["category"] == category]
    return templates


@router.post("/templates/seed")
async def seed_templates(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    existing = (await session.execute(select(ApprovalTemplate))).scalars().all()
    if existing:
        return {"message": f"Already seeded: {len(existing)} templates"}
    for t in SYSTEM_TEMPLATES:
        session.add(ApprovalTemplate(
            name=t["name"], display_name=t["display_name"],
            description=t["description"], category=t["category"],
            action_type=t["action_type"],
            title_template=t["title_template"],
            description_template=t.get("description_template"),
            risk_level=t["risk_level"],
            required_context_fields=t.get("required_context_fields"),
            is_system=True,
        ))
    await session.commit()
    return {"message": f"Seeded {len(SYSTEM_TEMPLATES)} templates"}


# ── Policies ──────────────────────────────────────────────────────────────────

@router.get("/policies")
async def list_policies(
    category: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(ApprovalPolicy).where(ApprovalPolicy.is_active == True)
    if category:
        stmt = stmt.where(ApprovalPolicy.category == category)
    rows = (await session.execute(stmt.order_by(ApprovalPolicy.priority.desc()))).scalars().all()
    return [{"id": str(r.id), "name": r.name, "category": r.category,
              "trigger_value": r.trigger_value, "min_approvers": r.min_approvers,
              "required_roles": r.required_roles,
              "approval_timeout_hours": r.approval_timeout_hours,
              "require_simulation": r.require_simulation,
              "is_system": r.is_system}
             for r in rows]


@router.post("/policies", status_code=status.HTTP_201_CREATED)
async def create_policy(
    body: CreatePolicyBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    policy = ApprovalPolicy(
        org_id=body.org_id, name=body.name, description=body.description,
        category=body.category, trigger_type=body.trigger_type,
        trigger_value=body.trigger_value, min_approvers=body.min_approvers,
        required_roles=body.required_roles,
        approval_timeout_hours=body.approval_timeout_hours,
        escalation_delay_hours=body.escalation_delay_hours,
        require_simulation=body.require_simulation,
        is_active=True,
    )
    session.add(policy)
    await session.commit()
    return {"id": str(policy.id), "name": policy.name, "trigger": policy.trigger_value}


@router.post("/policies/seed")
async def seed_policies(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    existing = (await session.execute(select(ApprovalPolicy))).scalars().all()
    if existing:
        return {"message": f"Already seeded: {len(existing)} policies"}

    system_policies = [
        {"name": "Production Deploy — Manager Required", "category": "operational",
         "trigger_value": "deploy.production", "min_approvers": 1,
         "required_roles": ["manager"], "timeout_h": 4.0, "simulation": True},
        {"name": "Delete Deployment — Admin Required", "category": "operational",
         "trigger_value": "deployment.delete", "min_approvers": 1,
         "required_roles": ["admin"], "timeout_h": 2.0, "simulation": False},
        {"name": "Payment Execution — Finance + Manager", "category": "financial",
         "trigger_value": "payment.execute", "min_approvers": 2,
         "required_roles": ["manager", "admin"], "timeout_h": 1.0, "simulation": True},
        {"name": "Trade Execution — Admin Required", "category": "financial",
         "trigger_value": "trade.execute", "min_approvers": 1,
         "required_roles": ["admin"], "timeout_h": 0.5, "simulation": True},
        {"name": "Secret Access — Security Required", "category": "security",
         "trigger_value": "secret.access", "min_approvers": 1,
         "required_roles": ["admin"], "timeout_h": 1.0, "simulation": False},
        {"name": "Data Export — Admin + Compliance", "category": "security",
         "trigger_value": "data.export", "min_approvers": 2,
         "required_roles": ["admin"], "timeout_h": 2.0, "simulation": False},
        {"name": "PR Merge — Manager Required", "category": "development",
         "trigger_value": "pr.merge", "min_approvers": 1,
         "required_roles": ["manager", "developer"], "timeout_h": 24.0, "simulation": False},
        {"name": "Compliance Override — Owner Required", "category": "enterprise",
         "trigger_value": "compliance.override", "min_approvers": 2,
         "required_roles": ["admin", "owner"], "timeout_h": 0.5, "simulation": False},
    ]

    for p in system_policies:
        session.add(ApprovalPolicy(
            name=p["name"], category=p["category"],
            trigger_type="action_type", trigger_value=p["trigger_value"],
            min_approvers=p["min_approvers"], required_roles=p["required_roles"],
            approval_timeout_hours=p["timeout_h"],
            escalation_delay_hours=min(p["timeout_h"] * 0.25, 2.0),
            require_simulation=p.get("simulation", False),
            is_system=True, is_active=True,
        ))
    await session.commit()
    return {"message": f"Seeded {len(system_policies)} system policies"}


# ── Agent approval ────────────────────────────────────────────────────────────

@router.post("/agent", status_code=status.HTTP_201_CREATED)
async def create_agent_request(
    body: AgentRequestBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.approvals.approval_engine import build_agent_title
    agent_spec = AgentApprovalSpec(
        agent_id=body.agent_id, agent_name=body.agent_name,
        agent_source=body.agent_source,
        permission_code=body.permission_code or "",
        tool_name=body.tool_name or "",
        capability=body.capability or "",
        agent_reasoning=body.agent_reasoning,
        trust_level=body.trust_level,
        sandbox_session_id=body.sandbox_session_id,
    )
    spec = ApprovalRequestSpec(
        action_type=body.action_type,
        title=build_agent_title(agent_spec, body.action_type),
        description=body.agent_reasoning,
        requester_user_id=None,
        requester_agent_id=body.agent_id,
        requester_name=body.agent_name,
        requester_type="agent",
        org_id=str(body.org_id) if body.org_id else None,
        resource_type="agent",
        resource_id=body.agent_id,
        resource_name=body.agent_name,
        context=body.context,
        agent_spec=agent_spec,
    )
    result = _orchestrator.create(spec)
    _observability.record_request(result.category, result.risk_level)

    db_req = ApprovalRequest(
        id=uuid.UUID(result.request_id),
        org_id=body.org_id, title=spec.title,
        requester_agent_id=body.agent_id, requester_name=body.agent_name,
        requester_type="agent", action_type=body.action_type,
        category=result.category, resource_type="agent",
        resource_id=body.agent_id, resource_name=body.agent_name,
        status="pending", risk_score=result.risk_score, risk_level=result.risk_level,
        required_approvers=result.required_approvers,
        expires_at=datetime.fromisoformat(result.expires_at),
    )
    session.add(db_req)
    await session.flush()

    session.add(AgentApprovalRequest(
        request_id=db_req.id, agent_id=body.agent_id, agent_name=body.agent_name,
        agent_source=body.agent_source, sandbox_session_id=body.sandbox_session_id,
        permission_code=body.permission_code, tool_name=body.tool_name,
        capability=body.capability, agent_reasoning=body.agent_reasoning,
        trust_level=body.trust_level,
    ))
    await session.commit()

    return {"request_id": result.request_id, "status": "pending",
            "risk_level": result.risk_level, "message": result.message}


# ── Swarm approval ────────────────────────────────────────────────────────────

@router.post("/swarm", status_code=status.HTTP_201_CREATED)
async def create_swarm_request(
    body: SwarmRequestBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.approvals.approval_engine import build_swarm_title
    swarm_spec = SwarmApprovalSpec(
        swarm_id=body.swarm_id, swarm_name=body.swarm_name,
        swarm_goal=body.swarm_goal, member_count=len(body.votes) or 0,
        votes=body.votes, approve_count=body.approve_count,
        reject_count=body.reject_count, abstain_count=body.abstain_count,
        consensus_pct=body.consensus_pct, swarm_confidence=body.swarm_confidence,
        swarm_reasoning=body.swarm_reasoning,
    )
    spec = ApprovalRequestSpec(
        action_type=body.action_type,
        title=build_swarm_title(swarm_spec, body.action_type),
        description=body.swarm_reasoning,
        requester_user_id=None, requester_agent_id=body.swarm_id,
        requester_name=body.swarm_name, requester_type="swarm",
        org_id=str(body.org_id) if body.org_id else None,
        context={**body.context, "swarm_goal": body.swarm_goal,
                  "consensus_pct": body.consensus_pct},
        swarm_spec=swarm_spec,
    )
    result = _orchestrator.create(spec)
    _observability.record_request(result.category, result.risk_level)

    db_req = ApprovalRequest(
        id=uuid.UUID(result.request_id),
        org_id=body.org_id, title=spec.title,
        requester_agent_id=body.swarm_id, requester_name=body.swarm_name,
        requester_type="swarm", action_type=body.action_type,
        category=result.category, status="pending",
        risk_score=result.risk_score, risk_level=result.risk_level,
        required_approvers=result.required_approvers,
        expires_at=datetime.fromisoformat(result.expires_at),
    )
    session.add(db_req)
    await session.flush()

    session.add(SwarmApprovalRequest(
        request_id=db_req.id, swarm_id=body.swarm_id, swarm_name=body.swarm_name,
        swarm_goal=body.swarm_goal, member_count=len(body.votes),
        votes=body.votes, approve_count=body.approve_count,
        reject_count=body.reject_count, abstain_count=body.abstain_count,
        consensus_pct=body.consensus_pct, swarm_confidence=body.swarm_confidence,
        swarm_reasoning=body.swarm_reasoning,
    ))
    await session.commit()

    return {"request_id": result.request_id, "status": "pending",
            "risk_level": result.risk_level, "swarm_confidence": body.swarm_confidence,
            "message": result.message}


# ── Audit ─────────────────────────────────────────────────────────────────────

@router.get("/audit")
async def get_audit(
    request_id: Optional[uuid.UUID] = Query(None),
    org_id: Optional[uuid.UUID] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(ApprovalAuditLog).order_by(ApprovalAuditLog.created_at.desc()).limit(limit)
    if request_id:
        stmt = stmt.where(ApprovalAuditLog.request_id == request_id)
    if org_id:
        stmt = stmt.where(ApprovalAuditLog.org_id == org_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [{"id": str(r.id), "request_id": str(r.request_id),
              "actor": r.actor_name, "actor_type": r.actor_type,
              "event": r.event_type, "data": r.event_data,
              "at": r.created_at.isoformat()} for r in rows]


# ── Metrics ───────────────────────────────────────────────────────────────────

@router.get("/metrics")
async def get_metrics(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import func
    counts = (await session.execute(
        select(ApprovalRequest.status, func.count(ApprovalRequest.id))
        .group_by(ApprovalRequest.status)
    )).all()
    cat_counts = (await session.execute(
        select(ApprovalRequest.category, func.count(ApprovalRequest.id))
        .group_by(ApprovalRequest.category)
    )).all()
    risk_counts = (await session.execute(
        select(ApprovalRequest.risk_level, func.count(ApprovalRequest.id))
        .group_by(ApprovalRequest.risk_level)
    )).all()

    by_status = {s: c for s, c in counts}
    total = sum(by_status.values())
    approved = by_status.get("approved", 0)

    return {
        "total_requests": total,
        "pending": by_status.get("pending", 0),
        "approved": approved,
        "denied": by_status.get("denied", 0),
        "expired": by_status.get("expired", 0),
        "approval_rate_pct": round(approved / max(total, 1) * 100, 1),
        "by_category": {cat: cnt for cat, cnt in cat_counts},
        "by_risk_level": {risk: cnt for risk, cnt in risk_counts},
        "critical_pending": next((cnt for risk, cnt in risk_counts
                                   if risk == "critical"), 0),
    }


# ── Copilot plan ──────────────────────────────────────────────────────────────

@router.post("/copilot/plan")
async def copilot_plan(
    body: CopilotPlanBody,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    plan = _copilot.detect_and_plan(body.command, body.context)
    return {
        "detected_action": plan.detected_action,
        "action_type": plan.action_type,
        "template": plan.template_name,
        "risk_level": plan.risk_level,
        "requires_approval": plan.requires_approval,
        "suggested_title": plan.suggested_title,
        "context_needed": plan.context_needed,
        "explanation": plan.explanation,
    }


# ── Marketplace card ──────────────────────────────────────────────────────────

@router.post("/marketplace-card")
async def marketplace_card(
    body: MarketplaceCardBody,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    card = _marketplace.build_card(body.agent_name, body.action_types)
    return {
        "agent_name": card.agent_name,
        "approval_requirements": card.approval_requirements,
        "has_critical": card.has_critical_approvals,
        "has_financial": card.has_financial_approvals,
        "has_security": card.has_security_approvals,
        "total_approvals_needed": card.total_approvals_needed,
        "summary": card.summary,
        "install_warning": card.install_warning,
    }


# ── Simulate ──────────────────────────────────────────────────────────────────

@router.post("/simulate")
async def simulate(
    body: SimulateBody,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    from src.services.approvals.approval_engine import ApprovalSimulator
    simulator = ApprovalSimulator()
    risk = _risk_engine.assess(body.action_type, body.context)
    result = simulator.simulate(body.action_type, body.context, risk)
    return {
        "action_type": body.action_type,
        "simulation_type": result.simulation_type,
        "success_probability": result.success_probability,
        "estimated_duration_seconds": result.estimated_duration_seconds,
        "downtime_seconds": result.downtime_seconds,
        "cost_impact_usd": result.cost_impact_usd,
        "warnings": result.warnings,
        "risk_factors": result.risk_factors,
        "rollback_feasible": result.rollback_feasible,
        "rollback_steps": result.rollback_steps,
        "blast_radius": result.blast_radius,
        "confidence": result.confidence,
        "summary": result.summary,
        "risk": {"level": risk.risk_level, "score": risk.risk_score},
    }


# ── Categories reference ──────────────────────────────────────────────────────

@router.get("/categories")
async def get_categories(current_user: User = Depends(get_current_active_user)) -> list[dict]:
    return [{"id": k, **{kk: vv for kk, vv in v.items() if kk != "action_types"},
              "action_count": len(v["action_types"])}
             for k, v in APPROVAL_CATEGORIES.items()]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _req_to_dict(r: ApprovalRequest) -> dict:
    return {
        "id": str(r.id), "title": r.title, "description": r.description,
        "requester_name": r.requester_name, "requester_type": r.requester_type,
        "action_type": r.action_type, "category": r.category,
        "resource_type": r.resource_type, "resource_name": r.resource_name,
        "status": r.status, "risk_score": r.risk_score, "risk_level": r.risk_level,
        "required_approvers": r.required_approvers,
        "approvals_received": r.approvals_received,
        "expires_at": r.expires_at.isoformat() if r.expires_at else None,
        "created_at": r.created_at.isoformat(),
        "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
    }
