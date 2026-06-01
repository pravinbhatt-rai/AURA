from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# Severity → sort order (lower = higher priority)
_SEVERITY_ORDER: dict[str, int] = {
    "critical": 0,
    "high": 1,
    "medium": 2,
    "low": 3,
    "info": 4,
}

# Max recommendations to emit (top-N by priority)
_MAX_RECOMMENDATIONS = 20


# ── Dataclass ─────────────────────────────────────────────────────────────────


@dataclass
class Recommendation:
    priority: int
    category: str
    title: str
    description: str
    action_steps: list[str]
    expected_improvement: str
    effort_level: str  # "low", "medium", "high"
    impact_level: str  # "low", "medium", "high"
    estimated_cost_savings_percent: float | None = None
    estimated_latency_reduction_ms: float | None = None


# ── Engine ────────────────────────────────────────────────────────────────────


class RecommendationEngine:
    """
    Convert aggregated findings into a ranked list of actionable recommendations.

    No LLM calls are made — recommendations are derived directly from finding
    metadata.
    """

    def generate(self, all_findings: list[dict[str, Any]]) -> list[Recommendation]:
        """
        Produce up to *_MAX_RECOMMENDATIONS* prioritised recommendations.

        Findings with the same title are deduplicated (only the first occurrence
        is emitted as a recommendation).

        Args:
            all_findings: combined list of finding dicts from all analysers.
                          Each dict should have: title, description, severity,
                          category, recommendation, expected_improvement, metadata.
        """
        if not all_findings:
            return []

        # Sort by severity, then category (for deterministic ordering)
        sorted_findings = sorted(
            all_findings,
            key=lambda f: (
                _SEVERITY_ORDER.get(f.get("severity", "info"), 4),
                f.get("category", ""),
            ),
        )

        recs: list[Recommendation] = []
        seen_titles: set[str] = set()
        priority = 1

        for finding in sorted_findings:
            if priority > _MAX_RECOMMENDATIONS:
                break

            title: str = finding.get("title", "")
            if not title or title in seen_titles:
                continue
            seen_titles.add(title)

            severity: str = finding.get("severity", "info")
            category: str = finding.get("category", "general")
            meta: dict[str, Any] = finding.get("metadata") or {}

            effort_level = self._effort_from_severity(severity)
            impact_level = self._impact_from_severity(severity)
            action_steps = self._build_action_steps(finding)

            recs.append(
                Recommendation(
                    priority=priority,
                    category=category,
                    title=title,
                    description=finding.get("description", ""),
                    action_steps=action_steps,
                    expected_improvement=(
                        finding.get("expected_improvement")
                        or finding.get("recommendation", "")
                    ),
                    effort_level=effort_level,
                    impact_level=impact_level,
                    estimated_cost_savings_percent=meta.get(
                        "estimated_savings_percent"
                    ),
                    estimated_latency_reduction_ms=meta.get("latency_reduction_ms"),
                )
            )
            priority += 1

        logger.debug(
            "Recommendations generated",
            total_findings=len(all_findings),
            recommendations=len(recs),
        )

        return recs

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _effort_from_severity(severity: str) -> str:
        """Heuristic: critical/high issues typically require high effort to fix."""
        return (
            "high"
            if severity in ("critical", "high")
            else "medium"
            if severity == "medium"
            else "low"
        )

    @staticmethod
    def _impact_from_severity(severity: str) -> str:
        """Heuristic: critical/high fixes have high impact."""
        return (
            "high"
            if severity in ("critical", "high")
            else "medium"
            if severity == "medium"
            else "low"
        )

    @staticmethod
    def _build_action_steps(finding: dict[str, Any]) -> list[str]:
        """
        Convert the free-text recommendation field into a list of action steps.
        Splits on sentence boundaries and returns up to 4 steps.
        """
        recommendation: str = finding.get("recommendation", "")
        if not recommendation:
            return []

        # Split on ". " and strip; keep non-empty sentences up to 4
        raw_steps = [s.strip() for s in recommendation.split(". ") if s.strip()]
        return raw_steps[:4]
