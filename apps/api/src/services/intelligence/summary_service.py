from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.repositories.repository_repository import RepositoryRepository

logger = structlog.get_logger(__name__)


class SummaryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo_repo = RepositoryRepository(session)

    async def generate_architecture_summary(
        self,
        repository_id: UUID,
        name: str,
        stats: dict,
        frameworks: list[str],
        agents: list,
        tools: list,
        models: list,
    ) -> str:
        """Generate template-based architecture summary (zero LLM cost)."""
        agent_lines = "\n".join(
            f"  - {a.name} ({a.framework}, {a.agent_type})" for a in agents
        ) or "  (none detected)"

        tool_lines = "\n".join(
            f"  - {t.name} ({t.tool_type})" for t in tools[:20]
        ) or "  (none detected)"

        model_lines = "\n".join(
            f"  - {m.model_identifier} ({m.provider})" for m in models
        ) or "  (none detected)"

        framework_str = ", ".join(frameworks) if frameworks else "unknown / custom"

        summary = (
            f"Repository: {name}\n"
            f"Primary Language: {stats.get('primary_language', 'unknown')}\n"
            f"Files: {stats.get('total_files', 0)} | "
            f"Lines (est.): {stats.get('total_lines_estimated', 0):,}\n"
            f"Frameworks: {framework_str}\n\n"
            f"Agents ({len(agents)}):\n{agent_lines}\n\n"
            f"Tools ({len(tools)}):\n{tool_lines}\n\n"
            f"Models:\n{model_lines}"
        )

        await self.repo_repo.upsert_summary(
            repository_id=repository_id,
            summary_type="architecture",
            title=f"{name} — Architecture Overview",
            content=summary,
            generated_by="template",
        )

        # Update architecture_summary on the repository record
        await self.repo_repo.update_architecture_summary(repository_id, summary)

        return summary
