from __future__ import annotations

import uuid

import structlog
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.projects.schemas import (
    InviteMemberRequest,
    ProjectCreate,
    ProjectListItem,
    ProjectMemberResponse,
    ProjectResponse,
    ProjectUpdate,
    UpdateMemberRoleRequest,
)
from src.modules.users.models import User
from src.services.project_service import ProjectService
from src.utils.pagination import PaginatedResponse, PaginationParams

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new project",
    description="Create a new project. The authenticated user becomes the OWNER.",
)
async def create_project(
    data: ProjectCreate,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ProjectResponse:
    service = ProjectService(session)
    return await service.create_project(owner_id=current_user.id, data=data)


@router.get(
    "",
    response_model=PaginatedResponse[ProjectListItem],
    status_code=status.HTTP_200_OK,
    summary="List projects",
    description="List all projects the authenticated user owns or is a member of.",
)
async def list_projects(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> PaginatedResponse[ProjectListItem]:
    service = ProjectService(session)
    return await service.list_projects(user_id=current_user.id, pagination=pagination)


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a project",
    description="Get project details. Must be a member or the project must be public.",
)
async def get_project(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ProjectResponse:
    service = ProjectService(session)
    return await service.get_project(project_id=project_id, user_id=current_user.id)


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a project",
    description="Update project details. Requires OWNER or ADMIN role.",
)
async def update_project(
    project_id: uuid.UUID,
    data: ProjectUpdate,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ProjectResponse:
    service = ProjectService(session)
    return await service.update_project(
        project_id=project_id,
        user_id=current_user.id,
        data=data,
    )


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a project",
    description="Soft delete a project. Requires OWNER role.",
)
async def delete_project(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    service = ProjectService(session)
    await service.delete_project(project_id=project_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{project_id}/archive",
    response_model=ProjectResponse,
    status_code=status.HTTP_200_OK,
    summary="Archive a project",
    description="Archive a project (status = ARCHIVED). Requires OWNER role.",
)
async def archive_project(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ProjectResponse:
    service = ProjectService(session)
    return await service.archive_project(project_id=project_id, user_id=current_user.id)


# ─── Members ──────────────────────────────────────────────────────────────────


@router.get(
    "/{project_id}/members",
    response_model=list[ProjectMemberResponse],
    status_code=status.HTTP_200_OK,
    summary="List project members",
    description="List all members of a project. Must be a member or project must be public.",
)
async def get_project_members(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[ProjectMemberResponse]:
    service = ProjectService(session)
    return await service.get_members(project_id=project_id, user_id=current_user.id)


@router.post(
    "/{project_id}/members",
    response_model=ProjectMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invite a member",
    description="Invite a user to the project by email. Requires OWNER or ADMIN role.",
)
async def invite_member(
    project_id: uuid.UUID,
    data: InviteMemberRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ProjectMemberResponse:
    service = ProjectService(session)
    return await service.invite_member(
        project_id=project_id,
        inviter_id=current_user.id,
        data=data,
    )


@router.patch(
    "/{project_id}/members/{member_user_id}",
    response_model=ProjectMemberResponse,
    status_code=status.HTTP_200_OK,
    summary="Update member role",
    description="Update a member's role in the project. Requires OWNER role.",
)
async def update_member_role(
    project_id: uuid.UUID,
    member_user_id: uuid.UUID,
    data: UpdateMemberRoleRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> ProjectMemberResponse:
    service = ProjectService(session)
    return await service.update_member_role(
        project_id=project_id,
        user_id=current_user.id,
        member_user_id=member_user_id,
        data=data,
    )


@router.delete(
    "/{project_id}/members/{member_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a member",
    description=(
        "Remove a member from the project. "
        "Requires OWNER or ADMIN role. Cannot remove the last owner."
    ),
)
async def remove_member(
    project_id: uuid.UUID,
    member_user_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    service = ProjectService(session)
    await service.remove_member(
        project_id=project_id,
        user_id=current_user.id,
        member_user_id=member_user_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
