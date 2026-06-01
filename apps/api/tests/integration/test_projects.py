"""Integration tests for project CRUD and member management."""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession


class TestCreateProject:
    """Tests for POST /api/v1/projects"""

    async def test_create_project_success(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should create a project and return 201."""
        response = await client.post(
            "/api/v1/projects",
            json={"name": "My AI Agent Project", "description": "Test project"},
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "My AI Agent Project"
        assert data["description"] == "Test project"
        assert "id" in data
        assert data["member_count"] == 1  # Owner is always added

    async def test_create_project_requires_auth(self, client: AsyncClient) -> None:
        """Should return 401 without authentication."""
        response = await client.post(
            "/api/v1/projects",
            json={"name": "Unauthorized Project"},
        )
        assert response.status_code == 401

    async def test_create_project_name_too_short(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should reject project name shorter than 3 chars."""
        response = await client.post(
            "/api/v1/projects",
            json={"name": "AB"},
            headers=auth_headers,
        )
        assert response.status_code == 422

    async def test_create_project_with_github_url(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should accept valid GitHub repo URL."""
        response = await client.post(
            "/api/v1/projects",
            json={
                "name": "GitHub Project",
                "github_repo_url": "https://github.com/user/my-repo",
            },
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["github_repo_url"] == "https://github.com/user/my-repo"

    async def test_create_project_invalid_github_url(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should reject non-GitHub URLs."""
        response = await client.post(
            "/api/v1/projects",
            json={
                "name": "Bad URL Project",
                "github_repo_url": "https://gitlab.com/user/repo",
            },
            headers=auth_headers,
        )
        assert response.status_code == 422


class TestListProjects:
    """Tests for GET /api/v1/projects"""

    async def test_list_projects_success(
        self, client: AsyncClient, auth_headers: dict, test_project
    ) -> None:
        """Should return paginated list of projects."""
        response = await client.get("/api/v1/projects", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "meta" in data
        assert data["meta"]["page"] == 1
        assert isinstance(data["items"], list)

    async def test_list_projects_pagination(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should support pagination parameters."""
        response = await client.get(
            "/api/v1/projects?page=1&size=5",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["meta"]["size"] == 5

    async def test_list_projects_requires_auth(self, client: AsyncClient) -> None:
        """Should return 401 without authentication."""
        response = await client.get("/api/v1/projects")
        assert response.status_code == 401


class TestGetProject:
    """Tests for GET /api/v1/projects/{id}"""

    async def test_get_project_success(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_project,
    ) -> None:
        """Should return project details."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(test_project.id)
        assert data["name"] == test_project.name

    async def test_get_project_not_found(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should return 404 for non-existent project."""
        response = await client.get(
            f"/api/v1/projects/{uuid.uuid4()}",
            headers=auth_headers,
        )
        assert response.status_code == 404

    async def test_get_project_requires_auth(
        self, client: AsyncClient, test_project
    ) -> None:
        """Should return 401 without authentication."""
        response = await client.get(f"/api/v1/projects/{test_project.id}")
        assert response.status_code == 401


class TestUpdateProject:
    """Tests for PATCH /api/v1/projects/{id}"""

    async def test_update_project_success(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_project,
    ) -> None:
        """Should update project fields."""
        response = await client.patch(
            f"/api/v1/projects/{test_project.id}",
            json={"name": "Updated Project Name", "description": "New description"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Project Name"
        assert data["description"] == "New description"

    async def test_update_project_no_fields(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_project,
    ) -> None:
        """Should return 422 when no fields provided."""
        response = await client.patch(
            f"/api/v1/projects/{test_project.id}",
            json={},
            headers=auth_headers,
        )
        assert response.status_code == 422

    async def test_update_project_not_owner_forbidden(
        self,
        client: AsyncClient,
        async_session: AsyncSession,
        test_project,
    ) -> None:
        """Non-member should not be able to update project."""
        from src.core.security.jwt import create_access_token
        from src.modules.users.models import User
        from src.core.security.password import hash_password

        # Create another user
        other_user = User(
            id=uuid.uuid4(),
            email=f"other_{uuid.uuid4().hex[:8]}@example.com",
            password_hash=hash_password("OtherPass1!"),
            first_name="Other",
            last_name="User",
            is_active=True,
            is_verified=True,
        )
        async_session.add(other_user)
        await async_session.commit()

        other_token = create_access_token({"sub": str(other_user.id)})
        other_headers = {"Authorization": f"Bearer {other_token}"}

        response = await client.patch(
            f"/api/v1/projects/{test_project.id}",
            json={"name": "Hacked Project"},
            headers=other_headers,
        )
        assert response.status_code in (403, 404)


class TestDeleteProject:
    """Tests for DELETE /api/v1/projects/{id}"""

    async def test_delete_project_success(
        self,
        client: AsyncClient,
        auth_headers: dict,
        async_session: AsyncSession,
        test_user,
    ) -> None:
        """Should soft delete a project."""
        from src.modules.projects.models import Project, ProjectMember, ProjectRole, ProjectStatus

        # Create a disposable project
        project = Project(
            id=uuid.uuid4(),
            owner_id=test_user.id,
            name="Deletable Project",
            status=ProjectStatus.ACTIVE,
            is_public=False,
            settings={},
        )
        async_session.add(project)
        await async_session.flush()
        member = ProjectMember(
            project_id=project.id,
            user_id=test_user.id,
            role=ProjectRole.OWNER,
        )
        async_session.add(member)
        await async_session.commit()

        response = await client.delete(
            f"/api/v1/projects/{project.id}",
            headers=auth_headers,
        )
        assert response.status_code == 204


class TestArchiveProject:
    """Tests for POST /api/v1/projects/{id}/archive"""

    async def test_archive_project_success(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_project,
    ) -> None:
        """Should archive a project."""
        response = await client.post(
            f"/api/v1/projects/{test_project.id}/archive",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "archived"


class TestProjectMembers:
    """Tests for project member management endpoints."""

    async def test_get_members(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_project,
    ) -> None:
        """Should return list of project members."""
        response = await client.get(
            f"/api/v1/projects/{test_project.id}/members",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1  # Owner is always a member

    async def test_invite_member(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_project,
        async_session: AsyncSession,
    ) -> None:
        """Should invite a user to the project."""
        from src.core.security.password import hash_password
        from src.modules.users.models import User

        # Create invitee
        invitee = User(
            id=uuid.uuid4(),
            email=f"invitee_{uuid.uuid4().hex[:8]}@example.com",
            password_hash=hash_password("InviteePass1!"),
            first_name="Invite",
            last_name="Me",
            is_active=True,
            is_verified=True,
        )
        async_session.add(invitee)
        await async_session.commit()

        response = await client.post(
            f"/api/v1/projects/{test_project.id}/members",
            json={"email": invitee.email, "role": "member"},
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["user_id"] == str(invitee.id)
        assert data["role"] == "member"

    async def test_remove_member(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_project,
        async_session: AsyncSession,
        test_user,
    ) -> None:
        """Should remove a non-owner member from the project."""
        from src.core.security.password import hash_password
        from src.modules.projects.models import ProjectMember, ProjectRole
        from src.modules.users.models import User

        # Add a member to remove
        member_user = User(
            id=uuid.uuid4(),
            email=f"member_{uuid.uuid4().hex[:8]}@example.com",
            password_hash=hash_password("MemberPass1!"),
            first_name="Remove",
            last_name="Me",
            is_active=True,
            is_verified=True,
        )
        async_session.add(member_user)
        await async_session.flush()

        membership = ProjectMember(
            project_id=test_project.id,
            user_id=member_user.id,
            role=ProjectRole.MEMBER,
            invited_by=test_user.id,
        )
        async_session.add(membership)
        await async_session.commit()

        response = await client.delete(
            f"/api/v1/projects/{test_project.id}/members/{member_user.id}",
            headers=auth_headers,
        )
        assert response.status_code == 204

    async def test_cannot_remove_last_owner(
        self,
        client: AsyncClient,
        auth_headers: dict,
        test_project,
        test_user,
    ) -> None:
        """Should prevent removing the last owner."""
        response = await client.delete(
            f"/api/v1/projects/{test_project.id}/members/{test_user.id}",
            headers=auth_headers,
        )
        assert response.status_code == 422
