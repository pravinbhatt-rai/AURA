"""
Query Service — aggregation and dashboard data.
"""
from __future__ import annotations

import structlog
from datetime import datetime, timezone, timedelta
from uuid import UUID
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

PERIOD_MAP = {
    "1h":  timedelta(hours=1),
    "24h": timedelta(hours=24),
    "7d":  timedelta(days=7),
    "30d": timedelta(days=30),
}


class QueryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _since(self, period: str) -> datetime:
        delta = PERIOD_MAP.get(period, timedelta(hours=24))
        return datetime.now(timezone.utc) - delta

    async def get_overview(self, project_id: str, period: str = "24h") -> dict:
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)
        since = self._since(period)
        return await repo.get_overview(project_id, since)

    async def get_cost_summary(self, project_id: str, period: str = "24h", deployment_id: str | None = None) -> dict:
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)
        return await repo.get_cost_summary(project_id, deployment_id, self._since(period))

    async def get_token_summary(self, project_id: str, period: str = "24h", deployment_id: str | None = None) -> dict:
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)
        return await repo.get_token_summary(project_id, deployment_id, self._since(period))

    async def get_hallucination_summary(self, project_id: str, period: str = "24h") -> dict:
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)
        return await repo.get_hallucination_summary(project_id, self._since(period))

    async def get_model_stats(self, project_id: str, period: str = "24h") -> list[dict]:
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)
        return await repo.get_model_stats(project_id, self._since(period))

    async def get_tool_stats(self, project_id: str, period: str = "24h") -> list[dict]:
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)
        return await repo.get_tool_stats(project_id, self._since(period))

    async def get_error_stats(self, project_id: str, period: str = "24h") -> dict:
        from src.repositories.observability_repository import ObservabilityRepository
        repo = ObservabilityRepository(self.session)
        return await repo.get_error_stats(project_id, self._since(period))
