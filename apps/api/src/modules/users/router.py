from __future__ import annotations

import uuid

import structlog
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User
from src.modules.users.schemas import (
    APIKeyCreateRequest,
    APIKeyCreateResponse,
    APIKeyResponse,
    UserResponse,
    UserUpdate,
)
from src.services.user_service import UserService

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current user profile",
    description="Returns the authenticated user's profile.",
)
async def get_my_profile(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> UserResponse:
    service = UserService(session)
    return await service.get_profile(user_id=current_user.id)


@router.patch(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Update current user profile",
    description="Update the authenticated user's first name, last name, or avatar URL.",
)
async def update_my_profile(
    data: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> UserResponse:
    service = UserService(session)
    return await service.update_profile(user_id=current_user.id, data=data)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete account",
    description="Permanently deactivate the authenticated user's account. Requires password.",
)
async def delete_my_account(
    password: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    service = UserService(session)
    await service.delete_account(user_id=current_user.id, password=password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ─── API Keys ──────────────────────────────────────────────────────────────────


@router.get(
    "/me/api-keys",
    response_model=list[APIKeyResponse],
    status_code=status.HTTP_200_OK,
    summary="List API keys",
    description="Returns all active API keys for the authenticated user.",
)
async def list_api_keys(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[APIKeyResponse]:
    service = UserService(session)
    return await service.list_api_keys(user_id=current_user.id)


@router.post(
    "/me/api-keys",
    response_model=APIKeyCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create API key",
    description=(
        "Create a new API key. The full key is returned ONCE — store it safely. "
        "Only a prefix is shown on subsequent requests."
    ),
)
async def create_api_key(
    data: APIKeyCreateRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> APIKeyCreateResponse:
    service = UserService(session)
    return await service.create_api_key(
        user_id=current_user.id,
        name=data.name,
        expires_in_days=data.expires_in_days,
    )


@router.delete(
    "/me/api-keys/{key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke API key",
    description="Revoke (deactivate) an API key. This action cannot be undone.",
)
async def revoke_api_key(
    key_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    service = UserService(session)
    await service.revoke_api_key(user_id=current_user.id, key_id=key_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
