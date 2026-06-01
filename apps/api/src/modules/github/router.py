from __future__ import annotations

import secrets
from typing import Any, Optional
from urllib.parse import urlencode

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.deps import get_current_active_user, get_session
from src.core.exceptions.base import ForbiddenError, ServiceUnavailableError, ValidationError
from src.modules.github.schemas import GitHubBranch, GitHubRepo
from src.modules.users.models import User

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/github", tags=["GitHub"])

# GitHub OAuth constants
GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_API_BASE = "https://api.github.com"

# In production this should be stored in Redis per user session with expiry
_oauth_states: dict[str, str] = {}  # state -> user_id


# ─── Helpers ──────────────────────────────────────────────────────────────────


def _get_github_settings() -> tuple[str, str, str]:
    """Return (client_id, client_secret, redirect_uri) or raise if not configured."""
    settings = get_settings()
    client_id = getattr(settings, "GITHUB_CLIENT_ID", "")
    client_secret = getattr(settings, "GITHUB_CLIENT_SECRET", "")
    redirect_uri = getattr(
        settings,
        "GITHUB_REDIRECT_URI",
        f"{getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')}/github/callback",
    )
    if not client_id or not client_secret:
        raise ServiceUnavailableError(
            message="GitHub OAuth is not configured on this server"
        )
    return client_id, client_secret, redirect_uri


async def _get_github_token_for_user(user: User) -> str:
    """
    Retrieve the stored GitHub OAuth token for the user.
    Raises ForbiddenError if not connected.

    NOTE: The full implementation should store tokens in a dedicated
    user_integrations table. This implementation reads from a hypothetical
    settings column; if the User model is extended with a settings JSON field
    (or a UserIntegration model is added), update this method accordingly.
    """
    settings_dict = getattr(user, "settings", None)
    token = (settings_dict or {}).get("github_token") if settings_dict is not None else None
    if not token:
        raise ForbiddenError(
            message=(
                "Your GitHub account is not connected. "
                "Visit /api/v1/github/auth to authorize."
            )
        )
    return token


async def _github_api_get(
    endpoint: str,
    token: str,
    params: Optional[dict[str, Any]] = None,
) -> Any:
    """
    Make an authenticated GET request to the GitHub API.
    Returns parsed JSON.
    """
    import httpx

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    url = f"{GITHUB_API_BASE}{endpoint}"

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(url, headers=headers, params=params or {})

    if response.status_code == 401:
        raise ForbiddenError(
            message="GitHub token is invalid or expired. Please reconnect your GitHub account."
        )
    if response.status_code == 403:
        raise ForbiddenError(
            message="Insufficient GitHub permissions for this operation."
        )
    if not response.is_success:
        raise ServiceUnavailableError(
            message=f"GitHub API returned {response.status_code}: {response.text[:200]}"
        )

    return response.json()


# ─── Endpoints ────────────────────────────────────────────────────────────────


@router.get(
    "/auth",
    status_code=status.HTTP_302_FOUND,
    summary="Start GitHub OAuth flow",
    description=(
        "Redirects the user to GitHub's OAuth authorization page. "
        "After authorization, GitHub redirects back to /github/callback."
    ),
)
async def github_auth(
    current_user: User = Depends(get_current_active_user),
) -> RedirectResponse:
    client_id, _, redirect_uri = _get_github_settings()

    state = secrets.token_urlsafe(32)
    _oauth_states[state] = str(current_user.id)

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": "repo,read:user,read:org",
        "state": state,
    }
    auth_url = f"{GITHUB_AUTHORIZE_URL}?{urlencode(params)}"
    logger.info("GitHub OAuth redirect initiated", user_id=str(current_user.id))
    return RedirectResponse(url=auth_url, status_code=status.HTTP_302_FOUND)


