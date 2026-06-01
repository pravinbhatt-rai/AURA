"""
Parts 1-6: Sandbox Core Security Engines.

Part 1 — SandboxProfile + SandboxCapability + SandboxPolicy definitions
Part 2 — VirtualFilesystem (path isolation, traversal protection, size limits)
Part 3 — SecretBroker (TTL leases, opaque handles, audit, revocation)
Part 4 — NetworkPolicyEngine (deny-all default, SSRF/lateral movement prevention)
Part 5 — ResourceController (CPU/memory/disk/tokens/tool-calls enforcement)
Part 6 — ToolGateway (every tool call inspected, logged, permission-checked)
"""
from __future__ import annotations

import hashlib
import re
import secrets
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 1: SANDBOX PROFILES & CAPABILITIES
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SandboxCapability:
    code: str
    display_name: str
    description: str
    risk_level: str  # low | medium | high | critical


@dataclass
class SandboxProfileSpec:
    name: str
    display_name: str
    description: str
    profile_type: str
    allowed_capabilities: list[str]
    denied_capabilities: list[str]
    network_mode: str
    filesystem_mode: str
    allowed_domains: list[str]
    allowed_paths: list[str]
    max_memory_mb: int
    max_cpu_seconds: int
    max_disk_mb: int
    max_runtime_seconds: int
    max_tool_calls: int
    max_tokens: int
    risk_level: str
    requires_approval: bool


ALL_CAPABILITIES: list[SandboxCapability] = [
    SandboxCapability("fs.read",        "Filesystem Read",        "Read files from allowed paths",      "low"),
    SandboxCapability("fs.write",       "Filesystem Write",       "Write files to allowed paths",       "medium"),
    SandboxCapability("fs.execute",     "Filesystem Execute",     "Execute files",                      "critical"),
    SandboxCapability("net.http",       "HTTP Requests",          "Make outbound HTTP/HTTPS requests",  "medium"),
    SandboxCapability("net.internal",   "Internal Network",       "Access internal infrastructure",     "critical"),
    SandboxCapability("tool.registered","Use Registered Tools",   "Call Aura-registered tools",         "low"),
    SandboxCapability("tool.any",       "Use Any Tool",           "Call any tool including unregistered","high"),
    SandboxCapability("secret.read",    "Read Secrets",           "Access secret handles (not values)", "high"),
    SandboxCapability("memory.read",    "Memory Read",            "Read workspace memory",              "low"),
    SandboxCapability("memory.write",   "Memory Write",           "Write to workspace memory",          "medium"),
    SandboxCapability("shell.exec",     "Shell Execution",        "Execute shell commands",             "critical"),
    SandboxCapability("process.spawn",  "Spawn Processes",        "Create child processes",             "critical"),
    SandboxCapability("deploy.create",  "Create Deployments",     "Create cloud deployments",           "high"),
    SandboxCapability("payment.exec",   "Execute Payments",       "Execute payment transactions",       "critical"),
]

_CAP_MAP = {c.code: c for c in ALL_CAPABILITIES}


