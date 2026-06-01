"""
Batch 38 + 39 API — Agent Networking + Public Endpoints

=== Batch 38: Networking ===
POST /network/send              Send direct message between agents
POST /network/broadcast         Broadcast to all agents in workspace
GET  /network/nodes             List active network nodes
GET  /network/nodes/{addr}      Get node by address
POST /network/nodes             Register a node (called by deployment engine)
GET  /network/messages          Message log
GET  /network/discover          Discover agents by capability/name/tag
GET  /network/graph             Network topology graph
GET  /network/health            Mesh health summary
POST /network/heartbeat         Agent heartbeat (presence update)

=== Batch 39: Endpoints ===
POST /endpoints                 Create public endpoint for deployment
GET  /endpoints                 List endpoints
GET  /endpoints/{id}            Get endpoint detail
PATCH /endpoints/{id}           Update endpoint settings
DELETE /endpoints/{id}          Delete endpoint
POST /endpoints/{id}/apikey     Generate new API key
DELETE /endpoints/{id}/apikey/{key_id}  Revoke key
GET  /endpoints/{id}/requests   Request log
POST /endpoints/{slug}/chat     Chat with deployed agent (public)
POST /endpoints/{slug}/invoke   Generic invocation
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.network.models import (
    AgentNetworkNode, AgentNetworkMessage, AgentNetworkPresence,
    AgentEndpoint, EndpointRequest, EndpointApiKey,
)
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

network_router = APIRouter(prefix="/network", tags=["Agent Networking"])
endpoints_router = APIRouter(prefix="/endpoints", tags=["Public Agent Endpoints"])

# ── Singletons ────────────────────────────────────────────────────────────────
from src.services.network.network_engine import (
    AgentMessageBus, CapabilityRouter, AgentDiscoveryService,
    PresenceSystem, AgentInbox, EndpointRegistry, AgentRequestRouter,
    EndpointRateLimiter, EndpointSpec,
    generate_agent_address, parse_address,
)

_bus = AgentMessageBus()
_capability_router = CapabilityRouter()
_discovery = AgentDiscoveryService()
_presence = PresenceSystem()
_inbox = AgentInbox()
_endpoint_registry = EndpointRegistry()
_request_router = AgentRequestRouter()
_rate_limiter = EndpointRateLimiter()


# ════════════════════════════════════════════════════════════════════════════════
# BATCH 38: NETWORK ROUTES
# ════════════════════════════════════════════════════════════════════════════════

class SendMessageBody(BaseModel):
    source: str = Field(..., description="agent://workspace/name")
    destination: str = Field(..., description="agent://workspace/name or capability://workspace/cap")
    payload: dict = Field(default_factory=dict)
    message_type: str = Field("direct", pattern="^(direct|request|response|event)$")
    reply_to: Optional[str] = None
    workspace_id: Optional[str] = None


class BroadcastBody(BaseModel):
    source: str
    workspace_id: str
    payload: dict
    event_type: str = "event"


class RegisterNodeBody(BaseModel):
    deployment_id: Optional[uuid.UUID] = None
    workspace_id: Optional[str] = None
    sandbox_id: Optional[uuid.UUID] = None
    agent_name: str
    node_type: str = "agent"
    capabilities: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class HeartbeatBody(BaseModel):
    agent_address: str
    status: str = "online"
    latency_ms: float = 0.0
    memory_mb: Optional[float] = None
    cpu_pct: Optional[float] = None
    tokens_used: int = 0


@network_router.post("/send", status_code=status.HTTP_201_CREATED)
async def send_message(
    body: SendMessageBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    # Resolve capability routing if destination uses capability://
    destination = body.destination
    if destination.startswith("capability://"):
        cap_name = parse_address(destination)["name"]
        ws = body.workspace_id or parse_address(body.source)["workspace"]
        # Find best matching node
        online_nodes = (await session.execute(
            select(AgentNetworkNode).where(
                AgentNetworkNode.workspace_id == ws,
                AgentNetworkNode.status == "online"
            )
        )).scalars().all()
        from src.services.network.network_engine import NetworkNode
        node_specs = [
            NetworkNode(str(n.id), n.agent_address, n.display_name or n.agent_address,
                        n.node_type, n.status, n.capabilities or [], n.tags or [],
                        n.health_score, n.avg_latency_ms or 100.0, n.workspace_id or ws)
            for n in online_nodes
        ]
        best = _capability_router.route(cap_name, ws, node_specs)
        if best:
            destination = best.agent_address
        else:
            raise HTTPException(status_code=404,
                                detail=f"No online agent found for capability: {cap_name}")

    result = _bus.send(
        source=body.source, destination=destination,
        payload=body.payload, message_type=body.message_type,
        reply_to=body.reply_to, workspace_id=body.workspace_id,
    )

    if result.delivery_status == "failed":
        raise HTTPException(status_code=422, detail=result.error)

    # Persist message log
    session.add(AgentNetworkMessage(
        message_id=result.message_id,
        source_address=body.source, destination_address=destination,
        message_type=body.message_type, payload=body.payload,
        correlation_id=result.message_id,
        delivery_status="sent", latency_ms=int(result.latency_ms),
        workspace_id=body.workspace_id,
        delivered_at=datetime.now(timezone.utc),
    ))
    await session.commit()

    return {
        "message_id": result.message_id, "delivery_status": result.delivery_status,
        "destination": destination, "latency_ms": result.latency_ms,
    }


@network_router.post("/broadcast")
async def broadcast_message(
    body: BroadcastBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    result = _bus.broadcast(body.source, body.workspace_id, body.payload, body.event_type)
    session.add(AgentNetworkMessage(
        message_id=result.message_id,
        source_address=body.source,
        destination_address=f"broadcast://{body.workspace_id[:8]}/*",
        message_type="broadcast", payload=body.payload,
        correlation_id=result.message_id, delivery_status="sent",
        workspace_id=body.workspace_id, delivered_at=datetime.now(timezone.utc),
    ))
    await session.commit()
    return {"message_id": result.message_id, "broadcast_to": f"broadcast://{body.workspace_id[:8]}/*",
            "latency_ms": result.latency_ms}


@network_router.post("/nodes", status_code=status.HTTP_201_CREATED)
async def register_node(
    body: RegisterNodeBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    ws = body.workspace_id or str(current_user.id)[:8]
    address = generate_agent_address(ws, body.agent_name)

    # Check for existing node with same address
    existing = (await session.execute(
        select(AgentNetworkNode).where(AgentNetworkNode.agent_address == address)
    )).scalar_one_or_none()
    if existing:
        existing.status = "online"
        existing.last_seen = datetime.now(timezone.utc)
        existing.capabilities = body.capabilities
        existing.updated_at = datetime.now(timezone.utc)
        await session.commit()
        return {"node_id": str(existing.id), "agent_address": address, "status": "online"}

    node = AgentNetworkNode(
        workspace_id=ws,
        deployment_id=body.deployment_id,
        sandbox_id=body.sandbox_id,
        agent_address=address,
        display_name=body.agent_name,
        node_type=body.node_type,
        status="online",
        capabilities=body.capabilities,
        tags=body.tags,
        health_score=1.0,
        last_seen=datetime.now(timezone.utc),
    )
    session.add(node)
    await session.flush()

    session.add(AgentNetworkPresence(
        node_id=node.id, agent_address=address,
        status="online", latency_ms=0.0,
    ))
    await session.commit()

    logger.info("Network node registered", address=address, type=body.node_type)
    return {"node_id": str(node.id), "agent_address": address, "status": "online"}


@network_router.get("/nodes")
async def list_nodes(
    workspace_id: Optional[str] = Query(None),
    status_filter: str = Query("online"),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(AgentNetworkNode).order_by(AgentNetworkNode.health_score.desc()).limit(limit)
    if workspace_id:
        stmt = stmt.where(AgentNetworkNode.workspace_id == workspace_id)
    if status_filter:
        stmt = stmt.where(AgentNetworkNode.status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()
    return [_node_to_dict(n) for n in rows]


@network_router.post("/heartbeat")
async def heartbeat(
    body: HeartbeatBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    node = (await session.execute(
        select(AgentNetworkNode).where(AgentNetworkNode.agent_address == body.agent_address)
    )).scalar_one_or_none()

    health = _presence.health_score(
        body.cpu_pct or 0, body.memory_mb or 0, 512, 0, body.latency_ms
    )
    node_status = _presence.status_from_health(health)

    if node:
        node.status = node_status
        node.health_score = health
        node.avg_latency_ms = body.latency_ms
        node.last_seen = datetime.now(timezone.utc)
        node.updated_at = datetime.now(timezone.utc)
        session.add(AgentNetworkPresence(
            node_id=node.id, agent_address=body.agent_address,
            heartbeat_time=datetime.now(timezone.utc),
            latency_ms=body.latency_ms, status=node_status,
            memory_mb=body.memory_mb, cpu_pct=body.cpu_pct,
            tokens_used=body.tokens_used,
        ))
    await session.commit()
    return {"status": node_status, "health_score": health}


@network_router.get("/messages")
async def list_messages(
    workspace_id: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(AgentNetworkMessage).order_by(AgentNetworkMessage.created_at.desc()).limit(limit)
    if workspace_id:
        stmt = stmt.where(AgentNetworkMessage.workspace_id == workspace_id)
    if source:
        stmt = stmt.where(AgentNetworkMessage.source_address == source)
    rows = (await session.execute(stmt)).scalars().all()
    return [{"id": str(r.id), "message_id": r.message_id,
              "from": r.source_address, "to": r.destination_address,
              "type": r.message_type, "status": r.delivery_status,
              "latency_ms": r.latency_ms, "at": r.created_at.isoformat()}
             for r in rows]


@network_router.get("/discover")
async def discover_agents(
    capability: Optional[str] = Query(None),
    name: Optional[str] = Query(None),
    tag: Optional[str] = Query(None),
    workspace_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(AgentNetworkNode).where(AgentNetworkNode.status == "online")
    if workspace_id:
        stmt = stmt.where(AgentNetworkNode.workspace_id == workspace_id)
    nodes = (await session.execute(stmt)).scalars().all()

    from src.services.network.network_engine import NetworkNode
    node_specs = [
        NetworkNode(str(n.id), n.agent_address, n.display_name or "",
                    n.node_type, n.status, n.capabilities or [],
                    n.tags or [], n.health_score, n.avg_latency_ms or 100,
                    n.workspace_id or "")
        for n in nodes
    ]

    if capability:
        node_specs = _discovery.find_by_capability(capability, node_specs, workspace_id)
    elif name:
        node_specs = _discovery.find_by_name(name, node_specs)
    elif tag:
        node_specs = _discovery.find_by_tag(tag, node_specs)

    return [{"address": n.agent_address, "name": n.display_name,
              "capabilities": n.capabilities, "health": n.health_score,
              "latency_ms": n.avg_latency_ms, "type": n.node_type}
             for n in node_specs[:20]]


@network_router.get("/graph")
async def get_graph(
    workspace_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    stmt = select(AgentNetworkNode)
    if workspace_id:
        stmt = stmt.where(AgentNetworkNode.workspace_id == workspace_id)
    nodes = (await session.execute(stmt.limit(50))).scalars().all()

    # Build edges from recent messages
    msg_stmt = select(AgentNetworkMessage).order_by(AgentNetworkMessage.created_at.desc()).limit(100)
    if workspace_id:
        msg_stmt = msg_stmt.where(AgentNetworkMessage.workspace_id == workspace_id)
    messages = (await session.execute(msg_stmt)).scalars().all()

    edges = [{"from": m.source_address, "to": m.destination_address,
               "type": m.message_type, "count": 1}
              for m in messages]

    return {
        "nodes": [_node_to_dict(n) for n in nodes],
        "edges": edges,
        "total_nodes": len(nodes),
        "total_edges": len(edges),
    }


@network_router.get("/health")
async def get_network_health(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from sqlalchemy import func
    counts = (await session.execute(
        select(AgentNetworkNode.status, func.count(AgentNetworkNode.id))
        .group_by(AgentNetworkNode.status)
    )).all()
    msg_counts = (await session.execute(
        select(AgentNetworkMessage.delivery_status, func.count(AgentNetworkMessage.id))
        .group_by(AgentNetworkMessage.delivery_status)
    )).all()

    return {
        "nodes_by_status": {s: c for s, c in counts},
        "messages_by_status": {s: c for s, c in msg_counts},
        "bus_stats": _bus.stats(),
    }


# ════════════════════════════════════════════════════════════════════════════════
# BATCH 39: ENDPOINT ROUTES
# ════════════════════════════════════════════════════════════════════════════════

class CreateEndpointBody(BaseModel):
    deployment_id: uuid.UUID
    workspace_id: Optional[str] = None
    sandbox_id: Optional[uuid.UUID] = None
    network_node_id: Optional[uuid.UUID] = None
    endpoint_type: str = Field("chat", pattern="^(chat|api|webhook|stream)$")
    auth_mode: str = Field("api_key", pattern="^(public|api_key|workspace|private)$")
    rate_limit_mode: str = Field("basic", pattern="^(none|basic|strict)$")
    rate_limit_per_hour: int = Field(100, ge=1, le=10000)
    description: Optional[str] = None


class UpdateEndpointBody(BaseModel):
    status: Optional[str] = None
    auth_mode: Optional[str] = None
    rate_limit_mode: Optional[str] = None
    rate_limit_per_hour: Optional[int] = None
    description: Optional[str] = None


class CreateApiKeyBody(BaseModel):
    key_name: str = Field("default", min_length=1, max_length=100)


class ChatBody(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    stream: bool = False


class InvokeBody(BaseModel):
    method: str = Field("POST", pattern="^(GET|POST|PUT|DELETE|PATCH)$")
    path: str = "/"
    body: dict = Field(default_factory=dict)
    headers: dict = Field(default_factory=dict)


@endpoints_router.post("", status_code=status.HTTP_201_CREATED)
async def create_endpoint(
    body: CreateEndpointBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    # Get agent name from deployment
    from src.modules.hosting.models import AgentDeployment
    dep = await session.get(AgentDeployment, body.deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")

    spec = EndpointSpec(
        deployment_id=str(body.deployment_id),
        agent_name=dep.agent_name,
        workspace_id=body.workspace_id,
        sandbox_id=str(body.sandbox_id) if body.sandbox_id else None,
        network_node_id=str(body.network_node_id) if body.network_node_id else None,
        endpoint_type=body.endpoint_type,
        auth_mode=body.auth_mode,
        rate_limit_mode=body.rate_limit_mode,
        rate_limit_per_hour=body.rate_limit_per_hour,
        description=body.description or f"Public endpoint for {dep.agent_name}",
    )
    result = _endpoint_registry.create(spec)

    ep = AgentEndpoint(
        id=uuid.UUID(result.endpoint_id),
        workspace_id=body.workspace_id,
        deployment_id=body.deployment_id,
        sandbox_id=body.sandbox_id,
        network_node_id=body.network_node_id,
        endpoint_name=dep.agent_name,
        endpoint_slug=result.endpoint_slug,
        full_url=result.full_url,
        internal_url=result.internal_url,
        endpoint_type=body.endpoint_type,
        auth_mode=body.auth_mode,
        status="active",
        description=spec.description,
        supported_methods=["POST"] if body.endpoint_type == "chat" else ["POST", "GET"],
        rate_limit_mode=body.rate_limit_mode,
        rate_limit_per_hour=body.rate_limit_per_hour,
    )
    session.add(ep)
    await session.flush()

    # Create initial API key
    session.add(EndpointApiKey(
        endpoint_id=ep.id, key_name="default",
        key_hash=hashlib.sha256(result.api_key.encode()).hexdigest() if result.api_key else "",
        key_prefix=result.api_key_prefix,
        status="active",
    ))

    # Update deployment endpoint_url
    if not dep.endpoint_url:
        dep.endpoint_url = result.full_url
        dep.updated_at = datetime.now(timezone.utc)

    await session.commit()
    logger.info("Endpoint created", slug=result.endpoint_slug, dep_id=str(body.deployment_id))

    return {
        "endpoint_id": result.endpoint_id,
        "endpoint_slug": result.endpoint_slug,
        "full_url": result.full_url,
        "endpoint_type": body.endpoint_type,
        "auth_mode": body.auth_mode,
        "api_key": result.api_key,   # show ONCE
        "api_key_prefix": result.api_key_prefix,
        "rate_limit": {"mode": body.rate_limit_mode, "per_hour": body.rate_limit_per_hour},
        "processing_ms": result.processing_ms,
        "message": f"Endpoint ready at {result.full_url}",
    }


@endpoints_router.get("")
async def list_endpoints(
    workspace_id: Optional[str] = Query(None),
    deployment_id: Optional[uuid.UUID] = Query(None),
    status_filter: Optional[str] = Query(None),
    limit: int = Query(20),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    stmt = select(AgentEndpoint).order_by(AgentEndpoint.created_at.desc()).limit(limit)
    if workspace_id:
        stmt = stmt.where(AgentEndpoint.workspace_id == workspace_id)
    if deployment_id:
        stmt = stmt.where(AgentEndpoint.deployment_id == deployment_id)
    if status_filter:
        stmt = stmt.where(AgentEndpoint.status == status_filter)
    rows = (await session.execute(stmt)).scalars().all()
    return [_ep_to_dict(e) for e in rows]


@endpoints_router.get("/{endpoint_id}")
async def get_endpoint(
    endpoint_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    ep = await session.get(AgentEndpoint, endpoint_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Endpoint not found")
    api_keys = (await session.execute(
        select(EndpointApiKey).where(EndpointApiKey.endpoint_id == endpoint_id,
                                     EndpointApiKey.status == "active")
    )).scalars().all()
    requests = (await session.execute(
        select(EndpointRequest).where(EndpointRequest.endpoint_id == endpoint_id)
        .order_by(EndpointRequest.created_at.desc()).limit(10)
    )).scalars().all()
    return {
        **_ep_to_dict(ep),
        "api_keys": [{"id": str(k.id), "name": k.key_name, "prefix": k.key_prefix,
                       "use_count": k.use_count} for k in api_keys],
        "recent_requests": [{"id": r.request_id, "method": r.method,
                               "status": r.status_code, "latency": r.latency_ms,
                               "at": r.created_at.isoformat()} for r in requests],
    }


@endpoints_router.patch("/{endpoint_id}")
async def update_endpoint(
    endpoint_id: uuid.UUID,
    body: UpdateEndpointBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    ep = await session.get(AgentEndpoint, endpoint_id)
    if not ep:
        raise HTTPException(status_code=404, detail="Not found")
    if body.status: ep.status = body.status
    if body.auth_mode: ep.auth_mode = body.auth_mode
    if body.rate_limit_mode: ep.rate_limit_mode = body.rate_limit_mode
    if body.rate_limit_per_hour: ep.rate_limit_per_hour = body.rate_limit_per_hour
    if body.description: ep.description = body.description
    ep.updated_at = datetime.now(timezone.utc)
    await session.commit()
    return _ep_to_dict(ep)


@endpoints_router.delete("/{endpoint_id}")
async def delete_endpoint(
    endpoint_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    ep = await session.get(AgentEndpoint, endpoint_id)
    if not ep: raise HTTPException(status_code=404, detail="Not found")
    ep.status = "disabled"
    await session.commit()
    return {"deleted": True, "endpoint_id": str(endpoint_id)}


@endpoints_router.post("/{endpoint_id}/apikey", status_code=status.HTTP_201_CREATED)
async def create_api_key(
    endpoint_id: uuid.UUID,
    body: CreateApiKeyBody,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    ep = await session.get(AgentEndpoint, endpoint_id)
    if not ep: raise HTTPException(status_code=404, detail="Not found")
    raw, h, prefix = _endpoint_registry.generate_new_key()
    session.add(EndpointApiKey(
        endpoint_id=endpoint_id, key_name=body.key_name,
        key_hash=h, key_prefix=prefix, status="active",
    ))
    await session.commit()
    return {"api_key": raw, "key_prefix": prefix, "key_name": body.key_name,
            "message": "Store this key securely — it will not be shown again"}


@endpoints_router.delete("/{endpoint_id}/apikey/{key_id}")
async def revoke_api_key(
    endpoint_id: uuid.UUID, key_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    key = await session.get(EndpointApiKey, key_id)
    if not key or key.endpoint_id != endpoint_id:
        raise HTTPException(status_code=404, detail="Key not found")
    key.status = "revoked"
    key.revoked_at = datetime.now(timezone.utc)
    await session.commit()
    return {"revoked": True, "key_id": str(key_id)}


@endpoints_router.get("/{endpoint_id}/requests")
async def get_endpoint_requests(
    endpoint_id: uuid.UUID,
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = (await session.execute(
        select(EndpointRequest).where(EndpointRequest.endpoint_id == endpoint_id)
        .order_by(EndpointRequest.created_at.desc()).limit(limit)
    )).scalars().all()
    return [{"id": r.request_id, "method": r.method, "status": r.status_code,
              "latency_ms": r.latency_ms, "tokens": r.tokens_used,
              "ip": r.source_ip, "at": r.created_at.isoformat()}
             for r in rows]


# ── Public chat endpoint (authenticated via x-aura-key header) ────────────────

@endpoints_router.post("/{slug}/chat")
async def chat_endpoint(
    slug: str,
    body: ChatBody,
    request: Request,
    session: AsyncSession = Depends(get_session),
    x_aura_key: Optional[str] = Header(None),
) -> dict:
    """Public chat endpoint — no login required, uses x-aura-key authentication."""
    ep = (await session.execute(
        select(AgentEndpoint).where(AgentEndpoint.endpoint_slug == slug,
                                     AgentEndpoint.status == "active")
    )).scalar_one_or_none()
    if not ep:
        raise HTTPException(status_code=404, detail="Agent endpoint not found")

    # Rate limit check
    rl = _rate_limiter.check(str(ep.id), ep.rate_limit_mode, ep.rate_limit_per_hour)
    if not rl.allowed:
        raise HTTPException(status_code=429,
                            detail=f"Rate limit exceeded. Resets in {rl.reset_in_seconds}s")

    # Auth check
    if ep.auth_mode == "api_key":
        if not x_aura_key:
            raise HTTPException(status_code=401, detail="API key required (x-aura-key header)")
        # Verify key
        keys = (await session.execute(
            select(EndpointApiKey).where(EndpointApiKey.endpoint_id == ep.id,
                                          EndpointApiKey.status == "active")
        )).scalars().all()
        valid = any(
            hashlib.sha256(x_aura_key.encode()).hexdigest() == k.key_hash
            for k in keys
        )
        if not valid:
            raise HTTPException(status_code=401, detail="Invalid API key")

    # Route to deployment
    response = _request_router.process_chat(body.message, str(ep.deployment_id))

    # Log request
    ep.request_count += 1
    ep.total_tokens += response.tokens_used
    ep.last_accessed = datetime.now(timezone.utc)
    if ep.avg_latency_ms:
        ep.avg_latency_ms = round((ep.avg_latency_ms + response.latency_ms) / 2, 1)
    else:
        ep.avg_latency_ms = response.latency_ms

    session.add(EndpointRequest(
        endpoint_id=ep.id, request_id=response.request_id,
        source_ip=request.client.host if request.client else None,
        method="POST", path="/chat", status_code=response.status_code,
        latency_ms=response.latency_ms, tokens_used=response.tokens_used,
    ))
    await session.commit()

    return {
        **response.body,
        "endpoint": ep.full_url,
        "rate_limit_remaining": rl.remaining,
    }


@endpoints_router.post("/{slug}/invoke")
async def invoke_endpoint(
    slug: str,
    body: InvokeBody,
    request: Request,
    session: AsyncSession = Depends(get_session),
    x_aura_key: Optional[str] = Header(None),
) -> dict:
    ep = (await session.execute(
        select(AgentEndpoint).where(AgentEndpoint.endpoint_slug == slug,
                                     AgentEndpoint.status == "active")
    )).scalar_one_or_none()
    if not ep:
        raise HTTPException(status_code=404, detail="Not found")
    if ep.auth_mode == "api_key" and not x_aura_key:
        raise HTTPException(status_code=401, detail="API key required")

    response = _request_router.process_api(body.method, body.path, body.body, str(ep.deployment_id))
    ep.request_count += 1
    ep.last_accessed = datetime.now(timezone.utc)
    await session.commit()
    return response.body


# ── Helpers ───────────────────────────────────────────────────────────────────

def _node_to_dict(n: AgentNetworkNode) -> dict:
    return {
        "id": str(n.id), "address": n.agent_address,
        "name": n.display_name, "type": n.node_type,
        "status": n.status, "health_score": n.health_score,
        "capabilities": n.capabilities or [], "tags": n.tags or [],
        "avg_latency_ms": n.avg_latency_ms, "messages_sent": n.messages_sent,
        "messages_received": n.messages_received,
        "last_seen": n.last_seen.isoformat() if n.last_seen else None,
    }


def _ep_to_dict(e: AgentEndpoint) -> dict:
    return {
        "id": str(e.id), "endpoint_name": e.endpoint_name,
        "slug": e.endpoint_slug, "full_url": e.full_url,
        "type": e.endpoint_type, "auth_mode": e.auth_mode,
        "status": e.status, "rate_limit_mode": e.rate_limit_mode,
        "rate_limit_per_hour": e.rate_limit_per_hour,
        "request_count": e.request_count, "error_count": e.error_count,
        "total_tokens": e.total_tokens, "avg_latency_ms": e.avg_latency_ms,
        "last_accessed": e.last_accessed.isoformat() if e.last_accessed else None,
        "created_at": e.created_at.isoformat(),
    }
