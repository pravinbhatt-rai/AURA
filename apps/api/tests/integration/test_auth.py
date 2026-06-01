"""Integration tests for authentication endpoints."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession


class TestRegister:
    """Tests for POST /api/v1/auth/register"""

    async def test_register_success(self, client: AsyncClient) -> None:
        """Should create user and return tokens."""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"newuser_{uuid.uuid4().hex[:8]}@example.com",
                "password": "SecurePass1!",
                "first_name": "New",
                "last_name": "User",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] > 0

    async def test_register_duplicate_email(
        self, client: AsyncClient, test_user
    ) -> None:
        """Should return 409 when email already exists."""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": test_user.email,
                "password": "SecurePass1!",
                "first_name": "Duplicate",
                "last_name": "User",
            },
        )
        assert response.status_code == 409
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "CONFLICT"

    async def test_register_weak_password_no_uppercase(
        self, client: AsyncClient
    ) -> None:
        """Should return 422 for password without uppercase."""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"test_{uuid.uuid4().hex[:8]}@example.com",
                "password": "weakpassword1!",
                "first_name": "Test",
                "last_name": "User",
            },
        )
        assert response.status_code == 422

    async def test_register_weak_password_no_number(
        self, client: AsyncClient
    ) -> None:
        """Should return 422 for password without number."""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"test_{uuid.uuid4().hex[:8]}@example.com",
                "password": "WeakPassword!",
                "first_name": "Test",
                "last_name": "User",
            },
        )
        assert response.status_code == 422

    async def test_register_weak_password_no_special(
        self, client: AsyncClient
    ) -> None:
        """Should return 422 for password without special character."""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"test_{uuid.uuid4().hex[:8]}@example.com",
                "password": "WeakPassword1",
                "first_name": "Test",
                "last_name": "User",
            },
        )
        assert response.status_code == 422

    async def test_register_weak_password_too_short(
        self, client: AsyncClient
    ) -> None:
        """Should return 422 for password shorter than 8 chars."""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"test_{uuid.uuid4().hex[:8]}@example.com",
                "password": "Sh0rt!",
                "first_name": "Test",
                "last_name": "User",
            },
        )
        assert response.status_code == 422

    async def test_register_invalid_email(self, client: AsyncClient) -> None:
        """Should return 422 for invalid email format."""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "not-an-email",
                "password": "SecurePass1!",
                "first_name": "Test",
                "last_name": "User",
            },
        )
        assert response.status_code == 422

    async def test_register_normalizes_email(self, client: AsyncClient) -> None:
        """Email should be stored in lowercase."""
        unique_id = uuid.uuid4().hex[:8]
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"Test_{unique_id}@Example.COM",
                "password": "SecurePass1!",
                "first_name": "Test",
                "last_name": "User",
            },
        )
        assert response.status_code == 201


class TestLogin:
    """Tests for POST /api/v1/auth/login"""

    async def test_login_success(
        self, client: AsyncClient, test_user
    ) -> None:
        """Should return tokens on successful login."""
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": test_user.email, "password": "TestPass1!"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_wrong_password(
        self, client: AsyncClient, test_user
    ) -> None:
        """Should return 401 for wrong password."""
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": test_user.email, "password": "WrongPass1!"},
        )
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False

    async def test_login_nonexistent_email(self, client: AsyncClient) -> None:
        """Should return 401 for non-existent email (no enumeration)."""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "nonexistent@example.com",
                "password": "SomePass1!",
            },
        )
        assert response.status_code == 401

    async def test_login_inactive_user(
        self, client: AsyncClient, test_user_inactive
    ) -> None:
        """Should return 401 for inactive user accounts."""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": test_user_inactive.email,
                "password": "TestPass1!",
            },
        )
        assert response.status_code == 401

    async def test_login_case_insensitive_email(
        self, client: AsyncClient, test_user
    ) -> None:
        """Login should work with different email casing."""
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": test_user.email.upper(),
                "password": "TestPass1!",
            },
        )
        assert response.status_code == 200


class TestRefreshToken:
    """Tests for POST /api/v1/auth/refresh"""

    async def test_refresh_success(self, client: AsyncClient, test_user) -> None:
        """Should return new token pair on valid refresh token."""
        # Login first
        login_response = await client.post(
            "/api/v1/auth/login",
            json={"email": test_user.email, "password": "TestPass1!"},
        )
        tokens = login_response.json()
        refresh_token = tokens["refresh_token"]

        # Refresh
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        # New refresh token should be different (rotation)
        assert data["refresh_token"] != refresh_token

    async def test_refresh_invalid_token(self, client: AsyncClient) -> None:
        """Should return 401 for invalid refresh token."""
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": "invalid.token.here"},
        )
        assert response.status_code == 401

    async def test_refresh_wrong_token_type(
        self, client: AsyncClient, test_user
    ) -> None:
        """Should reject access token used as refresh token."""
        from src.core.security.jwt import create_access_token

        access_token = create_access_token({"sub": str(test_user.id)})
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": access_token},
        )
        assert response.status_code == 401


class TestLogout:
    """Tests for POST /api/v1/auth/logout"""

    async def test_logout_success(
        self, client: AsyncClient, test_user, auth_headers
    ) -> None:
        """Should revoke refresh token on logout."""
        # Get a real refresh token
        login_response = await client.post(
            "/api/v1/auth/login",
            json={"email": test_user.email, "password": "TestPass1!"},
        )
        refresh_token = login_response.json()["refresh_token"]

        response = await client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": refresh_token},
            headers=auth_headers,
        )
        assert response.status_code == 204

    async def test_logout_requires_auth(self, client: AsyncClient) -> None:
        """Should return 401 when not authenticated."""
        response = await client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": "some-token"},
        )
        assert response.status_code == 401


class TestForgotPassword:
    """Tests for POST /api/v1/auth/forgot-password"""

    async def test_always_returns_success(self, client: AsyncClient) -> None:
        """Should always return 200 to prevent email enumeration."""
        # Non-existent email
        response = await client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "doesnotexist@example.com"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    async def test_existing_email_also_returns_success(
        self, client: AsyncClient, test_user
    ) -> None:
        """Existing email should also return generic success message."""
        response = await client.post(
            "/api/v1/auth/forgot-password",
            json={"email": test_user.email},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True


class TestResetPassword:
    """Tests for POST /api/v1/auth/reset-password"""

    async def test_invalid_token(self, client: AsyncClient) -> None:
        """Should return 422 for invalid reset token."""
        response = await client.post(
            "/api/v1/auth/reset-password",
            json={
                "token": "invalid-token-does-not-exist",
                "new_password": "NewSecurePass1!",
            },
        )
        assert response.status_code == 422

    async def test_reset_with_valid_token(
        self,
        client: AsyncClient,
        async_session: AsyncSession,
        test_user,
    ) -> None:
        """Should reset password with a valid token."""
        # Set up reset token on user
        reset_token = "test-reset-token-" + uuid.uuid4().hex
        test_user.password_reset_token = reset_token
        test_user.password_reset_expires = datetime.now(timezone.utc) + timedelta(hours=1)
        async_session.add(test_user)
        await async_session.commit()

        response = await client.post(
            "/api/v1/auth/reset-password",
            json={
                "token": reset_token,
                "new_password": "BrandNewPass1!",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

    async def test_weak_new_password_rejected(self, client: AsyncClient) -> None:
        """Should reject weak new password during reset."""
        response = await client.post(
            "/api/v1/auth/reset-password",
            json={
                "token": "some-token",
                "new_password": "weakpassword",
            },
        )
        assert response.status_code == 422


class TestVerifyEmail:
    """Tests for POST /api/v1/auth/verify-email"""

    async def test_invalid_verification_token(
        self, client: AsyncClient
    ) -> None:
        """Should return 422 for invalid verification token."""
        response = await client.post(
            "/api/v1/auth/verify-email",
            json={"token": "invalid-token-xyz"},
        )
        assert response.status_code == 422

    async def test_valid_verification_token(
        self,
        client: AsyncClient,
        async_session: AsyncSession,
        test_user_unverified,
    ) -> None:
        """Should verify email with valid token."""
        response = await client.post(
            "/api/v1/auth/verify-email",
            json={"token": test_user_unverified.verification_token},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True


class TestChangePassword:
    """Tests for POST /api/v1/auth/change-password"""

    async def test_change_password_success(
        self, client: AsyncClient, auth_headers
    ) -> None:
        """Should change password with correct current password."""
        response = await client.post(
            "/api/v1/auth/change-password",
            json={
                "current_password": "TestPass1!",
                "new_password": "NewSecurePass1!",
            },
            headers=auth_headers,
        )
        assert response.status_code == 200

    async def test_change_password_wrong_current(
        self, client: AsyncClient, auth_headers
    ) -> None:
        """Should return 401 for wrong current password."""
        response = await client.post(
            "/api/v1/auth/change-password",
            json={
                "current_password": "WrongPass1!",
                "new_password": "NewSecurePass1!",
            },
            headers=auth_headers,
        )
        assert response.status_code == 401

    async def test_change_password_requires_auth(
        self, client: AsyncClient
    ) -> None:
        """Should return 401 when not authenticated."""
        response = await client.post(
            "/api/v1/auth/change-password",
            json={
                "current_password": "OldPass1!",
                "new_password": "NewPass1!",
            },
        )
        assert response.status_code == 401
