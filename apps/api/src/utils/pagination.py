from __future__ import annotations

import math
from typing import Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field, computed_field

T = TypeVar("T")


class PaginationParams:
    """
    FastAPI dependency for pagination query parameters.

    Usage:
        @router.get("/items")
        async def list_items(pagination: PaginationParams = Depends()):
            skip = pagination.skip
            limit = pagination.size
    """

    MAX_SIZE: int = 100
    DEFAULT_SIZE: int = 20

    def __init__(
        self,
        page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
        size: int = Query(
            default=DEFAULT_SIZE,
            ge=1,
            le=MAX_SIZE,
            description=f"Number of items per page (max {MAX_SIZE})",
        ),
    ) -> None:
        self.page = page
        self.size = size

    @property
    def skip(self) -> int:
        """Calculate offset for database query."""
        return (self.page - 1) * self.size

    @property
    def limit(self) -> int:
        """Alias for size."""
        return self.size


class PaginationMeta(BaseModel):
    """Pagination metadata included in paginated responses."""

    page: int = Field(description="Current page number")
    size: int = Field(description="Number of items per page")
    total: int = Field(description="Total number of items")
    pages: int = Field(description="Total number of pages")
    has_next: bool = Field(description="Whether there is a next page")
    has_prev: bool = Field(description="Whether there is a previous page")


class PaginatedResponse(BaseModel, Generic[T]):
    """
    Generic paginated response model.

    Usage:
        PaginatedResponse[ProjectListItem](
            items=projects,
            total=count,
            page=pagination.page,
            size=pagination.size,
        )
    """

    items: list[T]
    meta: PaginationMeta

    @classmethod
    def create(
        cls,
        items: list[T],
        total: int,
        page: int,
        size: int,
    ) -> "PaginatedResponse[T]":
        pages = math.ceil(total / size) if size > 0 else 0
        return cls(
            items=items,
            meta=PaginationMeta(
                page=page,
                size=size,
                total=total,
                pages=pages,
                has_next=page < pages,
                has_prev=page > 1,
            ),
        )


def paginate(
    items: list[T],
    total: int,
    pagination: PaginationParams,
) -> PaginatedResponse[T]:
    """
    Helper to create a PaginatedResponse from items, total count, and pagination params.
    """
    return PaginatedResponse.create(
        items=items,
        total=total,
        page=pagination.page,
        size=pagination.size,
    )
