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
    from src.modules.users.models import User
    from src.modules.projects.models import Project


# ── Enums ──────────────────────────────────────────────────────────────────────


class PackageStatus(str, enum.Enum):
    draft = "draft"
    published = "published"
    deprecated = "deprecated"
    archived = "archived"


class InstallationStatus(str, enum.Enum):
    pending = "pending"
    installing = "installing"
    running = "running"
    stopped = "stopped"
    failed = "failed"
    uninstalled = "uninstalled"


class CertificationLevel(str, enum.Enum):
    none = "none"
    verified = "verified"
    certified = "certified"
    enterprise_ready = "enterprise_ready"
    optimized = "optimized"
    secure = "secure"


class PermissionType(str, enum.Enum):
    internet = "internet"
    filesystem = "filesystem"
    memory = "memory"
    database = "database"
    email = "email"
    browser = "browser"
    voice = "voice"
    external_api = "external_api"


# ── Core Registry ──────────────────────────────────────────────────────────────


class RegistryPackage(Base, UUIDMixin, TimestampMixin):
    """A published agent package in the registry."""

    __tablename__ = "registry_packages"

    __table_args__ = (
        Index("ix_registry_packages_name", "name"),
        Index("ix_registry_packages_slug", "slug"),
        Index("ix_registry_packages_status", "status"),
        Index("ix_registry_packages_category", "category"),
        Index("ix_registry_packages_publisher_id", "publisher_id"),
    )

    publisher_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
    )
    slug: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    status: Mapped[PackageStatus] = mapped_column(
        Enum(
            "draft",
            "published",
            "deprecated",
            "archived",
            name="package_status_enum",
            create_type=False,
        ),
        nullable=False,
        default=PackageStatus.draft,
        server_default="draft",
        index=True,
    )
    category: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="general",
        server_default="general",
        index=True,
    )
    tags: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    latest_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    total_installs: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    certification_level: Mapped[CertificationLevel] = mapped_column(
        Enum(
            "none",
            "verified",
            "certified",
            "enterprise_ready",
            "optimized",
            "secure",
            name="registry_certification_level_enum",
            create_type=False,
        ),
        nullable=False,
        default=CertificationLevel.none,
        server_default="none",
    )
    is_public: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    is_official: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    license: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="MIT",
        server_default="MIT",
    )
    homepage_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    readme: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    icon_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    versions: Mapped[list["RegistryVersion"]] = relationship(
        "RegistryVersion",
        back_populates="package",
        cascade="all, delete-orphan",
        lazy="select",
    )
    installations: Mapped[list["RegistryInstallation"]] = relationship(
        "RegistryInstallation",
        back_populates="package",
        cascade="all, delete-orphan",
        lazy="select",
    )
    reviews: Mapped[list["RegistryReview"]] = relationship(
        "RegistryReview",
        back_populates="package",
        cascade="all, delete-orphan",
        lazy="select",
    )
    rating: Mapped[Optional["RegistryRating"]] = relationship(
        "RegistryRating",
        back_populates="package",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )


