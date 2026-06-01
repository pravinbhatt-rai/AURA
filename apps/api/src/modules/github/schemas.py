from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class GitHubRepo(BaseModel):
    """A GitHub repository as returned by the GitHub API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    full_name: str
    description: Optional[str] = None
    private: bool = False
    html_url: str
    default_branch: str = "main"
    language: Optional[str] = None
    stargazers_count: int = 0
    forks_count: int = 0
    open_issues_count: int = 0
    topics: list[str] = Field(default_factory=list)
    updated_at: Optional[str] = None
    pushed_at: Optional[str] = None


class GitHubBranch(BaseModel):
    """A branch of a GitHub repository."""

    model_config = ConfigDict(from_attributes=True)

    name: str
    sha: str
    protected: bool = False


class GitHubUser(BaseModel):
    """A GitHub user or organization."""

    login: str
    id: int
    avatar_url: Optional[str] = None
    html_url: Optional[str] = None
    type: str = "User"


class GitHubInstallation(BaseModel):
    """A GitHub App installation."""

    id: int
    account: GitHubUser
    app_id: int
    target_type: str = "User"


class GitHubPushEvent(BaseModel):
    """GitHub push webhook payload (partial)."""

    ref: str
    before: str
    after: str
    repository: dict[str, Any]
    pusher: dict[str, Any] = Field(default_factory=dict)
    commits: list[dict[str, Any]] = Field(default_factory=list)
    head_commit: Optional[dict[str, Any]] = None


class GitHubInstallationEvent(BaseModel):
    """GitHub installation webhook event (partial)."""

    action: str
    installation: GitHubInstallation
    repositories: list[dict[str, Any]] = Field(default_factory=list)
    sender: Optional[GitHubUser] = None


class GitHubWebhookPayload(BaseModel):
    """
    Generic GitHub webhook payload.
    The actual structure depends on the event type;
    use the raw dict for type-specific parsing.
    """

    action: Optional[str] = None
    repository: Optional[dict[str, Any]] = None
    installation: Optional[dict[str, Any]] = None
    sender: Optional[dict[str, Any]] = None


class GitHubOAuthState(BaseModel):
    """CSRF state for GitHub OAuth flow."""

    state: str
    redirect_uri: Optional[str] = None


class GitHubTokenResponse(BaseModel):
    """GitHub OAuth access token response."""

    access_token: str
    token_type: str = "bearer"
    scope: Optional[str] = None
