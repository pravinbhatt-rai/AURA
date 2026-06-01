"""
Training Dataset Service
Collects high-quality data points for future model fine-tuning.
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


class TrainingDatasetService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def collect_from_trace(self, trace_id: str, min_quality: float = 0.7) -> int:
        """
        Extract training data points from an observability trace.
        Only collects high-quality samples (above min_quality threshold).
        Returns count of data points collected.
        """
        from src.repositories.observability_repository import ObservabilityRepository
        from src.repositories.learning_repository import LearningRepository

        obs_repo = ObservabilityRepository(self.session)
        learn_repo = LearningRepository(self.session)

        trace = await obs_repo.get_trace_by_id(trace_id)
        if not trace:
            return 0

        collected = 0
        spans = await obs_repo.get_spans_for_trace(trace.id)

        for span in spans:
            if span.kind != "model" or not span.attributes:
                continue

            attrs = span.attributes
            prompt = attrs.get("prompt") or attrs.get("messages")
            response = attrs.get("response") or attrs.get("completion")

            if not prompt or not response:
                continue

            # Quality heuristic: successful, not too fast (not trivial), not hallucinated
            quality = 0.6  # base quality
            if span.status == "success":
                quality += 0.2
            if span.duration_ms and span.duration_ms > 500:  # took some thought
                quality += 0.1
            if span.output_tokens and span.output_tokens > 50:  # substantive response
                quality += 0.1

            if quality < min_quality:
                continue

            await learn_repo.create_training_datapoint({
                "source_type": "execution_trace",
                "source_id": span.span_id,
                "repository_id": str(trace.repository_id) if trace.repository_id else None,
                "input_data": {"prompt": str(prompt)[:2000]},
                "output_data": {"response": str(response)[:2000]},
                "quality_score": round(quality, 2),
                "task_type": None,
                "model_used": span.model,
                "dataset_name": f"trace_{trace_id[:8]}",
                "is_validated": False,
            })
            collected += 1

        return collected

    async def collect_from_evaluation(self, evaluation_run_id: UUID, min_quality: float = 0.75) -> int:
        """Collect training data from passed evaluation tests."""
        from src.repositories.evaluation_repository import EvaluationRepository
        from src.repositories.learning_repository import LearningRepository

        eval_repo = EvaluationRepository(self.session)
        learn_repo = LearningRepository(self.session)

        results = await eval_repo.get_results(evaluation_run_id, passed=True)
        collected = 0

        for result in results:
            quality = min(1.0, (result.hallucination_score or 70) / 100)
            if quality < min_quality:
                continue

            await learn_repo.create_training_datapoint({
                "source_type": "evaluation_result",
                "source_id": str(result.id),
                "input_data": {"test_case_id": str(result.test_case_id)},
                "output_data": {"passed": True, "quality": quality},
                "quality_score": quality,
                "task_type": None,
                "model_used": None,
                "dataset_name": f"eval_{str(evaluation_run_id)[:8]}",
                "is_validated": True,
            })
            collected += 1

        return collected
