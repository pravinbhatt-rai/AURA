"""
Parts 7-10: Sandbox Execution Engine.

Part 7  — SandboxMonitor (execution monitoring, event streaming, metrics)
Part 8  — SandboxRuntime (runtime integration: wraps AgentRuntime + Importer + Marketplace)
Part 9  — SandboxScanner (static analysis: dangerous patterns, risk scoring)
Part 10 — SandboxApprovalEngine (pauses execution, routes to human approval)
"""
from __future__ import annotations

import hashlib
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional

from src.services.sandbox.sandbox_core import (
    SandboxProfileSpec, VirtualFilesystem, SecretBroker,
    NetworkPolicyEngine, ResourceController, ToolGateway,
    ResourceUsage, get_profile, has_capability,
    SYSTEM_PROFILES, ALL_CAPABILITIES,
)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 7: SANDBOX MONITOR
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SandboxEvent:
    event_id: str
    session_id: str
    event_type: str
    severity: str       # info | warning | violation | critical
    description: str
    details: dict
    was_blocked: bool
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id, "session_id": self.session_id,
            "event_type": self.event_type, "severity": self.severity,
            "description": self.description, "details": self.details,
            "was_blocked": self.was_blocked,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class SandboxTrace:
    session_id: str
    agent_name: str
    profile_name: str
    started_at: datetime
    events: list[SandboxEvent]
    metrics_snapshots: list[dict]
    violation_count: int = 0
    total_tool_calls: int = 0
    total_tokens: int = 0
    total_network_requests: int = 0
    status: str = "running"


class SandboxMonitor:
    """
    Part 7: Real-time monitoring of all sandboxed agent executions.
    Streams events to Observability Engine.
    """

    def __init__(self, on_event: Optional[Callable[[SandboxEvent], None]] = None):
        self._traces: dict[str, SandboxTrace] = {}
        self._on_event = on_event

    def start_trace(self, session_id: str, agent_name: str,
                     profile_name: str) -> SandboxTrace:
        trace = SandboxTrace(
            session_id=session_id, agent_name=agent_name,
            profile_name=profile_name, started_at=datetime.now(timezone.utc),
            events=[], metrics_snapshots=[],
        )
        self._traces[session_id] = trace
        self._emit(session_id, "session.started", "info",
                   f"Sandbox session started for {agent_name} (profile: {profile_name})",
                   {"agent": agent_name, "profile": profile_name})
        return trace

    def record_event(self, session_id: str, event_type: str, severity: str,
                      description: str, details: Optional[dict] = None,
                      was_blocked: bool = False) -> SandboxEvent:
        event = SandboxEvent(
            event_id=str(uuid.uuid4())[:8],
            session_id=session_id,
            event_type=event_type,
            severity=severity,
            description=description,
            details=details or {},
            was_blocked=was_blocked,
        )
        trace = self._traces.get(session_id)
        if trace:
            trace.events.append(event)
            if severity in ("violation", "critical"):
                trace.violation_count += 1
        if self._on_event:
            try: self._on_event(event)
            except Exception: pass
        return event

    def record_metric(self, session_id: str, cpu_pct: float,
                       memory_mb: float, tokens: int, tool_calls: int) -> None:
        trace = self._traces.get(session_id)
        if trace:
            trace.metrics_snapshots.append({
                "cpu_pct": cpu_pct, "memory_mb": memory_mb,
                "tokens": tokens, "tool_calls": tool_calls,
                "ts": datetime.now(timezone.utc).isoformat(),
            })
            trace.total_tokens = tokens
            trace.total_tool_calls = tool_calls

    def end_trace(self, session_id: str, status: str = "completed",
                   reason: str = "") -> Optional[SandboxTrace]:
        trace = self._traces.get(session_id)
        if trace:
            trace.status = status
            self._emit(session_id, "session.ended", "info",
                       f"Session {status}: {reason or 'normal completion'}",
                       {"status": status, "violations": trace.violation_count,
                        "events": len(trace.events)})
        return trace

    def get_trace(self, session_id: str) -> Optional[SandboxTrace]:
        return self._traces.get(session_id)

    def recent_violations(self, session_id: str, limit: int = 10) -> list[SandboxEvent]:
        trace = self._traces.get(session_id)
        if not trace: return []
        return [e for e in trace.events if e.severity in ("violation", "critical")][-limit:]

    def _emit(self, session_id: str, event_type: str, severity: str,
               description: str, details: dict) -> None:
        self.record_event(session_id, event_type, severity, description, details)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 9: SANDBOX SCANNER (before Part 8 — used in runtime integration)
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ScanFinding:
    severity: str       # low | medium | high | critical
    category: str
    description: str
    pattern: str
    line_hint: Optional[int] = None
    is_blocking: bool = False


