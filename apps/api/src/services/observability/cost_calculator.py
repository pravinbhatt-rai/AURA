"""
Cost Calculator — real-time cost estimation from token usage + model pricing.
"""
from __future__ import annotations

import structlog
from dataclasses import dataclass

logger = structlog.get_logger(__name__)

# Cost per 1M tokens in USD — fallback when model not in registry
FALLBACK_INPUT_COST = 1.0
FALLBACK_OUTPUT_COST = 3.0


@dataclass
class CostBreakdown:
    total_usd: float
    input_cost: float
    output_cost: float
    model: str
    input_tokens: int
    output_tokens: int


class CostCalculator:
    def calculate(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cached_tokens: int = 0,
    ) -> CostBreakdown:
        try:
            from src.services.analysis.model_registry import get_model_spec
            spec = get_model_spec(model)
            if spec:
                # Cached tokens are typically 50% of input price
                input_cost = ((input_tokens - cached_tokens) / 1_000_000 * spec.cost_input_per_1m_tokens +
                              cached_tokens / 1_000_000 * spec.cost_input_per_1m_tokens * 0.5)
                output_cost = output_tokens / 1_000_000 * spec.cost_output_per_1m_tokens
                total = input_cost + output_cost
                return CostBreakdown(
                    total_usd=round(total, 8),
                    input_cost=round(input_cost, 8),
                    output_cost=round(output_cost, 8),
                    model=model,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                )
        except Exception:
            pass

        # Fallback pricing
        total = (input_tokens / 1_000_000 * FALLBACK_INPUT_COST +
                 output_tokens / 1_000_000 * FALLBACK_OUTPUT_COST)
        return CostBreakdown(
            total_usd=round(total, 8),
            input_cost=round(input_tokens / 1_000_000 * FALLBACK_INPUT_COST, 8),
            output_cost=round(output_tokens / 1_000_000 * FALLBACK_OUTPUT_COST, 8),
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    def estimate_daily_cost(self, cost_per_request: float, requests_per_day: int) -> float:
        return round(cost_per_request * requests_per_day, 4)

    def detect_cost_anomaly(self, current_cost: float, avg_cost: float, threshold: float = 3.0) -> bool:
        """Return True if current_cost is threshold× above average."""
        if avg_cost <= 0:
            return False
        return current_cost > avg_cost * threshold