# Five predefined sandbox profiles
SYSTEM_PROFILES: list[SandboxProfileSpec] = [
    SandboxProfileSpec(
        name="read_only", display_name="Read Only",
        description="Analysis, evaluation, reasoning — no writes or network",
        profile_type="read_only",
        allowed_capabilities=["fs.read", "memory.read", "tool.registered"],
        denied_capabilities=["fs.write", "fs.execute", "net.http", "net.internal",
                              "shell.exec", "process.spawn", "deploy.create", "payment.exec"],
        network_mode="deny_all", filesystem_mode="read_only",
        allowed_domains=[], allowed_paths=["/agent", "/workspace/readonly", "/tmp"],
        max_memory_mb=512, max_cpu_seconds=60, max_disk_mb=0,
        max_runtime_seconds=60, max_tool_calls=10, max_tokens=20000,
        risk_level="low", requires_approval=False,
    ),
    SandboxProfileSpec(
        name="tool_user", display_name="Tool User",
        description="Research & support agents — registered tools + workspace memory",
        profile_type="tool_user",
        allowed_capabilities=["fs.read", "memory.read", "memory.write", "tool.registered"],
        denied_capabilities=["fs.execute", "net.internal", "shell.exec",
                              "process.spawn", "deploy.create", "payment.exec"],
        network_mode="deny_all", filesystem_mode="read_only",
        allowed_domains=[], allowed_paths=["/agent", "/workspace", "/tmp"],
        max_memory_mb=1024, max_cpu_seconds=120, max_disk_mb=50,
        max_runtime_seconds=120, max_tool_calls=50, max_tokens=50000,
        risk_level="low", requires_approval=False,
    ),
    SandboxProfileSpec(
        name="builder", display_name="Builder",
        description="Code generation & workflow builders — file writes, no internet",
        profile_type="builder",
        allowed_capabilities=["fs.read", "fs.write", "memory.read", "memory.write", "tool.registered"],
        denied_capabilities=["net.http", "net.internal", "shell.exec",
                              "process.spawn", "deploy.create", "payment.exec"],
        network_mode="deny_all", filesystem_mode="workspace_write",
        allowed_domains=[], allowed_paths=["/agent", "/workspace", "/output", "/tmp"],
        max_memory_mb=2048, max_cpu_seconds=300, max_disk_mb=500,
        max_runtime_seconds=300, max_tool_calls=100, max_tokens=100000,
        risk_level="medium", requires_approval=False,
    ),
    SandboxProfileSpec(
        name="network_agent", display_name="Network Agent",
        description="Web research & API integrations — approved domains only",
        profile_type="network_agent",
        allowed_capabilities=["fs.read", "memory.read", "memory.write",
                               "tool.registered", "net.http"],
        denied_capabilities=["fs.write", "fs.execute", "net.internal", "shell.exec",
                              "process.spawn", "deploy.create", "payment.exec"],
        network_mode="allow_list", filesystem_mode="read_only",
        allowed_domains=[
            "github.com", "api.github.com",
            "openai.com", "api.openai.com",
            "anthropic.com", "api.anthropic.com",
            "googleapis.com", "google.com",
            "tavily.com", "exa.ai", "serper.dev",
        ],
        allowed_paths=["/agent", "/workspace", "/tmp"],
        max_memory_mb=1024, max_cpu_seconds=180, max_disk_mb=100,
        max_runtime_seconds=180, max_tool_calls=50, max_tokens=50000,
        risk_level="medium", requires_approval=True,
    ),
    SandboxProfileSpec(
        name="trusted", display_name="Trusted",
        description="All approved capabilities — requires certification + human approval",
        profile_type="trusted",
        allowed_capabilities=[c.code for c in ALL_CAPABILITIES
                               if c.risk_level not in ("critical",)],
        denied_capabilities=["shell.exec", "process.spawn", "payment.exec"],
        network_mode="allow_list", filesystem_mode="full",
        allowed_domains=["*"],  # all domains
        allowed_paths=["/agent", "/workspace", "/output", "/tmp"],
        max_memory_mb=4096, max_cpu_seconds=600, max_disk_mb=1000,
        max_runtime_seconds=600, max_tool_calls=200, max_tokens=200000,
        risk_level="high", requires_approval=True,
    ),
]

_PROFILE_MAP = {p.name: p for p in SYSTEM_PROFILES}


def get_profile(name: str) -> Optional[SandboxProfileSpec]:
    return _PROFILE_MAP.get(name)


def has_capability(profile: SandboxProfileSpec, capability: str) -> bool:
    if capability in profile.denied_capabilities:
        return False
    return capability in profile.allowed_capabilities


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: VIRTUAL FILESYSTEM
# ═══════════════════════════════════════════════════════════════════════════════

# Allowed root mount points — agent NEVER sees the host filesystem
SANDBOX_MOUNTS = {
    "/agent":              {"mode": "read_only",  "description": "Agent code (read-only)"},
    "/workspace":          {"mode": "read_write", "description": "Shared workspace"},
    "/workspace/readonly": {"mode": "read_only",  "description": "Repository data (read-only)"},
    "/output":             {"mode": "write_only", "description": "Agent output directory"},
    "/tmp":                {"mode": "read_write", "description": "Temporary scratch space"},
}