# Static analysis patterns — ordered by severity
_SCAN_PATTERNS: list[tuple[str, str, str, str, bool]] = [
    # (pattern, severity, category, description, is_blocking)
    # CRITICAL — always block
    (r'\bsubprocess\b',         "critical", "shell",       "subprocess module detected — shell execution risk", True),
    (r'\bos\.system\s*\(',      "critical", "shell",       "os.system() — arbitrary command execution",         True),
    (r'\bos\.popen\s*\(',       "critical", "shell",       "os.popen() — shell pipe execution",                 True),
    (r'\beval\s*\(',            "critical", "code_exec",   "eval() — dynamic code execution",                   True),
    (r'\bexec\s*\(',            "critical", "code_exec",   "exec() — dynamic code execution",                   True),
    (r'\b__import__\s*\(',      "critical", "code_exec",   "__import__() — dynamic module loading",             True),
    (r'169\.254\.169\.254',     "critical", "ssrf",        "Cloud metadata endpoint hardcoded — SSRF risk",     True),
    (r'\bctypes\b',             "critical", "native",      "ctypes — native code execution risk",               True),
    (r'\bmultiprocessing\b',    "critical", "process",     "multiprocessing — process spawn risk",              True),
    # HIGH
    (r'\bsocket\s*\.',          "high",     "network",     "Direct socket usage — may bypass network controls", False),
    (r'open\s*\([^)]*["\']w',   "high",     "filesystem",  "File open for writing detected",                    False),
    (r'open\s*\([^)]*["\']a',   "high",     "filesystem",  "File open for append detected",                     False),
    (r'\bshutil\b',             "high",     "filesystem",  "shutil — file system operations",                   False),
    (r'\bpickle\b',             "high",     "deserialization","pickle — arbitrary code execution via deserialization",False),
    (r'\byaml\.load\b',         "high",     "deserialization","yaml.load() without SafeLoader",                  False),
    (r'\bparamiko\b',           "high",     "network",     "paramiko — SSH client",                             False),
    (r'\bftplib\b',             "high",     "network",     "ftplib — FTP access",                               False),
    (r'localhost|127\.0\.0\.1', "high",     "ssrf",        "localhost reference — potential SSRF",              False),
    (r'10\.\d+\.\d+\.\d+',     "high",     "ssrf",        "Private IP (RFC1918) — lateral movement risk",      False),
    # MEDIUM
    (r'\bimport\s+requests\b',  "medium",   "network",     "requests library — HTTP network access",            False),
    (r'\bimport\s+httpx\b',     "medium",   "network",     "httpx library — async HTTP access",                 False),
    (r'\bimport\s+aiohttp\b',   "medium",   "network",     "aiohttp — async HTTP access",                       False),
    (r'\bimport\s+urllib\b',    "medium",   "network",     "urllib — URL handling/HTTP",                        False),
    (r'\bos\.environ\b',        "medium",   "env",         "os.environ access — may read host secrets",         False),
    (r'\bos\.getenv\b',         "medium",   "env",         "os.getenv — environment variable access",           False),
    (r'\bopen\s*\([^)]*\)',     "medium",   "filesystem",  "File open detected — check permissions",            False),
    (r'\bglob\b',               "medium",   "filesystem",  "glob — filesystem traversal",                       False),
    (r'\bimport\s+psutil\b',    "medium",   "system",      "psutil — system/process information",               False),
    (r'\bimport\s+cryptography\b',"medium", "crypto",      "cryptography library",                              False),
    # LOW
    (r'\bimport\s+json\b',      "low",      "serialization","json — standard, low risk",                        False),
    (r'\bimport\s+logging\b',   "low",      "logging",     "logging module — standard, low risk",               False),
    (r'\bimport\s+time\b',      "low",      "timing",      "time module — may be used for timing attacks",      False),
]


