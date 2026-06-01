from __future__ import annotations

import uuid
from typing import Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions.base import ConflictError, ForbiddenError, NotFoundError, ValidationError
from src.modules.projects.models import ProjectRole, ProjectStatus
from src.modules.projects.schemas import (
    InviteMemberRequest,
    ProjectCreate,
    ProjectListItem,
    ProjectMemberResponse,
    ProjectResponse,
    ProjectUpdate,
    UpdateMemberRoleRequest,
)
from src.modules.users.schemas import UserResponse
from src.repositories.project_repository import ProjectRepository
from src.repositories.user_repository import UserRepository
from src.services.audit_service import AuditService
from src.utils.pagination import PaginatedResponse, PaginationParams, paginate

logger = structlog.get_logger(__name__)


class ProjectService:
    """Service for project lifecycle and member management."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.project_repo = ProjectRepository(session)
        self.user_repo = UserRepository(session)
        self.audit_service = AuditService(session)

    async def create_project(
        self,
        owner_id: uuid.UUID,
        data: ProjectCreate,
    ) -> ProjectResponse:
        """Create a new project and add the creator as OWNER member."""
        project = await self.project_repo.create(
            {
                "owner_id": owner_id,
                "name": data.name,
                "description": data.description,
                "github_repo_url": data.github_repo_url,
                "is_public": data.is_public,
                "status": ProjectStatus.ACTIVE,
                "settings": {},
            }
        )

        # Add owner as OWNER member
        await self.project_repo.add_member(
            project_id=project.id,
            user_id=owner_id,
            role=ProjectRole.OWNER,
            invited_by=None,
        )

        await self.audit_service.log(
            action="project.created",
            user_id=owner_id,
            resource_type="project",
            resource_id=str(project.id),
            metadata={"name": project.name},
        )

        logger.info("Project created", project_id=str(project.id), owner_id=str(owner_id))

        return await self._build_project_response(project.id, owner_id)

    async def get_project(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ProjectResponse:
        """Get a project by ID — user must be a member or project must be public."""
        project = await self.project_repo.get_by_id_or_404(project_id)

        if project.status == ProjectStatus.DELETED:
            raise NotFoundError("Project", project_id)

        # Check access
        is_member = await self.project_repo.is_member(project_id, user_id)
        if not is_member and not project.is_public:
            raise ForbiddenError(message="You do not have access to this project")

        return await self._build_project_response(project_id, user_id)

    async def list_projects(
        self,
        user_id: uuid.UUID,
        pagination: PaginationParams,
    ) -> PaginatedResponse[ProjectListItem]:
        """List all projects accessible to the user (owned + member of)."""
        projects, total = await self.project_repo.get_user_projects(
            user_id=user_id,
            skip=pagination.skip,
            limit=pagination.size,
        )

        items = []
        for project in projects:
            member_count = await self.project_repo.get_member_count(project.id)
            items.append(
                ProjectListItem(
                    id=project.id,
                    name=project.name,
                    description=project.description,
                    status=project.status,
                    is_public=project.is_public,
                    owner_id=project.owner_id,
                    created_at=project.created_at,
                    updated_at=project.updated_at,
                    member_count=member_count,
                )
            )

        return paginate(items=items, total=total, pagination=pagination)

    async def update_project(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        data: ProjectUpdate,
    ) -> ProjectResponse:
        """Update project — requires OWNER or ADMIN role."""
        await self._require_role(project_id, user_id, [ProjectRole.OWNER, ProjectRole.ADMIN])

        project = await self.project_repo.get_by_id_or_404(project_id)
        if project.status == ProjectStatus.DELETED:
            raise NotFoundError("Project", project_id)

        update_dict = data.model_dump(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(project, field, value)

        self.session.add(project)
        await self.session.flush()
        await self.session.refresh(project)

        await self.audit_service.log(
            action="project.updated",
            user_id=user_id,
            resource_type="project",
            resource_id=str(project_id),
            metadata={"fields_updated": list(update_dict.keys())},
        )

        return await self._build_project_response(project_id, user_id)

    async def archive_project(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ProjectResponse:
        """Archive a project — requires OWNER role."""
        await self._require_role(project_id, user_id, [ProjectRole.OWNER])

        project = await self.project_repo.get_by_id_or_404(project_id)
        if project.status == ProjectStatus.DELETED:
            raise NotFoundError("Project", project_id)

        project.status = ProjectStatus.ARCHIVED
        self.session.add(project)
        await self.session.flush()
        await self.session.refresh(project)

        await self.audit_service.log(
            action="project.archived",
            user_id=user_id,
            resource_type="project",
            resource_id=str(project_id),
        )

        return await self._build_project_response(project_id, user_id)

    async def delete_project(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> None:
        """Soft delete a project — requires OWNER role."""
        await self._require_role(project_id, user_id, [ProjectRole.OWNER])

        project = await self.project_repo.get_by_id_or_404(project_id)
        project.status = ProjectStatus.DELETED
        self.session.add(project)
        await self.session.flush()

        await self.audit_service.log(
            action="project.deleted",
            user_id=user_id,
            resource_type="project",
            resource_id=str(project_id),
        )

        logger.info("Project soft deleted", project_id=str(project_id), user_id=str(user_id))

    async def get_members(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[ProjectMemberResponse]:
        """Get project members — must be a member or project must be public."""
        project = await self.project_repo.get_by_id_or_404(project_id)
        if project.status == ProjectStatus.DELETED:
            raise NotFoundError("Project", project_id)

        is_member = await self.project_repo.is_member(project_id, user_id)
        if not is_member and not project.is_public:
            raise ForbiddenError(message="You do not have access to this project")

        members = await self.project_repo.get_members(project_id)

        return [
            ProjectMemberResponse(
                id=m.id,
                project_id=m.project_id,
                user_id=m.user_id,
                role=m.role,
                invited_by=m.invited_by,
                created_at=m.created_at,
                user=UserResponse.model_validate(m.user) if m.user else None,
            )
            for m in members
        ]

    async def invite_member(
        self,
        project_id: uuid.UUID,
        inviter_id: uuid.UUID,
        data: InviteMemberRequest,
    ) -> ProjectMemberResponse:
        """Invite a user to a project — requires OWNER or ADMIN role."""
        await self._require_role(project_id, inviter_id, [ProjectRole.OWNER, ProjectRole.ADMIN])

        project = await self.project_repo.get_by_id_or_404(project_id)
        if project.status == ProjectStatus.DELETED:
            raise NotFoundError("Project", project_id)

        # Find invitee by email
        invitee = await self.user_repo.get_by_email(data.email)
        if invitee is None:
            raise NotFoundError(message=f"No user found with email '{data.email}'")

        # Check if already a member
        if await self.project_repo.is_member(project_id, invitee.id):
            raise ConflictError(
                message=f"User '{data.email}' is already a member of this project"
            )

        member = await self.project_repo.add_member(
            project_id=project_id,
            user_id=invitee.id,
            role=data.role,
            invited_by=inviter_id,
        )

        await self.audit_service.log(
            action="project.member_invited",
            user_id=inviter_id,
            resource_type="project",
            resource_id=str(project_id),
            metadata={
                "invitee_id": str(invitee.id),
                "invitee_email": invitee.email,
                "role": data.role.value,
            },
        )

        return ProjectMemberResponse(
            id=member.id,
            project_id=member.project_id,
            user_id=member.user_id,
            role=member.role,
            invited_by=member.invited_by,
            created_at=member.created_at,
            user=UserResponse.model_validate(invitee),
        )

    async def update_member_role(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        member_user_id: uuid.UUID,
        data: UpdateMemberRoleRequest,
    ) -> ProjectMemberResponse:
        """Update a member's role — requires OWNER role."""
        await self._require_role(project_id, user_id, [ProjectRole.OWNER])

        # Cannot demote self if they are the only owner
        if user_id == member_user_id:
            owner_count = await self.project_repo.get_owner_count(project_id)
            if owner_count <= 1:
                raise ValidationError(
                    message="Cannot change your own role — you are the only owner of this project"
                )

        member = await self.project_repo.update_member_role(
            project_id=project_id,
            user_id=member_user_id,
            role=data.role,
        )

        if member is None:
            raise NotFoundError(
                message=f"User is not a member of this project"
            )

        await self.audit_service.log(
            action="project.member_role_updated",
            user_id=user_id,
            resource_type="project",
            resource_id=str(project_id),
            metadata={
                "member_user_id": str(member_user_id),
                "new_role": data.role.value,
            },
        )

        invitee = await self.user_repo.get_by_id(member_user_id)

        return ProjectMemberResponse(
            id=member.id,
            project_id=member.project_id,
            user_id=member.user_id,
            role=member.role,
            invited_by=member.invited_by,
            created_at=member.created_at,
            user=UserResponse.model_validate(invitee) if invitee else None,
        )

    async def remove_member(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        member_user_id: uuid.UUID,
    ) -> None:
        """Remove a member from a project — requires OWNER or ADMIN role."""
        current_role = await self.project_repo.get_member_role(project_id, user_id)

        if current_role is None:
            raise ForbiddenError(message="You are not a member of this project")

        # OWNER can remove anyone; ADMIN can remove MEMBER/VIEWER but not OWNER/other ADMIN
        target_role = await self.project_repo.get_member_role(project_id, member_user_id)

        if current_role == ProjectRole.ADMIN:
            if target_role in (ProjectRole.OWNER, ProjectRole.ADMIN):
                raise ForbiddenError(
                    message="Admins cannot remove owners or other admins from a project"
                )
        elif current_role not in (ProjectRole.OWNER, ProjectRole.ADMIN):
            raise ForbiddenError(message="You do not have permission to remove members")

        # Cannot remove the last owner
        if target_role == ProjectRole.OWNER:
            owner_count = await self.project_repo.get_owner_count(project_id)
            if owner_count <= 1:
                raise ValidationError(
                    message="Cannot remove the last owner of a project"
                )

        removed = await self.project_repo.remove_member(project_id, member_user_id)
        if not removed:
            raise NotFoundError(message="User is not a member of this project")

        await self.audit_service.log(
            action="project.member_removed",
            user_id=user_id,
            resource_type="project",
            resource_id=str(project_id),
            metadata={"removed_user_id": str(member_user_id)},
        )

    # ─── Private helpers ──────────────────────────────────────────────────────────

    async def _require_role(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
        allowed_roles: list[ProjectRole],
    ) -> ProjectRole:
        """Check that user has one of the required roles, raise ForbiddenError if not."""
        role = await self.project_repo.get_member_role(project_id, user_id)
        if role is None or role not in allowed_roles:
            raise ForbiddenError(
                message="You do not have sufficient permissions for this action"
            )
        return role

    async def _build_project_response(
        self,
        project_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> ProjectResponse:
        """Build a full ProjectResponse with member count and owner details."""
        project = await self.project_repo.get_by_id_or_404(project_id)
        member_count = await self.project_repo.get_member_count(project_id)
        owner = await self.user_repo.get_by_id(project.owner_id)

        return ProjectResponse(
            id=project.id,
            name=project.name,
            description=project.description,
            status=project.status,
            github_repo_url=project.github_repo_url,
            is_public=project.is_public,
            owner_id=project.owner_id,
            created_at=project.created_at,
            updated_at=project.updated_at,
            member_count=member_count,
            owner=UserResponse.model_validate(owner) if owner else None,
        )
