from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, or_, select, update

from src.modules.users.models import User
from src.repositories.base import BaseRepository
from sqlalchemy.ext.asyncio import AsyncSession


class UserRepository(BaseRepository[User]):
    """Repository for User model operations."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(User, session)

    async def get_by_email(self, email: str) -> Optional[User]:
        """Find user by email address (case-insensitive)."""
        result = await self.session.execute(
            select(User).where(func.lower(User.email) == email.lower())
        )
        return result.scalar_one_or_none()

    async def get_by_verification_token(self, token: str) -> Optional[User]:
        """Find user by email verification token."""
        result = await self.session.execute(
            select(User).where(User.verification_token == token)
        )
        return result.scalar_one_or_none()

    async def get_by_password_reset_token(self, token: str) -> Optional[User]:
        """Find user by password reset token."""
        result = await self.session.execute(
            select(User).where(User.password_reset_token == token)
        )
        return result.scalar_one_or_none()

    async def update_last_login(self, user_id: uuid.UUID) -> None:
        """Update the last_login_at timestamp for a user."""
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(last_login_at=datetime.now(timezone.utc))
        )
        await self.session.flush()

    async def soft_delete(self, user_id: uuid.UUID) -> bool:
        """
        Soft delete a user by deactivating their account.

        Sets is_active=False without removing the record.
        """
        result = await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(is_active=False)
            .returning(User.id)
        )
        await self.session.flush()
        return result.scalar_one_or_none() is not None

    async def search_users(
        self,
        query: str,
        skip: int = 0,
        limit: int = 20,
    ) -> list[User]:
        """
        Search users by name or email (partial match, case-insensitive).
        Excludes inactive users.
        """
        search_term = f"%{query.lower()}%"
        result = await self.session.execute(
            select(User)
            .where(
                User.is_active.is_(True),  # type: ignore[attr-defined]
                or_(
                    func.lower(User.email).like(search_term),
                    func.lower(User.first_name).like(search_term),
                    func.lower(User.last_name).like(search_term),
                ),
            )
            .offset(skip)
            .limit(limit)
            .order_by(User.created_at.desc())  # type: ignore[attr-defined]
        )
        return list(result.scalars().all())

    async def email_exists(self, email: str) -> bool:
        """Check if an email address is already registered."""
        result = await self.session.execute(
            select(
                select(User)
                .where(func.lower(User.email) == email.lower())
                .exists()
            )
        )
        return bool(result.scalar())