@dataclass
class SandboxRiskReport:
    agent_name: str
    agent_source: str
    risk_score: float         # 0-100
    risk_level: str           # low | medium | high | critical
    recommended_profile: str
    findings: list[ScanFinding]
    dangerous_patterns: list[str]
    required_permissions: list[str]
    blocked_patterns: list[str]
    is_safe_to_run: bool
    requires_human_approval: bool
    scanned_files: int
    scanned_lines: int

    @property
    def summary(self) -> str:
        blocking = sum(1 for f in self.findings if f.is_blocking)
        return (
            f"Risk: {self.risk_level} ({self.risk_score:.0f}/100). "
            f"{len(self.findings)} finding(s), {blocking} blocking. "
            f"Recommended profile: {self.recommended_profile}. "
            f"{'BLOCKED' if not self.is_safe_to_run else 'Requires approval' if self.requires_human_approval else 'Safe to run'}"
        )


class SandboxScanner:
    """
    Part 9: Static code analysis before any agent executes.
    Returns a risk report with severity levels and profile recommendations.
    Zero LLM calls — pure regex + AST heuristics.
    """

    SCORE_WEIGHTS = {
        "critical": 40,
        "high":     20,
        "medium":    8,
        "low":       2,
    }

    def scan(self, source_text: str, agent_name: str,
             agent_source: str = "unknown",
             file_count: int = 1) -> SandboxRiskReport:
        findings: list[ScanFinding] = []
        dangerous: list[str] = []
        blocked: list[str] = []
        required_permissions: set[str] = set()
        score = 0.0
        lines = source_text.count("\n") + 1

        for pattern, severity, category, description, is_blocking in _SCAN_PATTERNS:
            if re.search(pattern, source_text, re.IGNORECASE | re.MULTILINE):
                finding = ScanFinding(
                    severity=severity, category=category,
                    description=description, pattern=pattern[:50],
                    is_blocking=is_blocking,
                )
                findings.append(finding)
                score += self.SCORE_WEIGHTS.get(severity, 0)

                if is_blocking:
                    blocked.append(description)
                else:
                    dangerous.append(description)

                # Infer required permissions
                if category == "filesystem":
                    required_permissions.add("fs.write")
                elif category in ("network", "ssrf"):
                    required_permissions.add("net.http")
                elif category == "shell":
                    required_permissions.add("shell.exec")
                elif category == "env":
                    required_permissions.add("secret.read")
                elif category == "process":
                    required_permissions.add("process.spawn")

        score = min(score, 100.0)
        risk_level = (
            "critical" if score >= 80 or any(f.is_blocking for f in findings) else
            "high"     if score >= 50 else
            "medium"   if score >= 25 else
            "low"
        )

        # Recommend sandbox profile
        recommended_profile = self._recommend_profile(risk_level, required_permissions, blocked)

        # Safe to run if no blocking patterns found
        is_safe = len(blocked) == 0
        requires_approval = risk_level in ("high", "critical") or "shell.exec" in required_permissions

        return SandboxRiskReport(
            agent_name=agent_name,
            agent_source=agent_source,
            risk_score=round(score, 1),
            risk_level=risk_level,
            recommended_profile=recommended_profile,
            findings=findings,
            dangerous_patterns=dangerous[:10],
            required_permissions=sorted(required_permissions),
            blocked_patterns=blocked[:10],
            is_safe_to_run=is_safe,
            requires_human_approval=requires_approval,
            scanned_files=file_count,
            scanned_lines=lines,
        )

    def _recommend_profile(self, risk_level: str,
                            permissions: set[str], blocked: list[str]) -> str:
        if blocked:
            return "blocked"  # cannot run in any profile
        if "shell.exec" in permissions or "process.spawn" in permissions:
            return "blocked"
        if risk_level == "critical":
            return "blocked"
        if "net.http" in permissions and "fs.write" in permissions:
            return "trusted"
        if "net.http" in permissions:
            return "network_agent"
        if "fs.write" in permissions:
            return "builder"
        if "secret.read" in permissions:
            return "tool_user"
        return "read_only"


# ═══════════════════════════════════════════════════════════════════════════════
# PART 10: SANDBOX APPROVAL ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ApprovalRequest:
    approval_id: str
    session_id: str
    request_type: str
    description: str
    requested_permission: str
    risk_level: str
    status: str = "pending"
    auto_expire_seconds: int = 300
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    decided_at: Optional[datetime] = None
    approver_comment: Optional[str] = None


