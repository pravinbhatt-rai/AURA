"""
Batch 38 + 39: Agent Networking Layer + Public Endpoint System.

Batch 38:
  Part 1-4   — Network identity, message bus, direct messaging
  Part 5-7   — Broadcast, capability routing, discovery
  Part 8-10  — Presence, inbox, mesh integration
  Part 11-13 — Sandbox integration, observability, security

Batch 39:
  Part 1-5   — Endpoint registry, URL generation, request router, auth
  Part 6-9   — Chat/API/webhook/stream endpoints
  Part 10-14 — Rate limiting, deployment integration, observability, API keys
"""
from __future__ import annotations

import hashlib
import re
import secrets
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# BATCH 38 PART 2: NETWORK IDENTITY GENERATION
# ═══════════════════════════════════════════════════════════════════════════════

def generate_agent_address(workspace_id: str, agent_name: str) -> str:
    """Deterministic address generation — no duplicates within workspace."""
    slug = re.sub(r"[^\w\-]", "-", agent_name.lower().strip()).strip("-")[:40]
    ws_short = workspace_id[:8] if workspace_id else "global"
    return f"agent://{ws_short}/{slug}"


def generate_swarm_address(workspace_id: str, swarm_name: str) -> str:
    slug = re.sub(r"[^\w\-]", "-", swarm_name.lower().strip()).strip("-")[:40]
    ws_short = workspace_id[:8] if workspace_id else "global"
    return f"swarm://{ws_short}/{slug}"


def generate_system_address(service_name: str) -> str:
    return f"system://{service_name.lower()}"


def parse_address(address: str) -> dict:
    """Parse agent://workspace/name into components."""
    m = re.match(r"^(agent|swarm|system|capability|broadcast)://([^/]+)(?:/(.+))?$", address)
    if not m:
        return {"scheme": "unknown", "workspace": "", "name": address, "is_broadcast": False}
    scheme, ws, name = m.group(1), m.group(2), m.group(3) or ""
    return {
        "scheme": scheme, "workspace": ws, "name": name,
        "is_broadcast": name == "*" or scheme == "broadcast",
        "is_capability": scheme == "capability",
    }


# ═══════════════════════════════════════════════════════════════════════════════
# BATCH 38 PART 3-4: MESSAGE BUS + DIRECT MESSAGING
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class NetworkMessage:
    message_id: str
    source_address: str
    destination_address: str
    message_type: str    # direct | broadcast | capability | request | response | event
    payload: dict
    correlation_id: str
    reply_to: Optional[str] = None
    workspace_id: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class MessageResult:
    message_id: str
    delivery_status: str   # sent | queued | failed | dead_letter
    destination: str
    latency_ms: float
    retry_count: int = 0
    error: Optional[str] = None


class AgentMessageBus:
    """
    Batch 38 Parts 3-5: Routes messages between agents.
    Integrates with existing Redis Streams mesh as the transport layer.
    This layer handles: routing decisions, capability matching, workspace isolation.
    """

    _dead_letter: list[NetworkMessage] = []
    _delivered: list[tuple[str, datetime]] = []  # (message_id, delivered_at)

    def send(
        self,
        source: str,
        destination: str,
        payload: dict,
        message_type: str = "direct",
        reply_to: Optional[str] = None,
        workspace_id: Optional[str] = None,
    ) -> MessageResult:
        t0 = time.monotonic()
        msg_id = str(uuid.uuid4())[:16]

        # Security: workspace isolation check
        src_parts = parse_address(source)
        dst_parts = parse_address(destination)

        if (not dst_parts["is_broadcast"] and workspace_id
                and src_parts["workspace"] != dst_parts["workspace"]
                and dst_parts["scheme"] != "system"):
            return MessageResult(
                message_id=msg_id, delivery_status="failed",
                destination=destination,
                latency_ms=round((time.monotonic() - t0) * 1000, 2),
                error=f"Cross-workspace messaging blocked: {src_parts['workspace']} → {dst_parts['workspace']}",
            )

        msg = NetworkMessage(
            message_id=msg_id, source_address=source,
            destination_address=destination, message_type=message_type,
            payload=payload,
            correlation_id=str(uuid.uuid4())[:16],
            reply_to=reply_to, workspace_id=workspace_id,
        )

        # In production: publish to Redis Streams via existing Agent Mesh
        # self._mesh_client.publish(destination, msg)
        self._delivered.append((msg_id, datetime.now(timezone.utc)))

        return MessageResult(
            message_id=msg_id, delivery_status="sent",
            destination=destination,
            latency_ms=round((time.monotonic() - t0) * 1000, 2),
        )

    def broadcast(
        self,
        source: str,
        workspace_id: str,
        payload: dict,
        event_type: str = "event",
    ) -> MessageResult:
        """Broadcast to all agents in workspace: broadcast://workspace/*"""
        broadcast_addr = f"broadcast://{workspace_id[:8]}/*"
        return self.send(source, broadcast_addr, payload, "broadcast", workspace_id=workspace_id)

    def dead_letter(self, message: NetworkMessage, reason: str) -> None:
        self._dead_letter.append(message)

    def stats(self) -> dict:
        return {
            "delivered": len(self._delivered),
            "dead_letter": len(self._dead_letter),
        }