@router.get(
    "/callback",
    response_model=dict[str, str],
    status_code=status.HTTP_200_OK,
    summary="GitHub OAuth callback",
    description=(
        "Handle the OAuth callback from GitHub. "
        "Exchanges the code for an access token and stores it for the user."
    ),
)
async def github_callback(
    code: str = Query(..., description="Authorization code from GitHub"),
    state: str = Query(..., description="CSRF state token"),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    import httpx

    # Validate state
    user_id = _oauth_states.pop(state, None)
    if user_id is None:
        raise ValidationError(
            message="Invalid or expired OAuth state. Please restart the authorization flow."
        )

    client_id, client_secret, redirect_uri = _get_github_settings()

    # Exchange code for token
    async with httpx.AsyncClient(timeout=15.0) as client:
        token_response = await client.post(
            GITHUB_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
            headers={"Accept": "application/json"},
        )

    if not token_response.is_success:
        raise ServiceUnavailableError(
            message="Failed to exchange OAuth code with GitHub"
        )

    token_data = token_response.json()
    access_token = token_data.get("access_token")
    if not access_token:
        error = token_data.get("error_description", "No access_token returned")
        raise ValidationError(message=f"GitHub OAuth error: {error}")

    # Persist the token on the user record.
    # NOTE: When a UserIntegration model / user settings column is available,
    # update this to write to that table/column instead.
    from src.repositories.user_repository import UserRepository

    import uuid as _uuid

    user_repo = UserRepository(session)
    user = await user_repo.get_by_id_or_404(_uuid.UUID(user_id))

    # Store token using settings dict if the User model supports it.
    current_settings: dict[str, Any] = dict(getattr(user, "settings", None) or {})
    current_settings["github_token"] = access_token
    # Only write back if the model supports a settings field
    if hasattr(user, "settings"):
        await user_repo.update(user.id, {"settings": current_settings})

    logger.info("GitHub account connected", user_id=user_id)
    return {"message": "GitHub account connected successfully"}


@router.get(
    "/repos",
    response_model=list[GitHubRepo],
    status_code=status.HTTP_200_OK,
    summary="List user's GitHub repositories",
    description=(
        "List repositories the authenticated user has access to via GitHub. "
        "Requires a connected GitHub account."
    ),
)
async def list_github_repos(
    per_page: int = Query(default=30, ge=1, le=100, description="Results per page"),
    page: int = Query(default=1, ge=1, description="Page number"),
    visibility: str = Query(
        default="all",
        description="Repository visibility: all, public, private",
    ),
    current_user: User = Depends(get_current_active_user),
) -> list[GitHubRepo]:
    token = await _get_github_token_for_user(current_user)

    data = await _github_api_get(
        "/user/repos",
        token,
        params={
            "per_page": per_page,
            "page": page,
            "visibility": visibility,
            "sort": "updated",
            "direction": "desc",
        },
    )

    return [
        GitHubRepo(
            id=r["id"],
            name=r["name"],
            full_name=r["full_name"],
            description=r.get("description"),
            private=r.get("private", False),
            html_url=r["html_url"],
            default_branch=r.get("default_branch", "main"),
            language=r.get("language"),
            stargazers_count=r.get("stargazers_count", 0),
            forks_count=r.get("forks_count", 0),
            open_issues_count=r.get("open_issues_count", 0),
            topics=r.get("topics", []),
            updated_at=r.get("updated_at"),
            pushed_at=r.get("pushed_at"),
        )
        for r in data
        if isinstance(r, dict)
    ]


@router.get(
    "/repos/{owner}/{repo}/branches",
    response_model=list[GitHubBranch],
    status_code=status.HTTP_200_OK,
    summary="List repository branches",
    description="List branches of a GitHub repository. Requires a connected GitHub account.",
)
async def list_repo_branches(
    owner: str,
    repo: str,
    per_page: int = Query(default=30, ge=1, le=100),
    page: int = Query(default=1, ge=1),
    current_user: User = Depends(get_current_active_user),
) -> list[GitHubBranch]:
    token = await _get_github_token_for_user(current_user)

    data = await _github_api_get(
        f"/repos/{owner}/{repo}/branches",
        token,
        params={"per_page": per_page, "page": page},
    )

    return [
        GitHubBranch(
            name=b["name"],
            sha=b["commit"]["sha"],
            protected=b.get("protected", False),
        )
        for b in data
        if isinstance(b, dict)
    ]


@router.delete(
    "/disconnect",
    response_model=dict[str, str],
    status_code=status.HTTP_200_OK,
    summary="Disconnect GitHub account",
    description="Remove the stored GitHub OAuth token from the user's account.",
)
async def disconnect_github(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    from src.repositories.user_repository import UserRepository

    user_repo = UserRepository(session)

    current_settings: dict[str, Any] = dict(getattr(current_user, "settings", None) or {})
    if "github_token" not in current_settings:
        return {"message": "GitHub account was not connected"}

    current_settings.pop("github_token", None)
    # Only write back if the model supports a settings field
    if hasattr(current_user, "settings"):
        await user_repo.update(current_user.id, {"settings": current_settings})

    logger.info("GitHub account disconnected", user_id=str(current_user.id))
    return {"message": "GitHub account disconnected successfully"}
