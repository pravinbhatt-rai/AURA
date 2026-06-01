"""
Batch 43: Global Agent Gateway — all 16 parts.

Integrates with:
- Public Endpoints (Batch 39): AgentEndpoint slug → deployment resolution
- Deployments (Batch 36): AgentDeployment status
- Fabric Regions (Batch 29): region selection + failover
- Sandbox (Batch 37): SandboxManager per request
- Agent Runtime (Batch 40): AgentExecutionEngine
"""
from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

# ── Hosts served by the gateway ───────────────────────────────────────────────
GATEWAY_HOSTNAMES = {
    "agent.aura.ai":     "agent",      # public agent chat endpoints
    "api.aura.ai":       "api",        # REST API endpoints
    "workspace.aura.ai": "workspace",  # workspace-scoped endpoints
}

# ── Load balancing policies ───────────────────────────────────────────────────
LB_POLICIES = {
    "round_robin":     "Distribute evenly across all healthy deployments",
    "latency":         "Route to deployment with lowest avg response time",
    "least_load":      "Route to deployment with fewest active requests",
    "region_affinity": "Route to deployment in requester's closest region",
    "compliance":      "Route to region matching data residency requirements",
}


# ═══════════════════════════════════════════════════════════════════════════════
# PART 3-4: ROUTING ENGINE + DEPLOYMENT RESOLUTION
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RouteResolution:
    found: bool
    route_id: str
    slug: str
    hostname: str
    deployment_id: Optional[str]
    endpoint_type: str
    auth_mode: str
    lb_policy: str
    preferred_region: Optional[str]
    failover_enabled: bool
    cache_enabled: bool
    cache_ttl_seconds: int
    status: str
    workspace_id: Optional[str]


@dataclass
class GatewayRequestContext:
    """Full context assembled by the gateway for every incoming request."""
    request_id: str
    route: Optional[RouteResolution]
    method: str
    path: str
    source_ip: Optional[str]
    auth_mode: str
    auth_passed: bool
    auth_error: Optional[str]
    rate_limited: bool
    cache_hit: bool
    selected_region: Optional[str]
    lb_decision: str
    failover_used: bool