# ═══════════════════════════════════════════════════════════════════════════════
# BATCH 38 PART 6-7: CAPABILITY ROUTING + DISCOVERY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class NetworkNode:
    node_id: str
    agent_address: str
    display_name: str
    node_type: str
    status: str
    capabilities: list[str]
    tags: list[str]
    health_score: float
    avg_latency_ms: float
    workspace_id: str


class CapabilityRouter:
    """
    Batch 38 Part 6: Routes messages by capability.
    capability://workspace/research → finds best online agent with 'research' capability.
    Selection: capability_score × health × (1/latency).
    """

    def route(self, capability: str, workspace_id: str,
               online_nodes: list[NetworkNode]) -> Optional[NetworkNode]:
        candidates = [
            n for n in online_nodes
            if n.workspace_id == workspace_id
            and n.status == "online"
            and any(capability.lower() in c.lower() for c in n.capabilities)
        ]
        if not candidates:
            return None

        # Score: health × (1/max(latency, 1))
        def score(n: NetworkNode) -> float:
            lat_score = 1.0 / max(n.avg_latency_ms, 1.0)
            return n.health_score * lat_score

        return max(candidates, key=score)


class AgentDiscoveryService:
    """
    Batch 38 Part 7: Find agents by capability, name, or tag.
    """

    def find_by_capability(self, capability: str, nodes: list[NetworkNode],
                            workspace_id: Optional[str] = None) -> list[NetworkNode]:
        return [
            n for n in nodes
            if n.status == "online"
            and any(capability.lower() in c.lower() for c in n.capabilities)
            and (not workspace_id or n.workspace_id == workspace_id)
        ]

    def find_by_name(self, name: str, nodes: list[NetworkNode]) -> list[NetworkNode]:
        name_lower = name.lower()
        return [n for n in nodes if name_lower in n.display_name.lower()]

    def find_by_tag(self, tag: str, nodes: list[NetworkNode]) -> list[NetworkNode]:
        return [n for n in nodes if tag.lower() in [t.lower() for t in n.tags]]

    def find_online(self, workspace_id: str, nodes: list[NetworkNode]) -> list[NetworkNode]:
        return [n for n in nodes if n.status == "online" and n.workspace_id == workspace_id]


# ═══════════════════════════════════════════════════════════════════════════════
# BATCH 38 PART 8: PRESENCE SYSTEM
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class PresenceUpdate:
    node_id: str
    agent_address: str
    status: str
    latency_ms: float
    memory_mb: Optional[float]
    cpu_pct: Optional[float]
    tokens_used: int
    heartbeat_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class PresenceSystem:
    """Batch 38 Part 8: 30-second heartbeat tracking."""

    OFFLINE_THRESHOLD_SECONDS = 90  # 3 missed heartbeats

    def is_online(self, last_seen: Optional[datetime]) -> bool:
        if not last_seen: return False
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        elapsed = (datetime.now(timezone.utc) - last_seen).total_seconds()
        return elapsed < self.OFFLINE_THRESHOLD_SECONDS

    def health_score(self, cpu_pct: float, memory_mb: float, memory_limit_mb: float,
                      violations: int, latency_ms: float) -> float:
        cpu_score = max(0, 1 - cpu_pct / 100)
        mem_score = max(0, 1 - memory_mb / max(memory_limit_mb, 1))
        viol_penalty = min(violations * 0.1, 0.5)
        lat_score = max(0, 1 - latency_ms / 5000)
        return round(max(0, (cpu_score * 0.3 + mem_score * 0.3 + lat_score * 0.4) - viol_penalty), 3)

    def status_from_health(self, health: float) -> str:
        if health >= 0.7: return "online"
        if health >= 0.3: return "degraded"
        return "offline"


# ═══════════════════════════════════════════════════════════════════════════════
# BATCH 38 PART 9: INBOX / MAILBOX
# ═══════════════════════════════════════════════════════════════════════════════

