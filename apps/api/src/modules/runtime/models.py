from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID, ENUM as pgENUM
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base

if TYPE_CHECKING:
    from src.modules.users.models import User
    from src.modules.projects.models import Project
    from src.modules.repositories.models import Repository


class FrameworkType(str, enum.Enum):
    LANGGRAPH = "langgraph"
    CREWAI = "crewai"
    PYDANTIC_AI = "pydantic_ai"
    OPENAI_AGENTS = "openai_agents"
    HERMES = "hermes"
    OPENHANDS = "openhands"
    AUTOGEN = "autogen"
    LLAMA_INDEX = "llama_index"
    FASTAPI = "fastapi"
    CLI = "cli"
    CUSTOM = "custom"


class RuntimeStatus(str, enum.Enum):
    PENDING = "pending"
    CLONING = "cloning"
    ANALYZING = "analyzing"
    BUILDING = "building"
    DEPLOYING = "deploying"
    RUNNING = "running"
    STOPPED = "stopped"
    FAILED = "failed"
    CRASHED = "crashed"


class ExecutionStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


class RuntimeEventType(str, enum.Enum):
    TOOL_CALL = "tool_call"
    MODEL_CALL = "model_call"
    MEMORY_READ = "memory_read"
    MEMORY_WRITE = "memory_write"
    AGENT_START = "agent_start"
    AGENT_STOP = "agent_stop"
    ERROR = "error"
    STREAM_TOKEN = "stream_token"
    STATE_UPDATE = "state_update"
    HANDOFF = "handoff"


class CapabilityType(str, enum.Enum):
    STREAMING = "streaming"
    TOOLS = "tools"
    MEMORY = "memory"
    MULTI_MODEL = "multi_model"
    MULTI_AGENT = "multi_agent"
    ASYNC_EXECUTION = "async_execution"
    FILE_ACCESS = "file_access"
    WEB_ACCESS = "web_access"
    CODE_EXECUTION = "code_execution"
    HUMAN_IN_LOOP = "human_in_loop"
    STRUCTURED_OUTPUT = "structured_output"


class AgentRuntime(Base):
    __tablename__ = "agent_runtimes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    repository_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("repositories.id", ondelete="SET NULL"), nullable=True)
    deployment_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("deployments.id", ondelete="SET NULL"), nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    github_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    commit_sha: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)

    framework: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")

    entrypoint: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    agent_class: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    runtime_config: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    environment_vars: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    detected_agents: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    detected_tools: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    detected_models: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)

    container_image: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    container_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    endpoint_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    build_log: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_health_check: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_healthy: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    total_executions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    stopped_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    # Relationships
    sessions: Mapped[list[RuntimeSession]] = relationship("RuntimeSession", back_populates="runtime", cascade="all, delete-orphan")
    capabilities: Mapped[list[RuntimeCapability]] = relationship("RuntimeCapability", back_populates="runtime", cascade="all, delete-orphan")
    health_checks: Mapped[list[RuntimeHealth]] = relationship("RuntimeHealth", back_populates="runtime", cascade="all, delete-orphan")
    artifacts: Mapped[list[RuntimeArtifact]] = relationship("RuntimeArtifact", back_populates="runtime", cascade="all, delete-orphan")


class RuntimeCapability(Base):
    __tablename__ = "runtime_capabilities"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    runtime_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=False)
    capability: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    runtime: Mapped[AgentRuntime] = relationship("AgentRuntime", back_populates="capabilities")


class RuntimeSession(Base):
    __tablename__ = "runtime_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    runtime_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    session_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, unique=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    input_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    output_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    state: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    runtime: Mapped[AgentRuntime] = relationship("AgentRuntime", back_populates="sessions")
    executions: Mapped[list[RuntimeExecution]] = relationship("RuntimeExecution", back_populates="session", cascade="all, delete-orphan")
    events: Mapped[list[RuntimeEvent]] = relationship("RuntimeEvent", back_populates="session", cascade="all, delete-orphan")


class RuntimeExecution(Base):
    __tablename__ = "runtime_executions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("runtime_sessions.id", ondelete="CASCADE"), nullable=False)
    runtime_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=False)

    trace_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    step_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    step_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    input_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    output_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    tool_calls: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    model_calls: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)

    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_traceback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    session: Mapped[RuntimeSession] = relationship("RuntimeSession", back_populates="executions")
    events: Mapped[list[RuntimeEvent]] = relationship("RuntimeEvent", back_populates="execution", cascade="all, delete-orphan")


class RuntimeEvent(Base):
    __tablename__ = "runtime_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    execution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("runtime_executions.id", ondelete="CASCADE"), nullable=False)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("runtime_sessions.id", ondelete="CASCADE"), nullable=False)
    runtime_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)

    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    event_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    payload: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    model_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tool_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    input_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_error: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    execution: Mapped[RuntimeExecution] = relationship("RuntimeExecution", back_populates="events")
    session: Mapped[RuntimeSession] = relationship("RuntimeSession", back_populates="events")


class RuntimeHealth(Base):
    __tablename__ = "runtime_health"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    runtime_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=False)
    is_healthy: Mapped[bool] = mapped_column(Boolean, nullable=False)
    response_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    runtime: Mapped[AgentRuntime] = relationship("AgentRuntime", back_populates="health_checks")


class RuntimeArtifact(Base):
    __tablename__ = "runtime_artifacts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    runtime_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_runtimes.id", ondelete="CASCADE"), nullable=False)
    artifact_type: Mapped[str] = mapped_column(String(64), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    checksum: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    runtime: Mapped[AgentRuntime] = relationship("AgentRuntime", back_populates="artifacts")