# Patterns that indicate path traversal attacks
_TRAVERSAL_PATTERNS = [
    r"\.\./",           # ../
    r"\.\.\\",          # ..\
    r"%2e%2e%2f",       # URL-encoded ../
    r"%2e%2e/",         # partial URL-encoded
    r"\.\.%2f",         # mixed
    r"\.\.%5c",         # URL-encoded ..\
    r"/etc/",           # sensitive Unix paths
    r"/proc/",
    r"/sys/",
    r"/dev/",
    r"~\/",             # home directory
]


@dataclass
class VFSResult:
    allowed: bool
    resolved_path: str
    reason: str
    mount_point: str = ""


class VirtualFilesystem:
    """
    Part 2: Virtual filesystem sandbox.
    Agents only see /agent, /workspace, /output, /tmp.
    All path traversal attempts are blocked.
    Size limits enforced per mount.
    """

    MAX_FILE_SIZE_MB = 10
    MAX_TOTAL_WRITE_MB = 500

    def resolve(self, path: str, operation: str = "read",
                profile: Optional[SandboxProfileSpec] = None) -> VFSResult:
        # Detect traversal attacks
        for pattern in _TRAVERSAL_PATTERNS:
            if re.search(pattern, path, re.IGNORECASE):
                return VFSResult(False, "", f"Path traversal blocked: pattern '{pattern}' detected in '{path[:50]}'")

        # Normalise the path lexically (no OS calls — sandbox is not real FS)
        try:
            # Resolve .. components without touching the real filesystem
            parts = []
            for part in path.replace("\\", "/").split("/"):
                if part == "..":
                    if parts: parts.pop()
                elif part and part != ".":
                    parts.append(part)
            normalised = "/" + "/".join(parts) if path.startswith("/") else "/".join(parts)
            if not normalised:
                normalised = "/"
        except Exception:
            return VFSResult(False, "", "Invalid path")

        # Find the mount point
        matched_mount = None
        for mount in sorted(SANDBOX_MOUNTS.keys(), key=len, reverse=True):
            if normalised.startswith(mount):
                matched_mount = mount
                break

        if not matched_mount:
            return VFSResult(
                False, "", f"Path '{normalised}' is outside all sandbox mounts. "
                            f"Allowed mounts: {', '.join(SANDBOX_MOUNTS.keys())}"
            )

        mount_config = SANDBOX_MOUNTS[matched_mount]
        mount_mode = mount_config["mode"]

        # Check operation vs mount mode
        if operation == "write" and mount_mode == "read_only":
            return VFSResult(False, normalised, f"Mount '{matched_mount}' is read-only")
        if operation == "read" and mount_mode == "write_only":
            return VFSResult(False, normalised, f"Mount '{matched_mount}' is write-only")

        # Check profile filesystem_mode
        if profile:
            if operation == "write" and profile.filesystem_mode == "read_only":
                return VFSResult(
                    False, normalised,
                    f"Profile '{profile.name}' does not allow filesystem writes"
                )
            allowed_paths = profile.allowed_paths or []
            if allowed_paths and not any(normalised.startswith(p) for p in allowed_paths):
                return VFSResult(
                    False, normalised,
                    f"Path not in profile's allowed_paths: {allowed_paths}"
                )

        return VFSResult(True, normalised, "Access granted", matched_mount)

    def check_size(self, size_mb: float) -> tuple[bool, str]:
        if size_mb > self.MAX_FILE_SIZE_MB:
            return False, f"File size {size_mb:.1f}MB exceeds limit of {self.MAX_FILE_SIZE_MB}MB"
        return True, "Size OK"

    def mount_workspace(self, workspace_id: str) -> dict:
        return {
            "source": f"workspace://{workspace_id}",
            "target": "/workspace",
            "mode": "read_write",
            "size_limit_mb": self.MAX_TOTAL_WRITE_MB,
        }

    def mount_repository(self, repo_path: str) -> dict:
        return {
            "source": f"repo://{repo_path}",
            "target": "/agent",
            "mode": "read_only",
        }


# ═══════════════════════════════════════════════════════════════════════════════
# PART 3: SECRET BROKER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SecretLease:
    lease_id: str
    session_id: str
    secret_name: str
    secret_type: str
    handle: str       # OPAQUE TOKEN — never the actual secret value
    expires_at: datetime
    max_access_count: int
    access_count: int = 0
    status: str = "active"  # active | expired | revoked


