"""
Agent Sandbox Engine API — Part 12

GET    /sandbox/profiles              List sandbox profiles
POST   /sandbox/profiles/seed         Seed system profiles
GET    /sandbox/sessions              List sandbox sessions
GET    /sandbox/sessions/{id}         Get session + events + metrics
POST   /sandbox/scan                  Static security scan
POST   /sandbox/execute               Execute agent in sandbox
GET    /sandbox/events                Get security events
GET    /sandbox/metrics               Session resource metrics
POST   /sandbox/approve               Approve a sandbox request
POST   /sandbox/revoke                Revoke a session or lease
GET    /sandbox/network/check         Test a network request against policy
GET    /sandbox/risk-levels           Explain risk levels and profiles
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
from src.modules.sandbox.models import (
    SandboxProfile, SandboxSession, SandboxEvent, SandboxMetric,
    SandboxRiskReport, SandboxSecretLease, SandboxApproval,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/sandbox", tags=["Agent Sandbox Engine"])

# ── Module-level runtime (singleton per process) ──────────────────────────────
from src.services.sandbox.sandbox_engine import SandboxRuntime
from src.services.sandbox.sandbox_core import SYSTEM_PROFILES, ALL_CAPABILITIES

_runtime = SandboxRuntime()


# ── Schemas ───────────────────────────────────────────────────────────────────

class ScanRequest(BaseModel):
    agent_name: str = Field(..., min_length=2)
    agent_source: str = "unknown"
    agent_source_id: Optional[str] = None
    source_code: str = Field(..., min_length=1, description="Agent source code to scan")
    org_id: Optional[uuid.UUID] = None


class ExecuteRequest(BaseModel):
    agent_name: str = Field(..., min_length=2)
    agent_source: str = "unknown"
    agent_source_id: Optional[str] = None
    profile_name: str = Field("read_only",
                               description="Sandbox profile: read_only|tool_user|builder|network_agent|trusted")
    task: str = Field(..., min_length=3, max_length=2000)
    org_id: Optional[uuid.UUID] = None
    skip_scan: bool = False


class ToolCheckRequest(BaseModel):
    session_id: str
    tool_name: str
    arguments: dict = Field(default_factory=dict)
    profile_name: str = "read_only"


class NetworkCheckRequest(BaseModel):
    session_id: str
    target_url: str
    profile_name: str = "read_only"


class SecretRequest(BaseModel):
    session_id: str
    secret_name: str
    profile_name: str = "read_only"
    approved: bool = False


class ApprovalDecision(BaseModel):
    approval_id: str
    decision: str = Field(..., pattern="^(approve|reject)$")
    comment: str = ""


class RevokeRequest(BaseModel):
    session_id: Optional[str] = None
    handle: Optional[str] = None
    reason: str = "manual revocation"


# ── Profiles ──────────────────────────────────────────────────────────────────

@router.get("/profiles")
async def list_profiles(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    # Try DB first
    rows = (await session.execute(
        select(SandboxProfile).where(SandboxProfile.is_active == True)
        .order_by(SandboxProfile.risk_level)
    )).scalars().all()

    if rows:
        return [_profile_to_dict(r) for r in rows]

    # Fall back to in-memory system profiles
    return [
        {
            "name": p.name, "display_name": p.display_name,
            "description": p.description, "profile_type": p.profile_type,
            "allowed_capabilities": p.allowed_capabilities,
            "network_mode": p.network_mode, "filesystem_mode": p.filesystem_mode,
            "risk_level": p.risk_level, "requires_approval": p.requires_approval,
            "max_memory_mb": p.max_memory_mb, "max_runtime_seconds": p.max_runtime_seconds,
            "max_tool_calls": p.max_tool_calls, "max_tokens": p.max_tokens,
            "source": "system",
        }
        for p in SYSTEM_PROFILES
    ]


@router.post("/profiles/seed")
async def seed_profiles(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    existing = (await session.execute(select(SandboxProfile))).scalars().all()
    if existing:
        return {"message": f"Already seeded: {len(existing)} profiles"}

    for p in SYSTEM_PROFILES:
        session.add(SandboxProfile(
            name=p.name, display_name=p.display_name,
            description=p.description, profile_type=p.profile_type,
            is_system=True, is_active=True,
            allowed_capabilities=p.allowed_capabilities,
            denied_capabilities=p.denied_capabilities,
            network_mode=p.network_mode, filesystem_mode=p.filesystem_mode,
            allowed_domains=p.allowed_domains, allowed_paths=p.allowed_paths,
            max_memory_mb=p.max_memory_mb, max_cpu_seconds=p.max_cpu_seconds,
            max_disk_mb=p.max_disk_mb, max_runtime_seconds=p.max_runtime_seconds,
            max_tool_calls=p.max_tool_calls, max_tokens=p.max_tokens,
            risk_level=p.risk_level, requires_approval=p.requires_approval,
        ))
    await session.commit()
    return {"message": f"Seeded {len(SYSTEM_PROFILES)} sandbox profiles"}


# ── Scan ──────────────────────────────────────────────────────────────────────

@router.post("/scan", status_code=status.HTTP_201_CREATED)
async def scan_agent(
    body: ScanRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Part 9: Static security scan — run before importing or executing any agent."""
    report = _runtime.scan_before_import(
        body.source_code, body.agent_name, body.agent_source
    )

    # Persist risk report
    db_report = SandboxRiskReport(
        agent_name=body.agent_name,
        agent_source=body.agent_source,
        agent_source_id=body.agent_source_id,
        org_id=body.org_id,
        risk_score=report.risk_score,
        risk_level=report.risk_level,
        recommended_profile=report.recommended_profile,
        findings=[{"severity": f.severity, "category": f.category,
                    "description": f.description, "is_blocking": f.is_blocking}
                   for f in report.findings],
        dangerous_patterns=report.dangerous_patterns,
        required_permissions=report.required_permissions,
        blocked_patterns=report.blocked_patterns,
        is_safe_to_run=report.is_safe_to_run,
        requires_human_approval=report.requires_human_approval,
        scanned_files=report.scanned_files,
        scanned_lines=report.scanned_lines,
    )
    session.add(db_report)
    await session.commit()

    logger.info("Agent scan complete", agent=body.agent_name,
                risk=report.risk_level, score=report.risk_score,
                safe=report.is_safe_to_run)

    return {
        "report_id": str(db_report.id),
        "agent_name": report.agent_name,
        "risk_score": report.risk_score,
        "risk_level": report.risk_level,
        "recommended_profile": report.recommended_profile,
        "is_safe_to_run": report.is_safe_to_run,
        "requires_human_approval": report.requires_human_approval,
        "findings": [{"severity": f.severity, "category": f.category,
                       "description": f.description, "blocking": f.is_blocking}
                      for f in report.findings],
        "dangerous_patterns": report.dangerous_patterns,
        "blocked_patterns": report.blocked_patterns,
        "required_permissions": report.required_permissions,
        "summary": report.summary,
        "scanned_lines": report.scanned_lines,
        "marketplace_display": _runtime.get_marketplace_display(report),
    }


