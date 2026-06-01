from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from src.modules.projects.models import Project


# ─── Enums ────────────────────────────────────────────────────────────────────


class RepositoryStatus(str, enum.Enum):
    pending = "pending"
    scanning = "scanning"
    indexing = "indexing"
    ready = "ready"
    failed = "failed"
    archived = "archived"


class IngestionStatus(str, enum.Enum):
    pending = "pending"
    cloning = "cloning"
    scanning = "scanning"
    parsing = "parsing"
    embedding = "embedding"
    graph_building = "graph_building"
    summarizing = "summarizing"
    ready = "ready"
    failed = "failed"


# ─── Models ───────────────────────────────────────────────────────────────────


class Repository(Base, UUIDMixin, TimestampMixin):
    """Represents an uploaded or imported AI agent repository."""

    __tablename__ = "repositories"

    __table_args__ = (
        Index("ix_repositories_project_id", "project_id"),
        Index("ix_repositories_ingestion_status", "ingestion_status"),
        Index("ix_repositories_github_url", "github_url"),
        Index("ix_repositories_project_status", "project_id", "ingestion_status"),
        Index("ix_repositories_last_indexed_at", "last_indexed_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    github_url: Mapped[Optional[str]] = mapped_column(
        String(2048),
        nullable=True,
    )
    github_owner: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    github_repo: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    github_default_branch: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        default="main",
        server_default="main",
    )
    github_installation_id: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    local_path: Mapped[Optional[str]] = mapped_column(
        String(1024),
        nullable=True,
    )
    ingestion_status: Mapped[IngestionStatus] = mapped_column(
        Enum(
            IngestionStatus,
            name="ingestion_status_enum",
            create_type=False,
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=IngestionStatus.pending,
        server_default=IngestionStatus.pending.value,
        index=True,
    )
    ingestion_error: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    ingestion_started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    ingestion_completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # ─── Extracted metadata ───────────────────────────────────────────────────

    primary_language: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    detected_frameworks: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    file_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    total_lines: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    # ─── Incremental indexing ─────────────────────────────────────────────────

    last_commit_sha: Mapped[Optional[str]] = mapped_column(
        String(40),
        nullable=True,
    )
    last_indexed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # ─── Summary ─────────────────────────────────────────────────────────────

    architecture_summary: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # ─── Settings ────────────────────────────────────────────────────────────

    settings: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default=text("'{}'"),
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    project: Mapped["Project"] = relationship(
        "Project",
        lazy="select",
    )
    files: Mapped[list["RepositoryFile"]] = relationship(
        "RepositoryFile",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )
    functions: Mapped[list["RepositoryFunction"]] = relationship(
        "RepositoryFunction",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )
    classes: Mapped[list["RepositoryClass"]] = relationship(
        "RepositoryClass",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )
    prompts: Mapped[list["RepositoryPrompt"]] = relationship(
        "RepositoryPrompt",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )
    models: Mapped[list["RepositoryModelUsage"]] = relationship(
        "RepositoryModelUsage",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )
    tools: Mapped[list["RepositoryTool"]] = relationship(
        "RepositoryTool",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )
    summaries: Mapped[list["RepositorySummary"]] = relationship(
        "RepositorySummary",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )
    findings: Mapped[list["RepositoryFinding"]] = relationship(
        "RepositoryFinding",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )
    graph_nodes: Mapped[list["RepositoryGraphNode"]] = relationship(
        "RepositoryGraphNode",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )
    graph_edges: Mapped[list["RepositoryGraphEdge"]] = relationship(
        "RepositoryGraphEdge",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )
    embeddings: Mapped[list["RepositoryEmbedding"]] = relationship(
        "RepositoryEmbedding",
        back_populates="repository",
        cascade="all, delete-orphan",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<Repository id={self.id} name={self.name!r} status={self.ingestion_status.value}>"


class RepositoryFile(Base, UUIDMixin, TimestampMixin):
    """A single file within a repository."""

    __tablename__ = "repository_files"

    __table_args__ = (
        UniqueConstraint("repository_id", "path", name="uq_repository_files_repo_path"),
        Index("ix_repository_files_repository_id", "repository_id"),
        Index("ix_repository_files_content_hash", "content_hash"),
        Index("ix_repository_files_language", "language"),
        Index("ix_repository_files_file_type", "file_type"),
        Index("ix_repository_files_repo_language", "repository_id", "language"),
        Index("ix_repository_files_repo_file_type", "repository_id", "file_type"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    path: Mapped[str] = mapped_column(
        String(1024),
        nullable=False,
    )
    language: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    line_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    last_modified: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    file_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    is_entry_point: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    content_preview: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="files",
        lazy="select",
    )
    functions: Mapped[list["RepositoryFunction"]] = relationship(
        "RepositoryFunction",
        back_populates="file",
        cascade="all, delete-orphan",
        lazy="select",
    )
    classes: Mapped[list["RepositoryClass"]] = relationship(
        "RepositoryClass",
        back_populates="file",
        cascade="all, delete-orphan",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<RepositoryFile id={self.id} path={self.path!r}>"


class RepositoryFunction(Base, UUIDMixin, TimestampMixin):
    """A function or method extracted from a repository file."""

    __tablename__ = "repository_functions"

    __table_args__ = (
        Index("ix_repository_functions_repository_id", "repository_id"),
        Index("ix_repository_functions_file_id", "file_id"),
        Index("ix_repository_functions_name", "name"),
        Index("ix_repository_functions_repo_name", "repository_id", "name"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repository_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    qualified_name: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )
    language: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    start_line: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    end_line: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    signature: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    docstring: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    return_type: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    is_async: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    is_method: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    parent_class: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    decorators: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    parameters: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="functions",
        lazy="select",
    )
    file: Mapped["RepositoryFile"] = relationship(
        "RepositoryFile",
        back_populates="functions",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<RepositoryFunction id={self.id} name={self.qualified_name!r}>"


class RepositoryClass(Base, UUIDMixin, TimestampMixin):
    """A class extracted from a repository file."""

    __tablename__ = "repository_classes"

    __table_args__ = (
        Index("ix_repository_classes_repository_id", "repository_id"),
        Index("ix_repository_classes_file_id", "file_id"),
        Index("ix_repository_classes_name", "name"),
        Index("ix_repository_classes_repo_name", "repository_id", "name"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repository_files.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    qualified_name: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )
    language: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    start_line: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    end_line: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    docstring: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    base_classes: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    decorators: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    method_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="classes",
        lazy="select",
    )
    file: Mapped["RepositoryFile"] = relationship(
        "RepositoryFile",
        back_populates="classes",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<RepositoryClass id={self.id} name={self.qualified_name!r}>"


class RepositoryPrompt(Base, UUIDMixin, TimestampMixin):
    """A prompt string extracted from a repository."""

    __tablename__ = "repository_prompts"

    __table_args__ = (
        Index("ix_repository_prompts_repository_id", "repository_id"),
        Index("ix_repository_prompts_file_id", "file_id"),
        Index("ix_repository_prompts_content_hash", "content_hash"),
        Index("ix_repository_prompts_prompt_type", "prompt_type"),
        Index("ix_repository_prompts_repo_type", "repository_id", "prompt_type"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repository_files.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    prompt_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    line_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    function_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    class_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    model_used: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    template_variables: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="prompts",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<RepositoryPrompt id={self.id} type={self.prompt_type!r}>"


class RepositoryModelUsage(Base, UUIDMixin, TimestampMixin):
    """A model usage reference extracted from a repository."""

    __tablename__ = "repository_model_usages"

    __table_args__ = (
        Index("ix_repository_model_usages_repository_id", "repository_id"),
        Index("ix_repository_model_usages_file_id", "file_id"),
        Index("ix_repository_model_usages_model_identifier", "model_identifier"),
        Index("ix_repository_model_usages_provider", "provider"),
        Index("ix_repository_model_usages_repo_provider", "repository_id", "provider"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repository_files.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    model_identifier: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    context_window: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    usage_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    line_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    function_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    usage_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="models",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<RepositoryModelUsage id={self.id} model={self.model_identifier!r}>"


class RepositoryTool(Base, UUIDMixin, TimestampMixin):
    """An AI tool registered or defined in a repository."""

    __tablename__ = "repository_tools"

    __table_args__ = (
        Index("ix_repository_tools_repository_id", "repository_id"),
        Index("ix_repository_tools_file_id", "file_id"),
        Index("ix_repository_tools_name", "name"),
        Index("ix_repository_tools_tool_type", "tool_type"),
        Index("ix_repository_tools_repo_name", "repository_id", "name"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    file_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repository_files.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    tool_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    parameters: Mapped[list[Any]] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    return_type: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    implementation_file: Mapped[Optional[str]] = mapped_column(
        String(1024),
        nullable=True,
    )
    line_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    framework: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="tools",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<RepositoryTool id={self.id} name={self.name!r}>"


class RepositoryEmbedding(Base, UUIDMixin):
    """Tracks what has been embedded to avoid re-embedding."""

    __tablename__ = "repository_embeddings"

    __table_args__ = (
        Index("ix_repository_embeddings_repository_id", "repository_id"),
        Index("ix_repository_embeddings_content_hash", "content_hash"),
        Index("ix_repository_embeddings_qdrant_point_id", "qdrant_point_id"),
        Index("ix_repository_embeddings_created_at", "created_at"),
        Index("ix_repository_embeddings_chunk_type", "chunk_type"),
        Index("ix_repository_embeddings_repo_chunk", "repository_id", "chunk_type"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    source_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    qdrant_point_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )
    embedding_model: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="embeddings",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<RepositoryEmbedding id={self.id} chunk_type={self.chunk_type!r}>"


class RepositorySummary(Base, UUIDMixin, TimestampMixin):
    """An LLM-generated or rule-based summary for a repository or sub-module."""

    __tablename__ = "repository_summaries"

    __table_args__ = (
        Index("ix_repository_summaries_repository_id", "repository_id"),
        Index("ix_repository_summaries_summary_type", "summary_type"),
        Index("ix_repository_summaries_repo_type", "repository_id", "summary_type"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    summary_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    scope: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    generated_by: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    model_used: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="summaries",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<RepositorySummary id={self.id} type={self.summary_type!r}>"


class RepositoryFinding(Base, UUIDMixin, TimestampMixin):
    """A finding or insight discovered during repository analysis."""

    __tablename__ = "repository_findings"

    __table_args__ = (
        Index("ix_repository_findings_repository_id", "repository_id"),
        Index("ix_repository_findings_finding_type", "finding_type"),
        Index("ix_repository_findings_severity", "severity"),
        Index("ix_repository_findings_repo_type", "repository_id", "finding_type"),
        Index("ix_repository_findings_repo_severity", "repository_id", "severity"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    finding_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    severity: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    file_path: Mapped[Optional[str]] = mapped_column(
        String(1024),
        nullable=True,
    )
    line_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    extra_data: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSON,
        nullable=False,
        default=dict,
        server_default=text("'{}'"),
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="findings",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<RepositoryFinding id={self.id} type={self.finding_type!r} severity={self.severity!r}>"


class RepositoryGraphNode(Base, UUIDMixin):
    """A node in the repository code graph."""

    __tablename__ = "repository_graph_nodes"

    __table_args__ = (
        UniqueConstraint("repository_id", "node_id", name="uq_graph_nodes_repo_node"),
        Index("ix_repository_graph_nodes_repository_id", "repository_id"),
        Index("ix_repository_graph_nodes_node_type", "node_type"),
        Index("ix_repository_graph_nodes_node_id", "node_id"),
        Index("ix_repository_graph_nodes_created_at", "created_at"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    node_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    node_id: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )
    label: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )
    properties: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default=text("'{}'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="graph_nodes",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<RepositoryGraphNode id={self.id} node_id={self.node_id!r}>"


class RepositoryGraphEdge(Base, UUIDMixin):
    """A directed edge in the repository code graph."""

    __tablename__ = "repository_graph_edges"

    __table_args__ = (
        Index("ix_repository_graph_edges_repository_id", "repository_id"),
        Index("ix_repository_graph_edges_source_node_id", "source_node_id"),
        Index("ix_repository_graph_edges_target_node_id", "target_node_id"),
        Index("ix_repository_graph_edges_edge_type", "edge_type"),
        Index("ix_repository_graph_edges_repo_source", "repository_id", "source_node_id"),
        Index("ix_repository_graph_edges_repo_target", "repository_id", "target_node_id"),
        Index("ix_repository_graph_edges_created_at", "created_at"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_node_id: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )
    target_node_id: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )
    edge_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    properties: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default=text("'{}'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # ─── Relationships ────────────────────────────────────────────────────────

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="graph_edges",
        lazy="select",
    )

    def __repr__(self) -> str:
        return (
            f"<RepositoryGraphEdge id={self.id} "
            f"{self.source_node_id!r} --{self.edge_type!r}--> {self.target_node_id!r}>"
        )
