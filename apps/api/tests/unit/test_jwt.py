"""Unit tests for JWT token creation and verification."""
from __future__ import annotations

import uuid
from datetime import timedelta

import pytest

from src.core.security.jwt import (
    JWTError,
    TokenPayload,
    create_access_token,
    create_refresh_token,
    verify_token,
)


class TestCreateAccessToken:
    """Tests for create_access_token function."""

    def test_returns_string(self) -> None:
        """Should return a JWT string."""
        token = create_access_token({"sub": str(uuid.uuid4())})
        assert isinstance(token, str)
        assert len(token) > 0

    def test_contains_three_parts(self) -> None:
        """JWT should have 3 parts separated by dots."""
        token = create_access_token({"sub": str(uuid.uuid4())})
        parts = token.split(".")
        assert len(parts) == 3

    def test_custom_expiry(self) -> None:
        """Should accept custom expiry delta."""
        token = create_access_token(
            {"sub": str(uuid.uuid4())},
            expires_delta=timedelta(hours=1),
        )
        assert token is not None

    def test_token_type_is_access(self) -> None:
        """Token type should be 'access'."""
        user_id = str(uuid.uuid4())
        token = create_access_token({"sub": user_id})
        payload = verify_token(token, expected_type="access")
        assert payload.type == "access"


class TestCreateRefreshToken:
    """Tests for create_refresh_token function."""

    def test_returns_string(self) -> None:
        """Should return a JWT string."""
        token = create_refresh_token({"sub": str(uuid.uuid4())})
        assert isinstance(token, str)

    def test_token_type_is_refresh(self) -> None:
        """Token type should be 'refresh'."""
        user_id = str(uuid.uuid4())
        token = create_refresh_token({"sub": user_id})
        payload = verify_token(token, expected_type="refresh")
        assert payload.type == "refresh"

    def test_contains_jti(self) -> None:
        """Refresh token should include a JTI (JWT ID)."""
        token = create_refresh_token({"sub": str(uuid.uuid4())})
        payload = verify_token(token, expected_type="refresh")
        assert payload.jti is not None
        assert len(payload.jti) > 0

    def test_different_tokens_for_same_user(self) -> None:
        """Same user should get different refresh tokens (due to unique JTI)."""
        user_id = str(uuid.uuid4())
        token1 = create_refresh_token({"sub": user_id})
        token2 = create_refresh_token({"sub": user_id})
        assert token1 != token2


class TestVerifyToken:
    """Tests for verify_token function."""

    def test_valid_access_token(self) -> None:
        """Valid access token should be verified successfully."""
        user_id = str(uuid.uuid4())
        token = create_access_token({"sub": user_id})
        payload = verify_token(token, expected_type="access")

        assert isinstance(payload, TokenPayload)
        assert payload.sub == user_id
        assert payload.type == "access"

    def test_valid_refresh_token(self) -> None:
        """Valid refresh token should be verified successfully."""
        user_id = str(uuid.uuid4())
        token = create_refresh_token({"sub": user_id})
        payload = verify_token(token, expected_type="refresh")

        assert payload.sub == user_id
        assert payload.type == "refresh"

    def test_wrong_type_raises_error(self) -> None:
        """Verifying an access token as refresh token should raise JWTError."""
        token = create_access_token({"sub": str(uuid.uuid4())})
        with pytest.raises(JWTError, match="token type"):
            verify_token(token, expected_type="refresh")

    def test_wrong_secret_raises_error(self) -> None:
        """Token signed with wrong secret should raise JWTError."""
        from jose import jwt

        token = jwt.encode(
            {"sub": str(uuid.uuid4()), "type": "access"},
            "wrong-secret",
            algorithm="HS256",
        )
        with pytest.raises(JWTError):
            verify_token(token)

    def test_expired_token_raises_error(self) -> None:
        """Expired token should raise JWTError."""
        token = create_access_token(
            {"sub": str(uuid.uuid4())},
            expires_delta=timedelta(seconds=-1),  # Already expired
        )
        with pytest.raises(JWTError):
            verify_token(token)

    def test_malformed_token_raises_error(self) -> None:
        """Malformed token string should raise JWTError."""
        with pytest.raises(JWTError):
            verify_token("not.a.valid.token")

    def test_empty_token_raises_error(self) -> None:
        """Empty string should raise JWTError."""
        with pytest.raises(JWTError):
            verify_token("")

    def test_user_id_property(self) -> None:
        """TokenPayload.user_id should return a valid UUID."""
        user_id = uuid.uuid4()
        token = create_access_token({"sub": str(user_id)})
        payload = verify_token(token)
        assert payload.user_id == user_id
        assert isinstance(payload.user_id, uuid.UUID)

    def test_is_not_expired(self) -> None:
        """Fresh token should not be expired."""
        token = create_access_token({"sub": str(uuid.uuid4())})
        payload = verify_token(token)
        assert payload.is_expired() is False