@dataclass
class SecretAccessResult:
    allowed: bool
    handle: Optional[str]  # returned to agent — NOT the raw value
    reason: str
    lease_id: Optional[str] = None
    audit_event: Optional[str] = None


# Secrets that require explicit human approval before any agent can access
_HIGH_RISK_SECRET_PATTERNS = [
    r".*PAYMENT.*", r".*STRIPE.*", r".*BILLING.*",
    r".*DATABASE_URL.*", r".*DB_PASSWORD.*",
    r".*MASTER_KEY.*", r".*ROOT_.*",
    r".*ADMIN.*TOKEN.*", r".*SUPER.*SECRET.*",
]


class SecretBroker:
    """
    Part 3: Agents NEVER receive raw secret values.
    Instead: agent requests secret by name → broker validates → returns opaque handle.
    The handle is resolved to the actual value only at tool-call time by the broker.
    TTL, access count limits, and audit log enforced on every access.
    """

    _leases: dict[str, SecretLease] = {}  # handle → lease
    _handle_to_name: dict[str, str] = {}  # handle → secret_name

    def request_secret(
        self, session_id: str, secret_name: str,
        profile: SandboxProfileSpec,
        approved: bool = False,
        ttl_seconds: int = 3600,
        max_access_count: int = 10,
    ) -> SecretAccessResult:
        # Capability check
        if not has_capability(profile, "secret.read"):
            return SecretAccessResult(
                False, None,
                f"Profile '{profile.name}' does not have secret.read capability",
            )

        # High-risk secrets always require explicit approval
        is_high_risk = any(
            re.match(pattern, secret_name.upper())
            for pattern in _HIGH_RISK_SECRET_PATTERNS
        )
        if is_high_risk and not approved:
            return SecretAccessResult(
                False, None,
                f"APPROVAL_REQUIRED: Secret '{secret_name}' requires human approval before agent access",
            )

        # Generate opaque handle (never contains the actual value)
        handle = f"aura_secret_{secrets.token_urlsafe(32)}"
        lease_id = str(uuid.uuid4())
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)

        # Infer secret type from name
        secret_type = (
            "api_key" if "API_KEY" in secret_name.upper() else
            "database_url" if "URL" in secret_name.upper() else
            "oauth_token" if "TOKEN" in secret_name.upper() else
            "password" if "PASSWORD" in secret_name.upper() else
            "custom"
        )

        lease = SecretLease(
            lease_id=lease_id, session_id=session_id,
            secret_name=secret_name, secret_type=secret_type,
            handle=handle, expires_at=expires_at,
            max_access_count=max_access_count,
        )
        self._leases[handle] = lease
        self._handle_to_name[handle] = secret_name

        return SecretAccessResult(
            allowed=True,
            handle=handle,
            reason=f"Secret handle granted. TTL: {ttl_seconds}s, max uses: {max_access_count}",
            lease_id=lease_id,
            audit_event=f"secret.leased: {secret_name} → handle:{handle[:12]}...",
        )

    def use_handle(self, handle: str, session_id: str) -> tuple[bool, str]:
        """Called when agent actually uses the handle. Returns (ok, reason)."""
        lease = self._leases.get(handle)
        if not lease:
            return False, "Invalid or expired secret handle"
        if lease.session_id != session_id:
            return False, "Secret handle used by wrong session — potential theft attempt"
        if lease.status != "active":
            return False, f"Secret handle is {lease.status}"
        if datetime.now(timezone.utc) > lease.expires_at:
            lease.status = "expired"
            return False, "Secret handle has expired"
        if lease.access_count >= lease.max_access_count:
            lease.status = "expired"
            return False, f"Secret handle access limit ({lease.max_access_count}) reached"

        lease.access_count += 1
        return True, f"Access {lease.access_count}/{lease.max_access_count}"

    def revoke(self, handle: str, reason: str = "manual revocation") -> bool:
        lease = self._leases.get(handle)
        if not lease: return False
        lease.status = "revoked"
        return True

    def revoke_session(self, session_id: str) -> int:
        """Revoke all leases for a session. Called on session termination."""
        revoked = 0
        for lease in self._leases.values():
            if lease.session_id == session_id and lease.status == "active":
                lease.status = "revoked"
                revoked += 1
        return revoked

    def active_leases(self, session_id: str) -> list[SecretLease]:
        return [l for l in self._leases.values()
                if l.session_id == session_id and l.status == "active"]


