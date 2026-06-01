from __future__ import annotations

import asyncio
import structlog
from uuid import UUID

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(
    name="reason.build_tree",
    queue="reasoning",
    soft_time_limit=300,
    max_retries=2,
)
def build_repository_tree_task(repository_id: str) -> None:
    """Full reasoning pipeline: tree → page index → architecture → skills → graph."""

    async def _run():
        from src.core.database.session import AsyncSessionFactory
        from src.services.reasoning.tree_indexer import RepositoryTreeIndexer
        from src.services.reasoning.architecture_intelligence import ArchitectureIntelligenceService
        from src.services.reasoning.skill_extractor import SkillExtractorService
        from src.services.reasoning.knowledge_graph_service import KnowledgeGraphService

        repo_id = UUID(repository_id)
        async with AsyncSessionFactory() as session:
            # 1. Build tree
            indexer = RepositoryTreeIndexer(session)
            node_count = await indexer.build_tree(repo_id)
            logger.info("Tree built", repository_id=repository_id, nodes=node_count)

            # 2. Build PageIndex summaries
            indexed = await indexer.build_node_index(repo_id)
            logger.info("Node index built", repository_id=repository_id, indexed=indexed)

            # 3. Architecture analysis
            await ArchitectureIntelligenceService(session).analyze(repo_id)

            # 4. Extract skills
            await SkillExtractorService(session).extract_from_repository(repo_id)

            # 5. Pre-compute graph views
            graph_svc = KnowledgeGraphService(session)
            for view_type in ["full", "agent", "tool"]:
                await graph_svc.build_graph_view(repo_id, view_type)

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    except Exception as exc:
        logger.error("Reasoning pipeline failed", repository_id=repository_id, error=str(exc))
    finally:
        loop.close()
