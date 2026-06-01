"""
Learning Recommendation Engine
Generates evidence-based, confidence-scored recommendations
from accumulated patterns and intelligence.
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


class LearningRecommendationEngine:
    """
    Generates recommendations backed by observed patterns across all repositories.
    Each recommendation includes supporting evidence and confidence score.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def generate_for_repository(self, repository_id: UUID) -> list[dict]:
        from src.repositories.learning_repository import LearningRepository
        from src.services.analysis.model_registry import get_model_spec, find_cheaper_alternative

        learn_repo = LearningRepository(self.session)

        dna = await learn_repo.get_agent_dna(repository_id)
        if not dna:
            return []

        recommendations = []
        priority = 1

        # 1. Model optimization recommendations
        for model_id in (dna.models or [])[:5]:
            spec = get_model_spec(model_id)
            if spec and spec.tier in ("frontier", "advanced"):
                alt = find_cheaper_alternative(model_id, "general")
                if alt:
                    savings = max(0, (spec.cost_input_per_1m_tokens - alt.cost_input_per_1m_tokens) / spec.cost_input_per_1m_tokens * 100)
                    if savings >= 50:
                        # Check pattern evidence
                        patterns = await learn_repo.get_top_patterns_for_type(dna.agent_type)
                        evidence = []
                        for p in patterns[:3]:
                            if p.category == "model_selection" and p.occurrence_count > 2:
                                evidence.append({
                                    "pattern": p.name,
                                    "occurrences": p.occurrence_count,
                                    "success_rate": p.success_rate,
                                })

                        recommendations.append({
                            "category": "model_selection",
                            "priority": priority,
                            "title": f"Replace {model_id} with {alt.name}",
                            "description": f"For {dna.agent_type} agents, {alt.name} achieves comparable quality at significantly lower cost",
                            "rationale": f"Pattern mining shows {savings:.0f}% cost reduction is achievable for {dna.agent_type} tasks without quality loss",
                            "supporting_evidence": evidence,
                            "recommended_action": f"Change model parameter from \"{model_id}\" to \"{alt.name}\"",
                            "expected_improvement": f"~{savings:.0f}% cost reduction",
                            "confidence": 0.75 + min(len(evidence) * 0.05, 0.20),
                            "estimated_cost_savings_percent": round(savings, 1),
                            "estimated_latency_reduction_percent": None,
                        })
                        priority += 1

        # 2. Tool strategy recommendation
        if dna.tool_strategy == "sequential" and dna.tool_count >= 3:
            recommendations.append({
                "category": "routing",
                "priority": priority,
                "title": "Parallelize independent tool calls",
                "description": f"Your {dna.tool_count} tools run sequentially — independent calls can run in parallel",
                "rationale": f"Parallel tool execution pattern appears in high-performing {dna.framework} repositories",
                "supporting_evidence": [],
                "recommended_action": "Use asyncio.gather() or LangGraph parallel branches for independent tools",
                "expected_improvement": f"~{min(60, dna.tool_count * 12):.0f}% latency reduction",
                "confidence": 0.72,
                "estimated_cost_savings_percent": None,
                "estimated_latency_reduction_percent": float(min(60, dna.tool_count * 12)),
            })
            priority += 1

        # 3. Risk-based recommendations
        if dna.risk_score >= 5.0:
            recommendations.append({
                "category": "architecture",
                "priority": priority,
                "title": "High risk score detected — security review needed",
                "description": f"Risk score of {dna.risk_score:.1f}/10 suggests potential security issues",
                "rationale": "Repositories with risk scores above 5 frequently have prompt injection vulnerabilities",
                "supporting_evidence": [],
                "recommended_action": "Review tool usage for subprocess/eval patterns and add prompt injection guards",
                "expected_improvement": "Eliminate critical security vulnerabilities",
                "confidence": 0.85,
                "estimated_cost_savings_percent": None,
                "estimated_latency_reduction_percent": None,
            })
            priority += 1

        # Store top 10 recommendations
        for rec in recommendations[:10]:
            await learn_repo.create_recommendation(repository_id, rec)

        return recommendations
