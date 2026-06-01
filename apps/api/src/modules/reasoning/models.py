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
    Index,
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


# ─── Enums ────────────────────────────────────────────────────────────────────


class NodeType(str, enum.Enum):
    repository = "repository"
    domain = "domain"
    service = "service"
    package = "package"
    module = "module"
    file = "file"
    cls = "class"
    function = "function"
    prompt = "prompt"
    agent = "agent"
    tool = "tool"
    model = "model"
    workflow = "workflow"
    memory = "memory"
    deployment = "deployment"


class MemoryLayer(str, enum.Enum):
    structural = "structural"
    architectural = "architectural"
    execution = "execution"
    optimization = "optimization"
    evaluation = "evaluation"
    deployment = "deployment"


class SkillCategory(str, enum.Enum):
    research = "research"
    rag = "rag"
    coding = "coding"
    seo = "seo"
    evaluation = "evaluation"
    optimization = "optimization"
    customer_support = "customer_support"
    data_analysis = "data_analysis"
    workflow = "workflow"
    general = "general"


# ─── Models ───────────────────────────────────────────────────────────────────


class SkillLibrary(Base, UUIDMixin, TimestampMixin):
    """Extracted reusable skills from successful patterns."""

    __tablename__ = "skill_library"
    __table_args__ = (
        UniqueConstraint("name", "category", name="uq_skill_library_name_category"),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[SkillCategory] = mapped_column(
        Enum(SkillCategory, name="skillcategory"),
        nullable=False,
        index=True,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    canonical_implementation: Mapped[str] = mapped_column(Text, nullable=False)
    frameworks: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    required_tools: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    required_models: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    success_rate: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.0"
    )
    avg_complexity: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.0"
    )
    occurrence_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="1"
    )
    confidence: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5"
    )
    is_composable: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    tags: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )

    # Relationships
    versions: Mapped[list[SkillVersion]] = relationship(
        "SkillVersion",
        back_populates="skill",
        lazy="raise",
    )


class SkillVersion(Base, UUIDMixin, TimestampMixin):
    """Version history for a skill."""

    __tablename__ = "skill_versions"
    __table_args__ = (
        UniqueConstraint("skill_id", "version", name="uq_skill_versions_skill_version"),
    )

    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skill_library.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    changes: Mapped[str] = mapped_column(Text, nullable=False)
    performance_delta: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_by: Mapped[str] = mapped_column(String(50), nullable=False)

    # Relationships
    skill: Mapped[SkillLibrary] = relationship(
        "SkillLibrary",
        back_populates="versions",
        lazy="raise",
    )


class RepositoryMemory(Base, UUIDMixin, TimestampMixin):
    """Persistent layered memory for a repository."""

    __tablename__ = "repository_memory"
    __table_args__ = (
        UniqueConstraint(
            "repository_id", "layer", "key", name="uq_repository_memory_repo_layer_key"
        ),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    layer: Mapped[MemoryLayer] = mapped_column(
        Enum(MemoryLayer, name="memorylayer"),
        nullable=False,
        index=True,
    )
    key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    confidence: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.8"
    )
    importance: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="5"
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    tags: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )

    # Relationships
    repository: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )


class RepositorySnapshot(Base, UUIDMixin):
    """Point-in-time snapshot of repository state."""

    __tablename__ = "repository_snapshots"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    snapshot_type: Mapped[str] = mapped_column(String(50), nullable=False)
    state: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    analysis_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evaluation_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    optimization_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    commit_sha: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    taken_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    repository: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )


class RRTreeNode(Base, UUIDMixin, TimestampMixin):
    """
    Hierarchical tree node representing any element in a repository.
    The tree is the primary navigation structure (NOT vector similarity).
    """

    __tablename__ = "rr_tree_nodes"
    __table_args__ = (
        Index("ix_rr_tree_nodes_repo_qualified", "repository_id", "qualified_name"),
        Index("ix_rr_tree_nodes_repo_node_type", "repository_id", "node_type"),
        Index("ix_rr_tree_nodes_repo_parent", "repository_id", "parent_id"),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rr_tree_nodes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    node_type: Mapped[NodeType] = mapped_column(
        Enum(NodeType, name="nodetype"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    qualified_name: Mapped[str] = mapped_column(String(1000), nullable=False, index=True)
    file_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    line_start: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    line_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    depth: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    sibling_order: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    architecture_role: Mapped[Optional[str]] = mapped_column(
        String(100), nullable=True
    )
    language: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    attributes: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, server_default="{}"
    )
    is_entry_point: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    is_exported: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )

    # Relationships
    repository: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )
    parent: Mapped[Optional[RRTreeNode]] = relationship(
        "RRTreeNode",
        remote_side="RRTreeNode.id",
        foreign_keys=[parent_id],
        lazy="raise",
    )
    children: Mapped[list[RRTreeNode]] = relationship(
        "RRTreeNode",
        foreign_keys=[parent_id],
        back_populates="parent",
        lazy="raise",
    )
    node_index: Mapped[Optional[RRNodeIndex]] = relationship(
        "RRNodeIndex",
        back_populates="tree_node",
        uselist=False,
        lazy="raise",
    )


