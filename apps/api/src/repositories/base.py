from __future__ import annotations

import uuid
from typing import Any, Generic, Optional, Type, TypeVar

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.base import Base
from src.core.exceptions.base import NotFoundError

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """
    Generic async repository providing CRUD operations for SQLAlchemy models.

    Usage:
        class UserRepository(BaseRepository[User]):
            def __init__(self, session: AsyncSession) -> None:
                super().__init__(User, session)
    """

    def __init__(self, model: Type[ModelT], session: AsyncSession) -> None:
        self.model = model
        self.session = session

    async def get_by_id(self, id: uuid.UUID) -> Optional[ModelT]:
        """Return model instance by primary key, or None if not found."""
        result = await self.session.execute(
            select(self.model).where(self.model.id == id)  # type: ignore[attr-defined]
        )
        return result.scalar_one_or_none()

    async def get_by_id_or_404(self, id: uuid.UUID) -> ModelT:
        """Return model instance by primary key, or raise NotFoundError."""
        instance = await self.get_by_id(id)
        if instance is None:
            raise NotFoundError(self.model.__name__, id)
        return instance

    async def get_all(
        self,
        skip: int = 0,
        limit: int = 20,
    ) -> list[ModelT]:
        """Return paginated list of all model instances."""
        result = await self.session.execute(
            select(self.model).offset(skip).limit(limit)
        )
        return list(result.scalars().all())

    async def create(self, obj_in: dict[str, Any] | Any) -> ModelT:
        """Create a new model instance from dict or Pydantic model."""
        if isinstance(obj_in, dict):
            data = obj_in
        else:
            # Assume Pydantic model
            data = obj_in.model_dump(exclude_unset=False)

        db_obj = self.model(**data)
        self.session.add(db_obj)
        await self.session.flush()
        await self.session.refresh(db_obj)
        return db_obj

    async def update(
        self,
        id: uuid.UUID,
        obj_in: dict[str, Any] | Any,
    ) -> ModelT:
        """Update a model instance by id."""
        db_obj = await self.get_by_id_or_404(id)

        if isinstance(obj_in, dict):
            update_data = obj_in
        else:
            update_data = obj_in.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            setattr(db_obj, field, value)

        self.session.add(db_obj)
        await self.session.flush()
        await self.session.refresh(db_obj)
        return db_obj

    async def delete(self, id: uuid.UUID) -> bool:
        """Delete a model instance by id. Returns True if deleted, False if not found."""
        db_obj = await self.get_by_id(id)
        if db_obj is None:
            return False
        await self.session.delete(db_obj)
        await self.session.flush()
        return True

    async def count(self) -> int:
        """Return total count of model instances."""
        result = await self.session.execute(
            select(func.count()).select_from(self.model)  # type: ignore[arg-type]
        )
        return result.scalar_one()

    async def exists(self, id: uuid.UUID) -> bool:
        """Check if a model instance exists by id."""
        result = await self.session.execute(
            select(
                select(self.model)
                .where(self.model.id == id)  # type: ignore[attr-defined]
                .exists()
            )
        )
        return bool(result.scalar())