class SandboxApprovalEngine:
    """
    Part 10: Pauses execution when dangerous actions are requested.
    Routes to human approver. Auto-expires after timeout.
    """

    _pending: dict[str, ApprovalRequest] = {}

    def request(
        self, session_id: str, request_type: str,
        description: str, requested_permission: str,
        risk_level: str = "high",
    ) -> ApprovalRequest:
        req = ApprovalRequest(
            approval_id=str(uuid.uuid4()),
            session_id=session_id,
            request_type=request_type,
            description=description,
            requested_permission=requested_permission,
            risk_level=risk_level,
        )
        self._pending[req.approval_id] = req
        return req

    def approve(self, approval_id: str, approver_id: str,
                comment: str = "") -> tuple[bool, str]:
        req = self._pending.get(approval_id)
        if not req:
            return False, "Approval request not found"
        if self._is_expired(req):
            req.status = "expired"
            return False, "Approval request has expired"
        req.status = "approved"
        req.decided_at = datetime.now(timezone.utc)
        req.approver_comment = comment
        return True, f"Approved by {approver_id}"

    def reject(self, approval_id: str, approver_id: str,
               comment: str = "") -> tuple[bool, str]:
        req = self._pending.get(approval_id)
        if not req:
            return False, "Not found"
        req.status = "rejected"
        req.decided_at = datetime.now(timezone.utc)
        req.approver_comment = comment
        return True, f"Rejected by {approver_id}: {comment}"

    def check_status(self, approval_id: str) -> Optional[ApprovalRequest]:
        req = self._pending.get(approval_id)
        if req and self._is_expired(req):
            req.status = "expired"
        return req

    def pending_for_session(self, session_id: str) -> list[ApprovalRequest]:
        return [r for r in self._pending.values()
                if r.session_id == session_id and r.status == "pending"]

    def _is_expired(self, req: ApprovalRequest) -> bool:
        elapsed = (datetime.now(timezone.utc) - req.created_at).total_seconds()
        return elapsed > req.auto_expire_seconds


# ═══════════════════════════════════════════════════════════════════════════════
# PART 8: SANDBOX RUNTIME INTEGRATION
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SandboxExecutionResult:
    session_id: str
    agent_name: str
    profile_name: str
    status: str           # completed | failed | terminated | blocked | awaiting_approval
    output: Optional[dict]
    error: Optional[str]
    events: list[dict]
    metrics: dict
    violations: int
    tool_calls_made: int
    tokens_used: int
    risk_score: float
    processing_ms: float


