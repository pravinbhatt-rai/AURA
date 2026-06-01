"""
Agent Mesh Protocol — canonical message schema.

Every message in the mesh conforms to AgentMessage.
Versioned so the bus can evolve without breaking existing agents.

Address scheme:
  agent://workspace_slug/agent_name
  broadcast://workspace_slug          (fanout to all agents in workspace)
  capability://workspace_slug/cap_name (routed to best capable agent)
  skill://workspace_slug/skill_name
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Optional


# ── Address scheme ────────────────────────────────────────────────────────────

ADDRESS_RE = re.compile(
    r'^(agent|broadcast|capability|skill)://([a-z0-9_-]+)/([a-z0-9_/-]+)$'
)


class AddressType(str, Enum):
    AGENT = "agent"
    BROADCAST = "broadcast"
    CAPABILITY = "capability"
    SKILL = "skill"


@dataclass(frozen=True)
class AgentAddress:
    scheme: AddressType
    workspace: str
    name: str           # agent_name | capability_name | "*"

    @classmethod
    def parse(cls, address: str) -> "AgentAddress":
        m = ADDRESS_RE.match(address)
        if not m:
            raise ValueError(f"Invalid agent address: '{address}'. Expected agent://workspace/name")
        return cls(scheme=AddressType(m.group(1)), workspace=m.group(2), name=m.group(3))

    def __str__(self) -> str:
        return f"{self.scheme.value}://{self.workspace}/{self.name}"

    @property
    def is_broadcast(self) -> bool:
        return self.scheme == AddressType.BROADCAST

    @property
    def needs_routing(self) -> bool:
        return self.scheme in (AddressType.CAPABILITY, AddressType.SKILL)

    @staticmethod
    def make(workspace: str, name: str) -> str:
        workspace = re.sub(r'[^a-z0-9_-]', '_', workspace.lower())
        name = re.sub(r'[^a-z0-9_/-]', '_', name.lower())
        return f"agent://{workspace}/{name}"

    @staticmethod
    def capability(workspace: str, capability: str) -> str:
        return f"capability://{workspace}/{capability}"

    @staticmethod
    def broadcast(workspace: str) -> str:
        return f"broadcast://{workspace}/*"


# ── Message types ─────────────────────────────────────────────────────────────

class MessageType(str, Enum):
    TASK = "task"
    EVENT = "event"
    NOTIFICATION = "notification"
    RESULT = "result"
    ERROR = "error"
    HEARTBEAT = "heartbeat"
    ACK = "ack"
    BROADCAST = "broadcast"


class MessagePriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class MessageStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    DELIVERED = "delivered"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    DEAD_LETTERED = "dead_lettered"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


# ── Core message schema ───────────────────────────────────────────────────────

PROTOCOL_VERSION = "1.0"
DEFAULT_TTL_SECONDS = 3600       # 1 hour
MAX_PAYLOAD_SIZE_BYTES = 1_048_576  # 1 MB


@dataclass
class AgentMessage:
    """
    Canonical message for the Agent Mesh.

    Every communication in the mesh is an AgentMessage.
    Immutable after creation — status changes happen in the DB layer.
    """
    id: str
    version: str
    message_type: MessageType
    sender: str
    receiver: str
    payload: dict

    priority: MessagePriority = MessagePriority.NORMAL
    reply_to: Optional[str] = None
    correlation_id: Optional[str] = None
    trace_id: Optional[str] = None
    idempotency_key: Optional[str] = None
    route_key: Optional[str] = None       # capability/skill used for routing
    extra_data: Optional[dict] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: Optional[str] = None

    # Derived at build time
    payload_hash: str = ""

    @classmethod
    def build(
        cls,
        message_type: MessageType,
        sender: str,
        receiver: str,
        payload: dict,
        *,
        priority: MessagePriority = MessagePriority.NORMAL,
        reply_to: Optional[str] = None,
        correlation_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
        extra_data: Optional[dict] = None,
        idempotency_key: Optional[str] = None,
    ) -> "AgentMessage":
        now = datetime.now(timezone.utc)
        msg_id = str(uuid.uuid4())
        payload_bytes = json.dumps(payload, sort_keys=True).encode()

        if len(payload_bytes) > MAX_PAYLOAD_SIZE_BYTES:
            raise ValueError(f"Payload exceeds {MAX_PAYLOAD_SIZE_BYTES} bytes")

        idem_key = idempotency_key or _make_idempotency_key(sender, receiver, payload_bytes)

        return cls(
            id=msg_id,
            version=PROTOCOL_VERSION,
            message_type=message_type,
            sender=sender,
            receiver=receiver,
            payload=payload,
            priority=priority,
            reply_to=reply_to,
            correlation_id=correlation_id or msg_id,
            trace_id=trace_id or str(uuid.uuid4()),
            idempotency_key=idem_key,
            extra_data=extra_data,
            created_at=now.isoformat(),
            expires_at=(now + timedelta(seconds=ttl_seconds)).isoformat() if ttl_seconds else None,
            payload_hash=hashlib.sha256(payload_bytes).hexdigest()[:16],
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "version": self.version,
            "message_type": self.message_type.value,
            "sender": self.sender,
            "receiver": self.receiver,
            "payload": self.payload,
            "priority": self.priority.value,
            "reply_to": self.reply_to,
            "correlation_id": self.correlation_id,
            "trace_id": self.trace_id,
            "idempotency_key": self.idempotency_key,
            "route_key": self.route_key,
            "extra_data": self.extra_data,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "payload_hash": self.payload_hash,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AgentMessage":
        return cls(
            id=data["id"],
            version=data.get("version", PROTOCOL_VERSION),
            message_type=MessageType(data["message_type"]),
            sender=data["sender"],
            receiver=data["receiver"],
            payload=data.get("payload", {}),
            priority=MessagePriority(data.get("priority", "normal")),
            reply_to=data.get("reply_to"),
            correlation_id=data.get("correlation_id"),
            trace_id=data.get("trace_id"),
            idempotency_key=data.get("idempotency_key"),
            route_key=data.get("route_key"),
            extra_data=data.get("extra_data"),
            created_at=data.get("created_at", ""),
            expires_at=data.get("expires_at"),
            payload_hash=data.get("payload_hash", ""),
        )

    def is_expired(self) -> bool:
        if not self.expires_at:
            return False
        return datetime.fromisoformat(self.expires_at) < datetime.now(timezone.utc)

    def make_result(self, result_payload: dict, *, error: Optional[str] = None) -> "AgentMessage":
        """Create a RESULT or ERROR message in response to this message."""
        msg_type = MessageType.ERROR if error else MessageType.RESULT
        response_payload = {"result": result_payload, "error": error} if error else result_payload
        return AgentMessage.build(
            message_type=msg_type,
            sender=self.receiver,
            receiver=self.sender,
            payload=response_payload,
            reply_to=self.reply_to,
            correlation_id=self.correlation_id,
            trace_id=self.trace_id,
        )


# ── Task schema ───────────────────────────────────────────────────────────────

@dataclass
class AgentTask:
    """Higher-level task abstraction — tracks long-running work."""
    id: str
    task_name: str
    sender_address: str
    assignee_address: str
    input_data: dict
    capability_required: Optional[str] = None
    priority: MessagePriority = MessagePriority.NORMAL
    timeout_seconds: int = 300
    trace_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    idempotency_key: Optional[str] = None
    context: Optional[dict] = None

    @classmethod
    def build(cls, **kwargs: Any) -> "AgentTask":
        return cls(id=str(uuid.uuid4()), **kwargs)

    def to_message(self) -> AgentMessage:
        return AgentMessage.build(
            message_type=MessageType.TASK,
            sender=self.sender_address,
            receiver=self.assignee_address,
            payload={
                "task_id": self.id,
                "task_name": self.task_name,
                "input": self.input_data,
                "timeout": self.timeout_seconds,
                "context": self.context,
            },
            priority=self.priority,
            trace_id=self.trace_id,
            idempotency_key=self.idempotency_key,
        )


# ── Heartbeat builder ─────────────────────────────────────────────────────────

def build_heartbeat(agent_address: str, project_id: str, pending_count: int = 0) -> AgentMessage:
    return AgentMessage.build(
        message_type=MessageType.HEARTBEAT,
        sender=agent_address,
        receiver=f"broadcast://{AgentAddress.parse(agent_address).workspace}/*",
        payload={
            "agent_address": agent_address,
            "project_id": project_id,
            "pending_count": pending_count,
            "ts": datetime.now(timezone.utc).isoformat(),
        },
        ttl_seconds=120,
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_idempotency_key(sender: str, receiver: str, payload_bytes: bytes) -> str:
    raw = f"{sender}:{receiver}:{payload_bytes[:256].decode(errors='ignore')}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]
