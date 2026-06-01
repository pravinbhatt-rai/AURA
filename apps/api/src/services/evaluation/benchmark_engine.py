from __future__ import annotations

import structlog
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


@dataclass
class BenchmarkResult:
    dimension: str
    score: float
    percentile_rank: float      # 0-100, where 100 = best in group
    comparison_group_size: int
    category: str               # framework name used as category label


class BenchmarkEngine:
    """
    Computes percentile rankings for each evaluation dimension by comparing
    the current run's scores against all historical scores stored in the
    evaluation repository.

    When fewer than 2 historical data points are available for a dimension,
    a neutral 50th-percentile rank is returned so that early adopters are not
    penalised by sparse data.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def compute_benchmarks(
        self,
        evaluation_run_id: UUID,
        scores: list,  # list[EvalScore]
        framework: str = "unknown",
    ) -> list[BenchmarkResult]:
        """
        Parameters
        ----------
        evaluation_run_id:
            The UUID of the current evaluation run (used for repository lookup).
        scores:
            The list of EvalScore objects produced by EvaluationScorer.
            The ``overall`` dimension is skipped (it is a derived value).
        framework:
            Detected agent framework — used as the comparison-group label.
        """
        from src.repositories.evaluation_repository import EvaluationRepository

        repo = EvaluationRepository(self.session)
        results: list[BenchmarkResult] = []

        for score_obj in scores:
            if score_obj.dimension == "overall":
                continue

            all_scores = await repo.get_all_scores_for_benchmarking(score_obj.dimension)

            if len(all_scores) < 2:
                percentile = 50.0
            else:
                score_values = [s["score"] for s in all_scores]
                count_below = sum(1 for s in score_values if s < score_obj.score)
                percentile = (count_below / len(score_values)) * 100

            results.append(
                BenchmarkResult(
                    dimension=score_obj.dimension,
                    score=score_obj.score,
                    percentile_rank=round(percentile, 1),
                    comparison_group_size=len(all_scores),
                    category=framework,
                )
            )

        return results