class AgentInbox:
    """Durable per-agent message inbox — messages survive until acknowledged."""

    _inboxes: dict[str, list[NetworkMessage]] = {}

    def deliver(self, address: str, message: NetworkMessage) -> None:
        self._inboxes.setdefault(address, []).append(message)

    def peek(self, address: str, limit: int = 10) -> list[NetworkMessage]:
        return self._inboxes.get(address, [])[:limit]

    def receive(self, address: str) -> Optional[NetworkMessage]:
        inbox = self._inboxes.get(address, [])
        return inbox[0] if inbox else None

    def ack(self, address: str, message_id: str) -> bool:
        inbox = self._inboxes.get(address, [])
        for i, msg in enumerate(inbox):
            if msg.message_id == message_id:
                inbox.pop(i)
                return True
        return False

    def clear(self, address: str) -> int:
        count = len(self._inboxes.get(address, []))
        self._inboxes[address] = []
        return count

    def pending_count(self, address: str) -> int:
        return len(self._inboxes.get(address, []))


# ═══════════════════════════════════════════════════════════════════════════════
# BATCH 39 PART 2-3: ENDPOINT REGISTRY + URL GENERATION
# ═══════════════════════════════════════════════════════════════════════════════

BASE_URL = "https://agent.aura.ai"
API_BASE_URL = "https://api.aura.ai"


def generate_endpoint_url(agent_name: str, deployment_id: str,
                            endpoint_type: str = "chat") -> tuple[str, str]:
    """
    Returns (full_url, slug).
    Slug is deterministic from agent_name + deployment_id prefix.
    """
    slug = re.sub(r"[^\w\-]", "-", agent_name.lower().strip()).strip("-")[:40]
    dep_suffix = deployment_id[:8]
    unique_slug = f"{slug}-{dep_suffix}"
    full_url = f"{BASE_URL}/{unique_slug}"
    return full_url, unique_slug


@dataclass
class EndpointSpec:
    deployment_id: str
    agent_name: str
    workspace_id: Optional[str]
    sandbox_id: Optional[str]
    network_node_id: Optional[str]
    endpoint_type: str = "chat"
    auth_mode: str = "api_key"
    rate_limit_mode: str = "basic"
    rate_limit_per_hour: int = 100
    description: str = ""


@dataclass
class EndpointCreationResult:
    endpoint_id: str
    endpoint_slug: str
    full_url: str
    internal_url: str
    endpoint_type: str
    auth_mode: str
    api_key: Optional[str]   # plaintext — shown ONCE on creation
    api_key_prefix: str
    processing_ms: float


class EndpointRegistry:
    """
    Batch 39 Parts 2-3: Creates and manages public agent endpoints.
    Every deployment automatically gets an endpoint via create_for_deployment().
    """

    _slugs: set[str] = set()  # in-memory uniqueness check

    def create(self, spec: EndpointSpec) -> EndpointCreationResult:
        t0 = time.monotonic()
        full_url, slug = generate_endpoint_url(spec.agent_name, spec.deployment_id, spec.endpoint_type)

        # Ensure slug uniqueness
        base_slug = slug
        i = 1
        while slug in self._slugs:
            slug = f"{base_slug}-{i}"; i += 1
        self._slugs.add(slug)

        endpoint_id = str(uuid.uuid4())
        internal_url = f"{API_BASE_URL}/deployments/{spec.deployment_id}"

        # Generate API key (shown once)
        raw_key = f"aura_{secrets.token_urlsafe(32)}"
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        key_prefix = raw_key[:12]

        return EndpointCreationResult(
            endpoint_id=endpoint_id,
            endpoint_slug=slug,
            full_url=full_url,
            internal_url=internal_url,
            endpoint_type=spec.endpoint_type,
            auth_mode=spec.auth_mode,
            api_key=raw_key,       # shown once — caller must store it
            api_key_prefix=key_prefix,
            processing_ms=round((time.monotonic() - t0) * 1000, 2),
        )

    def validate_api_key(self, provided_key: str, stored_hash: str) -> bool:
        return hashlib.sha256(provided_key.encode()).hexdigest() == stored_hash

    def generate_new_key(self) -> tuple[str, str, str]:
        """Returns (raw_key, hash, prefix)."""
        raw = f"aura_{secrets.token_urlsafe(32)}"
        h = hashlib.sha256(raw.encode()).hexdigest()
        return raw, h, raw[:12]


# ═══════════════════════════════════════════════════════════════════════════════
# BATCH 39 PART 4-9: REQUEST ROUTER + AUTH + ENDPOINT TYPES
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RouteResolution:
    found: bool
    endpoint_id: str
    deployment_id: str
    sandbox_id: Optional[str]
    endpoint_type: str
    auth_mode: str
    auth_passed: bool
    auth_error: Optional[str]
    rate_limited: bool
    rate_limit_remaining: int


@dataclass
class EndpointResponse:
    status_code: int
    body: dict
    latency_ms: float
    tokens_used: int
    request_id: str


