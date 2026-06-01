"""
Agent Mesh API

POST   /agents/register           Register an agent in the mesh
DELETE /agents/{address}          Deregister agent
GET    /agents/mailbox/{address}   Get mailbox status + stats
GET    /agents/mailboxes           List all mailboxes in a project

POST   /agents/message             Send a message (direct, capability, or broadcast)
POST   /agents/task                Submit a long-running task
POST   /agents/broadcast           Broadcast to all agents in workspace

GET    /agents/messages            List recent messages
GET    /agents/tasks               List tasks
GET    /agents/tasks/{id}          Get task detail

GET    /agents/discovery           Find agents by capability/skill/tag
GET    /agents/routes              List routing table
GET    /agents/collaborations      Agent collaboration graph (learning)
GET    /agents/health              Mesh health

POST   /agents/heartbeat           Update agent liveness

WebSocket /agents/ws/{address}     Live message stream for an agent
"""
from __future__ import annotations

import json
import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User
from src.services.mesh.mesh import AgentMesh
from src.services.mesh.protocol import AgentTask, MessagePriority, MessageType
from src.services.mesh.router import AgentOffline, CapabilityNotFound

from .schemas import (
    BroadcastRequest, CollaborationResponse, DiscoveryRequest,
    MailboxResponse, MeshHealthResponse, MessageResponse,
    RegisterMailboxRequest, RouteResponse, SendMessageRequest,
    SendMessageResponse, SubmitTaskRequest, TaskResponse,
)

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/agents", tags=["Agent Mesh"])


def _get_mesh(session: AsyncSession) -> AgentMesh:
    return AgentMesh.from_settings(session)


# ── Registration ──────────────────────────────────────────────────────────────