class RRTreeEdge(Base, UUIDMixin):
    """Edges in the tree: parent-child + cross-cutting (imports, calls, uses)."""

    __tablename__ = "rr_tree_edges"
    __table_args__ = (
        UniqueConstraint(
            "source_node_id",
            "target_node_id",
            "edge_type",
            name="uq_rr_tree_edges_source_target_type",
        ),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_node_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rr_tree_nodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_node_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rr_tree_nodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    edge_type: Mapped[str] = mapped_column(String(50), nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False, server_default="1.0")
    attributes: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, server_default="{}"
    )

    # Relationships
    source_node: Mapped[RRTreeNode] = relationship(
        "RRTreeNode",
        foreign_keys=[source_node_id],
        lazy="raise",
    )
    target_node: Mapped[RRTreeNode] = relationship(
        "RRTreeNode",
        foreign_keys=[target_node_id],
        lazy="raise",
    )


class RRNodeIndex(Base, UUIDMixin, TimestampMixin):
    """
    PageIndex: pre-computed summary and metadata for every tree node.
    This is the primary lookup structure for repository reasoning.
    Updated incrementally — never requires re-reading the full file.
    """

    __tablename__ = "rr_node_index"

    tree_node_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("rr_tree_nodes.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    purpose: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    key_concepts: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    dependencies: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    consumers: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    complexity_score: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.0"
    )
    architecture_role: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    confidence_score: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5"
    )
    generation_method: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="structural"
    )
    last_indexed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Relationships
    tree_node: Mapped[RRTreeNode] = relationship(
        "RRTreeNode",
        back_populates="node_index",
        lazy="raise",
    )


class RRReasoningSession(Base, UUIDMixin):
    """Log of reasoning queries against a repository."""

    __tablename__ = "rr_reasoning_sessions"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str] = mapped_column(String(100), nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    traversal_path: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    confidence: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5"
    )
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Relationships
    repository: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )


class RRArchitectureMetric(Base, UUIDMixin, TimestampMixin):
    """Computed architecture metrics for a repository."""

    __tablename__ = "rr_architecture_metrics"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    total_nodes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    total_edges: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    max_depth: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    avg_fan_out: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.0"
    )
    circular_deps_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    dead_code_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    god_class_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    complexity_score: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.0"
    )
    maintainability_score: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.0"
    )
    architecture_smells: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    bottlenecks: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Relationships
    repository: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )


class RRGraphView(Base, UUIDMixin, TimestampMixin):
    """Cached pre-computed graph views for Obsidian-style visualization."""

    __tablename__ = "rr_graph_views"
    __table_args__ = (
        UniqueConstraint(
            "repository_id", "view_type", name="uq_rr_graph_views_repo_view_type"
        ),
    )

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    view_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    nodes: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    edges: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    layout_hints: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, server_default="{}"
    )
    node_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    edge_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Relationships
    repository: Mapped[Repository] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )


class WorkspaceContext(Base, UUIDMixin, TimestampMixin):
    """
    Workspace-level shared knowledge — extensibility point for future Agent OS.
    NOT a full agent OS — just the context layer.
    """

    __tablename__ = "workspace_context"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "context_type",
            "key",
            name="uq_workspace_context_project_type_key",
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    context_type: Mapped[str] = mapped_column(String(50), nullable=False)
    key: Mapped[str] = mapped_column(String(255), nullable=False)
    value: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    visibility: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="project"
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    project: Mapped[Project] = relationship(
        "Project",
        foreign_keys=[project_id],
        lazy="raise",
    )


class AgentPackage(Base, UUIDMixin, TimestampMixin):
    """
    Agent package registry — agent.yaml entries.
    Validates and stores agent package manifests for marketplace-readiness.
    """

    __tablename__ = "agent_packages"
    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_agent_packages_name_version"),
    )

    repository_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("repositories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    runtime_python: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="3.12"
    )
    permissions: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    memory_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    required_env_vars: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    skill_refs: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )
    manifest: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    is_valid: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    validation_errors: Mapped[list[Any]] = mapped_column(
        JSON, nullable=False, server_default="[]"
    )

    # Relationships
    repository: Mapped[Optional[Repository]] = relationship(
        "Repository",
        foreign_keys=[repository_id],
        lazy="raise",
    )
    project: Mapped[Optional[Project]] = relationship(
        "Project",
        foreign_keys=[project_id],
        lazy="raise",
    )
