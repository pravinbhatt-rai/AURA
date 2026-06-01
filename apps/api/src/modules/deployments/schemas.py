from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.modules.deployments.models import BuildStatus, DeploymentStatus, DeploymentTier

# ─── Request Schemas ──────────────────────────────────────────────────────────

_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$")
_KEY_RE = re.compile(r"^[A-Z0-9_]+$")


class CreateDeploymentRequest(BaseModel):
    repository_id: uuid.UUID
    project_id: uuid.UUID
    name: str = Field(..., min_length=3, max_length=50)
    description: Optional[str] = None
    tier: DeploymentTier = DeploymentTier.free
    env_vars: dict[str, str] = {}

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not _NAME_RE.match(v):
            raise ValueError(
                "name must be 3-50 chars, lowercase alphanumeric + hyphens, "
                "must start and end with alphanumeric"
            )
        return v


class RedeployRequest(BaseModel):
    commit_sha: Optional[str] = None
    reason: str = "manual"


class RollbackRequest(BaseModel):
    version: str


class ScaleRequest(BaseModel):
    replicas: int = Field(..., ge=1, le=10)


class AddSecretRequest(BaseModel):
    key_name: str
    value: str
    description: Optional[str] = None

    @field_validator("key_name")
    @classmethod
    def validate_key_name(cls, v: str) -> str:
        if not _KEY_RE.match(v):
            raise ValueError(
                "key_name must be uppercase alphanumeric and underscores only"
            )
        return v


# ─── Response Schemas ─────────────────────────────────────────────────────────


class DeploymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    repository_id: uuid.UUID
    name: str
    slug: str
    description: Optional[str]
    status: DeploymentStatus
    tier: DeploymentTier
    current_version: Optional[str]
    endpoint_url: Optional[str]
    replicas: int
    framework: Optional[str]
    python_version: str
    last_deployed_at: Optional[datetime]
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime


class BuildResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    deployment_id: uuid.UUID
    version: str
    status: BuildStatus
    commit_sha: Optional[str]
    commit_message: Optional[str]
    image_tag: Optional[str]
    image_size_mb: Optional[float]
    build_duration_seconds: Optional[float]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    triggered_by: str
    error_message: Optional[str]
    # build_log excluded — use streaming endpoint


class DeploymentVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version: str
    is_current: bool
    is_rollback_target: bool
    deployed_at: datetime
    agent_manifest_snapshot: dict


class DeploymentLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    level: str
    source: str
    message: str
    created_at: datetime
    metadata_: dict = Field(alias="metadata_")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class RuntimeMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    deployment_id: uuid.UUID
    request_count: int
    error_count: int
    avg_latency_ms: float
    p95_latency_ms: float
    total_tokens_used: int
    total_cost_usd: float
    active_replicas: int
    timestamp: datetime


class SecretResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key_name: str
    description: Optional[str]
    last_rotated_at: Optional[datetime]
    # value is intentionally excluded


class DeploymentDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    deployment: DeploymentResponse
    current_build: Optional[BuildResponse]
    recent_logs: list[DeploymentLogResponse]
    metrics_summary: Optional[RuntimeMetricResponse]
    versions: list[DeploymentVersionResponse]
