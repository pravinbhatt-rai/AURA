from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# ── Dimension weights ─────────────────────────────────────────────────────────
# Must sum to 1.0 across scored dimensions (latency is informational only).
DIMENSION_WEIGHTS: dict[str, float] = {
    "security": 0.20,
    "reliability": 0.18,
    "cost": 0.16,
    "model": 0.14,
    "prompt": 0.12,
    "routing": 0.08,
    "memory": 0.06,
    "tool": 0.06,
    # "latency" intentionally excluded — informational only in this version
}


# ── Score dataclass ───────────────────────────────────────────────────────────


@dataclass
class Score:
    dimension: str
    score: float
    max_score: float = 100.0
    weight: float = 1.0
    rationale: str = ""


# ── Scoring engine ────────────────────────────────────────────────────────────


class ScoringEngine:
    """
    Compute per-dimension and overall (weighted composite) scores.

    All inputs are numeric summaries produced by the individual analyzers —
    no LLM calls are made.
    """

    def calculate_scores(
        self,
        security_findings: list[dict[str, Any]],
        reliability_score: float,
        cost_savings_percent: float,
        prompt_health_score: float,
        model_overpowered_count: int,
        tool_issues_count: int,
    ) -> tuple[list[Score], float]:
        """
        Calculate all dimension scores and the overall composite score.

        Returns:
            (list_of_scores_including_overall, overall_score_float)
        """
        scores: list[Score] = []

        # ── Security ──────────────────────────────────────────────────────────
        sec_critical = sum(
            1 for f in security_findings if f.get("severity") == "critical"
        )
        sec_high = sum(1 for f in security_findings if f.get("severity") == "high")
        sec_score = max(0.0, 100.0 - sec_critical * 30.0 - sec_high * 15.0)
        scores.append(
            Score(
                dimension="security",
                score=round(sec_score, 1),
                weight=DIMENSION_WEIGHTS["security"],
                rationale=(
                    f"{sec_critical} critical, {sec_high} high security issues found"
                ),
            )
        )

        # ── Reliability ───────────────────────────────────────────────────────
        scores.append(
            Score(
                dimension="reliability",
                score=round(max(0.0, reliability_score), 1),
                weight=DIMENSION_WEIGHTS["reliability"],
                rationale="Based on missing retry logic, fallbacks, and error handling",
            )
        )

        # ── Cost ──────────────────────────────────────────────────────────────
        # Higher savings available → lower score (more waste detected)
        cost_score = max(0.0, 100.0 - cost_savings_percent * 0.8)
        scores.append(
            Score(
                dimension="cost",
                score=round(cost_score, 1),
                weight=DIMENSION_WEIGHTS["cost"],
                rationale=(
                    f"~{round(cost_savings_percent)}% cost savings available "
                    "via model right-sizing"
                ),
            )
        )

        # ── Prompt ────────────────────────────────────────────────────────────
        scores.append(
            Score(
                dimension="prompt",
                score=round(max(0.0, prompt_health_score), 1),
                weight=DIMENSION_WEIGHTS["prompt"],
                rationale=(
                    "Based on injection risks, duplicate prompts, and missing constraints"
                ),
            )
        )

        # ── Model ─────────────────────────────────────────────────────────────
        model_score = max(0.0, 100.0 - model_overpowered_count * 15.0)
        scores.append(
            Score(
                dimension="model",
                score=round(model_score, 1),
                weight=DIMENSION_WEIGHTS["model"],
                rationale=f"{model_overpowered_count} overpowered model usage(s) detected",
            )
        )

        # ── Tool ──────────────────────────────────────────────────────────────
        tool_score = max(0.0, 100.0 - tool_issues_count * 10.0)
        scores.append(
            Score(
                dimension="tool",
                score=round(tool_score, 1),
                weight=DIMENSION_WEIGHTS["tool"],
                rationale=f"{tool_issues_count} tool reliability issues found",
            )
        )

        # ── Placeholder pass-through dimensions ──────────────────────────────
        # routing and memory have no analyser yet; default to neutral 70
        for dim in ("routing", "memory"):
            scores.append(
                Score(
                    dimension=dim,
                    score=70.0,
                    weight=DIMENSION_WEIGHTS[dim],
                    rationale="Not yet analysed in this version",
                )
            )

        # ── Overall weighted composite ────────────────────────────────────────
        total_weight = sum(s.weight for s in scores)
        overall = (
            sum(s.score * s.weight for s in scores) / total_weight
            if total_weight > 0
            else 0.0
        )
        overall_score = round(overall, 1)

        scores.append(
            Score(
                dimension="overall",
                score=overall_score,
                weight=1.0,
                rationale="Weighted composite of all analysed dimensions",
            )
        )

        logger.debug(
            "Scores calculated",
            overall=overall_score,
            dimensions={s.dimension: s.score for s in scores},
        )

        return scores, overall_score
