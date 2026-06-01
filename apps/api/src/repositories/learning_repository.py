from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Text, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.learning.models import (
    LearnAgentDNA,
    LearnArchitecturePattern,
    LearnModelIntelligence,
    LearnPattern,
    LearnPromptPattern,
    LearnRecommendation,
    LearnRepositorySimilarity,
    LearnRoutingRule,
    LearnTrainingDataset,
    PatternCategory,
)


class LearningRepository:
    """Async SQLAlchemy repository for all learning engine tables."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ─── Write Methods ────────────────────────────────────────────────────────

    async def upsert_agent_dna(
        self, repo_id: uuid.UUID, data: dict[str, Any]
    ) -> LearnAgentDNA:
        """Insert or replace agent DNA for a repository."""
        existing = await self.get_agent_dna(repo_id)
        if existing is not None:
            for k, v in data.items():
                setattr(existing, k, v)
            existing.computed_at = datetime.now(timezone.utc)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        obj = LearnAgentDNA(repository_id=repo_id, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def upsert_pattern(
        self,
        category: PatternCategory,
        pattern_hash: str,
        data: dict[str, Any],
    ) -> LearnPattern:
        """
        Insert a new pattern or increment occurrence_count on conflict.
        Recalculates confidence as min(1.0, 0.5 + occurrences * 0.05).
        """
        result = await self.session.execute(
            select(LearnPattern).where(
                LearnPattern.category == category,
                LearnPattern.pattern_hash == pattern_hash,
            )
        )
        existing = result.scalar_one_or_none()

        if existing is not None:
            existing.occurrence_count += 1
            existing.last_seen_at = datetime.now(timezone.utc)
            # Update mutable stats if provided
            for k in ("success_rate", "avg_cost_usd", "avg_latency_ms", "avg_hallucination_rate"):
                if k in data:
                    setattr(existing, k, data[k])
            existing.confidence = min(1.0, 0.5 + existing.occurrence_count * 0.05)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        obj = LearnPattern(category=category, pattern_hash=pattern_hash, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def update_model_intelligence(
        self, model_id: str, data: dict[str, Any]
    ) -> LearnModelIntelligence:
        """Insert or update model intelligence record."""
        result = await self.session.execute(
            select(LearnModelIntelligence).where(
                LearnModelIntelligence.model_identifier == model_id
            )
        )
        existing = result.scalar_one_or_none()

        if existing is not None:
            for k, v in data.items():
                setattr(existing, k, v)
            existing.last_updated = datetime.now(timezone.utc)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        obj = LearnModelIntelligence(model_identifier=model_id, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def upsert_routing_rule(
        self,
        task_type: str,
        model: str,
        data: dict[str, Any],
    ) -> LearnRoutingRule:
        """Insert or update a routing rule for (task_type, model) pair."""
        result = await self.session.execute(
            select(LearnRoutingRule).where(
                LearnRoutingRule.task_type == task_type,
                LearnRoutingRule.recommended_model == model,
            )
        )
        existing = result.scalar_one_or_none()

        if existing is not None:
            for k, v in data.items():
                setattr(existing, k, v)
            existing.last_updated = datetime.now(timezone.utc)
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        obj = LearnRoutingRule(task_type=task_type, recommended_model=model, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def upsert_prompt_pattern(
        self, prompt_hash: str, data: dict[str, Any]
    ) -> LearnPromptPattern:
        """Insert or update a prompt pattern by hash."""
        result = await self.session.execute(
            select(LearnPromptPattern).where(
                LearnPromptPattern.prompt_hash == prompt_hash
            )
        )
        existing = result.scalar_one_or_none()

        if existing is not None:
            existing.occurrence_count += 1
            existing.last_seen_at = datetime.now(timezone.utc)
            for k in (
                "avg_hallucination_score",
                "avg_latency_ms",
                "avg_cost_usd",
                "success_rate",
                "quality_score",
                "risk_flags",
            ):
                if k in data:
                    setattr(existing, k, data[k])
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        obj = LearnPromptPattern(prompt_hash=prompt_hash, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def upsert_architecture_pattern(
        self, name: str, data: dict[str, Any]
    ) -> LearnArchitecturePattern:
        """Insert or update an architecture pattern by name."""
        result = await self.session.execute(
            select(LearnArchitecturePattern).where(
                LearnArchitecturePattern.pattern_name == name
            )
        )
        existing = result.scalar_one_or_none()

        if existing is not None:
            existing.occurrence_count += 1
            for k in (
                "avg_complexity_score",
                "avg_performance_score",
                "scalability_rating",
                "common_frameworks",
                "typical_use_cases",
                "known_bottlenecks",
                "recommended_improvements",
            ):
                if k in data:
                    setattr(existing, k, data[k])
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        obj = LearnArchitecturePattern(pattern_name=name, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def upsert_repository_similarity(
        self,
        repo_a: uuid.UUID,
        repo_b: uuid.UUID,
        score: float,
        shared: dict[str, Any],
    ) -> LearnRepositorySimilarity:
        """Insert or update a repository similarity edge."""
        # Canonical ordering: smaller UUID first to avoid duplicates
        a, b = (repo_a, repo_b) if repo_a < repo_b else (repo_b, repo_a)

        result = await self.session.execute(
            select(LearnRepositorySimilarity).where(
                LearnRepositorySimilarity.repo_a_id == a,
                LearnRepositorySimilarity.repo_b_id == b,
            )
        )
        existing = result.scalar_one_or_none()

        now = datetime.now(timezone.utc)
        if existing is not None:
            existing.similarity_score = score
            existing.shared_patterns = shared.get("shared_patterns", [])
            existing.shared_frameworks = shared.get("shared_frameworks", [])
            existing.shared_tools = shared.get("shared_tools", [])
            existing.computed_at = now
            self.session.add(existing)
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        obj = LearnRepositorySimilarity(
            repo_a_id=a,
            repo_b_id=b,
            similarity_score=score,
            shared_patterns=shared.get("shared_patterns", []),
            shared_frameworks=shared.get("shared_frameworks", []),
            shared_tools=shared.get("shared_tools", []),
            computed_at=now,
        )
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def create_recommendation(
        self, repo_id: uuid.UUID, data: dict[str, Any]
    ) -> LearnRecommendation:
        """Create a new learning recommendation."""
        obj = LearnRecommendation(repository_id=repo_id, **data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    async def create_training_datapoint(
        self, data: dict[str, Any]
    ) -> LearnTrainingDataset:
        """Create a new training dataset entry."""
        obj = LearnTrainingDataset(**data)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj

    # ─── Read Methods ─────────────────────────────────────────────────────────

    async def get_agent_dna(
        self, repo_id: uuid.UUID
    ) -> Optional[LearnAgentDNA]:
        result = await self.session.execute(
            select(LearnAgentDNA).where(LearnAgentDNA.repository_id == repo_id)
        )
        return result.scalar_one_or_none()

    async def get_patterns(
        self,
        category: Optional[PatternCategory] = None,
        min_confidence: float = 0.3,
        limit: int = 50,
    ) -> list[LearnPattern]:
        q = select(LearnPattern).where(LearnPattern.confidence >= min_confidence)
        if category is not None:
            q = q.where(LearnPattern.category == category)
        q = q.order_by(LearnPattern.occurrence_count.desc()).limit(limit)
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def get_pattern_by_hash(
        self, pattern_hash: str
    ) -> Optional[LearnPattern]:
        result = await self.session.execute(
            select(LearnPattern).where(LearnPattern.pattern_hash == pattern_hash)
        )
        return result.scalar_one_or_none()

    async def get_model_intelligence(
        self, model_id: Optional[str] = None
    ) -> list[LearnModelIntelligence]:
        q = select(LearnModelIntelligence)
        if model_id is not None:
            q = q.where(LearnModelIntelligence.model_identifier == model_id)
        q = q.order_by(LearnModelIntelligence.sample_count.desc())
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def get_routing_rules(
        self, task_type: Optional[str] = None
    ) -> list[LearnRoutingRule]:
        q = select(LearnRoutingRule)
        if task_type is not None:
            q = q.where(LearnRoutingRule.task_type == task_type)
        q = q.order_by(LearnRoutingRule.confidence.desc())
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def get_recommendations(
        self, repo_id: uuid.UUID, limit: int = 20
    ) -> list[LearnRecommendation]:
        result = await self.session.execute(
            select(LearnRecommendation)
            .where(LearnRecommendation.repository_id == repo_id)
            .order_by(LearnRecommendation.priority.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_similar_repositories(
        self,
        repo_id: uuid.UUID,
        min_score: float = 0.5,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        result = await self.session.execute(
            select(LearnRepositorySimilarity)
            .where(
                (LearnRepositorySimilarity.repo_a_id == repo_id)
                | (LearnRepositorySimilarity.repo_b_id == repo_id),
                LearnRepositorySimilarity.similarity_score >= min_score,
            )
            .order_by(LearnRepositorySimilarity.similarity_score.desc())
            .limit(limit)
        )
        rows = result.scalars().all()
        out = []
        for row in rows:
            other_id = row.repo_b_id if row.repo_a_id == repo_id else row.repo_a_id
            out.append(
                {
                    "repository_id": str(other_id),
                    "similarity_score": row.similarity_score,
                    "shared_patterns": row.shared_patterns,
                    "shared_frameworks": row.shared_frameworks,
                    "shared_tools": row.shared_tools,
                    "computed_at": row.computed_at.isoformat(),
                }
            )
        return out

    async def get_training_dataset_stats(self) -> dict[str, Any]:
        total_result = await self.session.execute(
            select(func.count(LearnTrainingDataset.id))
        )
        total = total_result.scalar_one()

        validated_result = await self.session.execute(
            select(func.count(LearnTrainingDataset.id)).where(
                LearnTrainingDataset.is_validated.is_(True)
            )
        )
        validated = validated_result.scalar_one()

        avg_quality_result = await self.session.execute(
            select(func.avg(LearnTrainingDataset.quality_score))
        )
        avg_quality = avg_quality_result.scalar_one()

        # Source type breakdown
        source_result = await self.session.execute(
            select(
                LearnTrainingDataset.source_type,
                func.count(LearnTrainingDataset.id).label("count"),
            ).group_by(LearnTrainingDataset.source_type)
        )
        by_source = {row.source_type: row.count for row in source_result}

        return {
            "total_datapoints": total,
            "validated_datapoints": validated,
            "avg_quality_score": float(avg_quality) if avg_quality is not None else 0.0,
            "by_source_type": by_source,
        }

    async def get_top_patterns_for_type(
        self, agent_type: str
    ) -> list[LearnPattern]:
        """Return patterns whose agent_types JSON array contains the given agent_type."""
        result = await self.session.execute(
            select(LearnPattern)
            .where(cast(LearnPattern.agent_types, Text).contains(agent_type))
            .order_by(LearnPattern.occurrence_count.desc())
            .limit(20)
        )
        return list(result.scalars().all())
