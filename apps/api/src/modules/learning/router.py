from __future__ import annotations

import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.learning.models import PatternCategory
from src.modules.learning.schemas import (
    AgentDNAResponse,
    IntelligenceQueryRequest,
    IntelligenceQueryResponse,
    LearningRecommendationResponse,
    ModelIntelligenceResponse,
    PatternResponse,
    RoutingRuleResponse,
)
from src.modules.users.models import User
from src.repositories.learning_repository import LearningRepository
from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/learn", tags=["Learning"])


# ─── Agent DNA ────────────────────────────────────────────────────────────────


@router.get(
    "/agent-dna/{repository_id}",
    response_model=AgentDNAResponse,
    summary="Get agent DNA for a repository",
)
async def get_agent_dna(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> AgentDNAResponse:
    repo = LearningRepository(session)
    dna = await repo.get_agent_dna(repository_id)
    if dna is None:
        from src.core.exceptions.base import NotFoundError
        raise NotFoundError("AgentDNA", repository_id)
    return AgentDNAResponse.from_orm_with_derived(dna)


@router.post(
    "/agent-dna/{repository_id}/compute",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger DNA computation via Celery",
)
async def compute_agent_dna(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
) -> dict:
    celery_app.send_task(
        "src.workers.tasks.learning.compute_agent_dna",
        args=[str(repository_id)],
    )
    return {"status": "queued"}


# ─── Patterns ─────────────────────────────────────────────────────────────────


@router.get(
    "/patterns",
    response_model=list[PatternResponse],
    summary="Query accumulated patterns",
)
async def list_patterns(
    category: Optional[PatternCategory] = Query(None),
    min_confidence: float = Query(default=0.3, ge=0.0, le=1.0),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[PatternResponse]:
    repo = LearningRepository(session)
    patterns = await repo.get_patterns(
        category=category,
        min_confidence=min_confidence,
        limit=limit,
    )
    return [PatternResponse.model_validate(p) for p in patterns]


@router.get(
    "/patterns/{pattern_hash}",
    response_model=PatternResponse,
    summary="Get a pattern by its hash",
)
async def get_pattern(
    pattern_hash: str,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> PatternResponse:
    repo = LearningRepository(session)
    pattern = await repo.get_pattern_by_hash(pattern_hash)
    if pattern is None:
        from src.core.exceptions.base import NotFoundError
        raise NotFoundError("Pattern", pattern_hash)
    return PatternResponse.model_validate(pattern)


# ─── Model Intelligence ───────────────────────────────────────────────────────


@router.get(
    "/intelligence/models",
    response_model=list[ModelIntelligenceResponse],
    summary="Get accumulated model intelligence",
)
async def get_model_intelligence(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[ModelIntelligenceResponse]:
    repo = LearningRepository(session)
    records = await repo.get_model_intelligence()
    return [ModelIntelligenceResponse.model_validate(r) for r in records]


# ─── Routing Rules ────────────────────────────────────────────────────────────


@router.get(
    "/intelligence/routing",
    response_model=list[RoutingRuleResponse],
    summary="Get learned routing rules",
)
async def get_routing_rules(
    task_type: Optional[str] = Query(None),
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[RoutingRuleResponse]:
    repo = LearningRepository(session)
    rules = await repo.get_routing_rules(task_type=task_type)
    return [RoutingRuleResponse.model_validate(r) for r in rules]


# ─── Recommendations ─────────────────────────────────────────────────────────


@router.get(
    "/recommendations/{repository_id}",
    response_model=list[LearningRecommendationResponse],
    summary="Get learning-powered recommendations for a repository",
)
async def get_recommendations(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> list[LearningRecommendationResponse]:
    repo = LearningRepository(session)
    recs = await repo.get_recommendations(repository_id)
    return [LearningRecommendationResponse.model_validate(r) for r in recs]


# ─── Intelligence Query ───────────────────────────────────────────────────────


@router.post(
    "/ask",
    response_model=IntelligenceQueryResponse,
    summary="Structured intelligence query answered from accumulated patterns",
)
async def ask_intelligence(
    request: IntelligenceQueryRequest,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> IntelligenceQueryResponse:
    """
    Answer natural language questions from accumulated pattern intelligence.
    Examples: "best model for research", "routing strategy for cost"
    """
    repo = LearningRepository(session)
    q = request.question.lower()

    supporting_data: list[dict] = []
    answer = ""
    confidence = 0.5

    # Routing / model selection questions
    if any(kw in q for kw in ["model", "routing", "cost", "cheapest", "fastest"]):
        rules = await repo.get_routing_rules()
        if rules:
            supporting_data = [
                {
                    "task_type": r.task_type,
                    "recommended_model": r.recommended_model,
                    "confidence": r.confidence,
                    "avg_cost_savings_vs_gpt4o": r.avg_cost_savings_vs_gpt4o,
                }
                for r in rules[:5]
            ]
            top = rules[0]
            answer = (
                f"Based on {len(rules)} routing rules accumulated, "
                f"'{top.recommended_model}' is recommended for '{top.task_type}' tasks. "
                f"{top.rationale}"
            )
            confidence = top.confidence
        else:
            answer = "No routing rules have been accumulated yet."

    # Architecture / pattern questions
    elif any(kw in q for kw in ["architecture", "pattern", "framework", "structure"]):
        patterns = await repo.get_patterns(
            category=PatternCategory.architecture, min_confidence=0.3, limit=5
        )
        if patterns:
            supporting_data = [
                {
                    "name": p.name,
                    "occurrence_count": p.occurrence_count,
                    "success_rate": p.success_rate,
                    "frameworks": p.frameworks,
                }
                for p in patterns
            ]
            top = patterns[0]
            answer = (
                f"The most common architecture pattern observed is '{top.name}' "
                f"(seen {top.occurrence_count} times, {top.success_rate:.0%} success rate). "
                f"{top.description}"
            )
            confidence = top.confidence
        else:
            answer = "No architecture patterns have been accumulated yet."

    # Research / task-specific questions
    elif "research" in q:
        rules = await repo.get_routing_rules(task_type="research")
        if rules:
            r = rules[0]
            supporting_data = [{"task_type": r.task_type, "model": r.recommended_model}]
            answer = f"For research tasks, '{r.recommended_model}' is recommended. {r.rationale}"
            confidence = r.confidence
        else:
            # Fall back to top model intelligence
            models = await repo.get_model_intelligence()
            if models:
                best = max(models, key=lambda m: m.success_rate)
                answer = f"Based on observed data, '{best.model_identifier}' has the highest success rate ({best.success_rate:.0%})."
                confidence = 0.6
            else:
                answer = "Insufficient data to answer this question yet."

    else:
        # Generic: return top patterns across all categories
        patterns = await repo.get_patterns(min_confidence=0.4, limit=5)
        if patterns:
            supporting_data = [
                {"category": p.category, "name": p.name, "confidence": p.confidence}
                for p in patterns
            ]
            answer = (
                f"Found {len(patterns)} high-confidence patterns. "
                f"Top pattern: '{patterns[0].name}' in category '{patterns[0].category}'."
            )
            confidence = patterns[0].confidence if patterns else 0.3
        else:
            answer = "The learning engine is still accumulating data. Run more analyses to build intelligence."

    return IntelligenceQueryResponse(
        question=request.question,
        answer=answer,
        supporting_data=supporting_data,
        confidence=confidence,
    )


# ─── Repository Network ───────────────────────────────────────────────────────


@router.get(
    "/repository-network/{repository_id}",
    summary="Get similar repositories and shared patterns",
)
async def get_repository_network(
    repository_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    repo = LearningRepository(session)
    similar = await repo.get_similar_repositories(repository_id)
    return {
        "repository_id": str(repository_id),
        "similar_repositories": similar,
        "total_similar": len(similar),
    }


# ─── Training Datasets ────────────────────────────────────────────────────────


@router.get(
    "/training-datasets",
    summary="Summary of training dataset collection stats",
)
async def get_training_dataset_stats(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    repo = LearningRepository(session)
    return await repo.get_training_dataset_stats()
