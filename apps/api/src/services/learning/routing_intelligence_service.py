"""
Routing Intelligence Service
Learns task→model routing from patterns and outcomes.
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

# Initial routing rules (seed knowledge, refined over time)
INITIAL_ROUTING_RULES = [
    {
        "task_type": "classification",
        "recommended_model": "gpt-4o-mini",
        "alternatives": ["claude-3-5-haiku-20241022", "gemini-2.0-flash"],
        "confidence": 0.80,
        "savings_vs_gpt4o": 93.0,
        "rationale": "Classification is simple pattern matching — mini models achieve 95%+ accuracy at 93% lower cost",
    },
    {
        "task_type": "summarization",
        "recommended_model": "gemini-2.0-flash",
        "alternatives": ["gpt-4o-mini", "claude-3-5-haiku-20241022"],
        "confidence": 0.78,
        "savings_vs_gpt4o": 96.0,
        "rationale": "Summarization needs broad context handling — Gemini Flash has 1M context at near-zero cost",
    },
    {
        "task_type": "extraction",
        "recommended_model": "gpt-4o-mini",
        "alternatives": ["claude-3-5-haiku-20241022"],
        "confidence": 0.82,
        "savings_vs_gpt4o": 93.0,
        "rationale": "Structured extraction follows patterns well-handled by mini models",
    },
    {
        "task_type": "research",
        "recommended_model": "claude-3-5-sonnet-20241022",
        "alternatives": ["gpt-4o", "gemini-2.0-pro"],
        "confidence": 0.75,
        "savings_vs_gpt4o": 20.0,
        "rationale": "Research requires synthesis across sources — Sonnet excels at extended reasoning",
    },
    {
        "task_type": "coding",
        "recommended_model": "claude-3-5-sonnet-20241022",
        "alternatives": ["gpt-4o", "o3-mini"],
        "confidence": 0.85,
        "savings_vs_gpt4o": 20.0,
        "rationale": "Code generation consistently favors Sonnet's instruction following",
    },
    {
        "task_type": "complex_reasoning",
        "recommended_model": "o3-mini",
        "alternatives": ["claude-opus-4", "gpt-4o"],
        "confidence": 0.72,
        "savings_vs_gpt4o": 56.0,
        "rationale": "Deep reasoning benefits from dedicated reasoning models",
    },
]


class RoutingIntelligenceService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def seed_initial_rules(self) -> int:
        """Populate initial routing rules from model registry knowledge."""
        from src.repositories.learning_repository import LearningRepository
        learn_repo = LearningRepository(self.session)

        seeded = 0
        for rule in INITIAL_ROUTING_RULES:
            existing = await learn_repo.get_routing_rules(rule["task_type"])
            if not existing:
                await learn_repo.upsert_routing_rule(
                    rule["task_type"],
                    rule["recommended_model"],
                    {
                        "alternative_models": rule["alternatives"],
                        "confidence": rule["confidence"],
                        "avg_cost_savings_vs_gpt4o": rule["savings_vs_gpt4o"],
                        "avg_quality_score": 0.85,
                        "rationale": rule["rationale"],
                        "sample_count": 0,
                    }
                )
                seeded += 1
        return seeded

    async def infer_task_type(self, function_name: str, tool_names: list[str]) -> str:
        """Classify the task type from context clues."""
        text = function_name.lower() + " " + " ".join(t.lower() for t in tool_names)

        task_keywords = {
            "classification": ["classif", "label", "categor", "route", "decide"],
            "summarization": ["summar", "brief", "digest", "compress"],
            "extraction": ["extract", "parse", "pull", "identify", "find"],
            "research": ["research", "search", "investigate", "analyze"],
            "coding": ["code", "program", "debug", "implement", "fix"],
            "complex_reasoning": ["reason", "plan", "strateg", "think", "complex"],
        }

        for task_type, keywords in task_keywords.items():
            if any(kw in text for kw in keywords):
                return task_type
        return "general"
