from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.exceptions.base import (
    ConflictError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)
from src.core.security.jwt import (
    JWTError,
    TokenPayload,
    create_access_token,
    create_refresh_token,
    verify_token,
)
from src.core.security.password import hash_password, needs_rehash, verify_password
from src.modules.auth.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from src.modules.users.models import User
from src.repositories.auth_repository import RefreshTokenRepository
from src.repositories.user_repository import UserRepository
from src.services.audit_service import AuditService

logger = structlog.get_logger(__name__)
_settings = get_settings()


def _hash_token(token: str) -> str:
    """Hash a token for secure storage."""
    return hashlib.sha256(token.encode()).hexdigest()


def _get_client_ip(request: Request) -> Optional[str]:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client:
        return request.client.host
    return None


class AuthService:
    """Service handling all authentication and authorization operations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.user_repo = UserRepository(session)
        self.token_repo = RefreshTokenRepository(session)
        self.audit_service = AuditService(session)

    async def register(
        self,
        data: RegisterRequest,
        request: Optional[Request] = None,
    ) -> TokenResponse:
        """Register a new user and return JWT tokens."""
        # Check email uniqueness
        if await self.user_repo.email_exists(data.email):
            raise ConflictError(
                message="An account with this email address already exists"
            )

        # Hash password with Argon2
        password_hash = hash_password(data.password)

        # Generate email verification token
        verification_token = secrets.token_urlsafe(32)
        verification_expires = datetime.now(timezone.utc) + timedelta(hours=24)

        # Create user
        user = await self.user_repo.create(
            {
                "email": data.email,
                "password_hash": password_hash,
                "first_name": data.first_name,
                "last_name": data.last_name,
                "verification_token": verification_token,
                "verification_token_expires": verification_expires,
                "is_active": True,
                "is_verified": False,
            }
        )

        logger.info("User registered", user_id=str(user.id), email=user.email)

        # Send verification email via Celery task (non-blocking)
        try:
            from src.workers.email_tasks import send_verification_email_task

            send_verification_email_task.delay(user.email, verification_token)
        except Exception as exc:
            # Don't fail registration if email task fails
            logger.warning("Failed to queue verification email", error=str(exc))

        # Create token pair
        token_response = await self._create_token_pair(
            user=user,
            request=request,
        )

        await self.audit_service.log(
            action="user.registered",
            user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
            ip_address=_get_client_ip(request) if request else None,
            user_agent=request.headers.get("User-Agent") if request else None,
        )

        return token_response

    async def login(
        self,
        data: LoginRequest,
        request: Optional[Request] = None,
    ) -> TokenResponse:
        """Authenticate user with email/password and return JWT tokens."""
        # Find user (use constant-time comparison to prevent timing attacks)
        user = await self.user_repo.get_by_email(data.email)

        # Always do password check even if user not found (timing attack prevention)
        dummy_hash = "$argon2id$v=19$m=65536,t=3,p=4$placeholder"
        stored_hash = user.password_hash if user else dummy_hash

        password_valid = verify_password(data.password, stored_hash)

        if user is None or not password_valid:
            # Log failed attempt without revealing whether email exists
            await self.audit_service.log(
                action="user.login_failed",
                metadata={"reason": "invalid_credentials"},
                ip_address=_get_client_ip(request) if request else None,
                user_agent=request.headers.get("User-Agent") if request else None,
            )
            raise UnauthorizedError(message="Invalid email or password")

        if not user.is_active:
            await self.audit_service.log(
                action="user.login_failed",
                user_id=user.id,
                metadata={"reason": "account_disabled"},
                ip_address=_get_client_ip(request) if request else None,
            )
            raise UnauthorizedError(message="Your account has been disabled. Please contact support")

        # Rehash password if needed (algorithm parameters changed)
        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(data.password)
            self.session.add(user)

        # Update last login
        await self.user_repo.update_last_login(user.id)

        token_response = await self._create_token_pair(user=user, request=request)

        await self.audit_service.log(
            action="user.login",
            user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
            ip_address=_get_client_ip(request) if request else None,
            user_agent=request.headers.get("User-Agent") if request else None,
        )

        logger.info("User logged in", user_id=str(user.id))
        return token_response

    async def logout(
        self,
        user_id_str: str,
        refresh_token: str,
        request: Optional[Request] = None,
    ) -> None:
        """Revoke the provided refresh token."""
        token_hash = _hash_token(refresh_token)
        await self.token_repo.revoke_token(token_hash)

        try:
            import uuid
            uid = uuid.UUID(user_id_str)
        except ValueError:
            uid = None

        await self.audit_service.log(
            action="user.logout",
            user_id=uid,
            ip_address=_get_client_ip(request) if request else None,
        )

    async def refresh(
        self,
        refresh_token_str: str,
        request: Optional[Request] = None,
    ) -> TokenResponse:
        """
        Rotate refresh token and issue new token pair.

        Implements token rotation: old token is revoked, new token pair issued.
        """
        # Verify JWT signature and structure
        try:
            payload = verify_token(refresh_token_str, expected_type="refresh")
        except JWTError as exc:
            raise UnauthorizedError(message="Invalid or expired refresh token") from exc

        # Look up stored token record
        token_hash = _hash_token(refresh_token_str)
        stored_token = await self.token_repo.get_by_hash(token_hash)

        if stored_token is None:
            raise UnauthorizedError(message="Refresh token not found or already used")

        if stored_token.is_revoked:
            # Possible token reuse attack — revoke all tokens for this user
            logger.warning(
                "Revoked refresh token reuse detected",
                user_id=str(stored_token.user_id),
            )
            await self.token_repo.revoke_all_user_tokens(stored_token.user_id)
            await self.audit_service.log(
                action="user.token_reuse_detected",
                user_id=stored_token.user_id,
                metadata={"action": "all_tokens_revoked"},
                ip_address=_get_client_ip(request) if request else None,
            )
            raise UnauthorizedError(message="Refresh token has been revoked")

        if stored_token.expires_at < datetime.now(timezone.utc):
            raise UnauthorizedError(message="Refresh token has expired")

        # Find the user
        user = await self.user_repo.get_by_id(stored_token.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError(message="User not found or account disabled")

        # Revoke the old token (rotation)
        await self.token_repo.revoke_token(token_hash)

        # Issue new token pair
        token_response = await self._create_token_pair(user=user, request=request)

        return token_response

    async def forgot_password(
        self,
        data: ForgotPasswordRequest,
        request: Optional[Request] = None,
    ) -> MessageResponse:
        """
        Initiate password reset.

        Always returns success to prevent email enumeration.
        """
        user = await self.user_repo.get_by_email(data.email)

        if user and user.is_active:
            reset_token = secrets.token_urlsafe(32)
            reset_expires = datetime.now(timezone.utc) + timedelta(hours=1)

            user.password_reset_token = reset_token
            user.password_reset_expires = reset_expires
            self.session.add(user)
            await self.session.flush()

            try:
                from src.workers.email_tasks import send_password_reset_email_task

                send_password_reset_email_task.delay(user.email, reset_token)
            except Exception as exc:
                logger.warning("Failed to queue password reset email", error=str(exc))

            await self.audit_service.log(
                action="user.password_reset_requested",
                user_id=user.id,
                ip_address=_get_client_ip(request) if request else None,
            )

        return MessageResponse(
            message="If an account with that email exists, you will receive a password reset link"
        )

    async def reset_password(
        self,
        data: ResetPasswordRequest,
        request: Optional[Request] = None,
    ) -> MessageResponse:
        """Complete password reset using the token from the reset email."""
        user = await self.user_repo.get_by_password_reset_token(data.token)

        if user is None:
            raise ValidationError(message="Invalid or expired password reset token")

        if (
            user.password_reset_expires is None
            or user.password_reset_expires < datetime.now(timezone.utc)
        ):
            raise ValidationError(message="Password reset token has expired")

        # Hash new password
        user.password_hash = hash_password(data.new_password)
        user.password_reset_token = None
        user.password_reset_expires = None
        self.session.add(user)
        await self.session.flush()

        # Revoke all refresh tokens (force re-login on all devices)
        await self.token_repo.revoke_all_user_tokens(user.id)

        await self.audit_service.log(
            action="user.password_reset",
            user_id=user.id,
            ip_address=_get_client_ip(request) if request else None,
        )

        logger.info("Password reset successful", user_id=str(user.id))
        return MessageResponse(
            message="Your password has been reset successfully. Please log in with your new password"
        )

    async def verify_email(
        self,
        data: VerifyEmailRequest,
        request: Optional[Request] = None,
    ) -> MessageResponse:
        """Verify user's email address using the verification token."""
        user = await self.user_repo.get_by_verification_token(data.token)

        if user is None:
            raise ValidationError(message="Invalid or expired verification token")

        if (
            user.verification_token_expires is None
            or user.verification_token_expires < datetime.now(timezone.utc)
        ):
            raise ValidationError(message="Verification token has expired. Please request a new one")

        if user.is_verified:
            return MessageResponse(message="Your email has already been verified")

        user.is_verified = True
        user.verification_token = None
        user.verification_token_expires = None
        self.session.add(user)
        await self.session.flush()

        await self.audit_service.log(
            action="user.email_verified",
            user_id=user.id,
            ip_address=_get_client_ip(request) if request else None,
        )

        # Send welcome email
        try:
            from src.workers.email_tasks import send_welcome_email_task

            send_welcome_email_task.delay(user.email, user.first_name)
        except Exception as exc:
            logger.warning("Failed to queue welcome email", error=str(exc))

        logger.info("Email verified", user_id=str(user.id))
        return MessageResponse(message="Email verified successfully. Welcome to Aura!")

    async def get_current_user(self, token: str) -> User:
        """Validate access token and return the associated user."""
        try:
            payload: TokenPayload = verify_token(token, expected_type="access")
        except JWTError as exc:
            raise UnauthorizedError(message="Invalid or expired access token") from exc

        user = await self.user_repo.get_by_id(payload.user_id)

        if user is None:
            raise UnauthorizedError(message="User not found")

        if not user.is_active:
            raise UnauthorizedError(message="Account is disabled")

        return user

    # ─── Private helpers ──────────────────────────────────────────────────────────

    async def _create_token_pair(
        self,
        user: User,
        request: Optional[Request] = None,
    ) -> TokenResponse:
        """Create access + refresh token pair and persist refresh token."""
        user_id_str = str(user.id)

        access_token = create_access_token(data={"sub": user_id_str})
        refresh_token_str = create_refresh_token(data={"sub": user_id_str})

        # Store refresh token hash in DB
        token_hash = _hash_token(refresh_token_str)
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=_settings.REFRESH_TOKEN_EXPIRE_DAYS
        )

        device_info: Optional[str] = None
        ip_address: Optional[str] = None
        if request:
            ua = request.headers.get("User-Agent", "")
            device_info = ua[:500] if ua else None
            ip_address = _get_client_ip(request)

        await self.token_repo.create_token(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            device_info=device_info,
            ip_address=ip_address,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token_str,
            token_type="bearer",
            expires_in=_settings.access_token_expire_seconds,
        )
