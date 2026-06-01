from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.exceptions.base import ForbiddenError, NotFoundError, UnauthorizedError, ValidationError
from src.core.security.password import hash_password, verify_password
from src.modules.users.api_key_model import APIKey
from src.modules.auth.schemas import PasswordChangeRequest
from src.modules.users.schemas import (
    APIKeyCreateResponse,
    APIKeyResponse,
    UserResponse,
    UserUpdate,
)
from src.repositories.auth_repository import RefreshTokenRepository
from src.repositories.user_repository import UserRepository
from src.services.audit_service import AuditService

logger = structlog.get_logger(__name__)
_settings = get_settings()

_API_KEY_PREFIX = "aura_"


def _generate_api_key() -> tuple[str, str]:
    """
    Generate a new API key.

    Returns (raw_key, key_prefix) where:
    - raw_key: full key to show user once
    - key_prefix: first 8 chars of the raw token for display
    """
    random_part = secrets.token_urlsafe(40)
    raw_key = f"{_API_KEY_PREFIX}{random_part}"
    key_prefix = raw_key[:8]
    return raw_key, key_prefix


def _hash_api_key(raw_key: str) -> str:
    """Hash an API key for secure storage."""
    return hashlib.sha256(raw_key.encode()).hexdigest()


class UserService:
    """Service for user profile and API key management."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.user_repo = UserRepository(session)
        self.token_repo = RefreshTokenRepository(session)
        self.audit_service = AuditService(session)

    async def get_profile(self, user_id: uuid.UUID) -> UserResponse:
        """Get user profile by ID."""
        user = await self.user_repo.get_by_id_or_404(user_id)
        return UserResponse.model_validate(user)

    async def update_profile(
        self,
        user_id: uuid.UUID,
        data: UserUpdate,
    ) -> UserResponse:
        """Update user profile fields."""
        user = await self.user_repo.get_by_id_or_404(user_id)

        update_dict = data.model_dump(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(user, field, value)

        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)

        await self.audit_service.log(
            action="user.profile_updated",
            user_id=user_id,
            resource_type="user",
            resource_id=str(user_id),
            metadata={"fields_updated": list(update_dict.keys())},
        )

        return UserResponse.model_validate(user)

    async def change_password(
        self,
        user_id: uuid.UUID,
        data: PasswordChangeRequest,
        request: Optional[object] = None,
    ) -> None:
        """Change user's password after verifying current password."""
        user = await self.user_repo.get_by_id_or_404(user_id)

        if not verify_password(data.current_password, user.password_hash):
            raise UnauthorizedError(message="Current password is incorrect")

        if data.current_password == data.new_password:
            raise ValidationError(message="New password must be different from current password")

        user.password_hash = hash_password(data.new_password)
        self.session.add(user)
        await self.session.flush()

        # Revoke all refresh tokens to force re-login
        await self.token_repo.revoke_all_user_tokens(user_id)

        await self.audit_service.log(
            action="user.password_changed",
            user_id=user_id,
            resource_type="user",
            resource_id=str(user_id),
        )

        logger.info("Password changed", user_id=str(user_id))

    async def delete_account(
        self,
        user_id: uuid.UUID,
        password: str,
    ) -> None:
        """
        Soft delete user account after verifying password.

        Deactivates account and revokes all tokens.
        """
        user = await self.user_repo.get_by_id_or_404(user_id)

        if not verify_password(password, user.password_hash):
            raise UnauthorizedError(message="Password is incorrect")

        # Soft delete
        await self.user_repo.soft_delete(user_id)

        # Revoke all tokens
        await self.token_repo.revoke_all_user_tokens(user_id)

        await self.audit_service.log(
            action="user.account_deleted",
            user_id=user_id,
            resource_type="user",
            resource_id=str(user_id),
        )

        logger.info("Account soft deleted", user_id=str(user_id))

    async def create_api_key(
        self,
        user_id: uuid.UUID,
        name: str,
        expires_in_days: Optional[int] = None,
    ) -> APIKeyCreateResponse:
        """
        Create a new API key for the user.

        The raw key is returned once and never stored — only the hash is stored.
        """
        raw_key, key_prefix = _generate_api_key()
        hashed_key = _hash_api_key(raw_key)

        expires_at: Optional[datetime] = None
        if expires_in_days is not None:
            expires_at = datetime.now(timezone.utc) + timedelta(days=expires_in_days)
        else:
            # Default expiry from settings
            expires_at = datetime.now(timezone.utc) + timedelta(
                days=_settings.API_KEY_EXPIRY_DAYS
            )

        api_key = APIKey(
            user_id=user_id,
            name=name,
            hashed_key=hashed_key,
            key_prefix=key_prefix,
            expires_at=expires_at,
            is_active=True,
            scopes=[],
        )
        self.session.add(api_key)
        await self.session.flush()
        await self.session.refresh(api_key)

        await self.audit_service.log(
            action="api_key.created",
            user_id=user_id,
            resource_type="api_key",
            resource_id=str(api_key.id),
            metadata={"name": name, "prefix": key_prefix},
        )

        logger.info("API key created", user_id=str(user_id), key_id=str(api_key.id))

        return APIKeyCreateResponse(
            id=api_key.id,
            name=api_key.name,
            key_prefix=api_key.key_prefix,
            is_active=api_key.is_active,
            last_used_at=api_key.last_used_at,
            expires_at=api_key.expires_at,
            created_at=api_key.created_at,
            raw_key=raw_key,
        )

    async def list_api_keys(self, user_id: uuid.UUID) -> list[APIKeyResponse]:
        """Get all active API keys for a user (without raw keys)."""
        from sqlalchemy import select

        result = await self.session.execute(
            select(APIKey)
            .where(
                APIKey.user_id == user_id,
                APIKey.is_active.is_(True),  # type: ignore[attr-defined]
            )
            .order_by(APIKey.created_at.desc())  # type: ignore[attr-defined]
        )
        api_keys = result.scalars().all()

        return [APIKeyResponse.model_validate(k) for k in api_keys]

    async def revoke_api_key(
        self,
        user_id: uuid.UUID,
        key_id: uuid.UUID,
    ) -> None:
        """Revoke (deactivate) an API key."""
        from sqlalchemy import select

        result = await self.session.execute(
            select(APIKey).where(
                APIKey.id == key_id,
                APIKey.user_id == user_id,
            )
        )
        api_key = result.scalar_one_or_none()

        if api_key is None:
            raise NotFoundError("API Key", key_id)

        if not api_key.is_active:
            raise ValidationError(message="API key is already revoked")

        api_key.is_active = False
        self.session.add(api_key)
        await self.session.flush()

        await self.audit_service.log(
            action="api_key.revoked",
            user_id=user_id,
            resource_type="api_key",
            resource_id=str(key_id),
        )

        logger.info("API key revoked", user_id=str(user_id), key_id=str(key_id))
