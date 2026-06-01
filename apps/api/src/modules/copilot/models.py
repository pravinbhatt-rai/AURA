from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from src.modules.projects.models import Project
    from src.modules.repositories.models import Repository
    from src.modules.users.models import User


# ─── Enums ────────────────────────────────────────────────────────────────────


class MessageRole(str, enum.Enum):
    user = "user"
    assistant = "assistant"
    system = "system"


class IntentType(str, enum.Enum):
    architecture = "architecture"
    performance = "performance"
    cost = "cost"
    prompt_quality = "prompt_quality"
    model = "model"
    tool = "tool"
    deployment = "deployment"
    optimization = "optimization"
    security = "security"
    memory = "memory"
    repository = "repository"
    general = "general"
    hallucination = "hallucination"


# ─── Models ───────────────────────────────────────────────────────────────────


class CopilotSession(Base, UUIDMixin, TimestampMixin):
    """A conversation session between a user and the Copilot."""

    __tablename__ = "copilot_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    repository_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    model_used: Mapped[str] = mapped_column(
        String(100), nullable=False, server_default="qwen2.5:3b"
    )
    message_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    last_message_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    context_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, server_default="{}"
    )

    # Relationships
    user: Mapped[User] = relationship(
        "User",
        foreign_keys=[user_id],
        lazy="raise",
    )
    project: Mapped[Optional[Project]] = relationship(
        "Project",
        foreign_keys=[project_id],
        lazy="raise",
    )
    repository: Mapped[Optional[Repository]] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )
    messages: Mapped[list[CopilotMessage]] = relationship(
        "CopilotMessage",
        back_populates="session",
        lazy="raise",
    )


class CopilotMessage(Base, UUIDMixin):
    """A single message exchange in a session."""

    __tablename__ = "copilot_messages"

    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("copilot_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[MessageRole] = mapped_column(
        Enum(MessageRole, name="message_role_enum"),
        nullable=False,
        index=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[Optional[IntentType]] = mapped_column(
        Enum(IntentType, name="intent_type_enum"),
        nullable=True,
    )
    evidence: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    context_sources: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    confidence: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5"
    )
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tokens_used: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    model_used: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    # Relationships
    session: Mapped[CopilotSession] = relationship(
        "CopilotSession",
        back_populates="messages",
        lazy="raise",
    )


class CopilotWorkspaceMemory(Base, UUIDMixin, TimestampMixin):
    """Persistent memory across sessions, scoped to project or user."""

    __tablename__ = "copilot_workspace_memory"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "user_id",
            "key",
            name="uq_copilot_workspace_memory_project_user_key",
        ),
    )

    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    importance: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="5"
    )
    source: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="system"
    )

    # Relationships
    project: Mapped[Optional[Project]] = relationship(
        "Project",
        foreign_keys=[project_id],
        lazy="raise",
    )
    user: Mapped[Optional[User]] = relationship(
        "User",
        foreign_keys=[user_id],
        lazy="raise",
    )


class CopilotExecutiveReport(Base, UUIDMixin, TimestampMixin):
    """Auto-generated executive summaries for a repository."""

    __tablename__ = "copilot_executive_reports"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    report_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    executive_summary: Mapped[str] = mapped_column(Text, nullable=False)
    key_findings: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, server_default="{}"
    )
    recommendations: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    generated_by: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="copilot"
    )
    model_used: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Relationships
    repository: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )
    project: Mapped[Optional[Project]] = relationship(
        "Project",
        foreign_keys=[project_id],
        lazy="raise",
    )
