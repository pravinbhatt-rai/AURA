from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.modules.repositories.models import IngestionStatus

# GitHub HTTPS URL pattern — must point to a repo, not just github.com
_GITHUB_REPO_URL_PATTERN = re.compile(
    r"^https://(?:www\.)?github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?/?$"
)


# ─── Repository import / create ───────────────────────────────────────────────


class RepositoryImportRequest(BaseModel):
    """Request body for importing a GitHub repository."""

    github_url: str = Field(
        ...,
        description="Full HTTPS GitHub repository URL (e.g. https://github.com/owner/repo)",
        examples=["https://github.com/openai/openai-python"],
    )
    project_id: uuid.UUID = Field(
        ...,
        description="Project to associate this repository with",
    )
    branch: Optional[str] = Field(
        default="main",
        max_length=255,
        description="Branch to index (defaults to the repository default branch)",
    )

    @field_validator("github_url")
    @classmethod
    def validate_github_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not _GITHUB_REPO_URL_PATTERN.match(v):
            raise ValueError(
                "Must be a valid HTTPS GitHub repository URL "
                "(e.g. https://github.com/owner/repo)"
            )
        # Strip .git suffix for consistency
        if v.endswith(".git"):
            v = v[:-4]
        return v

    @field_validator("branch")
    @classmethod
    def validate_branch(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if not v:
                return "main"
        return v


# ─── Repository responses ─────────────────────────────────────────────────────


class RepositoryResponse(BaseModel):
    """Full repository details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    description: Optional[str] = None
    github_url: Optional[str] = None
    github_owner: Optional[str] = None
    github_repo: Optional[str] = None
    github_default_branch: Optional[str] = None
    ingestion_status: IngestionStatus
    ingestion_error: Optional[str] = None
    primary_language: Optional[str] = None
    detected_frameworks: list[Any] = Field(default_factory=list)
    file_count: int = 0
    total_lines: int = 0
    last_commit_sha: Optional[str] = None
    last_indexed_at: Optional[datetime] = None
    architecture_summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class RepositoryListItem(BaseModel):
    """Lightweight repository item for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    ingestion_status: IngestionStatus
    primary_language: Optional[str] = None
    detected_frameworks: list[Any] = Field(default_factory=list)
    file_count: int = 0
    last_indexed_at: Optional[datetime] = None
    created_at: datetime


# ─── Architecture ─────────────────────────────────────────────────────────────


class AgentInfo(BaseModel):
    """Summary of a detected agent within a repository."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    agent_type: Optional[str] = None
    framework: Optional[str] = None
    tools: list[str] = Field(default_factory=list)
    models: list[str] = Field(default_factory=list)
    prompts_count: int = 0


class PromptInfo(BaseModel):
    """Lightweight prompt detail for listing."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: Optional[str] = None
    prompt_type: str
    content_preview: str = Field(
        ...,
        description="First 200 characters of the prompt content",
    )
    file_path: Optional[str] = None
    model_used: Optional[str] = None

    @classmethod
    def from_prompt(cls, prompt: Any) -> "PromptInfo":
        file_path: Optional[str] = None
        # file_id is set but path needs to be resolved externally
        return cls(
            id=prompt.id,
            name=prompt.name,
            prompt_type=prompt.prompt_type,
            content_preview=prompt.content[:200],
            file_path=file_path,
            model_used=prompt.model_used,
        )


class ModelInfo(BaseModel):
    """Summary of an AI model used within a repository."""

    model_config = ConfigDict(from_attributes=True)

    model_identifier: str
    provider: str
    context_window: Optional[int] = None
    usage_count: int = 0
    files_using: list[str] = Field(
        default_factory=list,
        description="File paths where this model is referenced",
    )


class ToolInfo(BaseModel):
    """Summary of a tool defined in a repository."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    tool_type: str
    description: Optional[str] = None
    parameters_count: int = 0
    framework: Optional[str] = None
    file_path: Optional[str] = None


class GraphStats(BaseModel):
    """Statistics about a repository's code graph."""

    nodes: int = 0
    edges: int = 0
    node_types: dict[str, int] = Field(default_factory=dict)


class ArchitectureResponse(BaseModel):
    """Full architecture overview of a repository."""

    repository_id: uuid.UUID
    summary: Optional[str] = None
    agents: list[AgentInfo] = Field(default_factory=list)
    models: list[ModelInfo] = Field(default_factory=list)
    tools: list[ToolInfo] = Field(default_factory=list)
    prompts: list[PromptInfo] = Field(default_factory=list)
    graph_stats: GraphStats = Field(default_factory=GraphStats)


# ─── Query ────────────────────────────────────────────────────────────────────


class RepositoryQueryRequest(BaseModel):
    """Request body for querying a repository's knowledge base."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Natural language question about the repository",
    )
    max_results: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum number of results to return",
    )
    include_types: Optional[list[str]] = Field(
        default=None,
        description="Filter results by chunk type: file, function, class, prompt, summary",
    )


class QueryResult(BaseModel):
    """A single result from a repository query."""

    chunk_type: str
    source_id: str
    content: str
    similarity_score: float = Field(ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RepositoryQueryResponse(BaseModel):
    """Response from a repository query."""

    query: str
    repository_id: uuid.UUID
    results: list[QueryResult] = Field(default_factory=list)


# ─── Ingestion status ─────────────────────────────────────────────────────────


class IngestionStatusResponse(BaseModel):
    """Real-time ingestion progress for a repository."""

    model_config = ConfigDict(from_attributes=True)

    repository_id: uuid.UUID
    status: IngestionStatus
    progress_percent: int = Field(ge=0, le=100, default=0)
    current_step: Optional[str] = None
    files_total: int = 0
    files_scanned: int = 0
    embeddings_total: int = 0
    embeddings_created: int = 0
    error: Optional[str] = None


# ─── Summary ─────────────────────────────────────────────────────────────────


class SummaryResponse(BaseModel):
    """A repository summary entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: uuid.UUID
    summary_type: str
    title: str
    content: str
    scope: Optional[str] = None
    generated_by: str
    model_used: Optional[str] = None
    created_at: datetime
    updated_at: datetime
