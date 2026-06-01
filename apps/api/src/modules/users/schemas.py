from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

# Password validation regex components
_PASSWORD_UPPERCASE = re.compile(r"[A-Z]")
_PASSWORD_NUMBER = re.compile(r"\d")
_PASSWORD_SPECIAL = re.compile(r'[!@#$%^&*(),.?":{}|<>_\-+=\[\]\\\/;\'`~]')


def validate_password_strength(password: str) -> str:
    """Validate password meets security requirements."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if not _PASSWORD_UPPERCASE.search(password):
        raise ValueError("Password must contain at least one uppercase letter")
    if not _PASSWORD_NUMBER.search(password):
        raise ValueError("Password must contain at least one number")
    if not _PASSWORD_SPECIAL.search(password):
        raise ValueError("Password must contain at least one special character")
    return password


# ─── Base ─────────────────────────────────────────────────────────────────────────

class UserBase(BaseModel):
    """Shared user fields."""

    model_config = ConfigDict(from_attributes=True)

    email: EmailStr
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)


# ─── Request schemas ──────────────────────────────────────────────────────────────

class UserCreate(UserBase):
    """Schema for user registration."""

    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return validate_password_strength(v)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.lower().strip()

    @field_validator("first_name", "last_name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        return v.strip()


class UserUpdate(BaseModel):
    """Schema for updating user profile."""

    model_config = ConfigDict(from_attributes=True)

    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    avatar_url: Optional[str] = Field(None, max_length=2048)

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def strip_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            return v.strip()
        return v

    @model_validator(mode="after")
    def at_least_one_field(self) -> "UserUpdate":
        if all(v is None for v in [self.first_name, self.last_name, self.avatar_url]):
            raise ValueError("At least one field must be provided for update")
        return self


# ─── Response schemas ─────────────────────────────────────────────────────────────

class UserResponse(BaseModel):
    """Public user response — never includes sensitive fields."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    first_name: str
    last_name: str
    avatar_url: Optional[str] = None
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


class UserProfile(UserResponse):
    """Extended user profile including additional metadata."""

    last_login_at: Optional[datetime] = None
    is_superuser: bool = False


# ─── API Key schemas ──────────────────────────────────────────────────────────────

class APIKeyResponse(BaseModel):
    """API key response (never includes the raw key)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    key_prefix: str
    is_active: bool
    last_used_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime


class APIKeyCreateRequest(BaseModel):
    """Request to create a new API key."""

    name: str = Field(..., min_length=1, max_length=255)
    expires_in_days: Optional[int] = Field(None, ge=1, le=3650)


class APIKeyCreateResponse(APIKeyResponse):
    """API key creation response — includes raw key ONCE."""

    raw_key: str = Field(..., description="The full API key — shown only once, store it safely")
