from __future__ import annotations

import contextlib
from collections.abc import AsyncGenerator

import structlog
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.core.config import get_settings

logger = structlog.get_logger(__name__)

_settings = get_settings()

# ─── Engine ─────────────────────────────────────────────────────────────────────

def _build_engine() -> AsyncEngine:
    """Build the async engine with driver-appropriate settings."""
    url = _settings.ASYNC_DATABASE_URL
    is_postgres = "postgresql" in url or "postgres" in url
    is_sqlite = "sqlite" in url

    kwargs: dict = {"echo": _settings.DB_ECHO}

    if is_postgres:
        # asyncpg-specific settings for production PostgreSQL
        kwargs.update(
            {
                "pool_size": _settings.DB_POOL_SIZE,
                "max_overflow": _settings.DB_MAX_OVERFLOW,
                "pool_pre_ping": _settings.DB_POOL_PRE_PING,
                "pool_timeout": 30,
                "pool_recycle": 1800,  # recycle connections after 30 minutes
                "connect_args": {
                    "server_settings": {
                        "application_name": _settings.APP_NAME,
                    },
                    "command_timeout": 60,
                },
            }
        )
    elif is_sqlite:
        # SQLite doesn't support connection pooling args
        kwargs["connect_args"] = {"check_same_thread": False}

    return create_async_engine(url, **kwargs)


engine: AsyncEngine = _build_engine()

# ─── Session Factory ─────────────────────────────────────────────────────────────

AsyncSessionFactory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


# ─── Dependency ──────────────────────────────────────────────────────────────────

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that provides an async database session."""
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ─── Health Check ─────────────────────────────────────────────────────────────────

async def check_database_health() -> dict[str, str | bool]:
    """Check database connectivity. Returns health status dict."""
    try:
        async with AsyncSessionFactory() as session:
            await session.execute(__import__("sqlalchemy").text("SELECT 1"))
        return {"status": "healthy", "connected": True}
    except Exception as exc:
        logger.error("Database health check failed", error=str(exc))
        return {"status": "unhealthy", "connected": False, "error": "Database unreachable"}


# ─── Context Manager ─────────────────────────────────────────────────────────────

@contextlib.asynccontextmanager
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Context manager for database sessions outside of FastAPI dependency injection."""
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
