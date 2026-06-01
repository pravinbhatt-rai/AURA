"""
Tool Permission System API — Parts 17

GET  /permissions                       List all permissions
GET  /permissions/{code}                Get single permission with risk score
POST /permissions/grant                 Grant permission to agent/user
POST /permissions/revoke                Revoke permission
POST /permissions/request               Request a permission (dynamic escalation)
GET  /permissions/audit                 Immutable audit log
GET  /permissions/graph                 Tool capability graph
GET  /permissions/metrics               Observability metrics

GET  /tools                             List all registered tools
GET  /tools/{name}                      Get tool with capabilities
POST /tools/register                    Register a new tool
POST /tools/seed                        Seed all system tools to DB

GET  /permissions/requests              List pending permission requests
POST /permissions/requests/{id}/approve Approve a request
POST /permissions/requests/{id}/reject  Reject a request

POST /permissions/plan                  Copilot permission planning
POST /permissions/marketplace-card      Marketplace pre-install display

GET  /permissions/agent/{agent_id}      Get agent identity + permissions
POST /permissions/agent                 Create agent identity
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.permissions.models import (
    ToolDefinition, ToolCapability, ToolPermission, PermissionGroup,
    AgentIdentity, PermissionRequest, PermissionApproval,
    PermissionAudit, PermissionRiskScore, ToolPermissionGraph,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/permissions", tags=["Tool Permission System"])
tools_router = APIRouter(prefix="/tools", tags=["Tool Registry"])

# ── Module-level singletons ───────────────────────────────────────────────────
from src.services.permissions.permission_engine import (
    PermissionEngine, PermissionRiskEngine, RBACEngine,
    TOOL_REGISTRY, RBAC_ROLE_PERMISSIONS,
    PermissionCode, expand_permission, matches_permission,
)
from src.services.permissions.permission_services import (
    DynamicPermissionEngine, ApprovalPolicyEngine,
    ToolCapabilityGraph, RuntimeEnforcer, PermissionAuditor,
    CopilotPermissionPlanner, MarketplacePermissionDisplay,
    PermissionObservabilityEngine,
)

_engine = PermissionEngine()
_risk_engine = PermissionRiskEngine()
_rbac = RBACEngine()
_graph = ToolCapabilityGraph()
_dynamic = DynamicPermissionEngine()
_approval_policy = ApprovalPolicyEngine()
_enforcer = RuntimeEnforcer()
_auditor = PermissionAuditor()
_copilot_planner = CopilotPermissionPlanner()
_marketplace_display = MarketplacePermissionDisplay()
_obs = PermissionObservabilityEngine()


# ── Schemas ───────────────────────────────────────────────────────────────────

class EvaluateRequest(BaseModel):
    requester_id: str
    requester_type: str = "agent"
    permission_code: str
    resource_scope: Optional[str] = None
    role: str = "developer"
    context: dict = Field(default_factory=dict)


class GrantRequest(BaseModel):
    agent_id: str
    permission_code: str
    resource_scope: Optional[str] = None
    granted_by: str = "human"


class RevokeRequest(BaseModel):
    agent_id: str
    permission_code: str


class PermissionRequestCreate(BaseModel):
    requester_id: str
    requester_name: str = ""
    requester_type: str = "agent"
    permission_code: str
    resource_scope: Optional[str] = None
    reason: str = ""
    org_id: Optional[uuid.UUID] = None


class ApprovalDecision(BaseModel):
    comment: str = ""


class AgentIdentityCreate(BaseModel):
    agent_id: str
    agent_name: str
    agent_source: str = "unknown"
    org_id: Optional[uuid.UUID] = None
    workspace_id: Optional[str] = None
    requested_permissions: list[str] = Field(default_factory=list)


class ToolCheckRequest(BaseModel):
    agent_id: str
    tool_name: str
    capability: str
    resource_scope: Optional[str] = None
    role: str = "developer"


class CopilotPlanRequest(BaseModel):
    intent: str = Field(..., min_length=5)


class MarketplaceCardRequest(BaseModel):
    agent_name: str
    tool_names: list[str]
    permission_codes: list[str]


# ── Permissions ───────────────────────────────────────────────────────────────

@router.get("")
async def list_permissions(
    namespace: Optional[str] = Query(None),
    risk_level: Optional[str] = Query(None),
    limit: int = Query(100),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(Permission).order_by(Permission.level, Permission.code).limit(limit)
    if namespace:
        stmt = stmt.where(Permission.namespace == namespace)
    if risk_level:
        stmt = stmt.where(Permission.risk_level == risk_level)
    rows = (await session.execute(stmt)).scalars().all()

    if not rows:
        # Return in-memory from capability map
        from src.services.permissions.permission_engine import _CAP_MAP
        caps = list(_CAP_MAP.values())
        if namespace: caps = [c for c in caps if c.code.startswith(namespace + ".")]
        if risk_level: caps = [c for c in caps if c.risk_level == risk_level]
        return [
            {"code": c.code, "display": c.display, "level": c.level,
             "risk_level": c.risk_level, "requires_approval": c.requires_approval,
             "is_destructive": c.is_destructive, "source": "system"}
            for c in caps[:limit]
        ]

    return [{"id": str(r.id), "code": r.code, "display_name": r.display_name,
              "namespace": r.namespace, "action": r.action, "level": r.level,
              "risk_level": r.risk_level, "requires_approval": r.requires_approval}
             for r in rows]


@router.get("/{permission_code:path}")
async def get_permission(
    permission_code: str,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    from src.services.permissions.permission_engine import _CAP_MAP
    cap = _CAP_MAP.get(permission_code)
    risk = _risk_engine.score(permission_code)
    expanded = expand_permission(permission_code)
    approval_req = _approval_policy.get_requirement(permission_code)

    return {
        "code": permission_code,
        "display": cap.display if cap else permission_code,
        "description": cap.description if cap else None,
        "level": cap.level if cap else "unknown",
        "risk_score": risk.risk_score,
        "risk_level": risk.risk_level,
        "requires_approval": risk.requires_approval,
        "min_role_required": risk.min_role_required,
        "approval_requirement": approval_req.__dict__,
        "is_wildcard": permission_code.endswith("*"),
        "expands_to": expanded if permission_code.endswith("*") else [permission_code],
        "risk_factors": risk.factors,
    }


@router.post("/evaluate")
async def evaluate_permission(
    body: EvaluateRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    decision = _engine.evaluate(
        requester_id=body.requester_id,
        requester_type=body.requester_type,
        permission_code=body.permission_code,
        resource_scope=body.resource_scope,
        role=body.role,
        context=body.context,
    )
    _obs.record(decision)

    # Persist audit
    session.add(PermissionAudit(
        requester_type=body.requester_type,
        requester_id=body.requester_id,
        permission_code=body.permission_code,
        tool_name=decision.tool_name,
        action="evaluate",
        resource_scope=body.resource_scope,
        outcome=decision.outcome,
        policy_applied=decision.policy_applied,
        risk_level=decision.risk_level,
        latency_ms=decision.latency_ms,
        audit_context=decision.audit_entry,
    ))
    await session.commit()

    return {
        "allowed": decision.allowed,
        "outcome": decision.outcome,
        "reason": decision.reason,
        "risk_level": decision.risk_level,
        "requires_approval": decision.requires_approval,
        "approver_role": decision.approver_role,
        "policy_applied": decision.policy_applied,
        "latency_ms": decision.latency_ms,
    }


@router.post("/grant")
async def grant_permission(
    body: GrantRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.permissions.permission_engine import AgentIdentityManager
    mgr = AgentIdentityManager()
    ok = mgr.grant(body.agent_id, body.permission_code, body.resource_scope, body.granted_by)

    # Update DB
    identity_row = (await session.execute(
        select(AgentIdentity).where(AgentIdentity.agent_id == body.agent_id)
    )).scalar_one_or_none()
    if identity_row:
        perms = list(identity_row.granted_permissions or [])
        if body.permission_code not in perms:
            perms.append(body.permission_code)
            identity_row.granted_permissions = perms
            identity_row.updated_at = datetime.now(timezone.utc)
        await session.commit()

    session.add(PermissionAudit(
        requester_type="user", requester_id=str(current_user.id),
        permission_code=body.permission_code, tool_name=body.permission_code.split(".")[0],
        action="grant", resource_scope=body.resource_scope, outcome="allow",
        audit_context={"agent_id": body.agent_id, "granted_by": body.granted_by},
    ))
    await session.commit()
    logger.info("Permission granted", agent=body.agent_id, perm=body.permission_code)
    return {"granted": ok, "agent_id": body.agent_id, "permission": body.permission_code}


@router.post("/revoke")
async def revoke_permission(
    body: RevokeRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.permissions.permission_engine import AgentIdentityManager
    mgr = AgentIdentityManager()
    ok = mgr.revoke(body.agent_id, body.permission_code)
    session.add(PermissionAudit(
        requester_type="user", requester_id=str(current_user.id),
        permission_code=body.permission_code, tool_name=body.permission_code.split(".")[0],
        action="revoke", outcome="revoked",
        audit_context={"agent_id": body.agent_id},
    ))
    await session.commit()
    return {"revoked": ok, "agent_id": body.agent_id, "permission": body.permission_code}


@router.post("/request", status_code=status.HTTP_201_CREATED)
async def request_permission(
    body: PermissionRequestCreate,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    risk = _risk_engine.score(body.permission_code)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=4)

    db_req = PermissionRequest(
        requester_type=body.requester_type,
        requester_id=body.requester_id,
        requester_name=body.requester_name or body.requester_id,
        org_id=body.org_id,
        permission_code=body.permission_code,
        resource_scope=body.resource_scope,
        reason=body.reason,
        status="pending",
        risk_level=risk.risk_level,
        expires_at=expires_at,
    )
    session.add(db_req)
    await session.commit()
    await session.refresh(db_req)

    approval_req = _approval_policy.get_requirement(body.permission_code)
    return {
        "request_id": str(db_req.id),
        "status": "pending",
        "permission_code": body.permission_code,
        "risk_level": risk.risk_level,
        "approval_required": not approval_req.auto_approve,
        "approver_role": approval_req.min_approver_role,
        "message": approval_req.message,
        "expires_at": expires_at.isoformat(),
    }


@router.get("/requests")
async def list_requests(
    status_filter: str = Query("pending"),
    org_id: Optional[uuid.UUID] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = (select(PermissionRequest).where(PermissionRequest.status == status_filter)
            .order_by(PermissionRequest.created_at.desc()).limit(limit))
    if org_id:
        stmt = stmt.where(PermissionRequest.org_id == org_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [{"id": str(r.id), "requester": r.requester_id, "permission": r.permission_code,
              "status": r.status, "risk": r.risk_level, "reason": r.reason,
              "created_at": r.created_at.isoformat()} for r in rows]


@router.post("/requests/{request_id}/approve")
async def approve_request(
    request_id: uuid.UUID,
    body: ApprovalDecision,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    req = await session.get(PermissionRequest, request_id)
    if not req: raise HTTPException(status_code=404, detail="Request not found")
    req.status = "approved"
    req.resolved_at = datetime.now(timezone.utc)
    session.add(PermissionApproval(
        request_id=request_id, approver_id=current_user.id,
        decision="approved", comment=body.comment,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
    ))
    await session.commit()
    logger.info("Permission request approved", req_id=str(request_id), by=str(current_user.id))
    return {"status": "approved", "request_id": str(request_id), "message": "Permission approved. Apply the grant manually."}


@router.post("/requests/{request_id}/reject")
async def reject_request(
    request_id: uuid.UUID,
    body: ApprovalDecision,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    req = await session.get(PermissionRequest, request_id)
    if not req: raise HTTPException(status_code=404, detail="Request not found")
    req.status = "rejected"
    req.resolved_at = datetime.now(timezone.utc)
    session.add(PermissionApproval(
        request_id=request_id, approver_id=current_user.id,
        decision="rejected", comment=body.comment,
    ))
    await session.commit()
    return {"status": "rejected", "request_id": str(request_id)}


@router.get("/audit")
async def get_audit(
    requester_id: Optional[str] = Query(None),
    tool_name: Optional[str] = Query(None),
    outcome: Optional[str] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(PermissionAudit).order_by(PermissionAudit.created_at.desc()).limit(limit)
    if requester_id: stmt = stmt.where(PermissionAudit.requester_id == requester_id)
    if tool_name: stmt = stmt.where(PermissionAudit.tool_name == tool_name)
    if outcome: stmt = stmt.where(PermissionAudit.outcome == outcome)
    rows = (await session.execute(stmt)).scalars().all()
    return [{"id": str(r.id), "requester": r.requester_id, "permission": r.permission_code,
              "tool": r.tool_name, "action": r.action, "outcome": r.outcome,
              "risk": r.risk_level, "latency_ms": r.latency_ms,
              "at": r.created_at.isoformat()} for r in rows]


@router.get("/graph")
async def get_permission_graph(
    tools: Optional[str] = Query(None, description="Comma-separated tool names"),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    tool_list = tools.split(",") if tools else None
    return _graph.build(tool_list)


@router.get("/metrics")
async def get_metrics(current_user: User = Depends(get_current_active_user)) -> dict:
    return _obs.metrics().__dict__


@router.get("/roles")
async def get_roles(current_user: User = Depends(get_current_active_user)) -> dict:
    return {
        role: {
            "permissions": _rbac.get_permissions(role),
            "permission_count": len(_rbac.get_permissions(role)),
        }
        for role in ["viewer", "developer", "operator", "manager", "admin", "owner"]
    }


@router.post("/plan")
async def copilot_plan(
    body: CopilotPlanRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    plan = _copilot_planner.plan(body.intent)
    return {
        "intent": plan.intent,
        "detected_domains": plan.detected_domains,
        "required_tools": plan.required_tools,
        "required_permissions": plan.required_permissions,
        "required_secrets": plan.required_secrets,
        "risk_assessment": plan.risk_assessment,
        "requires_approval": plan.requires_approval,
        "approval_permissions": plan.approval_permissions,
        "explanation": plan.explanation,
    }


@router.post("/marketplace-card")
async def marketplace_card(
    body: MarketplaceCardRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    card = _marketplace_display.build_card(
        body.agent_name, body.tool_names, body.permission_codes
    )
    return {
        "agent_name": card.agent_name,
        "tools": card.tools_requested,
        "permissions_by_risk": card.permissions_by_risk,
        "secrets_required": card.secrets_required,
        "overall_risk": card.overall_risk,
        "overall_score": card.overall_score,
        "requires_approval": card.requires_approval,
        "is_safe_to_install": card.is_safe_to_install,
        "warnings": card.install_warnings,
        "summary": card.permission_summary,
    }


@router.post("/check-tool")
async def check_tool(
    body: ToolCheckRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    enforcement = _enforcer.check_tool_call(
        agent_id=body.agent_id, tool_name=body.tool_name,
        capability=body.capability, resource_scope=body.resource_scope,
        role=body.role,
    )
    session.add(PermissionAudit(
        requester_type="agent", requester_id=body.agent_id,
        permission_code=enforcement.permission_code,
        tool_name=body.tool_name, action=body.capability,
        resource_scope=body.resource_scope, outcome=enforcement.outcome,
        audit_context=enforcement.audit_entry,
    ))
    await session.commit()
    return {
        "allowed": enforcement.allowed, "tool": body.tool_name,
        "capability": body.capability, "outcome": enforcement.outcome,
        "reason": enforcement.reason, "requires_approval": enforcement.requires_approval,
        "request_id": enforcement.request_id,
    }


# ── Agent Identity ────────────────────────────────────────────────────────────

@router.post("/agent", status_code=status.HTTP_201_CREATED)
async def create_agent_identity(
    body: AgentIdentityCreate,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from src.services.permissions.permission_engine import AgentIdentityManager
    mgr = AgentIdentityManager()
    identity = mgr.create(
        agent_id=body.agent_id, agent_name=body.agent_name,
        agent_source=body.agent_source,
        org_id=str(body.org_id) if body.org_id else None,
        workspace_id=body.workspace_id,
        requested_permissions=body.requested_permissions,
    )
    # Risk assessment for the granted set
    risk_summary = _risk_engine.score_set(identity.granted_permissions)

    db_identity = AgentIdentity(
        agent_id=body.agent_id, agent_name=body.agent_name,
        agent_source=body.agent_source, org_id=body.org_id,
        workspace_id=body.workspace_id,
        trust_level=identity.trust_level, risk_level=identity.risk_level,
        granted_permissions=identity.granted_permissions,
        denied_permissions=identity.denied_permissions,
        is_active=True,
    )
    session.add(db_identity)
    await session.commit()

    return {
        "agent_id": body.agent_id, "trust_level": identity.trust_level,
        "granted_permissions": identity.granted_permissions,
        "permission_count": len(identity.granted_permissions),
        "risk_summary": risk_summary,
    }


@router.get("/agent/{agent_id}")
async def get_agent_identity(
    agent_id: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    row = (await session.execute(
        select(AgentIdentity).where(AgentIdentity.agent_id == agent_id)
    )).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Agent identity not found")
    risk = _risk_engine.score_set(row.granted_permissions or [])
    return {
        "agent_id": row.agent_id, "agent_name": row.agent_name,
        "agent_source": row.agent_source, "trust_level": row.trust_level,
        "granted_permissions": row.granted_permissions,
        "denied_permissions": row.denied_permissions,
        "risk_summary": risk, "is_active": row.is_active,
        "created_at": row.created_at.isoformat(),
    }


# ── Tools ─────────────────────────────────────────────────────────────────────

@tools_router.get("")
async def list_tools(
    category: Optional[str] = Query(None),
    risk_level: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = (await session.execute(
        select(ToolDefinition).where(ToolDefinition.is_active == True)
        .order_by(ToolDefinition.category, ToolDefinition.name)
    )).scalars().all()

    if rows:
        result = [_tool_row_to_dict(r) for r in rows]
        if category: result = [t for t in result if t["category"] == category]
        if risk_level: result = [t for t in result if t["risk_level"] == risk_level]
        return result

    # Fall back to in-memory registry
    tools = TOOL_REGISTRY
    if category: tools = [t for t in tools if t.category == category]
    if risk_level: tools = [t for t in tools if t.risk_level == risk_level]
    return [_tool_def_to_dict(t) for t in tools]


@tools_router.get("/{tool_name}")
async def get_tool(
    tool_name: str,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    from src.services.permissions.permission_engine import _TOOL_MAP
    tool = _TOOL_MAP.get(tool_name)
    if not tool:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found")
    result = _tool_def_to_dict(tool)
    # Enrich with risk scores
    result["capability_risks"] = [
        {"code": c.code, "display": c.display, "level": c.level,
         "risk_score": _risk_engine.score(c.code).risk_score,
         "risk_level": c.risk_level, "requires_approval": c.requires_approval,
         "is_destructive": c.is_destructive}
        for c in tool.capabilities
    ]
    return result


@tools_router.post("/seed")
async def seed_tools(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    existing = (await session.execute(select(ToolDefinition))).scalars().all()
    if existing:
        return {"message": f"Already seeded: {len(existing)} tools"}

    for tool in TOOL_REGISTRY:
        db_tool = ToolDefinition(
            name=tool.name, display_name=tool.display_name,
            description=tool.description, category=tool.category,
            risk_level=tool.risk_level, requires_secret=tool.requires_secret,
            secret_names=tool.secret_names, tags=tool.tags,
            is_system=True, is_active=True,
        )
        session.add(db_tool)
        await session.flush()

        for cap in tool.capabilities:
            session.add(ToolCapability(
                tool_id=db_tool.id, name=cap.code, display_name=cap.display,
                description=cap.description, permission_code=cap.code,
                level=cap.level, risk_level=cap.risk_level,
                requires_approval=cap.requires_approval,
                is_destructive=cap.is_destructive,
                example_usage=cap.example,
            ))
            # Also add to permission graph
            session.add(ToolPermissionGraph(
                tool_name=tool.name, capability_code=cap.code,
                permission_code=cap.code, level=cap.level,
                risk_level=cap.risk_level, requires_approval=cap.requires_approval,
            ))

    await session.commit()
    return {"message": f"Seeded {len(TOOL_REGISTRY)} tools with capabilities"}


def _tool_def_to_dict(t) -> dict:
    return {
        "name": t.name, "display_name": t.display_name,
        "description": t.description, "category": t.category,
        "risk_level": t.risk_level, "requires_secret": t.requires_secret,
        "secret_names": t.secret_names, "tags": t.tags,
        "capability_count": len(t.capabilities),
        "capabilities": [{"code": c.code, "display": c.display, "level": c.level,
                            "risk": c.risk_level, "destructive": c.is_destructive}
                          for c in t.capabilities],
    }


def _tool_row_to_dict(r: ToolDefinition) -> dict:
    return {
        "id": str(r.id), "name": r.name, "display_name": r.display_name,
        "category": r.category, "risk_level": r.risk_level,
        "requires_secret": r.requires_secret, "tags": r.tags,
    }
