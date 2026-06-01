from __future__ import annotations

import uuid
from typing import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Use in-memory SQLite for tests (no PostgreSQL required for CI)
# Each test session gets a fresh DB
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

from src.core.database.base import Base
from src.core.security.password import hash_password

# Import all models to ensure they're registered with Base.metadata
from src.modules.auth.models import RefreshToken  # noqa: F401
from src.modules.projects.models import Project, ProjectMember  # noqa: F401
from src.modules.users.api_key_model import APIKey  # noqa: F401
from src.modules.users.audit_log_model import AuditLog  # noqa: F401
from src.modules.users.models import User  # noqa: F401


# ─── Test Engine & Session ────────────────────────────────────────────────────────

@pytest_asyncio.fixture(scope="session")
async def test_engine():
    """
    Create test database engine with SQLite in-memory.

    For CI/CD without PostgreSQL. For full integration testing,
    set TEST_DATABASE_URL to a real PostgreSQL URL.
    """
    import os

    db_url = os.environ.get("TEST_DATABASE_URL", TEST_DATABASE_URL)

    if "postgresql" in db_url:
        # Real PostgreSQL — use asyncpg
        engine = create_async_engine(db_url, echo=False)
    else:
        # SQLite in-memory for fast tests
        engine = create_async_engine(
            db_url,
            echo=False,
            connect_args={"check_same_thread": False},
        )

    # Create all tables
    async with engine.begin() as conn:
        # SQLite needs this pragma for FK constraints
        if "sqlite" in db_url:
            await conn.execute(__import__("sqlalchemy").text("PRAGMA foreign_keys=ON"))
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    # Drop all tables after test session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture
async def async_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a test database session with automatic rollback."""
    TestSessionFactory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )

    async with TestSessionFactory() as session:
        yield session
        await session.rollback()


# ─── App Fixture ──────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client(async_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provide an async test client with overridden DB dependency."""
    import os

    os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "true")
    # Prevent rate limiting in tests
    os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

    from main import create_app
    from src.core.database.session import get_db

    app = create_app()

    # Override DB dependency with test session
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield async_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


# ─── User Fixtures ─────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_user(async_session: AsyncSession) -> User:
    """Create a test user in the database."""
    user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        password_hash=hash_password("TestPass1!"),
        first_name="Test",
        last_name="User",
        is_active=True,
        is_verified=True,
    )
    async_session.add(user)
    await async_session.commit()
    await async_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def test_user_unverified(async_session: AsyncSession) -> User:
    """Create an unverified test user."""
    user = User(
        id=uuid.uuid4(),
        email="unverified@example.com",
        password_hash=hash_password("TestPass1!"),
        first_name="Unverified",
        last_name="User",
        is_active=True,
        is_verified=False,
        verification_token="test-verify-token-abc123",
    )
    async_session.add(user)
    await async_session.commit()
    await async_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def test_user_inactive(async_session: AsyncSession) -> User:
    """Create an inactive test user."""
    user = User(
        id=uuid.uuid4(),
        email="inactive@example.com",
        password_hash=hash_password("TestPass1!"),
        first_name="Inactive",
        last_name="User",
        is_active=False,
        is_verified=True,
    )
    async_session.add(user)
    await async_session.commit()
    await async_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def auth_headers(test_user: User) -> dict[str, str]:
    """Get Authorization headers for the test user."""
    from src.core.security.jwt import create_access_token

    access_token = create_access_token(data={"sub": str(test_user.id)})
    return {"Authorization": f"Bearer {access_token}"}


# ─── Project Fixtures ─────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_project(async_session: AsyncSession, test_user: User) -> Project:
    """Create a test project with the test user as OWNER."""
    project = Project(
        id=uuid.uuid4(),
        owner_id=test_user.id,
        name="Test Project",
        description="A test project for unit tests",
        status="active",
        is_public=False,
        settings={},
    )
    async_session.add(project)
    await async_session.flush()

    # Add owner as OWNER member
    member = ProjectMember(
        project_id=project.id,
        user_id=test_user.id,
        role="owner",
    )
    async_session.add(member)
    await async_session.commit()
    await async_session.refresh(project)
    return project
