from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import structlog
from jose import JWTError as JoseJWTError
from jose import jwt
from pydantic import BaseModel, Field

from src.core.config import get_settings

logger = structlog.get_logger(__name__)
_settings = get_settings()


# ─── Exceptions ──────────────────────────────────────────────────────────────────

class JWTError(Exception):
    """Custom JWT exception to decouple from jose internals."""

    def __init__(self, message: str = "Invalid or expired token") -> None:
        self.message = message
        super().__init__(self.message)


# ─── Models ──────────────────────────────────────────────────────────────────────

class TokenPayload(BaseModel):
    """JWT token payload model."""

    sub: str  # user ID as string
    exp: datetime
    iat: datetime
    type: str = Field(..., description="Token type: 'access' or 'refresh'")
    jti: str | None = None  # JWT ID for refresh token tracking

    @property
    def user_id(self) -> UUID:
        return UUID(self.sub)

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) >= self.exp


# ─── Token Creation ──────────────────────────────────────────────────────────────

def create_access_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)

    if expires_delta is not None:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=_settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update(
        {
            "exp": expire,
            "iat": now,
            "type": "access",
        }
    )

    return jwt.encode(
        to_encode,
        _settings.SECRET_KEY,
        algorithm=_settings.ALGORITHM,
    )


def create_refresh_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT refresh token."""
    import secrets

    to_encode = data.copy()
    now = datetime.now(timezone.utc)

    if expires_delta is not None:
        expire = now + expires_delta
    else:
        expire = now + timedelta(days=_settings.REFRESH_TOKEN_EXPIRE_DAYS)

    to_encode.update(
        {
            "exp": expire,
            "iat": now,
            "type": "refresh",
            "jti": secrets.token_urlsafe(32),
        }
    )

    return jwt.encode(
        to_encode,
        _settings.SECRET_KEY,
        algorithm=_settings.ALGORITHM,
    )


# ─── Token Verification ──────────────────────────────────────────────────────────

def verify_token(token: str, expected_type: str = "access") -> TokenPayload:
    """
    Decode and verify a JWT token.

    Raises JWTError if invalid, expired, or wrong type.
    """
    try:
        payload = jwt.decode(
            token,
            _settings.SECRET_KEY,
            algorithms=[_settings.ALGORITHM],
        )

        token_data = TokenPayload(**payload)

        if token_data.type != expected_type:
            raise JWTError(f"Expected token type '{expected_type}', got '{token_data.type}'")

        if token_data.is_expired():
            raise JWTError("Token has expired")

        return token_data

    except JoseJWTError as exc:
        logger.debug("JWT decode failed", error=str(exc))
        raise JWTError("Invalid token signature or format") from exc
    except Exception as exc:
        if isinstance(exc, JWTError):
            raise
        logger.error("Unexpected error verifying token", error=str(exc))
        raise JWTError("Token verification failed") from exc


def decode_token_unsafe(token: str) -> dict[str, Any]:
    """
    Decode a JWT token WITHOUT verifying signature — for debugging only.
    Never use in production paths.
    """
    return jwt.decode(
        token,
        _settings.SECRET_KEY,
        algorithms=[_settings.ALGORITHM],
        options={"verify_signature": False},
    )
