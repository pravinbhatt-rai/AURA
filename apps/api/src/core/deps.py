from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Optional

import structlog
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.session import get_db
from src.core.exceptions.base import ForbiddenError, UnauthorizedError
from src.modules.projects.models import ProjectRole
from src.modules.users.models import User
from src.repositories.project_repository import ProjectRepository

logger = structlog.get_logger(__name__)

# OAuth2 bearer scheme
_bearer_scheme = HTTPBearer(auto_error=False)


# ─── Database ──────────────────────────────────────────────────────────────────


async def get_session(session: AsyncSession = Depends(get_db)) -> AsyncSession:
    """
    FastAPI dependency that returns an async database session.

    This is a thin wrapper around get_db that allows test overrides
    to work correctly via dependency_overrides.
    """
    return session


# ─── Auth dependencies ──────────────────────────────────────────────────────────


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    """
    Extract and validate Bearer token from Authorization header.
    Returns the authenticated user.
    """
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError(message="Authentication credentials were not provided")

    from src.services.auth_service import AuthService

    auth_service = AuthService(session)
    user = await auth_service.get_current_user(credentials.credentials)
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Returns authenticated user, ensuring their account is active."""
    if not current_user.is_active:
        raise UnauthorizedError(message="Your account has been disabled")
    return current_user


async def get_current_verified_user(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Returns authenticated user, ensuring their email is verified."""
    if not current_user.is_verified:
        raise ForbiddenError(
            message="Please verify your email address before performing this action"
        )
    return current_user


async def get_current_superuser(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Returns authenticated user, ensuring they are a superuser."""
    if not current_user.is_superuser:
        raise ForbiddenError(message="This action requires superuser privileges")
    return current_user


# ─── Project role dependencies ───────────────────────────────────────────────────


async def get_project_member_role(
    project_id: uuid.UUID,
    user_id: uuid.UUID,
    session: AsyncSession,
) -> Optional[ProjectRole]:
    """Get a user's role in a project, or None if not a member."""
    repo = ProjectRepository(session)
    return await repo.get_member_role(project_id, user_id)


def require_project_role(allowed_roles: list[ProjectRole]) -> Callable:  # type: ignore[type-arg]
    """
    Dependency factory for project-level role checking.

    Usage:
        @router.delete("/{project_id}")
        async def delete_project(
            project_id: UUID,
            current_user: User = Depends(get_current_active_user),
            session: AsyncSession = Depends(get_session),
            _: None = Depends(require_project_role([ProjectRole.OWNER])),
        ):
    """

    async def _check_role(
        project_id: uuid.UUID,
        current_user: User = Depends(get_current_active_user),
        session: AsyncSession = Depends(get_session),
    ) -> User:
        role = await get_project_member_role(project_id, current_user.id, session)
        if role is None or role not in allowed_roles:
            raise ForbiddenError(
                message="You do not have sufficient permissions for this action"
            )
        return current_user

    return _check_role


# ─── Request utilities ────────────────────────────────────────────────────────────


def get_request_id(request: Request) -> str:
    """Get the X-Request-ID from the current request state."""
    return getattr(request.state, "request_id", "unknown")
