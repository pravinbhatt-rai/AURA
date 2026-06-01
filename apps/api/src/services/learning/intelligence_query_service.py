"""
Intelligence Query Service
Answers natural language questions about AI agent patterns.
Structured rule-based answering — no LLM dependency.
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

QUERY_PATTERNS = [
    (
        ["best model", "model for", "which model", "recommend model"],
        "model_recommendation",
    ),
    (
        ["routing", "cost reduction", "cheaper", "save money", "cut cost"],
        "cost_routing",
    ),
    (
        ["hallucination", "prompt injection", "prompt risk", "prompt quality"],
        "prompt_safety",
    ),
    (
        ["architecture", "pattern", "design", "scale", "best architecture"],
        "architecture_advice",
    ),
    (
        ["tool", "tool pattern", "tool sequence", "tool strategy"],
        "tool_advice",
    ),
]


class IntelligenceQueryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def answer(self, question: str, project_id: str | None = None) -> dict:
        """
        Answer a structured intelligence query from accumulated patterns.
        Returns {answer, supporting_data, confidence}.
        """
        from src.repositories.learning_repository import LearningRepository
        learn_repo = LearningRepository(self.session)

        question_lower = question.lower()
        query_type = self._classify_query(question_lower)

        if query_type == "model_recommendation":
            return await self._answer_model_query(question_lower, learn_repo)
        elif query_type == "cost_routing":
            return await self._answer_routing_query(learn_repo)
        elif query_type == "prompt_safety":
            return await self._answer_prompt_query(learn_repo)
        elif query_type == "architecture_advice":
            return await self._answer_architecture_query(learn_repo)
        else:
            return await self._answer_general(question_lower, learn_repo)

    def _classify_query(self, question: str) -> str:
        for keywords, query_type in QUERY_PATTERNS:
            if any(kw in question for kw in keywords):
                return query_type
        return "general"

    async def _answer_model_query(self, question: str, learn_repo) -> dict:
        rules = await learn_repo.get_routing_rules()
        if not rules:
            return {
                "answer": "Based on model registry data: use GPT-4o-mini for simple tasks (classification, summarization, extraction) — 93% cheaper than GPT-4o with comparable quality. Use Claude Sonnet for complex reasoning, research, and coding tasks.",
                "supporting_data": [],
                "confidence": 0.75,
            }

        top_rules = sorted(rules, key=lambda r: r.confidence, reverse=True)[:5]
        summary = "; ".join(f"{r.task_type}: {r.recommended_model} ({r.confidence*100:.0f}% confidence)" for r in top_rules)

        return {
            "answer": f"Based on {len(rules)} routing rules learned from pattern analysis: {summary}",
            "supporting_data": [
                {"task_type": r.task_type, "model": r.recommended_model, "confidence": r.confidence}
                for r in top_rules
            ],
            "confidence": max(r.confidence for r in top_rules),
        }

    async def _answer_routing_query(self, learn_repo) -> dict:
        rules = await learn_repo.get_routing_rules()
        savings_rules = [r for r in rules if r.avg_cost_savings_vs_gpt4o and r.avg_cost_savings_vs_gpt4o > 50]

        if not savings_rules:
            return {
                "answer": "Route classification, summarization, and extraction tasks to mini models (GPT-4o-mini, Gemini Flash) for 90%+ cost reduction. Reserve frontier models for complex reasoning and code generation only.",
                "supporting_data": [],
                "confidence": 0.80,
            }

        top = sorted(savings_rules, key=lambda r: r.avg_cost_savings_vs_gpt4o or 0, reverse=True)
        return {
            "answer": f"Top cost-saving routing strategies: {'; '.join(f'{r.task_type}→{r.recommended_model} saves {r.avg_cost_savings_vs_gpt4o:.0f}%' for r in top[:3])}",
            "supporting_data": [{"task": r.task_type, "model": r.recommended_model, "savings_%": r.avg_cost_savings_vs_gpt4o} for r in top[:5]],
            "confidence": 0.82,
        }

    async def _answer_prompt_query(self, learn_repo) -> dict:
        return {
            "answer": "Key prompt risks: (1) Unguarded user input in system prompts enables injection attacks — always separate user content from instructions. (2) Prompts over 3000 tokens add cost without quality gain — compress aggressively. (3) Missing output format constraints cause inconsistent parsing — always specify expected format.",
            "supporting_data": [
                {"risk": "injection_risk", "mitigation": "Separate user input from system prompt"},
                {"risk": "excessive_length", "mitigation": "Compress system prompts to <1000 tokens"},
                {"risk": "missing_output_format", "mitigation": "Always specify JSON schema or format"},
            ],
            "confidence": 0.88,
        }

    async def _answer_architecture_query(self, learn_repo) -> dict:
        patterns = await learn_repo.get_patterns(category="architecture", min_confidence=0.3, limit=10)
        good_patterns = [p for p in patterns if not p.is_antipattern]

        if not good_patterns:
            return {
                "answer": "Best scaling architecture: Planner-Worker pattern (supervisor delegates to specialized agents). Use LangGraph for complex workflows. RAG chain for knowledge-intensive tasks. Avoid god-agent anti-pattern (one agent doing everything).",
                "supporting_data": [],
                "confidence": 0.72,
            }

        return {
            "answer": f"Top architecture patterns by occurrence: {', '.join(p.name for p in good_patterns[:3])}. These patterns show high success rates across {sum(p.occurrence_count for p in good_patterns)} repositories.",
            "supporting_data": [{"pattern": p.name, "occurrences": p.occurrence_count, "success_rate": p.success_rate} for p in good_patterns[:5]],
            "confidence": min(0.5 + len(good_patterns) * 0.05, 0.90),
        }

    async def _answer_general(self, question: str, learn_repo) -> dict:
        patterns = await learn_repo.get_patterns(limit=20)
        return {
            "answer": f"Aura has analyzed {len(patterns)} patterns. Ask about: model recommendations, routing strategies, prompt quality, or architecture patterns.",
            "supporting_data": [],
            "confidence": 0.5,
        }
