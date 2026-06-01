from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.auth.models import RefreshToken


class RefreshTokenRepository:
    """Repository for RefreshToken operations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_token(
        self,
        user_id: uuid.UUID,
        token_hash: str,
        expires_at: datetime,
        device_info: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> RefreshToken:
        """Create and store a new refresh token record."""
        token = RefreshToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
            device_info=device_info,
            ip_address=ip_address,
            is_revoked=False,
        )
        self.session.add(token)
        await self.session.flush()
        await self.session.refresh(token)
        return token

    async def get_by_hash(self, token_hash: str) -> Optional[RefreshToken]:
        """Find a refresh token by its hash."""
        result = await self.session.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        return result.scalar_one_or_none()

    async def revoke_token(self, token_hash: str) -> bool:
        """Revoke a specific refresh token. Returns True if found and revoked."""
        result = await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .values(is_revoked=True)
            .returning(RefreshToken.id)
        )
        await self.session.flush()
        return result.scalar_one_or_none() is not None

    async def revoke_all_user_tokens(self, user_id: uuid.UUID) -> int:
        """Revoke all active refresh tokens for a user. Returns count revoked."""
        result = await self.session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.is_revoked.is_(False),  # type: ignore[attr-defined]
            )
            .values(is_revoked=True)
            .returning(RefreshToken.id)
        )
        await self.session.flush()
        return len(result.fetchall())

    async def cleanup_expired_tokens(self) -> int:
        """Delete all expired refresh tokens. Returns count deleted."""
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            delete(RefreshToken)
            .where(RefreshToken.expires_at < now)
            .returning(RefreshToken.id)
        )
        await self.session.flush()
        return len(result.fetchall())

    async def get_active_tokens_for_user(self, user_id: uuid.UUID) -> list[RefreshToken]:
        """Get all non-revoked, non-expired tokens for a user."""
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            select(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.is_revoked.is_(False),  # type: ignore[attr-defined]
                RefreshToken.expires_at > now,
            )
            .order_by(RefreshToken.created_at.desc())  # type: ignore[attr-defined]
        )
        return list(result.scalars().all())
