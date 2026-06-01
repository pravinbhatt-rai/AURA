from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, field_validator

from src.modules.registry.models import PermissionType

# ── Manifest ───────────────────────────────────────────────────────────────────

_NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,48}[a-z0-9]$")
_SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)
_VALID_PERMISSIONS = {p.value for p in PermissionType}


class AgentManifestSchema(BaseModel):
    name: str
    version: str
    description: str
    runtime: dict = {"python": "3.12"}
    entrypoint: str = "app/main.py"
    permissions: list[str] = []
    memory: Optional[dict] = None
    models: list[str] = []
    tools: list[str] = []
    resources: dict = {"memory_mb": 256, "cpu_millicores": 100}

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not _NAME_RE.match(v):
            raise ValueError(
                "name must match ^[a-z][a-z0-9-]{1,48}[a-z0-9]$ "
                "(lowercase, hyphens allowed, 3-50 chars)"
            )
        return v

    @field_validator("version")
    @classmethod
    def validate_version(cls, v: str) -> str:
        if not _SEMVER_RE.match(v):
            raise ValueError(f"version '{v}' is not valid semver (e.g. 1.0.0, 2.1.0-beta)")
        return v

    @field_validator("permissions")
    @classmethod
    def validate_permissions(cls, v: list[str]) -> list[str]:
        invalid = [p for p in v if p not in _VALID_PERMISSIONS]
        if invalid:
            raise ValueError(
                f"Unknown permissions: {invalid}. "
                f"Allowed: {sorted(_VALID_PERMISSIONS)}"
            )
        return v


# ── Registry requests ──────────────────────────────────────────────────────────


class PublishPackageRequest(BaseModel):
    manifest: AgentManifestSchema
    readme: Optional[str] = None
    changelog: Optional[str] = None
    is_public: bool = True
    license: str = "MIT"
    source_url: Optional[str] = None


class SearchPackagesRequest(BaseModel):
    query: Optional[str] = None
    category: Optional[str] = None
    certification_level: Optional[str] = None
    is_official: Optional[bool] = None
    limit: int = 20
    offset: int = 0


class InstallPackageRequest(BaseModel):
    package_name: str
    version: Optional[str] = None
    project_id: uuid.UUID
    alias: Optional[str] = None
    config_overrides: dict = {}


# ── Registry responses ─────────────────────────────────────────────────────────


class RegistryPackageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str
    status: str
    category: str
    latest_version: Optional[str]
    certification_level: str
    total_installs: int
    is_official: bool
    tags: list[Any]
    created_at: datetime
    updated_at: datetime


class RegistryVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    package_id: uuid.UUID
    version: str
    manifest: Any
    permissions: list[Any]
    models: list[Any]
    tools: list[Any]
    download_count: int
    is_prerelease: bool
    published_at: Optional[datetime]
    created_at: datetime


class InstallationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    package_id: uuid.UUID
    version_id: Optional[uuid.UUID]
    project_id: uuid.UUID
    status: str
    alias: Optional[str]
    installed_at: Optional[datetime]
    created_at: datetime


class CertificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    level: str
    overall_score: Optional[float]
    certificate_id: str
    issued_at: datetime
    passed_checks: list[Any]
    failed_checks: list[Any]


class WorkspaceAgentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    installation_id: uuid.UUID
    package_id: Optional[uuid.UUID]
    role: str
    is_active: bool
    priority: int
    created_at: datetime