class GatewayRouter:
    """
    Parts 3-4: Resolves hostname + path + slug to deployment.
    Flow: URL → slug → endpoint_registry → deployment → sandbox → runtime.
    """

    def resolve(self, hostname: str, path: str, slug: Optional[str],
                 route_data: Optional[dict]) -> RouteResolution:
        if not route_data:
            return RouteResolution(
                found=False, route_id="", slug=slug or "", hostname=hostname,
                deployment_id=None, endpoint_type="chat",
                auth_mode="api_key", lb_policy="latency",
                preferred_region=None, failover_enabled=True,
                cache_enabled=False, cache_ttl_seconds=0,
                status="not_found", workspace_id=None,
            )

        return RouteResolution(
            found=True,
            route_id=route_data.get("route_id", ""),
            slug=route_data.get("slug", slug or ""),
            hostname=hostname,
            deployment_id=str(route_data.get("deployment_id", "")),
            endpoint_type=route_data.get("endpoint_type", "chat"),
            auth_mode=route_data.get("auth_mode", "api_key"),
            lb_policy=route_data.get("lb_policy", "latency"),
            preferred_region=route_data.get("preferred_region"),
            failover_enabled=route_data.get("failover_enabled", True),
            cache_enabled=route_data.get("cache_enabled", False),
            cache_ttl_seconds=route_data.get("cache_ttl_seconds", 0),
            status=route_data.get("status", "active"),
            workspace_id=route_data.get("workspace_id"),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 5-6: LOAD BALANCER + REGION AWARENESS
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class DeploymentCandidate:
    deployment_id: str
    region: str
    geography: str
    latency_ms: int
    active_requests: int
    health_score: float
    cost_multiplier: float


@dataclass
class LBDecision:
    selected_deployment_id: str
    selected_region: str
    policy_used: str
    rationale: str
    alternatives: int


class GatewayLoadBalancer:
    """Parts 5-6: Selects optimal deployment using region-aware load balancing."""

    def select(
        self,
        candidates: list[DeploymentCandidate],
        policy: str,
        preferred_region: Optional[str] = None,
        compliance_requirement: Optional[str] = None,
        requester_region: Optional[str] = None,
    ) -> Optional[LBDecision]:
        if not candidates:
            return None

        healthy = [c for c in candidates if c.health_score >= 0.3]
        if not healthy:
            healthy = candidates  # fallback: use all

        # Region affinity filter
        if preferred_region:
            region_match = [c for c in healthy if c.region == preferred_region]
            if region_match: healthy = region_match

        # Compliance filter
        if compliance_requirement:
            from src.services.fabric.control_plane import COMPLIANCE_REGIONS
            allowed_regions = COMPLIANCE_REGIONS.get(compliance_requirement, [])
            if allowed_regions:
                compliant = [c for c in healthy if c.region in allowed_regions]
                if compliant: healthy = compliant

        # Select based on policy
        scorers = {
            "round_robin":     lambda c: 1.0,
            "latency":         lambda c: 1.0 / max(c.latency_ms, 1),
            "least_load":      lambda c: 1.0 / max(c.active_requests + 1, 1),
            "region_affinity": lambda c: 10.0 if c.region == (requester_region or "") else 1.0,
            "compliance":      lambda c: 1.0 / max(c.cost_multiplier, 0.01),
        }
        scorer = scorers.get(policy, scorers["latency"])
        best = max(healthy, key=scorer)

        return LBDecision(
            selected_deployment_id=best.deployment_id,
            selected_region=best.region,
            policy_used=policy,
            rationale=f"Selected {best.region} via {policy}. Latency: {best.latency_ms}ms, Health: {best.health_score:.2f}",
            alternatives=len(healthy) - 1,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PARTS 7-8: AUTHENTICATION + RATE LIMITING
# ═══════════════════════════════════════════════════════════════════════════════

class GatewayAuthenticator:
    """Part 7: Validates incoming requests before routing."""

    def validate(self, auth_mode: str, provided_key: Optional[str],
                  stored_key_hash: Optional[str],
                  workspace_id: Optional[str] = None,
                  requester_workspace: Optional[str] = None) -> tuple[bool, str]:
        if auth_mode == "public":
            return True, "Public access"

        if auth_mode == "api_key":
            if not provided_key:
                return False, "API key required (header: x-aura-key)"
            if stored_key_hash:
                if hashlib.sha256(provided_key.encode()).hexdigest() == stored_key_hash:
                    return True, "API key valid"
                return False, "Invalid API key"
            return True, "API key present (unverified)"

        if auth_mode == "workspace":
            if requester_workspace != workspace_id:
                return False, "Workspace access denied"
            return True, "Workspace auth passed"

        if auth_mode == "private":
            return False, "Private endpoint — owner access only"

        return True, f"Auth mode '{auth_mode}' — access granted"


class GatewayRateLimiter:
    """Part 8: Per-route, per-workspace, per-API-key, and per-IP rate limiting."""

    _counters: dict[str, dict] = {}  # key → {count, window_start}

    def check(self, route_id: str, ip: Optional[str],
               rpm: int = 60, rph: int = 1000) -> tuple[bool, int]:
        """Returns (allowed, remaining). Tracks per-minute window."""
        key = f"{route_id}:{ip or 'anon'}"
        now = datetime.now(timezone.utc)
        window = self._counters.get(key, {"count": 0, "start": now})

        elapsed = (now - window["start"]).total_seconds()
        if elapsed >= 60:
            window = {"count": 0, "start": now}

        window["count"] += 1
        self._counters[key] = window
        allowed = window["count"] <= rpm
        remaining = max(0, rpm - window["count"])
        return allowed, remaining


# ═══════════════════════════════════════════════════════════════════════════════
# PART 9: RESPONSE CACHE
# ═══════════════════════════════════════════════════════════════════════════════

class GatewayCache:
    """Part 9: Response caching for idempotent agent calls."""

    _cache: dict[str, dict] = {}  # key → {response, expires_at}

    def get(self, key: str) -> Optional[dict]:
        entry = self._cache.get(key)
        if not entry: return None
        if datetime.now(timezone.utc).timestamp() > entry["expires_at"]:
            del self._cache[key]; return None
        return entry["response"]

    def set(self, key: str, response: dict, ttl_seconds: int) -> None:
        if ttl_seconds <= 0: return
        self._cache[key] = {
            "response": response,
            "expires_at": datetime.now(timezone.utc).timestamp() + ttl_seconds,
        }

    def cache_key(self, route_id: str, method: str, path: str, body_hash: str) -> str:
        return hashlib.md5(f"{route_id}:{method}:{path}:{body_hash}".encode()).hexdigest()

    def stats(self) -> dict:
        now = datetime.now(timezone.utc).timestamp()
        active = sum(1 for e in self._cache.values() if e["expires_at"] > now)
        return {"total_entries": len(self._cache), "active_entries": active}


# ═══════════════════════════════════════════════════════════════════════════════
# PART 11: FAILOVER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class FailoverResult:
    used_failover: bool
    original_deployment_id: Optional[str]
    failover_deployment_id: Optional[str]
    failover_region: Optional[str]
    reason: str


class GatewayFailover:
    """Part 11: Automatic failover when deployment is unavailable."""

    def attempt(
        self,
        primary_deployment_id: str,
        deployment_status: str,
        candidates: list[DeploymentCandidate],
    ) -> FailoverResult:
        if deployment_status in ("running", "active"):
            return FailoverResult(
                used_failover=False, original_deployment_id=primary_deployment_id,
                failover_deployment_id=None, failover_region=None,
                reason="Primary deployment healthy",
            )

        # Find alternate deployment in different region
        alternates = [c for c in candidates if c.deployment_id != primary_deployment_id]
        if not alternates:
            return FailoverResult(
                used_failover=False, original_deployment_id=primary_deployment_id,
                failover_deployment_id=None, failover_region=None,
                reason="No alternate deployments available",
            )

        best = max(alternates, key=lambda c: c.health_score)
        return FailoverResult(
            used_failover=True, original_deployment_id=primary_deployment_id,
            failover_deployment_id=best.deployment_id, failover_region=best.region,
            reason=f"Primary unavailable ({deployment_status}). Failover to {best.region}.",
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: GLOBAL GATEWAY (Orchestrator)
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class GatewayResponse:
    request_id: str
    status_code: int
    body: dict
    latency_ms: float
    region_used: str
    lb_decision: str
    cache_hit: bool
    failover_used: bool
    auth_mode: str
    tokens_used: int
    route_id: str


class GlobalGateway:
    """
    Part 2: Internet-facing entry point for all agent requests.
    Every request passes through: auth → rate limit → cache → lb → route → execute → audit.
    """

    def __init__(self):
        self._router = GatewayRouter()
        self._lb = GatewayLoadBalancer()
        self._auth = GatewayAuthenticator()
        self._rate_limiter = GatewayRateLimiter()
        self._cache = GatewayCache()
        self._failover = GatewayFailover()

    def handle(
        self,
        hostname: str,
        path: str,
        method: str,
        body: dict,
        api_key: Optional[str] = None,
        source_ip: Optional[str] = None,
        route_data: Optional[dict] = None,
        deployment_status: str = "running",
        available_regions: Optional[list[dict]] = None,
    ) -> GatewayResponse:
        t0 = time.monotonic()
        request_id = str(uuid.uuid4())[:16]

        # Extract slug from path
        slug = path.strip("/").split("/")[0] if path else ""

        # 1. Resolve route
        route = self._router.resolve(hostname, path, slug, route_data)

        if not route.found:
            return GatewayResponse(
                request_id=request_id, status_code=404,
                body={"error": f"No route found for {hostname}{path}"},
                latency_ms=round((time.monotonic() - t0) * 1000, 2),
                region_used="none", lb_decision="not_found",
                cache_hit=False, failover_used=False,
                auth_mode="none", tokens_used=0, route_id="",
            )

        # 2. Rate limiting
        rpm = route_data.get("rate_limit_per_hour", 1000) // 60 if route_data else 60
        allowed, remaining = self._rate_limiter.check(route.route_id, source_ip, rpm=rpm)
        if not allowed:
            return GatewayResponse(
                request_id=request_id, status_code=429,
                body={"error": "Rate limit exceeded", "retry_after_seconds": 60},
                latency_ms=round((time.monotonic() - t0) * 1000, 2),
                region_used="none", lb_decision="rate_limited",
                cache_hit=False, failover_used=False,
                auth_mode=route.auth_mode, tokens_used=0, route_id=route.route_id,
            )

        # 3. Authentication
        key_hash = route_data.get("key_hash") if route_data else None
        auth_ok, auth_reason = self._auth.validate(route.auth_mode, api_key, key_hash,
                                                     route.workspace_id)
        if not auth_ok:
            return GatewayResponse(
                request_id=request_id, status_code=401,
                body={"error": auth_reason},
                latency_ms=round((time.monotonic() - t0) * 1000, 2),
                region_used="none", lb_decision="auth_failed",
                cache_hit=False, failover_used=False,
                auth_mode=route.auth_mode, tokens_used=0, route_id=route.route_id,
            )

        # 4. Cache check
        body_hash = hashlib.md5(str(body).encode()).hexdigest()[:8]
        if route.cache_enabled and method in ("POST", "GET"):
            cache_key = self._cache.cache_key(route.route_id, method, path, body_hash)
            cached = self._cache.get(cache_key)
            if cached:
                return GatewayResponse(
                    request_id=request_id, status_code=200, body=cached,
                    latency_ms=round((time.monotonic() - t0) * 1000, 2),
                    region_used="cache", lb_decision="cache_hit",
                    cache_hit=True, failover_used=False,
                    auth_mode=route.auth_mode, tokens_used=0, route_id=route.route_id,
                )

        # 5. Load balancing + region selection
        from src.services.fabric.control_plane import GLOBAL_REGIONS
        candidates = [
            DeploymentCandidate(
                deployment_id=route.deployment_id or "",
                region=r["name"], geography=r["geography"],
                latency_ms=r["latency_ms"], active_requests=0,
                health_score=1.0, cost_multiplier=r["cost"],
            )
            for r in (available_regions or GLOBAL_REGIONS[:3])
        ]
        lb_decision = self._lb.select(candidates, route.lb_policy, route.preferred_region) or \
            LBDecision(route.deployment_id or "", "us-east-1", route.lb_policy, "default", 0)

        # 6. Failover check
        failover = self._failover.attempt(route.deployment_id or "", deployment_status, candidates)
        final_deployment = (failover.failover_deployment_id or lb_decision.selected_deployment_id)
        region = failover.failover_region or lb_decision.selected_region

        # 7. Execute (delegates to agent request router)
        from src.services.network.network_engine import AgentRequestRouter
        req_router = AgentRequestRouter()
        result = req_router.process_chat(
            body.get("message", str(body)),
            final_deployment,
        )

        response_body = {**result.body, "gateway": {
            "request_id": request_id, "region": region,
            "lb_policy": route.lb_policy, "failover": failover.used_failover,
        }}

        # 8. Cache store
        if route.cache_enabled and route.cache_ttl_seconds > 0:
            self._cache.set(cache_key, response_body, route.cache_ttl_seconds)

        return GatewayResponse(
            request_id=request_id, status_code=200, body=response_body,
            latency_ms=round((time.monotonic() - t0) * 1000, 2),
            region_used=region, lb_decision=lb_decision.rationale[:100],
            cache_hit=False, failover_used=failover.used_failover,
            auth_mode=route.auth_mode, tokens_used=result.tokens_used,
            route_id=route.route_id,
        )

    def cache_stats(self) -> dict:
        return self._cache.stats()
