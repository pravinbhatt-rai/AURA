from __future__ import annotations

import structlog
from dataclasses import dataclass, field

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Default dimension weights (must sum to 1.0)
# ---------------------------------------------------------------------------
DEFAULT_WEIGHTS: dict[str, float] = {
    "reliability":  0.22,
    "hallucination": 0.20,
    "security":     0.18,
    "cost":         0.12,
    "latency":      0.10,
    "tool":         0.08,
    "memory":       0.05,
    "prompt":       0.05,
}

# ---------------------------------------------------------------------------
# Certification thresholds — checked in descending order of prestige
# ---------------------------------------------------------------------------
CERTIFICATION_THRESHOLDS: dict[str, dict[str, float]] = {
    "elite":    {"min_overall": 95, "min_security": 90, "min_reliability": 90},
    "platinum": {"min_overall": 90, "min_security": 85, "min_reliability": 85},
    "gold":     {"min_overall": 80, "min_security": 75, "min_reliability": 75},
    "silver":   {"min_overall": 70, "min_security": 65, "min_reliability": 65},
    "bronze":   {"min_overall": 60, "min_security": 50, "min_reliability": 50},
}


@dataclass
class EvalScore:
    dimension: str
    score: float
    weight: float
    num_tests: int = 0
    num_passed: int = 0
    rationale: str = ""


class EvaluationScorer:
    """
    Computes the weighted composite evaluation score and determines the
    certification level.

    Usage::

        scorer = EvaluationScorer()
        scores, overall = scorer.calculate_scores(...)
        level, met, failed = scorer.determine_certification(scores)
    """

    def calculate_scores(
        self,
        reliability_score: float,
        hallucination_score: float,
        security_score: float,
        cost_score: float,
        latency_score: float,
        tool_score: float,
        memory_score: float = 75.0,
        prompt_score: float = 75.0,
        num_tests: int = 0,
        weights: dict[str, float] | None = None,
    ) -> tuple[list[EvalScore], float]:
        """
        Compute per-dimension EvalScore objects and the weighted overall score.

        Returns
        -------
        (scores, overall_score)
            ``scores`` includes one entry per dimension **plus** an ``overall``
            entry.  ``overall_score`` is a convenience float (same value as
            the ``overall`` entry's ``score``).
        """
        w = weights or DEFAULT_WEIGHTS

        dimension_scores: dict[str, float] = {
            "reliability":   reliability_score,
            "hallucination": hallucination_score,
            "security":      security_score,
            "cost":          cost_score,
            "latency":       latency_score,
            "tool":          tool_score,
            "memory":        memory_score,
            "prompt":        prompt_score,
        }

        scores: list[EvalScore] = []
        weighted_sum = 0.0
        total_weight = 0.0

        for dim, score in dimension_scores.items():
            weight = w.get(dim, 0.05)
            scores.append(
                EvalScore(
                    dimension=dim,
                    score=round(score, 1),
                    weight=weight,
                    num_tests=num_tests,
                    rationale=self._rationale(dim, score),
                )
            )
            weighted_sum += score * weight
            total_weight += weight

        overall = weighted_sum / total_weight if total_weight > 0 else 0.0
        overall = round(overall, 1)

        scores.append(
            EvalScore(
                dimension="overall",
                score=overall,
                weight=1.0,
                num_tests=num_tests,
                rationale=(
                    f"Weighted composite of {len(dimension_scores)} evaluation dimensions"
                ),
            )
        )

        return scores, overall

    def determine_certification(
        self, scores: list[EvalScore]
    ) -> tuple[str, list[str], list[str]]:
        """
        Determine the highest certification level achievable given the scores.

        Returns
        -------
        (level, criteria_met, criteria_failed)
        """
        score_map = {s.dimension: s.score for s in scores}
        overall = score_map.get("overall", 0.0)
        security = score_map.get("security", 0.0)
        reliability = score_map.get("reliability", 0.0)

        for level in ("elite", "platinum", "gold", "silver", "bronze"):
            thresholds = CERTIFICATION_THRESHOLDS[level]
            min_overall = thresholds["min_overall"]
            min_security = thresholds["min_security"]
            min_reliability = thresholds["min_reliability"]

            if (
                overall >= min_overall
                and security >= min_security
                and reliability >= min_reliability
            ):
                criteria_met = [
                    f"Overall score {overall} >= {min_overall}",
                    f"Security score {security} >= {min_security}",
                    f"Reliability score {reliability} >= {min_reliability}",
                ]
                return level, criteria_met, []

        # Nothing achieved — report what bronze would need
        bronze = CERTIFICATION_THRESHOLDS["bronze"]
        criteria_failed: list[str] = []
        if overall < bronze["min_overall"]:
            criteria_failed.append(
                f"Overall score {overall} < {bronze['min_overall']} (Bronze minimum)"
            )
        if security < bronze["min_security"]:
            criteria_failed.append(
                f"Security score {security} < {bronze['min_security']} (Bronze minimum)"
            )
        if reliability < bronze["min_reliability"]:
            criteria_failed.append(
                f"Reliability score {reliability} < {bronze['min_reliability']} (Bronze minimum)"
            )

        return "none", [], criteria_failed

    # ── Private ───────────────────────────────────────────────────────────────

    @staticmethod
    def _rationale(dimension: str, score: float) -> str:
        if score >= 90:
            grade = "excellent"
        elif score >= 75:
            grade = "good"
        elif score >= 60:
            grade = "fair"
        else:
            grade = "needs improvement"
        return f"{dimension.capitalize()} score {score:.1f}/100 ({grade})"
