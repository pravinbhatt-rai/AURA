from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.modules.projects.models import Project, ProjectMember, ProjectRole, ProjectStatus
from src.repositories.base import BaseRepository


class ProjectRepository(BaseRepository[Project]):
    """Repository for Project and ProjectMember operations."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Project, session)

    async def get_by_owner(
        self,
        owner_id: uuid.UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[Project]:
        """Get all projects owned by a user (excluding deleted)."""
        result = await self.session.execute(
            select(Project)
            .where(
                Project.owner_id == owner_id,
                Project.status != ProjectStatus.DELETED,
            )
            .order_by(Project.created_at.desc())  # type: ignore[attr-defined]
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_user_projects(
        self,
        user_id: uuid.UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[Project], int]:
        """
        Get all projects accessible to a user (owned + member of), excluding deleted.
        Returns (projects, total_count).
        """
        # Build subquery for projects where user is a member
        member_project_ids = (
            select(ProjectMember.project_id)
            .where(ProjectMember.user_id == user_id)
            .scalar_subquery()
        )

        base_query = (
            select(Project)
            .where(
                Project.status != ProjectStatus.DELETED,
                or_(
                    Project.owner_id == user_id,
                    Project.id.in_(member_project_ids),
                ),
            )
            .order_by(Project.created_at.desc())  # type: ignore[attr-defined]
        )

        # Total count
        count_result = await self.session.execute(
            select(func.count()).select_from(base_query.subquery())
        )
        total = count_result.scalar_one()

        # Paginated results
        result = await self.session.execute(base_query.offset(skip).limit(limit))
        projects = list(result.scalars().all())

        return projects, total

    async def get_member_count(self, project_id: uuid.UUID) -> int:
        """Get number of members in a project."""
        result = await self.session.execute(
            select(func.count())
            .select_from(ProjectMember)
            .where(ProjectMember.project_id == project_id)
        )
        return result.scalar_one()

    async def get_members(self, project_id: uuid.UUID) -> list[ProjectMember]:
        """Get all members of a project with user details eagerly loaded."""
        result = await self.session.execute(
            select(ProjectMember)
            .where(ProjectMember.project_id == project_id)
            .options(selectinload(ProjectMember.user))
            .order_by(ProjectMember.created_at)  # type: ignore[attr-defined]
        )
        return list(result.scalars().all())

    async def add_member(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        role: ProjectRole,
        invited_by: Optional[uuid.UUID] = None,
    ) -> ProjectMember:
        """Add a user to a project with the given role."""
        member = ProjectMember(
            project_id=project_id,
            user_id=user_id,
            role=role,
            invited_by=invited_by,
        )
        self.session.add(member)
        await self.session.flush()
        await self.session.refresh(member)
        return member

    async def update_member_role(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        role: ProjectRole,
    ) -> Optional[ProjectMember]:
        """Update a member's role in a project."""
        result = await self.session.execute(
            select(ProjectMember).where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == user_id,
            )
        )
        member = result.scalar_one_or_none()
        if member is None:
            return None
        member.role = role
        self.session.add(member)
        await self.session.flush()
        await self.session.refresh(member)
        return member

    async def remove_member(self, project_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """Remove a user from a project."""
        result = await self.session.execute(
            select(ProjectMember).where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == user_id,
            )
        )
        member = result.scalar_one_or_none()
        if member is None:
            return False
        await self.session.delete(member)
        await self.session.flush()
        return True

    async def is_member(self, project_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """Check if a user is a member of a project."""
        result = await self.session.execute(
            select(
                select(ProjectMember)
                .where(
                    ProjectMember.project_id == project_id,
                    ProjectMember.user_id == user_id,
                )
                .exists()
            )
        )
        return bool(result.scalar())

    async def get_member_role(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Optional[ProjectRole]:
        """Get a user's role in a project, or None if not a member."""
        result = await self.session.execute(
            select(ProjectMember.role).where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_owner_count(self, project_id: uuid.UUID) -> int:
        """Get the number of OWNER members in a project."""
        result = await self.session.execute(
            select(func.count())
            .select_from(ProjectMember)
            .where(
                ProjectMember.project_id == project_id,
                ProjectMember.role == ProjectRole.OWNER,
            )
        )
        return result.scalar_one()
