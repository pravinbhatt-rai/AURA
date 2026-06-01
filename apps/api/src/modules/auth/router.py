from __future__ import annotations

from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.auth.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    PasswordChangeRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from src.modules.users.models import User
from src.services.auth_service import AuthService

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
    description="Create a new user account and return JWT tokens. Sends a verification email.",
)
async def register(
    data: RegisterRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    service = AuthService(session)
    return await service.register(data=data, request=request)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Log in with email and password",
    description="Authenticate with email and password. Returns JWT access and refresh tokens.",
)
async def login(
    data: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    service = AuthService(session)
    return await service.login(data=data, request=request)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Log out and revoke refresh token",
    description="Revoke the provided refresh token. The access token remains valid until expiry.",
)
async def logout(
    data: RefreshTokenRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
    request: Request = None,  # type: ignore[assignment]
) -> Response:
    service = AuthService(session)
    await service.logout(
        user_id_str=str(current_user.id),
        refresh_token=data.refresh_token,
        request=request,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh access token",
    description=(
        "Exchange a valid refresh token for a new token pair. "
        "Implements token rotation — the old refresh token is revoked."
    ),
)
async def refresh(
    data: RefreshTokenRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    service = AuthService(session)
    return await service.refresh(refresh_token_str=data.refresh_token, request=request)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Request password reset email",
    description=(
        "Send a password reset link to the provided email address. "
        "Always returns success to prevent email enumeration."
    ),
)
async def forgot_password(
    data: ForgotPasswordRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    service = AuthService(session)
    return await service.forgot_password(data=data, request=request)


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Reset password with token",
    description="Complete the password reset flow using the token from the reset email.",
)
async def reset_password(
    data: ResetPasswordRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    service = AuthService(session)
    return await service.reset_password(data=data, request=request)


@router.post(
    "/verify-email",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify email address",
    description="Verify email address using the token sent during registration.",
)
async def verify_email(
    data: VerifyEmailRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    service = AuthService(session)
    return await service.verify_email(data=data, request=request)


@router.post(
    "/change-password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Change password (authenticated)",
    description="Change password while logged in. Requires current password verification.",
)
async def change_password(
    data: PasswordChangeRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> MessageResponse:
    from src.services.user_service import UserService

    service = UserService(session)
    await service.change_password(user_id=current_user.id, data=data)
    return MessageResponse(message="Password changed successfully")