@router.post("/register", response_model=MailboxResponse, status_code=status.HTTP_201_CREATED)
async def register_agent(
    body: RegisterMailboxRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> MailboxResponse:
    """Register an agent in the mesh. Creates a mailbox and sets up routing."""
    mesh = _get_mesh(session)
    await mesh.connect()
    try:
        mailbox = await mesh.register(
            project_id=body.project_id,
            workspace_slug=body.workspace_slug,
            agent_name=body.agent_name,
            display_name=body.display_name,
            description=body.description,
            capabilities=body.capabilities,
            skills=body.skills,
            tags=body.tags,
            endpoint_url=body.endpoint_url,
            runtime_id=body.runtime_id,
            owner_id=current_user.id,
        )
        return MailboxResponse.model_validate(mailbox)
    finally:
        await mesh.disconnect()


@router.delete("/mailbox/{agent_address:path}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def deregister_agent(
    agent_address: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    mesh = _get_mesh(session)
    await mesh.disconnect()  # no-op if not connected
    await mesh._mailbox_mgr._mailbox_mgr if False else None
    from src.services.mesh.mailbox import MailboxManager
    from src.services.mesh.bus.redis_bus import RedisStreamsBus
    from src.core.config import get_settings
    bus = RedisStreamsBus(get_settings().REDIS_URL)
    mm = MailboxManager(session, bus)
    await mm.deregister(agent_address)
    await session.commit()


# ── Mailboxes ─────────────────────────────────────────────────────────────────


@router.get("/mailbox/{agent_address:path}", response_model=MailboxResponse)
async def get_mailbox(
    agent_address: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> MailboxResponse:
    from sqlalchemy import select
    from src.modules.mesh.models import AgentMailbox
    stmt = select(AgentMailbox).where(AgentMailbox.agent_address == agent_address)
    mb = (await session.execute(stmt)).scalar_one_or_none()
    if not mb:
        raise HTTPException(status_code=404, detail=f"No mailbox for {agent_address}")
    return MailboxResponse.model_validate(mb)


@router.get("/mailboxes", response_model=list[MailboxResponse])
async def list_mailboxes(
    project_id: uuid.UUID = Query(...),
    status_filter: Optional[str] = Query(None, alias="status"),
    workspace: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[MailboxResponse]:
    from sqlalchemy import select
    from src.modules.mesh.models import AgentMailbox
    stmt = select(AgentMailbox).where(AgentMailbox.project_id == project_id)
    if status_filter:
        stmt = stmt.where(AgentMailbox.status == status_filter)
    if workspace:
        stmt = stmt.where(AgentMailbox.workspace_slug == workspace)
    stmt = stmt.limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return [MailboxResponse.model_validate(r) for r in rows]


# ── Messaging ─────────────────────────────────────────────────────────────────


@router.post("/message", response_model=SendMessageResponse)
async def send_message(
    body: SendMessageRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> SendMessageResponse:
    """
    Send a message from one agent to another.

    Receiver formats:
      agent://workspace/name           → direct delivery
      capability://workspace/cap       → routed to best capable agent
      skill://workspace/skill          → routed by skill
      broadcast://workspace/*          → all agents in workspace
    """
    mesh = _get_mesh(session)
    await mesh.connect()
    try:
        msg_type = MessageType(body.message_type)
        priority = MessagePriority(body.priority)
        message = await mesh.send(
            sender=body.sender,
            receiver=body.receiver,
            payload=body.payload,
            message_type=msg_type,
            priority=priority,
            reply_to=body.reply_to,
            correlation_id=body.correlation_id,
            ttl_seconds=body.ttl_seconds,
            idempotency_key=body.idempotency_key,
            project_id=body.project_id,
        )
        await session.commit()
        return SendMessageResponse(
            message_id=message.id,
            trace_id=message.trace_id or "",
            receiver=message.receiver,
            status="delivered",
            route_key=message.route_key,
        )
    except CapabilityNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except AgentOffline as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    finally:
        await mesh.disconnect()


@router.post("/task", response_model=SendMessageResponse)
async def submit_task(
    body: SubmitTaskRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> SendMessageResponse:
    """Submit a long-running task. Persists in agent_tasks table."""
    mesh = _get_mesh(session)
    await mesh.connect()
    try:
        task = AgentTask.build(
            task_name=body.task_name,
            sender_address=body.sender,
            assignee_address=body.receiver,
            input_data=body.input_data,
            capability_required=body.capability_required,
            priority=MessagePriority(body.priority),
            timeout_seconds=body.timeout_seconds,
            context=body.context,
            idempotency_key=body.idempotency_key,
        )
        message = await mesh.submit_task(task, project_id=body.project_id)
        await session.commit()
        return SendMessageResponse(
            message_id=message.id,
            trace_id=message.trace_id or "",
            receiver=message.receiver,
            status="queued",
        )
    except CapabilityNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        await mesh.disconnect()


@router.post("/broadcast")
async def broadcast(
    body: BroadcastRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    mesh = _get_mesh(session)
    await mesh.connect()
    try:
        delivered = await mesh.broadcast(
            sender=body.sender,
            workspace=body.workspace,
            payload=body.payload,
            event_name=body.event_name,
            project_id=body.project_id,
        )
        await session.commit()
        return {"delivered_count": len(delivered), "workspace": body.workspace}
    finally:
        await mesh.disconnect()


@router.post("/heartbeat")
async def heartbeat(
    agent_address: str = Query(...),
    project_id: str = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    mesh = _get_mesh(session)
    await mesh.connect()
    try:
        await mesh.heartbeat(agent_address, project_id)
        await session.commit()
        return {"status": "ok", "agent": agent_address}
    finally:
        await mesh.disconnect()


# ── Query ─────────────────────────────────────────────────────────────────────


@router.get("/messages", response_model=list[MessageResponse])
async def list_messages(
    project_id: uuid.UUID = Query(...),
    agent_address: Optional[str] = Query(None),
    message_type: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[MessageResponse]:
    from sqlalchemy import select
    from src.modules.mesh.models import MeshMessage as AgentMessageModel
    stmt = select(AgentMessageModel).where(AgentMessageModel.project_id == project_id)
    if agent_address:
        stmt = stmt.where(
            (AgentMessageModel.sender_address == agent_address) |
            (AgentMessageModel.receiver_address == agent_address)
        )
    if message_type:
        stmt = stmt.where(AgentMessageModel.message_type == message_type)
    stmt = stmt.order_by(AgentMessageModel.created_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return [MessageResponse.model_validate(r) for r in rows]


@router.get("/tasks", response_model=list[TaskResponse])
async def list_tasks(
    project_id: uuid.UUID = Query(...),
    assignee: Optional[str] = Query(None),
    task_status: Optional[str] = Query(None),
    limit: int = Query(50),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[TaskResponse]:
    from sqlalchemy import select
    from src.modules.mesh.models import MeshTask as AgentTaskModel
    stmt = select(AgentTaskModel).where(AgentTaskModel.project_id == project_id)
    if assignee:
        stmt = stmt.where(AgentTaskModel.assignee_address == assignee)
    if task_status:
        stmt = stmt.where(AgentTaskModel.status == task_status)
    stmt = stmt.order_by(AgentTaskModel.created_at.desc()).limit(limit)
    rows = (await session.execute(stmt)).scalars().all()
    return [TaskResponse.model_validate(r) for r in rows]


@router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> TaskResponse:
    from src.modules.mesh.models import MeshTask as AgentTaskModel
    task = await session.get(AgentTaskModel, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskResponse.model_validate(task)


# ── Discovery ─────────────────────────────────────────────────────────────────


@router.get("/discovery", response_model=list[MailboxResponse])
async def discover_agents(
    workspace: str = Query(...),
    capability: Optional[str] = Query(None),
    skill: Optional[str] = Query(None),
    tag: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[MailboxResponse]:
    """Find agents by capability, skill, or tag."""
    mesh = _get_mesh(session)
    agents = await mesh.find_agents(
        workspace=workspace,
        capability=capability,
        skill=skill,
        tag=tag,
    )
    return [MailboxResponse.model_validate(a) for a in agents]


@router.get("/routes", response_model=list[RouteResponse])
async def list_routes(
    project_id: uuid.UUID = Query(...),
    route_type: Optional[str] = Query(None),
    active_only: bool = Query(True),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[RouteResponse]:
    from sqlalchemy import select
    from src.modules.mesh.models import AgentRoute
    stmt = select(AgentRoute).where(AgentRoute.project_id == project_id)
    if route_type:
        stmt = stmt.where(AgentRoute.route_type == route_type)
    if active_only:
        stmt = stmt.where(AgentRoute.is_active == True)
    rows = (await session.execute(stmt)).scalars().all()
    return [RouteResponse.model_validate(r) for r in rows]


@router.get("/collaborations", response_model=list[CollaborationResponse])
async def list_collaborations(
    project_id: uuid.UUID = Query(...),
    agent_address: Optional[str] = Query(None),
    min_interactions: int = Query(1, ge=1),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[CollaborationResponse]:
    """Agent collaboration graph — who talks to whom and how successfully."""
    from sqlalchemy import select
    from src.modules.mesh.models import AgentCollaboration
    stmt = (
        select(AgentCollaboration)
        .where(
            AgentCollaboration.project_id == project_id,
            AgentCollaboration.interaction_count >= min_interactions,
        )
    )
    if agent_address:
        stmt = stmt.where(
            (AgentCollaboration.agent_a == agent_address) |
            (AgentCollaboration.agent_b == agent_address)
        )
    stmt = stmt.order_by(AgentCollaboration.interaction_count.desc()).limit(100)
    rows = (await session.execute(stmt)).scalars().all()
    return [CollaborationResponse.model_validate(r) for r in rows]


# ── Health ────────────────────────────────────────────────────────────────────


@router.get("/health", response_model=MeshHealthResponse)
async def mesh_health(
    project_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> MeshHealthResponse:
    from sqlalchemy import select, func
    from src.modules.mesh.models import AgentMailbox

    mesh = _get_mesh(session)
    await mesh.connect()
    redis_ok = await mesh._bus.health()
    await mesh.disconnect()

    total = (await session.execute(
        select(func.count()).select_from(AgentMailbox).where(AgentMailbox.project_id == project_id)
    )).scalar() or 0

    active = (await session.execute(
        select(func.count()).select_from(AgentMailbox)
        .where(AgentMailbox.project_id == project_id, AgentMailbox.status.in_(["active"]))
    )).scalar() or 0

    pending = (await session.execute(
        select(func.sum(AgentMailbox.pending_count)).select_from(AgentMailbox)
        .where(AgentMailbox.project_id == project_id)
    )).scalar() or 0

    return MeshHealthResponse(
        redis_connected=redis_ok,
        total_mailboxes=total,
        active_mailboxes=active,
        pending_messages=pending,
    )


# ── WebSocket live stream ─────────────────────────────────────────────────────


@router.websocket("/ws/{agent_address:path}")
async def websocket_inbox(
    websocket: WebSocket,
    agent_address: str,
    session: AsyncSession = Depends(get_session),
) -> None:
    """
    WebSocket endpoint for live message delivery.
    Connect as the agent and receive messages in real-time.

    Protocol:
      → {"type": "message", "data": {...}}   incoming messages
      ← {"type": "ack", "id": "redis-id"}    client acknowledges
    """
    await websocket.accept()
    mesh = _get_mesh(session)
    await mesh.connect()

    try:
        async for redis_id, message in mesh.consume(agent_address, batch_size=5, block_ms=500):
            try:
                await websocket.send_text(json.dumps({
                    "type": "message",
                    "redis_id": redis_id,
                    "data": message.to_dict(),
                }))
                # Wait for ack
                ack_raw = await websocket.receive_text()
                ack = json.loads(ack_raw)
                if ack.get("type") == "ack":
                    await mesh.ack(agent_address, redis_id)
            except Exception as exc:
                logger.warning("WS delivery error", error=str(exc))
                break
    except WebSocketDisconnect:
        pass
    finally:
        await mesh.disconnect()
