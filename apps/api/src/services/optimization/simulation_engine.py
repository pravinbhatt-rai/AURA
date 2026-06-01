"""
Simulation Engine
Projects before/after metrics from all optimizer results.
"""
from __future__ import annotations
import structlog
from dataclasses import dataclass, field

logger = structlog.get_logger(__name__)


@dataclass
class SimulationResult:
    current_cost_per_request_usd: float
    optimized_cost_per_request_usd: float
    current_latency_ms: float
    optimized_latency_ms: float
    current_reliability_percent: float
    optimized_reliability_percent: float
    current_hallucination_percent: float
    optimized_hallucination_percent: float
    current_overall_score: float
    optimized_overall_score: float
    simulation_details: list[dict]
    confidence_score: float
    metrics_for_display: list[dict]


class SimulationEngine:
    """
    Takes raw optimizer outputs and projects before/after state.
    Uses conservative estimates to avoid overpromising.
    """

    def simulate(
        self,
        cost_savings_percent: float = 0.0,
        latency_reduction_percent: float = 0.0,
        reliability_gain_percent: float = 0.0,
        hallucination_reduction_percent: float = 0.0,
        current_cost_per_request: float = 0.01,
        current_latency_ms: float = 3000.0,
        current_reliability_percent: float = 85.0,
        current_hallucination_percent: float = 15.0,
        current_overall_score: float = 70.0,
        confidence: float = 0.75,
    ) -> SimulationResult:
        # Apply conservative factor (80% of projected savings are realistic)
        conservative_factor = 0.8

        opt_cost = current_cost_per_request * (
            1 - cost_savings_percent / 100 * conservative_factor
        )
        opt_latency = current_latency_ms * (
            1 - latency_reduction_percent / 100 * conservative_factor
        )
        opt_reliability = min(
            99.0,
            current_reliability_percent + reliability_gain_percent * conservative_factor,
        )
        opt_hallucination = max(
            1.0,
            current_hallucination_percent
            - hallucination_reduction_percent * conservative_factor,
        )

        # Project score improvement
        score_delta = (
            cost_savings_percent * 0.12
            + latency_reduction_percent * 0.10
            + reliability_gain_percent * 0.18
            + hallucination_reduction_percent * 0.20
        ) * conservative_factor * 0.5  # max +25 points
        opt_score = min(100.0, current_overall_score + score_delta)

        def pct_change(curr: float, opt: float) -> float:
            if curr == 0:
                return 0.0
            return round((curr - opt) / curr * 100, 1)

        simulation_details = [
            {
                "dimension": "Cost per request",
                "current": f"${current_cost_per_request:.5f}",
                "optimized": f"${opt_cost:.5f}",
                "change_description": f"-{pct_change(current_cost_per_request, opt_cost)}%",
                "confidence": confidence * 0.9,
            },
            {
                "dimension": "p95 Latency",
                "current": f"{round(current_latency_ms)}ms",
                "optimized": f"{round(opt_latency)}ms",
                "change_description": f"-{pct_change(current_latency_ms, opt_latency)}%",
                "confidence": confidence * 0.8,
            },
            {
                "dimension": "Reliability",
                "current": f"{current_reliability_percent:.1f}%",
                "optimized": f"{opt_reliability:.1f}%",
                "change_description": f"+{reliability_gain_percent:.1f}pp",
                "confidence": confidence * 0.85,
            },
            {
                "dimension": "Hallucination rate",
                "current": f"{current_hallucination_percent:.1f}%",
                "optimized": f"{opt_hallucination:.1f}%",
                "change_description": (
                    f"-{pct_change(current_hallucination_percent, opt_hallucination)}%"
                ),
                "confidence": confidence * 0.7,
            },
        ]

        metrics_for_display = [
            {
                "name": "Cost/request",
                "current_value": round(current_cost_per_request, 6),
                "optimized_value": round(opt_cost, 6),
                "unit": "USD",
                "improvement_percent": pct_change(current_cost_per_request, opt_cost),
                "confidence": confidence,
            },
            {
                "name": "p95 Latency",
                "current_value": round(current_latency_ms),
                "optimized_value": round(opt_latency),
                "unit": "ms",
                "improvement_percent": pct_change(current_latency_ms, opt_latency),
                "confidence": confidence,
            },
            {
                "name": "Reliability",
                "current_value": round(current_reliability_percent, 1),
                "optimized_value": round(opt_reliability, 1),
                "unit": "%",
                "improvement_percent": round(
                    (opt_reliability - current_reliability_percent)
                    / max(1, current_reliability_percent)
                    * 100,
                    1,
                ),
                "confidence": confidence,
            },
            {
                "name": "Hallucination",
                "current_value": round(current_hallucination_percent, 1),
                "optimized_value": round(opt_hallucination, 1),
                "unit": "%",
                "improvement_percent": pct_change(
                    current_hallucination_percent, opt_hallucination
                ),
                "confidence": confidence,
            },
            {
                "name": "Aura Score",
                "current_value": round(current_overall_score, 1),
                "optimized_value": round(opt_score, 1),
                "unit": "/100",
                "improvement_percent": round(
                    (opt_score - current_overall_score)
                    / max(1, current_overall_score)
                    * 100,
                    1,
                ),
                "confidence": confidence,
            },
        ]

        return SimulationResult(
            current_cost_per_request_usd=round(current_cost_per_request, 6),
            optimized_cost_per_request_usd=round(opt_cost, 6),
            current_latency_ms=round(current_latency_ms, 1),
            optimized_latency_ms=round(opt_latency, 1),
            current_reliability_percent=round(current_reliability_percent, 1),
            optimized_reliability_percent=round(opt_reliability, 1),
            current_hallucination_percent=round(current_hallucination_percent, 1),
            optimized_hallucination_percent=round(opt_hallucination, 1),
            current_overall_score=round(current_overall_score, 1),
            optimized_overall_score=round(opt_score, 1),
            simulation_details=simulation_details,
            confidence_score=confidence,
            metrics_for_display=metrics_for_display,
        )