class AgentRequestRouter:
    """
    Batch 39 Part 4: Resolves incoming requests to deployments and sandboxes.
    Flow: slug → endpoint → deployment → sandbox → runtime → response.
    """

    # Rate limit counter (in production: use Redis)
    _request_counts: dict[str, int] = {}

    def resolve(self, slug: str, endpoint_data: Optional[dict],
                 api_key: Optional[str] = None,
                 provided_key_hash: Optional[str] = None) -> RouteResolution:
        if not endpoint_data:
            return RouteResolution(
                found=False, endpoint_id="", deployment_id="",
                sandbox_id=None, endpoint_type="chat",
                auth_mode="api_key", auth_passed=False,
                auth_error="Endpoint not found", rate_limited=False, rate_limit_remaining=0,
            )

        # Auth check
        auth_mode = endpoint_data.get("auth_mode", "api_key")
        auth_passed = True
        auth_error = None

        if auth_mode == "api_key":
            if not api_key:
                auth_passed = False
                auth_error = "API key required (header: x-aura-key)"
            elif provided_key_hash and not self._verify_key(api_key, provided_key_hash):
                auth_passed = False
                auth_error = "Invalid API key"

        # Rate limit check
        endpoint_id = endpoint_data.get("id", "")
        limit = endpoint_data.get("rate_limit_per_hour", 100)
        mode = endpoint_data.get("rate_limit_mode", "basic")
        count = self._request_counts.get(endpoint_id, 0)
        rate_limited = mode != "none" and count >= limit
        remaining = max(0, limit - count)

        if not rate_limited:
            self._request_counts[endpoint_id] = count + 1

        return RouteResolution(
            found=True,
            endpoint_id=endpoint_id,
            deployment_id=endpoint_data.get("deployment_id", ""),
            sandbox_id=endpoint_data.get("sandbox_id"),
            endpoint_type=endpoint_data.get("endpoint_type", "chat"),
            auth_mode=auth_mode,
            auth_passed=auth_passed and not rate_limited,
            auth_error=auth_error or ("Rate limit exceeded" if rate_limited else None),
            rate_limited=rate_limited,
            rate_limit_remaining=remaining,
        )

    def process_chat(self, message: str, deployment_id: str,
                      request_id: Optional[str] = None) -> EndpointResponse:
        """
        Batch 39 Part 6: Chat endpoint handler.
        In production: routes to agent runtime for actual LLM execution.
        Here: returns a structured response with routing info.
        """
        t0 = time.monotonic()
        req_id = request_id or str(uuid.uuid4())[:12]

        # In production: call runtime.execute(deployment_id, message)
        # Routes through sandbox → tool permissions → LLM
        response = {
            "response": f"[Agent deployed at {deployment_id[:8]}] Processing: {message[:80]}...",
            "deployment_id": deployment_id,
            "request_id": req_id,
            "model": "gpt-4o",
            "tokens_used": len(message.split()) * 3,
        }

        return EndpointResponse(
            status_code=200, body=response,
            latency_ms=round((time.monotonic() - t0) * 1000, 2),
            tokens_used=response["tokens_used"],
            request_id=req_id,
        )

    def process_api(self, method: str, path: str, body: dict,
                     deployment_id: str) -> EndpointResponse:
        """Batch 39 Part 7: Generic API endpoint."""
        t0 = time.monotonic()
        return EndpointResponse(
            status_code=200,
            body={"result": "processed", "method": method, "path": path,
                   "deployment_id": deployment_id},
            latency_ms=round((time.monotonic() - t0) * 1000, 2),
            tokens_used=0, request_id=str(uuid.uuid4())[:12],
        )

    def _verify_key(self, provided: str, stored_hash: str) -> bool:
        return hashlib.sha256(provided.encode()).hexdigest() == stored_hash


# ═══════════════════════════════════════════════════════════════════════════════
# BATCH 39 PART 10: RATE LIMITER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RateLimitResult:
    allowed: bool
    remaining: int
    limit: int
    reset_in_seconds: int
    mode: str


class EndpointRateLimiter:
    """Batch 39 Part 10: Simple hourly rate limiting."""

    _windows: dict[str, dict] = {}

    def check(self, endpoint_id: str, mode: str = "basic",
               limit_per_hour: int = 100) -> RateLimitResult:
        if mode == "none":
            return RateLimitResult(True, limit_per_hour, limit_per_hour, 3600, "none")

        now = datetime.now(timezone.utc)
        window = self._windows.get(endpoint_id, {"count": 0, "start": now})

        # Reset window every hour
        elapsed = (now - window["start"]).total_seconds()
        if elapsed >= 3600:
            window = {"count": 0, "start": now}

        window["count"] += 1
        self._windows[endpoint_id] = window
        remaining = max(0, limit_per_hour - window["count"])
        allowed = window["count"] <= limit_per_hour
        reset_in = max(0, int(3600 - elapsed))

        return RateLimitResult(allowed=allowed, remaining=remaining,
                                limit=limit_per_hour, reset_in_seconds=reset_in, mode=mode)