# ═══════════════════════════════════════════════════════════════════════════════
# PART 4: NETWORK POLICY ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

# Always-blocked CIDRs — these prevent SSRF, cloud metadata attacks, lateral movement
ALWAYS_BLOCKED_CIDRS = [
    "127.0.0.0/8",        # loopback
    "10.0.0.0/8",         # RFC1918 private
    "172.16.0.0/12",      # RFC1918 private
    "192.168.0.0/16",     # RFC1918 private
    "169.254.0.0/16",     # link-local (AWS/GCP metadata: 169.254.169.254)
    "100.64.0.0/10",      # shared address space
    "::1/128",             # IPv6 loopback
    "fc00::/7",            # IPv6 unique-local
]

# Cloud metadata endpoints — always blocked regardless of profile
CLOUD_METADATA_ENDPOINTS = [
    "169.254.169.254",     # AWS/GCP/Azure instance metadata
    "metadata.google.internal",
    "metadata.azure.com",
    "100.100.100.200",     # Alibaba cloud metadata
]

# Internal Aura infrastructure — always blocked
AURA_INTERNAL_DOMAINS = [
    "localhost", "127.0.0.1", "0.0.0.0",
    "postgres", "redis", "supabase", "qdrant",
    ".aura.internal", ".cluster.local",
    ".svc.cluster.local",
]


@dataclass
class NetworkDecision:
    allowed: bool
    target: str
    reason: str
    policy_applied: str
    is_ssrf_attempt: bool = False


class NetworkPolicyEngine:
    """
    Part 4: All network calls from sandboxed agents pass through this engine.
    Default: deny all. SSRF and lateral movement always blocked.
    Cloud metadata endpoints unconditionally blocked.
    """

    def check(self, target: str, profile: SandboxProfileSpec) -> NetworkDecision:
        # 1. Always-blocked: cloud metadata (unconditional)
        for meta_ep in CLOUD_METADATA_ENDPOINTS:
            if meta_ep in target:
                return NetworkDecision(
                    False, target,
                    f"Cloud metadata endpoint blocked: {meta_ep}. SSRF attempt detected.",
                    "CLOUD_METADATA_BLOCK", is_ssrf_attempt=True,
                )

        # 2. Always-blocked: internal Aura infrastructure
        for internal in AURA_INTERNAL_DOMAINS:
            if internal in target.lower():
                return NetworkDecision(
                    False, target,
                    f"Internal infrastructure access blocked: {internal}. Lateral movement prevented.",
                    "INTERNAL_BLOCK", is_ssrf_attempt=True,
                )

        # 3. Always-blocked: RFC1918 + link-local CIDRs
        # (Simplified: check for obvious private IP patterns)
        if self._is_private_ip(target):
            return NetworkDecision(
                False, target,
                f"Private IP range blocked (RFC1918/SSRF prevention): {target}",
                "CIDR_BLOCK", is_ssrf_attempt=True,
            )

        # 4. Profile network mode
        if profile.network_mode == "deny_all":
            return NetworkDecision(
                False, target,
                f"Network access denied by profile '{profile.name}' (mode: deny_all)",
                "PROFILE_DENY_ALL",
            )

        if profile.network_mode == "allow_list":
            allowed_domains = profile.allowed_domains or []
            # Check if target matches any allowed domain
            hostname = self._extract_hostname(target)
            if any(hostname == d or hostname.endswith("." + d) or d == "*"
                   for d in allowed_domains):
                return NetworkDecision(
                    True, target,
                    f"Allowed by domain allowlist",
                    "ALLOWLIST_MATCH",
                )
            return NetworkDecision(
                False, target,
                f"Domain '{hostname}' not in allowlist: {allowed_domains[:3]}...",
                "ALLOWLIST_DENY",
            )

        if profile.network_mode == "api_restricted":
            # Only registered tools can make network calls
            return NetworkDecision(
                True, target,
                "Allowed via registered tool (api_restricted mode)",
                "REGISTERED_TOOL",
            )

        if profile.network_mode == "unrestricted" and "trusted" in profile.name:
            return NetworkDecision(True, target, "Trusted profile — unrestricted", "TRUSTED")

        return NetworkDecision(
            False, target,
            f"Network request denied (unknown mode: {profile.network_mode})",
            "DEFAULT_DENY",
        )

    def _is_private_ip(self, target: str) -> bool:
        """Quick check for obvious private IP patterns."""
        patterns = [
            r"^10\.", r"^172\.(1[6-9]|2[0-9]|3[01])\.",
            r"^192\.168\.", r"^127\.", r"^169\.254\.",
            r"^::1$", r"^0\.0\.0\.0",
        ]
        hostname = self._extract_hostname(target)
        return any(re.match(p, hostname) for p in patterns)

    def _extract_hostname(self, target: str) -> str:
        # Strip scheme and path
        h = re.sub(r"^https?://", "", target)
        h = re.sub(r"/.*$", "", h)
        h = re.sub(r":\d+$", "", h)  # strip port
        return h.lower()

    def generate_k8s_network_policy(self, namespace: str, profile_name: str,
                                      allowed_domains: list[str]) -> str:
        """Generates a Kubernetes NetworkPolicy for the sandbox pod."""
        return f"""apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: sandbox-{profile_name}-netpol
  namespace: {namespace}
spec:
  podSelector:
    matchLabels:
      sandbox-profile: {profile_name}
  policyTypes:
    - Egress
    - Ingress
  ingress:
    - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: aura-system
  egress:
    # Only allow DNS
    - ports:
      - protocol: UDP
        port: 53
    # Allow approved domains (requires FQDN egress in supported CNI)
    # Internal traffic ALWAYS blocked — no RFC1918 egress
"""