class RegistryVersion(Base, UUIDMixin, TimestampMixin):
    """A specific version of a registry package."""

    __tablename__ = "registry_versions"

    __table_args__ = (
        UniqueConstraint("package_id", "version", name="uq_registry_versions_package_version"),
        Index("ix_registry_versions_package_id", "package_id"),
    )

    package_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_packages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    manifest: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
    )
    runtime_python: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="3.12",
        server_default="3.12",
    )
    entrypoint: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        default="app/main.py",
        server_default="app/main.py",
    )
    permissions: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    models: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    tools: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    memory_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    min_memory_mb: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=256,
        server_default="256",
    )
    min_cpu_millicores: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=100,
        server_default="100",
    )
    artifact_path: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    artifact_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    signature: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    changelog: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    download_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    is_prerelease: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    package: Mapped["RegistryPackage"] = relationship(
        "RegistryPackage",
        back_populates="versions",
        lazy="select",
    )
    dependencies: Mapped[list["RegistryDependency"]] = relationship(
        "RegistryDependency",
        back_populates="version",
        cascade="all, delete-orphan",
        lazy="select",
    )
    certification: Mapped[Optional["RegistryCertification"]] = relationship(
        "RegistryCertification",
        back_populates="version",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    capabilities: Mapped[list["AgentCapability"]] = relationship(
        "AgentCapability",
        back_populates="version",
        cascade="all, delete-orphan",
        lazy="select",
    )


class RegistryDependency(Base, UUIDMixin, TimestampMixin):
    """Package-to-package dependencies."""

    __tablename__ = "registry_dependencies"

    __table_args__ = (
        Index("ix_registry_dependencies_version_id", "version_id"),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    depends_on_name: Mapped[str] = mapped_column(String(255), nullable=False)
    depends_on_version: Mapped[str] = mapped_column(String(50), nullable=False)
    is_optional: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    dependency_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="runtime",
        server_default="runtime",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    version: Mapped["RegistryVersion"] = relationship(
        "RegistryVersion",
        back_populates="dependencies",
        lazy="select",
    )


class RegistryInstallation(Base, UUIDMixin, TimestampMixin):
    """An installed instance of a registry package."""

    __tablename__ = "registry_installations"

    __table_args__ = (
        Index("ix_registry_installations_package_id", "package_id"),
        Index("ix_registry_installations_project_id", "project_id"),
        Index("ix_registry_installations_status", "status"),
    )

    package_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_packages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    installed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[InstallationStatus] = mapped_column(
        Enum(
            "pending",
            "installing",
            "running",
            "stopped",
            "failed",
            "uninstalled",
            name="installation_status_enum",
            create_type=False,
        ),
        nullable=False,
        default=InstallationStatus.pending,
        server_default="pending",
        index=True,
    )
    alias: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    config_overrides: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    allocated_memory_mb: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=256,
        server_default="256",
    )
    installed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    last_started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    version_pinned: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    package: Mapped["RegistryPackage"] = relationship(
        "RegistryPackage",
        back_populates="installations",
        lazy="select",
    )
    permissions: Mapped[list["RegistryPermission"]] = relationship(
        "RegistryPermission",
        back_populates="installation",
        cascade="all, delete-orphan",
        lazy="select",
    )
    workspace_agent: Mapped[Optional["WorkspaceAgent"]] = relationship(
        "WorkspaceAgent",
        back_populates="installation",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    runtime_profile: Mapped[Optional["AgentRuntimeProfile"]] = relationship(
        "AgentRuntimeProfile",
        back_populates="installation",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    tasks: Mapped[list["AgentTask"]] = relationship(
        "AgentTask",
        back_populates="installation",
        cascade="all, delete-orphan",
        lazy="select",
    )


class RegistryCertification(Base, UUIDMixin, TimestampMixin):
    """Certification record for a package version."""

    __tablename__ = "registry_certifications"

    __table_args__ = (
        Index("ix_registry_certifications_version_id", "version_id"),
        Index("ix_registry_certifications_level", "level"),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_versions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    level: Mapped[CertificationLevel] = mapped_column(
        Enum(
            "none",
            "verified",
            "certified",
            "enterprise_ready",
            "optimized",
            "secure",
            name="registry_certification_level_enum",
            create_type=False,
        ),
        nullable=False,
        default=CertificationLevel.none,
        server_default="none",
        index=True,
    )
    analysis_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evaluation_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    security_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    overall_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    passed_checks: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    failed_checks: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=list,
        server_default="[]",
    )
    certificate_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
    )
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    version: Mapped["RegistryVersion"] = relationship(
        "RegistryVersion",
        back_populates="certification",
        lazy="select",
    )


class RegistryPermission(Base, UUIDMixin, TimestampMixin):
    """Permission grants for an installation."""

    __tablename__ = "registry_permissions"

    __table_args__ = (
        UniqueConstraint(
            "installation_id", "permission", name="uq_registry_permissions_installation_permission"
        ),
        Index("ix_registry_permissions_installation_id", "installation_id"),
        Index("ix_registry_permissions_permission", "permission"),
    )

    installation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_installations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    permission: Mapped[PermissionType] = mapped_column(
        Enum(
            "internet",
            "filesystem",
            "memory",
            "database",
            "email",
            "browser",
            "voice",
            "external_api",
            name="permission_type_enum",
            create_type=False,
        ),
        nullable=False,
        index=True,
    )
    granted_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    installation: Mapped["RegistryInstallation"] = relationship(
        "RegistryInstallation",
        back_populates="permissions",
        lazy="select",
    )


class RegistryReview(Base, UUIDMixin, TimestampMixin):
    """User reviews for marketplace packages."""

    __tablename__ = "registry_reviews"

    __table_args__ = (
        UniqueConstraint(
            "package_id", "reviewer_id", name="uq_registry_reviews_package_reviewer"
        ),
        Index("ix_registry_reviews_package_id", "package_id"),
        Index("ix_registry_reviews_reviewer_id", "reviewer_id"),
    )

    package_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_packages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_verified_install: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    is_published: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    package: Mapped["RegistryPackage"] = relationship(
        "RegistryPackage",
        back_populates="reviews",
        lazy="select",
    )


class RegistryRating(Base, UUIDMixin, TimestampMixin):
    """Aggregated rating per package."""

    __tablename__ = "registry_ratings"

    package_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_packages.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    avg_rating: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
        server_default="0.0",
    )
    total_reviews: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    five_star: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    four_star: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    three_star: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    two_star: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    one_star: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    package: Mapped["RegistryPackage"] = relationship(
        "RegistryPackage",
        back_populates="rating",
        lazy="select",
    )


class WorkspaceAgent(Base, UUIDMixin, TimestampMixin):
    """An agent assigned to a project workspace."""

    __tablename__ = "workspace_agents"

    __table_args__ = (
        Index("ix_workspace_agents_project_id", "project_id"),
        Index("ix_workspace_agents_installation_id", "installation_id"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    installation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_installations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    package_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_packages.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    role: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="worker",
        server_default="worker",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    priority: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=5,
        server_default="5",
    )
    config: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    installation: Mapped["RegistryInstallation"] = relationship(
        "RegistryInstallation",
        back_populates="workspace_agent",
        lazy="select",
    )


class AgentMessage(Base, UUIDMixin):
    """Communication contract: message between agents or user→agent."""

    __tablename__ = "agent_messages"

    __table_args__ = (
        Index("ix_agent_messages_project_id", "project_id"),
    )

    from_agent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_installations.id", ondelete="SET NULL"),
        nullable=True,
    )
    to_agent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_installations.id", ondelete="SET NULL"),
        nullable=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    message_type: Mapped[str] = mapped_column(String(50), nullable=False)
    payload: Mapped[Any] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )
    correlation_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class AgentTask(Base, UUIDMixin, TimestampMixin):
    """Task queue record for agent work items."""

    __tablename__ = "agent_tasks"

    __table_args__ = (
        Index("ix_agent_tasks_installation_id", "installation_id"),
        Index("ix_agent_tasks_project_id", "project_id"),
        Index("ix_agent_tasks_task_type", "task_type"),
        Index("ix_agent_tasks_status", "status"),
    )

    installation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_installations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    payload: Mapped[Any] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="queued",
        server_default="queued",
    )
    priority: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=5,
        server_default="5",
    )
    result: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    installation: Mapped["RegistryInstallation"] = relationship(
        "RegistryInstallation",
        back_populates="tasks",
        lazy="select",
    )