class SandboxRuntime:
    """
    Part 8: The single execution wrapper that ALL agent launches must pass through.
    Replaces direct runtime.execute() calls.
    Integrates with: Agent Runtime, Importer, Marketplace, Governance, OS.
    """

    def __init__(self):
        self._vfs = VirtualFilesystem()
        self._secret_broker = SecretBroker()
        self._network_policy = NetworkPolicyEngine()
        self._resource_controller = ResourceController()
        self._tool_gateway = ToolGateway()
        self._monitor = SandboxMonitor()
        self._scanner = SandboxScanner()
        self._approval_engine = SandboxApprovalEngine()

    def scan_before_import(self, source_text: str, agent_name: str,
                            agent_source: str) -> SandboxRiskReport:
        """
        Called by Importer before accepting any GitHub agent.
        Returns risk report — blocked agents never reach execution.
        """
        return self._scanner.scan(source_text, agent_name, agent_source)

    def auto_select_profile(self, risk_report: SandboxRiskReport) -> str:
        """Auto-select the least-privileged safe profile for an agent."""
        if not risk_report.is_safe_to_run:
            return "blocked"
        return risk_report.recommended_profile

    def execute(
        self,
        session_id: str,
        agent_name: str,
        agent_source: str,
        profile_name: str,
        task: str,
        org_id: Optional[str] = None,
        pre_scan_report: Optional[SandboxRiskReport] = None,
    ) -> SandboxExecutionResult:
        """
        Full sandboxed execution pipeline:
        Validate → Scan → Profile → Filesystem → Monitor → Execute → Cleanup
        """
        t0 = time.monotonic()

        # 1. Get profile
        profile = get_profile(profile_name)
        if not profile:
            return self._blocked_result(
                session_id, agent_name, profile_name,
                f"Unknown sandbox profile: '{profile_name}'", t0
            )

        # 2. Security scan (if not already done)
        risk_report = pre_scan_report or self._scanner.scan(
            task, agent_name, agent_source
        )

        # 3. Block if profile is 'blocked' or risk_report says not safe
        if profile_name == "blocked" or not risk_report.is_safe_to_run:
            return self._blocked_result(
                session_id, agent_name, profile_name,
                f"Agent blocked by security scan: {risk_report.summary}", t0,
                risk_score=risk_report.risk_score,
            )

        # 4. Require approval if profile demands it
        if profile.requires_approval:
            approval_req = self._approval_engine.request(
                session_id=session_id,
                request_type="profile_escalation",
                description=f"Agent '{agent_name}' requesting profile '{profile_name}'",
                requested_permission=profile_name,
                risk_level=profile.risk_level,
            )
            return SandboxExecutionResult(
                session_id=session_id, agent_name=agent_name,
                profile_name=profile_name,
                status="awaiting_approval",
                output=None,
                error=f"Execution paused — awaiting approval for profile '{profile_name}'",
                events=[{
                    "type": "approval.required",
                    "approval_id": approval_req.approval_id,
                    "risk_level": profile.risk_level,
                }],
                metrics={}, violations=0, tool_calls_made=0,
                tokens_used=0, risk_score=risk_report.risk_score,
                processing_ms=round((time.monotonic() - t0) * 1000, 1),
            )

        # 5. Start monitoring
        trace = self._monitor.start_trace(session_id, agent_name, profile_name)
        usage = self._resource_controller.init_session(session_id)

        # 6. Filesystem validation
        vfs_result = self._vfs.resolve("/workspace", "read", profile)
        if not vfs_result.allowed:
            self._monitor.record_event(
                session_id, "filesystem.blocked", "violation",
                vfs_result.reason, {"path": "/workspace"}, was_blocked=True
            )

        # 7. Simulate execution (real impl plugs into AgentRuntime)
        # In production: calls runtime.execute() with sandbox context injected
        simulated_output = {
            "result": f"[SANDBOXED] Task executed: {task[:80]}",
            "profile": profile_name,
            "capabilities_used": profile.allowed_capabilities[:3],
        }
        self._resource_controller.update(
            session_id,
            cpu_seconds=2.0, memory_mb=128.0, tokens=500, tool_calls=2,
        )
        self._monitor.record_metric(session_id, cpu_pct=15.0, memory_mb=128.0,
                                     tokens=500, tool_calls=2)

        # 8. Final resource check
        should_terminate, terminate_reason = self._resource_controller.should_terminate(
            session_id, profile
        )
        if should_terminate:
            self._monitor.end_trace(session_id, "terminated", terminate_reason)
            self._secret_broker.revoke_session(session_id)
            return self._terminated_result(
                session_id, agent_name, profile_name, terminate_reason, trace, t0
            )

        # 9. Cleanup
        self._secret_broker.revoke_session(session_id)
        self._resource_controller.cleanup(session_id)
        self._monitor.end_trace(session_id, "completed", "normal")

        return SandboxExecutionResult(
            session_id=session_id, agent_name=agent_name,
            profile_name=profile_name, status="completed",
            output=simulated_output, error=None,
            events=[e.to_dict() for e in trace.events[-10:]],
            metrics={
                "cpu_seconds": usage.cpu_seconds,
                "memory_peak_mb": usage.memory_mb,
                "tokens_used": usage.tokens,
                "tool_calls_made": usage.tool_calls,
                "runtime_seconds": round(time.monotonic() - t0, 2),
            },
            violations=trace.violation_count,
            tool_calls_made=usage.tool_calls,
            tokens_used=usage.tokens,
            risk_score=risk_report.risk_score,
            processing_ms=round((time.monotonic() - t0) * 1000, 1),
        )

    def check_tool_call(self, session_id: str, tool_name: str,
                         arguments: dict, profile_name: str) -> dict:
        profile = get_profile(profile_name)
        if not profile:
            return {"allowed": False, "reason": f"Unknown profile: {profile_name}"}
        usage = self._resource_controller.get_usage(session_id) or ResourceUsage(session_id)
        result = self._tool_gateway.check_tool_call(session_id, tool_name, arguments, profile, usage)
        if result.allowed:
            self._resource_controller.update(session_id, tool_calls=1)
        else:
            self._monitor.record_event(
                session_id, "tool.blocked",
                "violation" if not result.requires_approval else "warning",
                f"Tool '{tool_name}': {result.reason}",
                result.audit_entry, was_blocked=not result.requires_approval,
            )
        return {
            "allowed": result.allowed, "action": result.action,
            "reason": result.reason, "requires_approval": result.requires_approval,
            "audit": result.audit_entry,
        }

    def check_network(self, session_id: str, target: str, profile_name: str) -> dict:
        profile = get_profile(profile_name)
        if not profile:
            return {"allowed": False, "reason": "Unknown profile"}
        decision = self._network_policy.check(target, profile)
        if not decision.allowed:
            severity = "critical" if decision.is_ssrf_attempt else "violation"
            self._monitor.record_event(
                session_id, "network.blocked", severity,
                decision.reason, {"target": target[:100], "policy": decision.policy_applied},
                was_blocked=True,
            )
        return {
            "allowed": decision.allowed, "reason": decision.reason,
            "policy": decision.policy_applied,
            "is_ssrf_attempt": decision.is_ssrf_attempt,
        }

    def request_secret(self, session_id: str, secret_name: str,
                        profile_name: str, approved: bool = False) -> dict:
        profile = get_profile(profile_name)
        if not profile:
            return {"allowed": False, "handle": None, "reason": "Unknown profile"}
        result = self._secret_broker.request_secret(session_id, secret_name, profile, approved)
        self._monitor.record_event(
            session_id,
            "secret.leased" if result.allowed else "secret.denied",
            "info" if result.allowed else "warning",
            f"Secret '{secret_name}': {result.reason}",
            {"secret_name": secret_name, "handle_prefix": (result.handle or "")[:12]},
            was_blocked=not result.allowed,
        )
        return {
            "allowed": result.allowed, "handle": result.handle,
            "reason": result.reason, "lease_id": result.lease_id,
        }

    def get_marketplace_display(self, risk_report: SandboxRiskReport) -> dict:
        """
        Part 8: Generates the permission display for marketplace listings.
        Shows users exactly what an agent can access before they install it.
        """
        return {
            "permissions_required": risk_report.required_permissions,
            "network_access": "net.http" in risk_report.required_permissions,
            "filesystem_write": "fs.write" in risk_report.required_permissions,
            "secret_access": "secret.read" in risk_report.required_permissions,
            "shell_access": "shell.exec" in risk_report.required_permissions,
            "risk_level": risk_report.risk_level,
            "risk_score": risk_report.risk_score,
            "recommended_profile": risk_report.recommended_profile,
            "is_safe_to_install": risk_report.is_safe_to_run,
            "requires_approval": risk_report.requires_human_approval,
            "dangerous_patterns": risk_report.dangerous_patterns[:5],
            "blocked_patterns": risk_report.blocked_patterns[:5],
        }

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _blocked_result(self, session_id: str, agent_name: str, profile_name: str,
                          reason: str, t0: float, risk_score: float = 100.0) -> SandboxExecutionResult:
        self._monitor.record_event(
            session_id, "session.blocked", "critical",
            reason, {"agent": agent_name, "profile": profile_name}, was_blocked=True,
        )
        return SandboxExecutionResult(
            session_id=session_id, agent_name=agent_name,
            profile_name=profile_name, status="blocked",
            output=None, error=reason,
            events=[{"type": "session.blocked", "reason": reason}],
            metrics={}, violations=1, tool_calls_made=0,
            tokens_used=0, risk_score=risk_score,
            processing_ms=round((time.monotonic() - t0) * 1000, 1),
        )

    def _terminated_result(self, session_id: str, agent_name: str, profile_name: str,
                             reason: str, trace: SandboxTrace, t0: float) -> SandboxExecutionResult:
        return SandboxExecutionResult(
            session_id=session_id, agent_name=agent_name,
            profile_name=profile_name, status="terminated",
            output=None, error=reason,
            events=[e.to_dict() for e in trace.events[-5:]],
            metrics={}, violations=trace.violation_count,
            tool_calls_made=trace.total_tool_calls, tokens_used=trace.total_tokens,
            risk_score=0.0,
            processing_ms=round((time.monotonic() - t0) * 1000, 1),
        )