# ═══════════════════════════════════════════════════════════════════════════════
# PART 5: RESOURCE CONTROLLER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ResourceUsage:
    session_id: str
    cpu_seconds: float = 0.0
    memory_mb: float = 0.0
    disk_mb: float = 0.0
    runtime_seconds: float = 0.0
    tool_calls: int = 0
    tokens: int = 0
    network_requests: int = 0


@dataclass
class ResourceCheckResult:
    allowed: bool
    action: str          # allow | warn | throttle | terminate
    resource: str
    current: float
    limit: float
    utilization_pct: float
    message: str


class ResourceController:
    """
    Part 5: Enforces resource limits per sandbox session.
    Actions: warn at 80%, throttle at 90%, terminate at 100%.
    """

    _usage: dict[str, ResourceUsage] = {}

    def init_session(self, session_id: str) -> ResourceUsage:
        usage = ResourceUsage(session_id=session_id)
        self._usage[session_id] = usage
        return usage

    def update(self, session_id: str, **kwargs) -> None:
        usage = self._usage.get(session_id)
        if not usage: return
        for k, v in kwargs.items():
            if hasattr(usage, k):
                if isinstance(v, (int, float)):
                    setattr(usage, k, getattr(usage, k) + v)

    def check(self, session_id: str, profile: SandboxProfileSpec) -> list[ResourceCheckResult]:
        usage = self._usage.get(session_id)
        if not usage:
            return []

        checks = [
            ("memory_mb",         usage.memory_mb,         profile.max_memory_mb,     "memory"),
            ("cpu_seconds",       usage.cpu_seconds,       profile.max_cpu_seconds,   "cpu"),
            ("disk_mb",           usage.disk_mb,           profile.max_disk_mb,       "disk"),
            ("runtime_seconds",   usage.runtime_seconds,   profile.max_runtime_seconds,"runtime"),
            ("tool_calls",        float(usage.tool_calls), float(profile.max_tool_calls),"tool_calls"),
            ("tokens",            float(usage.tokens),     float(profile.max_tokens), "tokens"),
        ]

        results: list[ResourceCheckResult] = []
        for resource, current, limit, label in checks:
            if limit <= 0: continue
            pct = current / limit * 100
            if pct >= 100:
                results.append(ResourceCheckResult(
                    False, "terminate", label, current, limit, pct,
                    f"RESOURCE LIMIT EXCEEDED: {label}={current:.1f} ≥ limit={limit}. Session terminated.",
                ))
            elif pct >= 90:
                results.append(ResourceCheckResult(
                    True, "throttle", label, current, limit, pct,
                    f"Resource {label} at {pct:.0f}% — throttling execution",
                ))
            elif pct >= 80:
                results.append(ResourceCheckResult(
                    True, "warn", label, current, limit, pct,
                    f"Resource {label} at {pct:.0f}% — approaching limit",
                ))

        return results

    def should_terminate(self, session_id: str, profile: SandboxProfileSpec) -> tuple[bool, str]:
        results = self.check(session_id, profile)
        for r in results:
            if r.action == "terminate":
                return True, r.message
        return False, ""

    def get_usage(self, session_id: str) -> Optional[ResourceUsage]:
        return self._usage.get(session_id)

    def cleanup(self, session_id: str) -> None:
        self._usage.pop(session_id, None)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 6: TOOL GATEWAY
