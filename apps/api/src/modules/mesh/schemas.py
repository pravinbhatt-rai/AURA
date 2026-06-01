from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


# ── Requests ──────────────────────────────────────────────────────────────────

class RegisterMailboxRequest(BaseModel):
    project_id: uuid.UUID
    workspace_slug: str = Field(..., min_length=1, max_length=100, pattern=r'^[a-z0-9_-]+$')
    agent_name: str = Field(..., min_length=1, max_length=255)
    display_name: Optional[str] = None
    description: Optional[str] = None
    capabilities: list[str] = []
    skills: list[str] = []
    tags: list[str] = []
    endpoint_url: Optional[str] = None
    runtime_id: Optional[uuid.UUID] = None


class SendMessageRequest(BaseModel):
    project_id: uuid.UUID
    sender: str = Field(..., description="agent://workspace/name")
    receiver: str = Field(..., description="agent://, capability://, broadcast://, skill://")
    payload: dict = Field(default_factory=dict)
    message_type: str = "notification"
    priority: str = "normal"
    reply_to: Optional[str] = None
    correlation_id: Optional[str] = None
    ttl_seconds: int = Field(3600, ge=1, le=86400)
    idempotency_key: Optional[str] = None


class SubmitTaskRequest(BaseModel):
    project_id: uuid.UUID
    task_name: str
    sender: str
    receiver: str
    input_data: dict = Field(default_factory=dict)
    capability_required: Optional[str] = None
    priority: str = "normal"
    timeout_seconds: int = 300
    context: Optional[dict] = None
    idempotency_key: Optional[str] = None


class BroadcastRequest(BaseModel):
    project_id: uuid.UUID
    sender: str
    workspace: str
    payload: dict
    event_name: Optional[str] = None


class DiscoveryRequest(BaseModel):
    workspace: str
    capability: Optional[str] = None
    skill: Optional[str] = None
    tag: Optional[str] = None


# ── Responses ─────────────────────────────────────────────────────────────────

class MailboxResponse(BaseModel):
    id: uuid.UUID
    agent_address: str
    agent_name: str
    workspace_slug: str
    display_name: Optional[str]
    status: str
    capabilities: Optional[list]
    skills: Optional[list]
    tags: Optional[list]
    pending_count: int
    total_received: int
    total_sent: int
    is_discoverable: bool
    last_heartbeat: Optional[datetime]
    endpoint_url: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    id: uuid.UUID
    sender_address: str
    receiver_address: str
    message_type: str
    priority: str
    status: str
    trace_id: Optional[str]
    correlation_id: Optional[str]
    latency_ms: Optional[float]
    delivered_at: Optional[datetime]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TaskResponse(BaseModel):
    id: uuid.UUID
    task_name: str
    sender_address: str
    assignee_address: str
    capability_required: Optional[str]
    priority: str
    status: str
    input_data: Optional[dict]
    output_data: Optional[dict]
    trace_id: Optional[str]
    attempt_count: int
    latency_ms: Optional[float]
    created_at: datetime
    completed_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)


class RouteResponse(BaseModel):
    route_type: str
    route_key: str
    agent_address: str
    priority_score: float
    success_rate: float
    avg_latency_ms: Optional[float]
    total_routed: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class CollaborationResponse(BaseModel):
    agent_a: str
    agent_b: str
    interaction_count: int
    success_count: int
    failure_count: int
    avg_latency_ms: Optional[float]
    last_interacted_at: datetime
    success_rate: float = 0.0

    model_config = ConfigDict(from_attributes=True)

    def model_post_init(self, __context: Any) -> None:
        if self.interaction_count > 0:
            self.success_rate = self.success_count / self.interaction_count


class MeshHealthResponse(BaseModel):
    redis_connected: bool
    total_mailboxes: int
    active_mailboxes: int
    pending_messages: int


class SendMessageResponse(BaseModel):
    message_id: str
    trace_id: str
    receiver: str
    status: str
    route_key: Optional[str] = None
