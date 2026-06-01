"""
Batch 43: Global Agent Gateway API

POST /gateway/request               Process request through gateway
POST /gateway/routes                Create gateway route
GET  /gateway/routes                List routes
GET  /gateway/routes/{id}           Get route detail
PATCH /gateway/routes/{id}          Update route
GET  /gateway/traffic               Traffic analytics
GET  /gateway/health                Gateway health summary
GET  /gateway/regions               Available regions with health
GET  /gateway/failovers             Recent failover events
GET  /gateway/cache                 Cache statistics
POST /gateway/routes/{id}/disable   Disable a route
POST /gateway/routes/{id}/enable    Enable a route
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.gateway.models import GatewayRoute, GatewayRequest, GatewayRateLimit
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/gateway", tags=["Global Agent Gateway"])

from src.services.gateway.gateway_engine import GlobalGateway, LB_POLICIES, GATEWAY_HOSTNAMES

_gateway = GlobalGateway()


class GatewayRequestBody(BaseModel):
    hostname: str = Field("agent.aura.ai")
    path: str = Field("/")
    method: str = Field("POST", pattern="^(GET|POST|PUT|DELETE|PATCH)$")
    body: dict = Field(default_factory=dict)
    source_ip: Optional[str] = None


class CreateRouteBody(BaseModel):
    deployment_id: uuid.UUID
    workspace_id: Optional[str] = None
    endpoint_id: Optional[uuid.UUID] = None
    hostname: str = Field("agent.aura.ai")
    path_prefix: str = "/"
    slug: Optional[str] = None
    endpoint_type: str = "chat"
    auth_mode: str = "api_key"
    lb_policy: str = Field("latency", pattern="^(round_robin|latency|least_load|region_affinity|compliance)$")
    preferred_region: Optional[str] = None
    failover_enabled: bool = True
    cache_enabled: bool = False
    cache_ttl_seconds: int = 0
    rate_limit_rpm: int = 60
    rate_limit_rph: int = 1000
    rate_limit_burst: int = 20


class UpdateRouteBody(BaseModel):
    status: Optional[str] = None
    lb_policy: Optional[str] = None
    cache_enabled: Optional[bool] = None
    cache_ttl_seconds: Optional[int] = None
    preferred_region: Optional[str] = None


@router.post("/request")
async def process_request(
    body: GatewayRequestBody,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
    x_aura_key: Optional[str] = Header(None),
) -> dict:
    """Process any request through the Global Gateway."""
    slug = body.path.strip("/").split("/")[0] if body.path != "/" else ""

    # Look up route from DB
    route_data = None
    if slug:
        route_row = (await session.execute(
            select(GatewayRoute).where(GatewayRoute.slug == slug,
                                        GatewayRoute.status == "active")
        )).scalar_one_or_none()
        if route_row:
            route_data = {
                "route_id": route_row.route_id, "slug": route_row.slug,
                "deployment_id": str(route_row.deployment_id) if route_row.deployment_id else None,
                "endpoint_type": route_row.endpoint_type, "auth_mode": route_row.auth_mode,
                "lb_policy": route_row.lb_policy, "preferred_region": route_row.preferred_region,
                "failover_enabled": route_row.failover_enabled,
                "cache_enabled": route_row.cache_enabled,
                "cache_ttl_seconds": route_row.cache_ttl_seconds,
                "workspace_id": route_row.workspace_id, "status": route_row.status,
            }

    # Also check endpoint registry if not found in gateway routes
    if not route_data and slug:
        from src.modules.network.models import AgentEndpoint
        ep = (await session.execute(
            select(AgentEndpoint).where(AgentEndpoint.endpoint_slug == slug,
                                         AgentEndpoint.status == "active")
        )).scalar_one_or_none()
        if ep:
            route_data = {
                "route_id": f"ep-{str(ep.id)[:8]}", "slug": ep.endpoint_slug,
                "deployment_id": str(ep.deployment_id),
                "endpoint_type": ep.endpoint_type, "auth_mode": ep.auth_mode,
                "lb_policy": "latency", "preferred_region": None,
                "failover_enabled": True, "cache_enabled": False, "cache_ttl_seconds": 0,
                "workspace_id": ep.workspace_id, "status": "active",
                "rate_limit_per_hour": ep.rate_limit_per_hour,
            }

    source_ip = body.source_ip or (request.client.host if request.client else None)
    gw_response = _gateway.handle(
        hostname=body.hostname, path=body.path, method=body.method,
        body=body.body, api_key=x_aura_key, source_ip=source_ip,
        route_data=route_data,
    )

    # Log request
    route_id = gw_response.route_id or (route_data.get("route_id") if route_data else None)
    session.add(GatewayRequest(
        request_id=gw_response.request_id,
        route_id=route_id,
        deployment_id=uuid.UUID(route_data["deployment_id"]) if route_data and route_data.get("deployment_id") else None,
        region_used=gw_response.region_used, method=body.method, path=body.path,
        status_code=gw_response.status_code, latency_ms=gw_response.latency_ms,
        source_ip=source_ip, auth_mode=gw_response.auth_mode,
        auth_passed=gw_response.status_code not in (401, 403),
        cache_hit=gw_response.cache_hit, failover_used=gw_response.failover_used,
        lb_decision=gw_response.lb_decision[:32] if gw_response.lb_decision else None,
        tokens_used=gw_response.tokens_used,
    ))

    # Update route stats
    if route_id:
        route_row2 = (await session.execute(
            select(GatewayRoute).where(GatewayRoute.route_id == route_id)
        )).scalar_one_or_none()
        if route_row2:
            route_row2.total_requests += 1
            if gw_response.status_code >= 400:
                route_row2.total_errors += 1
            if route_row2.avg_latency_ms:
                route_row2.avg_latency_ms = round(
                    (route_row2.avg_latency_ms + gw_response.latency_ms) / 2, 1
                )
            else:
                route_row2.avg_latency_ms = gw_response.latency_ms

    await session.commit()

    if gw_response.status_code != 200:
        raise HTTPException(status_code=gw_response.status_code, detail=gw_response.body)

    return {**gw_response.body, "_gateway": {
        "request_id": gw_response.request_id, "region": gw_response.region_used,
        "latency_ms": gw_response.latency_ms, "cache_hit": gw_response.cache_hit,
    }}


@router.post("/routes", status_code=status.HTTP_201_CREATED)
async def create_route(
    body: CreateRouteBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    import re
    route_id = str(uuid.uuid4())[:12]

    # Get slug from deployment endpoint if not provided
    slug = body.slug
    if not slug:
        from src.modules.hosting.models import AgentDeployment
        dep = await session.get(AgentDeployment, body.deployment_id)
        if dep:
            slug = dep.deployment_slug

    route = GatewayRoute(
        route_id=route_id, workspace_id=body.workspace_id,
        deployment_id=body.deployment_id, endpoint_id=body.endpoint_id,
        hostname=body.hostname, path_prefix=body.path_prefix, slug=slug,
        endpoint_type=body.endpoint_type, auth_mode=body.auth_mode,
        status="active", lb_policy=body.lb_policy,
        preferred_region=body.preferred_region,
        failover_enabled=body.failover_enabled,
        cache_enabled=body.cache_enabled, cache_ttl_seconds=body.cache_ttl_seconds,
    )
    session.add(route)
    await session.flush()

    session.add(GatewayRateLimit(
        route_id=route_id, scope="route",
        requests_per_minute=body.rate_limit_rpm,
        requests_per_hour=body.rate_limit_rph,
        burst_limit=body.rate_limit_burst,
    ))
    await session.commit()
    logger.info("Gateway route created", route_id=route_id, slug=slug, dep=str(body.deployment_id))
    return {
        "route_id": route_id, "slug": slug, "hostname": body.hostname,
        "public_url": f"https://{body.hostname}/{slug}",
        "lb_policy": body.lb_policy, "auth_mode": body.auth_mode,
        "status": "active",
    }


@router.get("/routes")
async def list_routes(
    workspace_id: Optional[str] = Query(None),
    status_filter: str = Query("active"),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(GatewayRoute).where(GatewayRoute.status == status_filter).limit(limit)
    if workspace_id: stmt = stmt.where(GatewayRoute.workspace_id == workspace_id)
    rows = (await session.execute(stmt.order_by(GatewayRoute.created_at.desc()))).scalars().all()
    return [{"route_id": r.route_id, "slug": r.slug, "hostname": r.hostname,
              "public_url": f"https://{r.hostname}/{r.slug}",
              "lb_policy": r.lb_policy, "auth_mode": r.auth_mode, "status": r.status,
              "total_requests": r.total_requests, "total_errors": r.total_errors,
              "avg_latency_ms": r.avg_latency_ms, "created_at": r.created_at.isoformat()}
             for r in rows]


@router.patch("/routes/{route_id}")
async def update_route(
    route_id: str,
    body: UpdateRouteBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    row = (await session.execute(
        select(GatewayRoute).where(GatewayRoute.route_id == route_id)
    )).scalar_one_or_none()
    if not row: raise HTTPException(status_code=404, detail="Route not found")
    if body.status: row.status = body.status
    if body.lb_policy: row.lb_policy = body.lb_policy
    if body.cache_enabled is not None: row.cache_enabled = body.cache_enabled
    if body.cache_ttl_seconds is not None: row.cache_ttl_seconds = body.cache_ttl_seconds
    if body.preferred_region is not None: row.preferred_region = body.preferred_region
    row.updated_at = datetime.now(timezone.utc)
    await session.commit()
    return {"route_id": route_id, "status": row.status, "lb_policy": row.lb_policy}


@router.get("/traffic")
async def get_traffic(
    hours: int = Query(24, ge=1, le=168),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    total = (await session.execute(
        select(func.count(GatewayRequest.id))
    )).scalar() or 0
    errors = (await session.execute(
        select(func.count(GatewayRequest.id)).where(GatewayRequest.status_code >= 400)
    )).scalar() or 0
    cache_hits = (await session.execute(
        select(func.count(GatewayRequest.id)).where(GatewayRequest.cache_hit == True)
    )).scalar() or 0
    failovers = (await session.execute(
        select(func.count(GatewayRequest.id)).where(GatewayRequest.failover_used == True)
    )).scalar() or 0
    avg_lat = (await session.execute(
        select(func.avg(GatewayRequest.latency_ms))
    )).scalar() or 0

    by_region = (await session.execute(
        select(GatewayRequest.region_used, func.count(GatewayRequest.id))
        .group_by(GatewayRequest.region_used)
    )).all()

    return {
        "total_requests": total, "total_errors": errors,
        "error_rate_pct": round(errors / max(total, 1) * 100, 1),
        "cache_hits": cache_hits, "cache_hit_rate_pct": round(cache_hits / max(total, 1) * 100, 1),
        "failovers": failovers, "avg_latency_ms": round(float(avg_lat), 1),
        "by_region": {region: count for region, count in by_region if region},
        "gateway_stats": _gateway.cache_stats(),
    }


@router.get("/health")
async def get_health(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    total_routes = (await session.execute(
        select(func.count(GatewayRoute.id)).where(GatewayRoute.status == "active")
    )).scalar() or 0
    total_requests = (await session.execute(
        select(func.count(GatewayRequest.id))
    )).scalar() or 0
    return {
        "status": "operational", "active_routes": total_routes,
        "total_requests_processed": total_requests,
        "supported_hostnames": list(GATEWAY_HOSTNAMES.keys()),
        "lb_policies": list(LB_POLICIES.keys()),
        "features": ["auth", "rate_limiting", "caching", "failover", "load_balancing",
                     "region_routing", "ssl"],
        "cache": _gateway.cache_stats(),
    }


@router.get("/regions")
async def get_regions(current_user: User = Depends(get_current_active_user)) -> list[dict]:
    from src.services.fabric.control_plane import GLOBAL_REGIONS
    return [{"name": r["name"], "display": r["display"], "geography": r["geography"],
              "gpu": r["gpu"], "edge": r["edge"], "status": "active",
              "latency_ms": r["latency_ms"], "cost_multiplier": r["cost"]}
             for r in GLOBAL_REGIONS]
