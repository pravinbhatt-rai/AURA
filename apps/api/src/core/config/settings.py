from __future__ import annotations

import secrets
from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, EmailStr, Field, PostgresDsn, RedisDsn, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ─── App ────────────────────────────────────────────────────────────────────
    APP_NAME: str = "Aura API"
    VERSION: str = "0.1.0"
    DEBUG: bool = False
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # ─── Database ───────────────────────────────────────────────────────────────
    POSTGRESQL_URL: str = "postgresql://aura_user:aura_password@localhost:5432/aura_db"
    ASYNC_DATABASE_URL: str = "postgresql+asyncpg://aura_user:aura_password@localhost:5432/aura_db"

    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_PRE_PING: bool = True
    DB_ECHO: bool = False

    # ─── Redis ──────────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_MAX_CONNECTIONS: int = 10

    # ─── JWT ────────────────────────────────────────────────────────────────────
    SECRET_KEY: str = Field(
        default_factory=lambda: secrets.token_urlsafe(64),
        description="JWT secret key — must be set in production",
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ─── CORS ───────────────────────────────────────────────────────────────────
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:3001"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    # ─── Rate Limiting ───────────────────────────────────────────────────────────
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_DEFAULT: str = "100/minute"
    RATE_LIMIT_LOGIN: str = "5/minute"
    RATE_LIMIT_REGISTER: str = "10/minute"
    RATE_LIMIT_FORGOT_PASSWORD: str = "3/minute"

    # ─── Email ──────────────────────────────────────────────────────────────────
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@aura.ai"
    SMTP_FROM_NAME: str = "Aura Platform"
    SMTP_TLS: bool = True
    SMTP_SSL: bool = False

    # ─── Celery ─────────────────────────────────────────────────────────────────
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    CELERY_TASK_ALWAYS_EAGER: bool = False

    # ─── Frontend ───────────────────────────────────────────────────────────────
    FRONTEND_URL: str = "http://localhost:3000"

    # ─── Logging ────────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    JSON_LOGS: bool = False

    # ─── Security ───────────────────────────────────────────────────────────────
    ALLOWED_HOSTS: list[str] = ["localhost", "127.0.0.1"]

    @field_validator("ALLOWED_HOSTS", mode="before")
    @classmethod
    def parse_allowed_hosts(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [host.strip() for host in v.split(",") if host.strip()]
        return v

    # ─── API Keys ───────────────────────────────────────────────────────────────
    API_KEY_EXPIRY_DAYS: int = 365

    # ─── GitHub OAuth ───────────────────────────────────────────────────────────
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    GITHUB_WEBHOOK_SECRET: str = ""
    GITHUB_APP_ID: str = ""

    # ─── OpenAI / Ollama ────────────────────────────────────────────────────────
    # For Ollama: set OPENAI_API_KEY=ollama, OPENAI_BASE_URL=http://localhost:11434/v1
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = ""  # empty = use official OpenAI; set to Ollama URL for local

    # ─── Ollama (local LLM) ─────────────────────────────────────────────────────
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_DEFAULT_MODEL: str = "qwen2.5:3b"
    ENABLE_LLM_SUMMARIES: bool = False  # set True to use LLM for architecture summaries

    # ─── Qdrant ─────────────────────────────────────────────────────────────────
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_COLLECTION: str = "repository_chunks"
    QDRANT_API_KEY: str = ""

    # ─── Repository Intelligence ─────────────────────────────────────────────────
    MAX_REPO_SIZE_MB: int = 500
    MAX_FILES_PER_REPO: int = 100000
    CLONE_BASE_PATH: str = "/tmp/aura_repos"
    EMBEDDING_BATCH_SIZE: int = 50
    ENABLE_LLM_SUMMARIES: bool = False

    # ─── Computed ───────────────────────────────────────────────────────────────
    @computed_field  # type: ignore[misc]
    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @computed_field  # type: ignore[misc]
    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT == "development"

    @computed_field  # type: ignore[misc]
    @property
    def access_token_expire_seconds(self) -> int:
        return self.ACCESS_TOKEN_EXPIRE_MINUTES * 60

    @computed_field  # type: ignore[misc]
    @property
    def refresh_token_expire_seconds(self) -> int:
        return self.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