class AgentCapability(Base, UUIDMixin, TimestampMixin):
    """Declared capabilities of a package version."""

    __tablename__ = "agent_capabilities"

    __table_args__ = (
        UniqueConstraint(
            "version_id", "capability_name", name="uq_agent_capabilities_version_name"
        ),
        Index("ix_agent_capabilities_version_id", "version_id"),
        Index("ix_agent_capabilities_capability_name", "capability_name"),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    capability_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    capability_type: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    input_schema: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    output_schema: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)

    # ── Relationships ──────────────────────────────────────────────────────────
    version: Mapped["RegistryVersion"] = relationship(
        "RegistryVersion",
        back_populates="capabilities",
        lazy="select",
    )


class AgentRuntimeProfile(Base, UUIDMixin, TimestampMixin):
    """Runtime configuration profile for an agent installation."""

    __tablename__ = "agent_runtime_profiles"

    installation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("registry_installations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    python_version: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="3.12",
        server_default="3.12",
    )
    environment_vars: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    resource_limits: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    scaling_config: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    health_check_path: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="/health",
        server_default="/health",
    )
    restart_policy: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="always",
        server_default="always",
    )
    network_policy: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    installation: Mapped["RegistryInstallation"] = relationship(
        "RegistryInstallation",
        back_populates="runtime_profile",
        lazy="select",
    )


class RegistryAuditLog(Base, UUIDMixin):
    """Security audit trail for registry operations."""

    __tablename__ = "registry_audit_logs"

    __table_args__ = (
        Index("ix_registry_audit_logs_action", "action"),
        Index("ix_registry_audit_logs_user_id", "user_id"),
    )

    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(255), nullable=False)
    details: Mapped[Any] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
