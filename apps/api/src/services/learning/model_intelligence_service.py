"""
Model Intelligence Service
Accumulates real-world model performance data from observability + evaluation.
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

TASK_TYPE_KEYWORDS = {
    "summarization": ["summar", "brief", "tldr", "digest"],
    "research": ["research", "search", "find", "investigate"],
    "classification": ["classif", "label", "categor", "route"],
    "extraction": ["extract", "parse", "pull", "identify"],
    "coding": ["code", "program", "debug", "implement"],
    "planning": ["plan", "strateg", "step", "breakdown"],
    "general": [],
}


class ModelIntelligenceService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def update_from_evaluation(self, evaluation_run_id: UUID) -> None:
        """Update model intelligence from an evaluation run's results."""
        from src.repositories.evaluation_repository import EvaluationRepository
        from src.repositories.learning_repository import LearningRepository

        eval_repo = EvaluationRepository(self.session)
        learn_repo = LearningRepository(self.session)

        run = await eval_repo.get_by_id(evaluation_run_id)
        if not run:
            return

        cost_metrics = run.cost_metrics if hasattr(run, 'cost_metrics') else None

        # Update model intelligence from cost metrics model breakdown
        if cost_metrics:
            breakdown = getattr(cost_metrics, 'model_breakdown', {}) or {}
            for model_name, data in breakdown.items():
                if not model_name:
                    continue
                tokens = data.get("tokens", 0)
                cost = data.get("cost", 0)
                cost_per_1k = (cost / tokens * 1000) if tokens > 0 else 0
                await learn_repo.update_model_intelligence(model_name, {
                    "provider": self._infer_provider(model_name),
                    "observed_cost_input_per_1m": cost_per_1k * 1000 if cost_per_1k else None,
                })

    async def get_best_model_for_task(self, task_type: str) -> dict | None:
        """Return the best model recommendation for a given task type."""
        from src.repositories.learning_repository import LearningRepository
        learn_repo = LearningRepository(self.session)

        rules = await learn_repo.get_routing_rules(task_type)
        if rules:
            best = max(rules, key=lambda r: r.confidence)
            return {
                "model": best.recommended_model,
                "confidence": best.confidence,
                "rationale": best.rationale,
                "estimated_savings": best.avg_cost_savings_vs_gpt4o,
            }

        # Fallback: use model registry heuristics
        try:
            from src.services.analysis.model_registry import find_cheaper_alternative, MODEL_REGISTRY
            # For simple tasks, mini models are best
            if task_type in ("classification", "summarization", "extraction"):
                return {
                    "model": "gpt-4o-mini",
                    "confidence": 0.75,
                    "rationale": f"Mini models handle {task_type} well at 95% lower cost",
                    "estimated_savings": 90.0,
                }
        except Exception:
            pass
        return None

    def _infer_provider(self, model: str) -> str:
        m = model.lower()
        if "gpt" in m or "o1" in m or "o3" in m:
            return "openai"
        if "claude" in m:
            return "anthropic"
        if "gemini" in m:
            return "google"
        if "mistral" in m:
            return "mistral"
        return "unknown"
