"""
Enterprise Organizations & Governance API

POST  /organizations                        Create organization
GET   /organizations/{id}                   Get org + hierarchy
POST  /organizations/{id}/invite            Invite member
POST  /organizations/{id}/department        Create department
POST  /organizations/{id}/team              Create team
POST  /organizations/{id}/policy            Create governance policy
POST  /organizations/{id}/budget            Create budget
GET   /organizations/{id}/audit             Audit log
GET   /organizations/{id}/dashboard         Org observability dashboard
GET   /organizations/{id}/compliance        Compliance status
POST  /organizations/{id}/sso              Configure SSO
GET   /organizations/{id}/agents            Agent directory
GET   /organizations/{id}/memory/search     Search org memory

POST  /approvals                            Create approval request
GET   /approvals/{id}                       Get approval detail
POST  /approvals/{id}/approve               Approve request
POST  /approvals/{id}/reject                Reject request
GET   /approvals                            List pending approvals

POST  /governance/check                     Gate any action through governance
"""
from __future__ import annotations

import re
import secrets
import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.enterprise.models import (
    Organization, Department, Team, Membership, Role, Policy,
    EnterpriseAuditLog,
    EnterpriseApprovalRequest as ApprovalRequest,
    EnterpriseApprovalStep as ApprovalStep,
    Budget, BudgetEvent,
    OrganizationMemory, ComplianceControl, SsoProvider,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/organizations", tags=["Enterprise Governance"])
approvals_router = APIRouter(prefix="/approvals", tags=["Approval Workflows"])
governance_router = APIRouter(prefix="/governance", tags=["Global Governance"])


# ── Schemas ───────────────────────────────────────────────────────────────────

class CreateOrgRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    display_name: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    plan: str = "free"


class InviteMemberRequest(BaseModel):
    email: str
    role_name: str = "developer"
    department_id: Optional[uuid.UUID] = None
    team_id: Optional[uuid.UUID] = None


class CreateDepartmentRequest(BaseModel):
    name: str = Field(..., min_length=2)
    description: Optional[str] = None
    budget_usd: Optional[float] = None


class CreateTeamRequest(BaseModel):
    name: str = Field(..., min_length=2)
    department_id: Optional[uuid.UUID] = None
    description: Optional[str] = None
    is_private: bool = False


class CreatePolicyRequest(BaseModel):
    name: str = Field(..., min_length=3)
    description: Optional[str] = None
    policy_type: str
    effect: str = Field("deny", pattern="^(allow|deny|require_approval|alert)$")
    conditions: dict = Field(default_factory=dict)
    scope: Optional[dict] = None
    priority: int = Field(50, ge=1, le=100)


class CreateBudgetRequest(BaseModel):
    name: str = Field(..., min_length=3)
    scope: str = Field("organization", pattern="^(organization|department|team|project|workspace)$")
    limit_usd: float = Field(..., gt=0)
    period: str = "monthly"
    alert_threshold_pct: float = Field(80.0, ge=50, le=99)
    hard_limit: bool = False
    department_id: Optional[uuid.UUID] = None
    team_id: Optional[uuid.UUID] = None


class CreateApprovalRequest(BaseModel):
    org_id: uuid.UUID
    title: str = Field(..., min_length=5)
    description: Optional[str] = None
    request_type: str
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    resource_name: Optional[str] = None
    payload: Optional[dict] = None


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(approved|rejected|delegated)$")
    comment: Optional[str] = None


class GovernanceCheckRequest(BaseModel):
    org_id: uuid.UUID
    action: str
    resource_type: str
    resource_id: str = ""
    resource_name: str = ""
    resource_attributes: dict = Field(default_factory=dict)
    required_permission: Optional[str] = None
    proposed_spend_usd: float = 0.0


# ── Create organization ───────────────────────────────────────────────────────

@router.post("", status_code=status.HTTP_201_CREATED)
async def create_organization(
    body: CreateOrgRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    slug = _slugify(body.name)
    # Ensure unique slug
    i = 1
    base_slug = slug
    while (await session.execute(select(Organization).where(Organization.slug == slug))).scalar_one_or_none():
        slug = f"{base_slug}-{i}"; i += 1

    org = Organization(
        name=body.name, slug=slug,
        display_name=body.display_name or body.name,
        description=body.description,
        industry=body.industry, plan=body.plan,
        owner_user_id=current_user.id,
        status="active",
    )
    session.add(org)
    await session.flush()

    # Create default system roles for this org
    await _seed_default_roles(session, org.id)

    # Auto-assign owner role to creator
    owner_role = (await session.execute(
        select(Role).where(Role.org_id == org.id, Role.name == "owner")
    )).scalar_one_or_none()

    if owner_role:
        membership = Membership(
            user_id=current_user.id, org_id=org.id,
            role_id=owner_role.id, status="active",
            joined_at=datetime.now(timezone.utc),
        )
        session.add(membership)

    await session.commit()
    logger.info("Organization created", org_id=str(org.id), name=org.name,
                owner=str(current_user.id))

    return {"id": str(org.id), "slug": org.slug, "name": org.name,
            "plan": org.plan, "status": org.status}


# ── Get organization ──────────────────────────────────────────────────────────

@router.get("/{org_id}")
async def get_organization(
    org_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    org = await session.get(Organization, org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    await _assert_member(session, current_user.id, org_id)

    depts = (await session.execute(
        select(Department).where(Department.org_id == org_id)
    )).scalars().all()
    teams = (await session.execute(
        select(Team).where(Team.org_id == org_id)
    )).scalars().all()

    return {
        "id": str(org.id), "name": org.name, "slug": org.slug,
        "display_name": org.display_name, "description": org.description,
        "industry": org.industry, "plan": org.plan, "status": org.status,
        "member_count": org.member_count, "agent_count": org.agent_count,
        "sso_enabled": org.sso_enabled,
        "departments": [{"id": str(d.id), "name": d.name, "slug": d.slug,
                         "member_count": d.member_count} for d in depts],
        "teams": [{"id": str(t.id), "name": t.name, "slug": t.slug,
                   "department_id": str(t.department_id) if t.department_id else None}
                  for t in teams],
        "created_at": org.created_at.isoformat(),
    }


# ── Invite member ─────────────────────────────────────────────────────────────

@router.post("/{org_id}/invite", status_code=status.HTTP_201_CREATED)
async def invite_member(
    org_id: uuid.UUID,
    body: InviteMemberRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _assert_member(session, current_user.id, org_id, min_role="manager")

    role = (await session.execute(
        select(Role).where(Role.org_id == org_id, Role.name == body.role_name)
    )).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail=f"Role '{body.role_name}' not found in org")

    invite_token = secrets.token_urlsafe(32)
    membership = Membership(
        user_id=uuid.uuid4(),  # placeholder — real user linked on accept
        org_id=org_id,
        role_id=role.id,
        department_id=body.department_id,
        team_id=body.team_id,
        status="invited",
        invited_by=current_user.id,
        invite_token=invite_token,
    )
    session.add(membership)

    # Audit
    session.add(EnterpriseAuditLog(
        org_id=org_id, user_id=current_user.id,
        actor_name=str(current_user.id)[:8],
        action="member.invited", resource_type="member",
        resource_name=body.email, outcome="success",
    ))
    await session.commit()

    return {"invite_token": invite_token, "role": body.role_name,
            "message": f"Invitation created for {body.email}"}


# ── Department ────────────────────────────────────────────────────────────────

@router.post("/{org_id}/department", status_code=status.HTTP_201_CREATED)
async def create_department(
    org_id: uuid.UUID,
    body: CreateDepartmentRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _assert_member(session, current_user.id, org_id, min_role="admin")
    dept = Department(
        org_id=org_id, name=body.name, slug=_slugify(body.name),
        description=body.description, budget_usd=body.budget_usd,
    )
    session.add(dept)
    await session.commit()
    return {"id": str(dept.id), "name": dept.name, "slug": dept.slug}


# ── Team ──────────────────────────────────────────────────────────────────────

@router.post("/{org_id}/team", status_code=status.HTTP_201_CREATED)
async def create_team(
    org_id: uuid.UUID,
    body: CreateTeamRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _assert_member(session, current_user.id, org_id, min_role="manager")
    team = Team(
        org_id=org_id, name=body.name, slug=_slugify(body.name),
        department_id=body.department_id, description=body.description,
        is_private=body.is_private,
    )
    session.add(team)
    await session.commit()
    return {"id": str(team.id), "name": team.name, "slug": team.slug}


# ── Policy ────────────────────────────────────────────────────────────────────

@router.post("/{org_id}/policy", status_code=status.HTTP_201_CREATED)
async def create_policy(
    org_id: uuid.UUID,
    body: CreatePolicyRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _assert_member(session, current_user.id, org_id, min_role="admin")
    policy = Policy(
        org_id=org_id, name=body.name, description=body.description,
        policy_type=body.policy_type, effect=body.effect,
        conditions=body.conditions, scope=body.scope,
        priority=body.priority, created_by=current_user.id,
    )
    session.add(policy)
    session.add(EnterpriseAuditLog(
        org_id=org_id, user_id=current_user.id,
        actor_name=str(current_user.id)[:8],
        action="policy.created", resource_type="policy",
        resource_name=body.name, outcome="success",
    ))
    await session.commit()
    logger.info("Policy created", org_id=str(org_id), name=body.name, effect=body.effect)
    return {"id": str(policy.id), "name": policy.name, "effect": policy.effect,
            "type": policy.policy_type, "priority": policy.priority}


# ── Budget ────────────────────────────────────────────────────────────────────

@router.post("/{org_id}/budget", status_code=status.HTTP_201_CREATED)
async def create_budget(
    org_id: uuid.UUID,
    body: CreateBudgetRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _assert_member(session, current_user.id, org_id, min_role="admin")
    budget = Budget(
        org_id=org_id, name=body.name, scope=body.scope,
        limit_usd=body.limit_usd, period=body.period,
        alert_threshold_pct=body.alert_threshold_pct,
        hard_limit=body.hard_limit,
        department_id=body.department_id,
        team_id=body.team_id,
    )
    session.add(budget)
    await session.commit()
    return {"id": str(budget.id), "name": budget.name, "limit_usd": budget.limit_usd,
            "scope": budget.scope, "hard_limit": budget.hard_limit}


# ── Audit log ─────────────────────────────────────────────────────────────────

@router.get("/{org_id}/audit")
async def get_audit_log(
    org_id: uuid.UUID,
    action: Optional[str] = Query(None),
    outcome: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    await _assert_member(session, current_user.id, org_id, min_role="analyst")
    stmt = (
        select(EnterpriseAuditLog).where(EnterpriseAuditLog.org_id == org_id)
        .order_by(EnterpriseAuditLog.created_at.desc()).limit(limit)
    )
    if action:
        stmt = stmt.where(EnterpriseAuditLog.action.contains(action))
    if outcome:
        stmt = stmt.where(EnterpriseAuditLog.outcome == outcome)

    rows = (await session.execute(stmt)).scalars().all()
    return [
        {"id": str(r.id), "action": r.action, "resource_type": r.resource_type,
         "resource_name": r.resource_name, "outcome": r.outcome,
         "actor_name": r.actor_name, "reason": r.reason,
         "created_at": r.created_at.isoformat()}
        for r in rows
    ]


# ── Dashboard ─────────────────────────────────────────────────────────────────

@router.get("/{org_id}/dashboard")
async def get_dashboard(
    org_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.enterprise.org_services import EnterpriseObservabilityService
    org = await session.get(Organization, org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Not found")
    await _assert_member(session, current_user.id, org_id)

    memberships = (await session.execute(
        select(Membership).where(Membership.org_id == org_id, Membership.status == "active")
    )).scalars().all()
    audit_logs = (await session.execute(
        select(EnterpriseAuditLog).where(EnterpriseAuditLog.org_id == org_id)
        .order_by(EnterpriseAuditLog.created_at.desc()).limit(100)
    )).scalars().all()
    pending_approvals = (await session.execute(
        select(ApprovalRequest).where(
            ApprovalRequest.org_id == org_id, ApprovalRequest.status == "pending"
        )
    )).scalars().all()

    svc = EnterpriseObservabilityService()
    dashboard = svc.build_dashboard(
        org={"id": str(org.id), "name": org.name},
        members=len(memberships),
        agents=[], deployments=[],
        budget_events=[],
        audit_logs=[{"outcome": a.outcome} for a in audit_logs],
        pending_approvals=len(pending_approvals),
        compliance_pct=0.0,
    )

    return dashboard.__dict__


# ── Compliance ────────────────────────────────────────────────────────────────

@router.get("/{org_id}/compliance")
async def get_compliance(
    org_id: uuid.UUID,
    framework: str = Query("soc2"),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.enterprise.governance_engine import ComplianceEngine
    await _assert_member(session, current_user.id, org_id, min_role="analyst")

    controls = (await session.execute(
        select(ComplianceControl).where(
            ComplianceControl.org_id == org_id,
            ComplianceControl.framework == framework,
        )
    )).scalars().all()

    engine = ComplianceEngine()
    if not controls:
        # Seed framework controls if not yet initialized
        template = engine.get_template(framework)
        for t in template:
            session.add(ComplianceControl(
                org_id=org_id, framework=framework,
                control_id=t["id"], control_name=t["name"],
                description=t["description"], status="not_started",
            ))
        await session.commit()
        controls = (await session.execute(
            select(ComplianceControl).where(
                ComplianceControl.org_id == org_id,
                ComplianceControl.framework == framework,
            )
        )).scalars().all()

    report = engine.generate_report(
        org_id=str(org_id), framework=framework,
        controls=[{"control_id": c.control_id, "control_name": c.control_name,
                   "status": c.status} for c in controls],
    )
    return report.__dict__


# ── SSO config ────────────────────────────────────────────────────────────────

@router.post("/{org_id}/sso")
async def configure_sso(
    org_id: uuid.UUID,
    provider: str = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.enterprise.governance_engine import SSOAbstraction, SSO_PROVIDERS
    await _assert_member(session, current_user.id, org_id, min_role="admin")

    if provider not in SSO_PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")

    existing = (await session.execute(
        select(SsoProvider).where(SsoProvider.org_id == org_id)
    )).scalar_one_or_none()

    if existing:
        existing.provider = provider
        existing.updated_at = datetime.now(timezone.utc)
    else:
        sso = SsoProvider(org_id=org_id, provider=provider, is_active=False)
        session.add(sso)

    await session.commit()
    sso_abs = SSOAbstraction()
    org = await session.get(Organization, org_id)
    return {
        "provider": provider,
        "auth_url": sso_abs.get_auth_url(provider, org.slug if org else str(org_id), "/callback"),
        "attribute_mapping": sso_abs.map_attributes(provider, {}),
        "supported_providers": sso_abs.supported_providers(),
    }


# ── Agent directory ───────────────────────────────────────────────────────────

@router.get("/{org_id}/agents")
async def get_agent_directory(
    org_id: uuid.UUID,
    q: str = Query(""),
    environment: str = Query(""),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from src.services.enterprise.org_services import AgentDirectoryService
    await _assert_member(session, current_user.id, org_id)
    svc = AgentDirectoryService()
    sql, params = svc.build_search_query(str(org_id), q, environment=environment)
    params["limit"] = limit
    rows = (await session.execute(text(sql + " LIMIT :limit"), params)).mappings().all()
    return [dict(r) for r in rows]


# ── Memory search ─────────────────────────────────────────────────────────────

@router.get("/{org_id}/memory/search")
async def search_org_memory(
    org_id: uuid.UUID,
    q: str = Query(..., min_length=2),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    from src.services.enterprise.org_services import OrganizationMemoryService
    await _assert_member(session, current_user.id, org_id)
    svc = OrganizationMemoryService()
    sql, params = svc.build_search_query(q, str(org_id))
    rows = (await session.execute(text(sql), params)).mappings().all()
    return [dict(r) for r in rows]


# ── Policy templates ──────────────────────────────────────────────────────────

@router.get("/{org_id}/policy-templates")
async def get_policy_templates(
    org_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
) -> list[dict]:
    from src.services.enterprise.rbac_engine import POLICY_TEMPLATES
    return POLICY_TEMPLATES


# ── APPROVAL ROUTES ───────────────────────────────────────────────────────────

@approvals_router.post("", status_code=status.HTTP_201_CREATED)
async def create_approval_request(
    body: CreateApprovalRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.enterprise.governance_engine import ApprovalWorkflowEngine
    engine = ApprovalWorkflowEngine()
    req_type = body.request_type
    approver_role = engine.get_required_approver(req_type)

    approval = ApprovalRequest(
        org_id=body.org_id, requester_id=current_user.id,
        title=body.title, description=body.description,
        request_type=req_type,
        resource_type=body.resource_type,
        resource_id=body.resource_id,
        resource_name=body.resource_name,
        payload=body.payload,
        status="pending", required_approvers=1,
    )
    session.add(approval)
    await session.flush()

    step = ApprovalStep(
        request_id=approval.id, approver_role=approver_role, step_order=1,
    )
    session.add(step)

    session.add(EnterpriseAuditLog(
        org_id=body.org_id, user_id=current_user.id,
        actor_name=str(current_user.id)[:8],
        action="approval.requested", resource_type=body.resource_type or "approval",
        resource_name=body.title, outcome="pending",
    ))
    await session.commit()
    logger.info("Approval requested", req_id=str(approval.id), type=req_type)
    return {"id": str(approval.id), "status": "pending",
            "required_approver": approver_role, "title": body.title}


@approvals_router.get("/{approval_id}")
async def get_approval(
    approval_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.enterprise.governance_engine import ApprovalWorkflowEngine
    req = await session.get(ApprovalRequest, approval_id)
    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found")

    steps = (await session.execute(
        select(ApprovalStep).where(ApprovalStep.request_id == approval_id)
        .order_by(ApprovalStep.step_order)
    )).scalars().all()

    membership = (await session.execute(
        select(Membership).join(Role).where(
            Membership.user_id == current_user.id,
            Membership.org_id == req.org_id,
        )
    )).scalar_one_or_none()
    user_role = "viewer"
    if membership:
        role_row = await session.get(Role, membership.role_id)
        user_role = role_row.name if role_row else "viewer"

    engine = ApprovalWorkflowEngine()
    summary = engine.build_summary(
        {"id": str(req.id), "status": req.status, "request_type": req.request_type,
         "required_approvers": req.required_approvers, "approvals_received": req.approvals_received,
         "title": req.title},
        [{"step_order": s.step_order, "approver_role": s.approver_role,
          "decision": s.decision, "comment": s.comment}
         for s in steps],
        user_role,
    )

    return {
        "id": str(req.id), "title": req.title, "status": req.status,
        "request_type": req.request_type, "resource_name": req.resource_name,
        "description": req.description, "payload": req.payload,
        "required_approvers": req.required_approvers,
        "approvals_received": req.approvals_received,
        "can_approve": summary.can_approve,
        "next_approver_role": summary.next_approver_role,
        "message": summary.message,
        "steps": summary.steps,
        "created_at": req.created_at.isoformat(),
    }


@approvals_router.post("/{approval_id}/approve")
async def approve_request(
    approval_id: uuid.UUID,
    body: ApprovalDecisionRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    req = await session.get(ApprovalRequest, approval_id)
    if not req:
        raise HTTPException(status_code=404, detail="Not found")
    if req.status != "pending":
        raise HTTPException(status_code=422, detail=f"Request is already {req.status}")

    step = (await session.execute(
        select(ApprovalStep).where(
            ApprovalStep.request_id == approval_id,
            ApprovalStep.decision == None,
        ).order_by(ApprovalStep.step_order)
    )).scalar_one_or_none()

    if step:
        step.decision = body.decision
        step.comment = body.comment
        step.approver_id = current_user.id
        step.decided_at = datetime.now(timezone.utc)

    if body.decision == "approved":
        req.approvals_received += 1
        if req.approvals_received >= req.required_approvers:
            req.status = "approved"
            req.resolved_at = datetime.now(timezone.utc)
    elif body.decision == "rejected":
        req.status = "rejected"
        req.resolved_at = datetime.now(timezone.utc)

    session.add(EnterpriseAuditLog(
        org_id=req.org_id, user_id=current_user.id,
        actor_name=str(current_user.id)[:8],
        action=f"approval.{body.decision}", resource_type="approval",
        resource_name=req.title, outcome="success",
        reason=body.comment,
    ))
    await session.commit()
    logger.info("Approval decision", req_id=str(approval_id), decision=body.decision)
    return {"id": str(approval_id), "status": req.status, "decision": body.decision}


@approvals_router.post("/{approval_id}/reject")
async def reject_request(
    approval_id: uuid.UUID,
    body: ApprovalDecisionRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    body.decision = "rejected"
    return await approve_request(approval_id, body, current_user, session)


@approvals_router.get("")
async def list_approvals(
    org_id: uuid.UUID = Query(...),
    status_filter: str = Query("pending"),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = (await session.execute(
        select(ApprovalRequest)
        .where(ApprovalRequest.org_id == org_id,
               ApprovalRequest.status == status_filter)
        .order_by(ApprovalRequest.created_at.desc()).limit(limit)
    )).scalars().all()
    return [{"id": str(r.id), "title": r.title, "status": r.status,
             "request_type": r.request_type, "resource_name": r.resource_name,
             "created_at": r.created_at.isoformat()} for r in rows]


# ── GOVERNANCE GATE ───────────────────────────────────────────────────────────

@governance_router.post("/check")
async def governance_check(
    body: GovernanceCheckRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """
    Part 20: Universal governance gate.
    Every significant action in Aura should pass through this before executing.
    """
    from src.services.enterprise.rbac_engine import TenantContext
    from src.services.enterprise.governance_engine import GlobalGovernanceEngine

    membership = (await session.execute(
        select(Membership).join(Role).where(
            Membership.user_id == current_user.id,
            Membership.org_id == body.org_id,
            Membership.status == "active",
        )
    )).scalar_one_or_none()

    if not membership:
        raise HTTPException(status_code=403, detail="Not a member of this organization")

    role_row = await session.get(Role, membership.role_id)
    user_role = role_row.name if role_row else "viewer"
    permissions = role_row.permissions if role_row else []

    ctx = TenantContext(
        org_id=str(body.org_id), user_id=str(current_user.id),
        role=user_role, permissions=permissions,
        department_id=str(membership.department_id) if membership.department_id else None,
        team_id=str(membership.team_id) if membership.team_id else None,
        is_org_owner=(user_role == "owner"),
        is_admin=(user_role in ("admin", "owner")),
    )
    ctx.actor_name = str(current_user.id)[:8]  # type: ignore

    policies = (await session.execute(
        select(Policy).where(Policy.org_id == body.org_id, Policy.is_active == True)
        .order_by(Policy.priority.desc())
    )).scalars().all()

    engine = GlobalGovernanceEngine()
    decision = engine.gate(
        ctx=ctx,
        action=body.action,
        resource_type=body.resource_type,
        resource_id=body.resource_id,
        resource_name=body.resource_name,
        resource_attributes=body.resource_attributes,
        org_policies=[{"id": str(p.id), "name": p.name, "effect": p.effect,
                        "conditions": p.conditions, "priority": p.priority,
                        "is_active": p.is_active, "description": p.description}
                       for p in policies],
        required_permission=body.required_permission,
        proposed_spend_usd=body.proposed_spend_usd,
        ip_address=request.client.host if request.client else None,
    )

    # Persist audit log
    audit = decision.audit_event
    session.add(EnterpriseAuditLog(
        org_id=body.org_id, user_id=current_user.id,
        actor_name=audit.actor_name, action=audit.action,
        resource_type=audit.resource_type, resource_id=audit.resource_id,
        resource_name=audit.resource_name, outcome=audit.outcome,
        reason=audit.reason, ip_address=audit.ip_address,
        audit_context=audit.context, policy_id=decision.policy_id,
    ))

    # Persist approval request if required
    approval_id = None
    if decision.requires_approval and decision.approval_request_data:
        data = decision.approval_request_data
        approval = ApprovalRequest(
            org_id=body.org_id, requester_id=current_user.id,
            title=data["title"], request_type=data["request_type"],
            resource_type=data.get("resource_type"),
            resource_id=data.get("resource_id"),
            resource_name=data.get("resource_name"),
            payload=data.get("payload"), policy_id=data.get("policy_id"),
            status="pending", required_approvers=1,
        )
        session.add(approval)
        await session.flush()
        approval_id = str(approval.id)

    await session.commit()

    return {
        "allowed": decision.allowed,
        "decision": decision.decision,
        "requires_approval": decision.requires_approval,
        "approval_id": approval_id,
        "budget_warning": decision.budget_warning,
        "policy_id": decision.policy_id,
        "action": body.action,
        "role": user_role,
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _slugify(name: str) -> str:
    return re.sub(r"[^\w\-]", "-", name.lower().strip()).strip("-")[:60]


_ROLE_HIERARCHY = ["viewer", "analyst", "developer", "operator", "manager", "admin", "owner"]


async def _assert_member(
    session: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID,
    min_role: str = "viewer"
) -> Membership:
    membership = (await session.execute(
        select(Membership).where(
            Membership.user_id == user_id,
            Membership.org_id == org_id,
            Membership.status == "active",
        )
    )).scalar_one_or_none()
    if not membership:
        raise HTTPException(status_code=403, detail="Not a member of this organization")

    role_row = await session.get(Role, membership.role_id)
    user_role = role_row.name if role_row else "viewer"
    user_idx = _ROLE_HIERARCHY.index(user_role) if user_role in _ROLE_HIERARCHY else 0
    min_idx = _ROLE_HIERARCHY.index(min_role) if min_role in _ROLE_HIERARCHY else 0
    if user_idx < min_idx:
        raise HTTPException(status_code=403,
                            detail=f"Requires '{min_role}' role or higher (you have '{user_role}')")
    return membership


async def _seed_default_roles(session: AsyncSession, org_id: uuid.UUID) -> None:
    from src.services.enterprise.rbac_engine import SYSTEM_ROLES
    for role_name, role_data in SYSTEM_ROLES.items():
        session.add(Role(
            org_id=org_id, name=role_name,
            display_name=role_data["display_name"],
            description=role_data["description"],
            permissions=role_data["permissions"],
            is_system=True,
        ))