# ── Execute ───────────────────────────────────────────────────────────────────

@router.post("/execute", status_code=status.HTTP_201_CREATED)
async def execute_in_sandbox(
    body: ExecuteRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Execute an agent inside the sandbox. All executions pass through the security pipeline."""
    session_id = str(uuid.uuid4())

    # Get profile (validate it exists)
    profile = _runtime.auto_select_profile(
        _runtime._scanner.scan("", body.agent_name, body.agent_source)
    ) if body.skip_scan else body.profile_name

    result = _runtime.execute(
        session_id=session_id,
        agent_name=body.agent_name,
        agent_source=body.agent_source,
        profile_name=body.profile_name,
        task=body.task,
        org_id=str(body.org_id) if body.org_id else None,
    )

    # Find profile ID
    profile_row = (await session.execute(
        select(SandboxProfile).where(SandboxProfile.name == body.profile_name)
    )).scalar_one_or_none()
    profile_id = profile_row.id if profile_row else uuid.uuid4()

    # Persist session
    db_session = SandboxSession(
        id=uuid.UUID(session_id),
        agent_name=body.agent_name,
        agent_source=body.agent_source,
        agent_source_id=body.agent_source_id,
        org_id=body.org_id,
        user_id=current_user.id,
        profile_id=profile_id,
        profile_name=body.profile_name,
        status=result.status,
        task_description=body.task[:500],
        risk_score=result.risk_score,
        risk_level="low" if result.risk_score < 25 else "medium" if result.risk_score < 50 else "high",
        tokens_used=result.tokens_used,
        tool_calls_made=result.tool_calls_made,
        violations=result.violations,
        exit_reason=result.error,
        output=result.output,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc) if result.status == "completed" else None,
    )
    session.add(db_session)

    # Persist events
    for event in result.events[:20]:
        session.add(SandboxEvent(
            session_id=uuid.UUID(session_id),
            org_id=body.org_id,
            event_type=event.get("type", "unknown"),
            severity=event.get("severity", "info"),
            description=event.get("description", str(event))[:500],
            details=event,
            was_blocked=event.get("was_blocked", False),
        ))

    await session.commit()

    logger.info("Sandbox execution complete", session=session_id,
                agent=body.agent_name, status=result.status,
                violations=result.violations, ms=result.processing_ms)

    return {
        "session_id": session_id,
        "status": result.status,
        "profile": body.profile_name,
        "output": result.output,
        "error": result.error,
        "violations": result.violations,
        "metrics": result.metrics,
        "events": result.events[:5],
        "risk_score": result.risk_score,
        "processing_ms": result.processing_ms,
    }


# ── Sessions ──────────────────────────────────────────────────────────────────

@router.get("/sessions")
async def list_sessions(
    org_id: Optional[uuid.UUID] = Query(None),
    status_filter: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(SandboxSession).order_by(SandboxSession.created_at.desc()).limit(limit)
    if org_id:
        stmt = stmt.where(SandboxSession.org_id == org_id)
    if status_filter:
        stmt = stmt.where(SandboxSession.status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()
    return [_session_to_dict(r) for r in rows]


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    row = await session.get(SandboxSession, session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Session not found")

    events = (await session.execute(
        select(SandboxEvent).where(SandboxEvent.session_id == session_id)
        .order_by(SandboxEvent.created_at.desc()).limit(50)
    )).scalars().all()

    metrics = (await session.execute(
        select(SandboxMetric).where(SandboxMetric.session_id == session_id)
        .order_by(SandboxMetric.recorded_at.desc()).limit(20)
    )).scalars().all()

    return {
        **_session_to_dict(row),
        "events": [{"type": e.event_type, "severity": e.severity,
                     "description": e.description, "blocked": e.was_blocked,
                     "at": e.created_at.isoformat()} for e in events],
        "metrics": [{"cpu": m.cpu_pct, "memory_mb": m.memory_mb,
                      "tokens": m.tokens_used, "tools": m.tool_calls,
                      "at": m.recorded_at.isoformat()} for m in metrics],
    }


# ── Events ────────────────────────────────────────────────────────────────────

@router.get("/events")
async def get_events(
    session_id: Optional[uuid.UUID] = Query(None),
    severity: Optional[str] = Query(None),
    event_type: Optional[str] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(SandboxEvent).order_by(SandboxEvent.created_at.desc()).limit(limit)
    if session_id:
        stmt = stmt.where(SandboxEvent.session_id == session_id)
    if severity:
        stmt = stmt.where(SandboxEvent.severity == severity)
    if event_type:
        stmt = stmt.where(SandboxEvent.event_type == event_type)
    rows = (await session.execute(stmt)).scalars().all()
    return [{"id": str(r.id), "session_id": str(r.session_id),
              "type": r.event_type, "severity": r.severity,
              "description": r.description, "blocked": r.was_blocked,
              "details": r.details, "at": r.created_at.isoformat()}
             for r in rows]


# ── Tool / Network / Secret checks ───────────────────────────────────────────

@router.post("/check/tool")
async def check_tool(
    body: ToolCheckRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return _runtime.check_tool_call(
        body.session_id, body.tool_name, body.arguments, body.profile_name
    )


@router.post("/check/network")
async def check_network(
    body: NetworkCheckRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return _runtime.check_network(body.session_id, body.target_url, body.profile_name)


@router.post("/check/secret")
async def check_secret(
    body: SecretRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return _runtime.request_secret(
        body.session_id, body.secret_name, body.profile_name, body.approved
    )


# ── Approve / Revoke ──────────────────────────────────────────────────────────

@router.post("/approve")
async def approve_or_reject(
    body: ApprovalDecision,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if body.decision == "approve":
        ok, msg = _runtime._approval_engine.approve(
            body.approval_id, str(current_user.id), body.comment
        )
    else:
        ok, msg = _runtime._approval_engine.reject(
            body.approval_id, str(current_user.id), body.comment
        )

    # Also update DB record if it exists
    db_approval = (await session.execute(
        select(SandboxApproval).where(SandboxApproval.id == uuid.UUID(body.approval_id))
    )).scalar_one_or_none()
    if db_approval:
        db_approval.status = "approved" if body.decision == "approve" else "rejected"
        db_approval.approver_id = current_user.id
        db_approval.comment = body.comment
        db_approval.decided_at = datetime.now(timezone.utc)
        await session.commit()

    return {"ok": ok, "message": msg, "decision": body.decision}


@router.post("/revoke")
async def revoke(
    body: RevokeRequest,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    if body.session_id:
        revoked = _runtime._secret_broker.revoke_session(body.session_id)
        return {"revoked_leases": revoked, "session_id": body.session_id}
    if body.handle:
        ok = _runtime._secret_broker.revoke(body.handle, body.reason)
        return {"revoked": ok, "handle": body.handle[:12] + "..."}
    raise HTTPException(status_code=400, detail="Provide session_id or handle")


# ── Risk levels reference ─────────────────────────────────────────────────────

@router.get("/risk-levels")
async def get_risk_levels(
    current_user: User = Depends(get_current_active_user),
) -> dict:
    return {
        "risk_levels": {
            "low":      "Minimal risk. Runs in read_only profile. No approval needed.",
            "medium":   "Some network or file access. Runs in tool_user or builder. May need approval.",
            "high":     "Significant access (network + file + secrets). Requires trusted profile + approval.",
            "critical": "Dangerous patterns detected (shell, subprocess, metadata). BLOCKED.",
        },
        "profiles": [
            {"name": p.name, "risk": p.risk_level,
             "approval": p.requires_approval, "desc": p.description}
            for p in SYSTEM_PROFILES
        ],
        "always_blocked": [
            "subprocess.run/call/Popen", "os.system/popen", "eval()", "exec()",
            "__import__()", "ctypes", "169.254.169.254 (cloud metadata)",
            "10.x.x.x (RFC1918 — lateral movement)",
        ],
        "always_blocked_cidrs": [
            "127.0.0.0/8 (loopback)", "10.0.0.0/8 (RFC1918)",
            "172.16.0.0/12 (RFC1918)", "192.168.0.0/16 (RFC1918)",
            "169.254.0.0/16 (cloud metadata)", "100.64.0.0/10 (shared)",
        ],
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _profile_to_dict(p: SandboxProfile) -> dict:
    return {
        "id": str(p.id), "name": p.name, "display_name": p.display_name,
        "description": p.description, "profile_type": p.profile_type,
        "allowed_capabilities": p.allowed_capabilities,
        "network_mode": p.network_mode, "filesystem_mode": p.filesystem_mode,
        "risk_level": p.risk_level, "requires_approval": p.requires_approval,
        "max_memory_mb": p.max_memory_mb, "max_runtime_seconds": p.max_runtime_seconds,
        "max_tool_calls": p.max_tool_calls, "max_tokens": p.max_tokens,
    }


def _session_to_dict(s: SandboxSession) -> dict:
    return {
        "id": str(s.id), "agent_name": s.agent_name, "agent_source": s.agent_source,
        "profile_name": s.profile_name, "status": s.status,
        "risk_score": s.risk_score, "risk_level": s.risk_level,
        "violations": s.violations, "tokens_used": s.tokens_used,
        "tool_calls_made": s.tool_calls_made, "network_requests": s.network_requests,
        "secret_accesses": s.secret_accesses,
        "started_at": s.started_at.isoformat() if s.started_at else None,
        "created_at": s.created_at.isoformat(),
    }
