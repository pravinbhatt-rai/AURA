"""Integration tests for user profile endpoints."""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession


class TestGetProfile:
    """Tests for GET /api/v1/users/me"""

    async def test_get_profile_success(
        self, client: AsyncClient, auth_headers: dict, test_user
    ) -> None:
        """Should return the current user's profile."""
        response = await client.get("/api/v1/users/me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_user.email
        assert data["first_name"] == test_user.first_name
        assert data["last_name"] == test_user.last_name
        assert "id" in data
        assert "password_hash" not in data  # Never expose password hash

    async def test_get_profile_requires_auth(self, client: AsyncClient) -> None:
        """Should return 401 without authentication."""
        response = await client.get("/api/v1/users/me")
        assert response.status_code == 401

    async def test_get_profile_expired_token(self, client: AsyncClient) -> None:
        """Should return 401 with expired token."""
        from datetime import timedelta

        from src.core.security.jwt import create_access_token

        expired_token = create_access_token(
            {"sub": str(uuid.uuid4())},
            expires_delta=timedelta(seconds=-1),
        )
        response = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert response.status_code == 401


class TestUpdateProfile:
    """Tests for PATCH /api/v1/users/me"""

    async def test_update_first_name(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should update the user's first name."""
        response = await client.patch(
            "/api/v1/users/me",
            json={"first_name": "UpdatedFirst"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["first_name"] == "UpdatedFirst"

    async def test_update_last_name(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should update the user's last name."""
        response = await client.patch(
            "/api/v1/users/me",
            json={"last_name": "UpdatedLast"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["last_name"] == "UpdatedLast"

    async def test_update_avatar_url(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should update the user's avatar URL."""
        response = await client.patch(
            "/api/v1/users/me",
            json={"avatar_url": "https://example.com/avatar.png"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["avatar_url"] == "https://example.com/avatar.png"

    async def test_update_no_fields_rejected(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should return 422 when no fields provided."""
        response = await client.patch(
            "/api/v1/users/me",
            json={},
            headers=auth_headers,
        )
        assert response.status_code == 422

    async def test_update_requires_auth(self, client: AsyncClient) -> None:
        """Should return 401 without authentication."""
        response = await client.patch(
            "/api/v1/users/me",
            json={"first_name": "Hacker"},
        )
        assert response.status_code == 401


class TestDeleteAccount:
    """Tests for DELETE /api/v1/users/me"""

    async def test_delete_account_wrong_password(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should return 401 with wrong password."""
        response = await client.delete(
            "/api/v1/users/me",
            params={"password": "WrongPass1!"},
            headers=auth_headers,
        )
        assert response.status_code == 401

    async def test_delete_account_requires_auth(
        self, client: AsyncClient
    ) -> None:
        """Should return 401 without authentication."""
        response = await client.delete(
            "/api/v1/users/me",
            params={"password": "TestPass1!"},
        )
        assert response.status_code == 401


class TestAPIKeys:
    """Tests for API key management endpoints."""

    async def test_list_api_keys_empty(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should return empty list when no API keys exist."""
        response = await client.get(
            "/api/v1/users/me/api-keys",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    async def test_create_api_key(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should create an API key and return raw key once."""
        response = await client.post(
            "/api/v1/users/me/api-keys",
            json={"name": "My Integration Key"},
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert "raw_key" in data
        assert data["raw_key"].startswith("aura_")
        assert data["name"] == "My Integration Key"
        assert "key_prefix" in data
        # Raw key should be prefixed and substantial
        assert len(data["raw_key"]) > 20

    async def test_raw_key_not_in_list(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """List endpoint should not return raw keys."""
        # Create a key first
        await client.post(
            "/api/v1/users/me/api-keys",
            json={"name": "Hidden Key"},
            headers=auth_headers,
        )

        # List keys
        response = await client.get(
            "/api/v1/users/me/api-keys",
            headers=auth_headers,
        )
        data = response.json()
        for key in data:
            assert "raw_key" not in key
            assert "hashed_key" not in key

    async def test_revoke_api_key(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should revoke an existing API key."""
        # Create a key
        create_response = await client.post(
            "/api/v1/users/me/api-keys",
            json={"name": "Key to Revoke"},
            headers=auth_headers,
        )
        key_id = create_response.json()["id"]

        # Revoke it
        response = await client.delete(
            f"/api/v1/users/me/api-keys/{key_id}",
            headers=auth_headers,
        )
        assert response.status_code == 204

    async def test_revoke_nonexistent_key(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should return 404 for non-existent key ID."""
        response = await client.delete(
            f"/api/v1/users/me/api-keys/{uuid.uuid4()}",
            headers=auth_headers,
        )
        assert response.status_code == 404

    async def test_create_key_requires_auth(
        self, client: AsyncClient
    ) -> None:
        """Should return 401 without authentication."""
        response = await client.post(
            "/api/v1/users/me/api-keys",
            json={"name": "Unauthorized Key"},
        )
        assert response.status_code == 401

    async def test_create_key_with_expiry(
        self, client: AsyncClient, auth_headers: dict
    ) -> None:
        """Should create key with explicit expiry."""
        response = await client.post(
            "/api/v1/users/me/api-keys",
            json={"name": "Expiring Key", "expires_in_days": 30},
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["expires_at"] is not None