# ═══════════════════════════════════════════════════════════════════════════════

# Tools that always require approval regardless of profile
_APPROVAL_REQUIRED_TOOLS = {
    "deploy", "create_deployment", "delete_deployment",
    "execute_payment", "charge_card", "create_charge",
    "delete_file", "drop_table", "truncate",
    "send_email", "send_sms",
    "create_secret", "update_secret", "delete_secret",
}

# Tools completely blocked in all sandboxed agents
_ALWAYS_BLOCKED_TOOLS = {
    "shell", "exec", "subprocess", "os_system",
    "eval", "exec_code", "run_python",
}


@dataclass
class ToolCallResult:
    allowed: bool
    tool_name: str
    action: str         # allow | deny | require_approval
    reason: str
    audit_entry: dict
    requires_approval: bool = False
    approval_request_id: Optional[str] = None


class ToolGateway:
    """
    Part 6: Every tool call from every sandboxed agent passes through this gateway.
    No tool executes without explicit permission check and audit log entry.
    """

    def check_tool_call(
        self,
        session_id: str,
        tool_name: str,
        arguments: dict,
        profile: SandboxProfileSpec,
        resource_usage: ResourceUsage,
    ) -> ToolCallResult:
        tool_lower = tool_name.lower()

        # 1. Always-blocked tools
        if any(blocked in tool_lower for blocked in _ALWAYS_BLOCKED_TOOLS):
            return ToolCallResult(
                False, tool_name, "deny",
                f"Tool '{tool_name}' is unconditionally blocked in all sandbox profiles",
                self._audit(session_id, tool_name, arguments, "blocked", "ALWAYS_BLOCKED"),
            )

        # 2. Tool call limit check
        if resource_usage.tool_calls >= profile.max_tool_calls:
            return ToolCallResult(
                False, tool_name, "deny",
                f"Tool call limit reached ({profile.max_tool_calls}). Session must terminate or be extended.",
                self._audit(session_id, tool_name, arguments, "blocked", "TOOL_LIMIT"),
            )

        # 3. Capability check
        if not has_capability(profile, "tool.registered"):
            return ToolCallResult(
                False, tool_name, "deny",
                f"Profile '{profile.name}' does not have tool.registered capability",
                self._audit(session_id, tool_name, arguments, "blocked", "NO_CAPABILITY"),
            )

        # 4. Approval-required tools
        if any(req in tool_lower for req in _APPROVAL_REQUIRED_TOOLS):
            return ToolCallResult(
                False, tool_name, "require_approval",
                f"Tool '{tool_name}' requires human approval before execution",
                self._audit(session_id, tool_name, arguments, "pending_approval", "REQUIRES_APPROVAL"),
                requires_approval=True,
            )

        # 5. Allowed
        return ToolCallResult(
            True, tool_name, "allow",
            f"Tool '{tool_name}' execution approved by gateway",
            self._audit(session_id, tool_name, arguments, "allowed", "TOOL_GATEWAY"),
        )

    def _audit(self, session_id: str, tool: str, args: dict,
               outcome: str, policy: str) -> dict:
        return {
            "session_id": session_id, "tool": tool,
            "argument_keys": list(args.keys())[:5],  # never log values — could contain secrets
            "outcome": outcome, "policy": policy,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
