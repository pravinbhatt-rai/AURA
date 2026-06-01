from __future__ import annotations

import asyncio
import structlog
from uuid import UUID

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(
    name="learn.compute_agent_dna",
    queue="learning",
    soft_time_limit=120,
    max_retries=2,
)
def compute_agent_dna_task(repository_id: str) -> None:
    """Compute and store Agent DNA for a repository."""
    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from src.services.learning.agent_dna_engine import AgentDNAEngine
        from src.services.learning.pattern_mining_service import PatternMiningService
        from src.services.learning.prompt_intelligence_service import PromptIntelligenceService
        from src.services.learning.architecture_intelligence_service import ArchitectureIntelligenceService
        from src.services.learning.recommendation_engine import LearningRecommendationEngine

        async with AsyncSessionLocal() as session:
            repo_id = UUID(repository_id)

            # 1. Compute and store Agent DNA
            await AgentDNAEngine(session).compute_and_store(repo_id)

            # 2. Mine patterns
            await PatternMiningService(session).mine_from_repository(repo_id)

            # 3. Fingerprint prompts
            await PromptIntelligenceService(session).fingerprint_and_store(repo_id)

            # 4. Detect architecture patterns
            await ArchitectureIntelligenceService(session).analyze_and_store(repo_id)

            # 5. Generate recommendations
            await LearningRecommendationEngine(session).generate_for_repository(repo_id)

            logger.info("Learning pipeline complete", repository_id=repository_id)

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    except Exception as exc:
        logger.error("Learning pipeline failed", repository_id=repository_id, error=str(exc))
    finally:
        loop.close()


@celery_app.task(
    name="learn.seed_routing_rules",
    queue="learning",
    soft_time_limit=60,
)
def seed_routing_rules_task() -> None:
    """Seed initial routing intelligence from model registry knowledge."""
    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from src.services.learning.routing_intelligence_service import RoutingIntelligenceService

        async with AsyncSessionLocal() as session:
            count = await RoutingIntelligenceService(session).seed_initial_rules()
            logger.info("Routing rules seeded", count=count)

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()


@celery_app.task(
    name="learn.compute_similarity",
    queue="learning",
    soft_time_limit=60,
)
def compute_repository_similarity_task(repo_a_id: str, repo_b_id: str) -> None:
    """Compute similarity between two repositories."""
    async def _run():
        from src.core.database.session import AsyncSessionLocal
        from src.services.learning.pattern_mining_service import PatternMiningService

        async with AsyncSessionLocal() as session:
            score = await PatternMiningService(session).compute_repository_similarity(
                UUID(repo_a_id), UUID(repo_b_id)
            )
            logger.info("Similarity computed", repo_a=repo_a_id, repo_b=repo_b_id, score=score)

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()
