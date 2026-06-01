from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from src.modules.projects.models import ProjectRole, ProjectStatus
from src.modules.users.schemas import UserResponse

_GITHUB_URL_PATTERN = re.compile(
    r"^https?://(?:www\.)?github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$"
)


# ─── Project schemas ──────────────────────────────────────────────────────────────

class ProjectBase(BaseModel):
    """Shared project fields."""

    model_config = ConfigDict(from_attributes=True)

    name: str = Field(..., min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=2000)
    github_repo_url: Optional[str] = Field(None, max_length=2048)
    is_public: bool = False

    @field_validator("github_repo_url", mode="before")
    @classmethod
    def validate_github_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        if not _GITHUB_URL_PATTERN.match(v):
            raise ValueError("Must be a valid GitHub repository URL")
        return v

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        return v.strip()


class ProjectCreate(ProjectBase):
    """Request schema for creating a new project."""
    pass


class ProjectUpdate(BaseModel):
    """Request schema for updating a project."""

    model_config = ConfigDict(from_attributes=True)

    name: Optional[str] = Field(None, min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=2000)
    github_repo_url: Optional[str] = Field(None, max_length=2048)
    is_public: Optional[bool] = None

    @field_validator("github_repo_url", mode="before")
    @classmethod
    def validate_github_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        if not _GITHUB_URL_PATTERN.match(v):
            raise ValueError("Must be a valid GitHub repository URL")
        return v

    @model_validator(mode="after")
    def at_least_one_field(self) -> "ProjectUpdate":
        if all(
            v is None
            for v in [self.name, self.description, self.github_repo_url, self.is_public]
        ):
            raise ValueError("At least one field must be provided for update")
        return self


# ─── Response schemas ─────────────────────────────────────────────────────────────

class ProjectMemberResponse(BaseModel):
    """Project member details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    user_id: uuid.UUID
    role: ProjectRole
    invited_by: Optional[uuid.UUID] = None
    created_at: datetime
    user: Optional[UserResponse] = None


class ProjectListItem(BaseModel):
    """Lightweight project item for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: Optional[str] = None
    status: ProjectStatus
    is_public: bool
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    member_count: int = 0


class ProjectResponse(BaseModel):
    """Full project response with owner details and member count."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: Optional[str] = None
    status: ProjectStatus
    github_repo_url: Optional[str] = None
    is_public: bool
    owner_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    member_count: int = 0
    owner: Optional[UserResponse] = None


# ─── Member management schemas ────────────────────────────────────────────────────

class InviteMemberRequest(BaseModel):
    """Request to invite a user to a project."""

    email: str = Field(..., description="Email of the user to invite")
    role: ProjectRole = Field(default=ProjectRole.MEMBER)

    @field_validator("role")
    @classmethod
    def cannot_invite_as_owner(cls, v: ProjectRole) -> ProjectRole:
        if v == ProjectRole.OWNER:
            raise ValueError("Cannot invite a user with OWNER role — transfer ownership instead")
        return v


class UpdateMemberRoleRequest(BaseModel):
    """Request to update a member's role."""

    role: ProjectRole

    @field_validator("role")
    @classmethod
    def cannot_set_owner_via_update(cls, v: ProjectRole) -> ProjectRole:
        if v == ProjectRole.OWNER:
            raise ValueError("Cannot set OWNER role via this endpoint — use ownership transfer")
        return v
