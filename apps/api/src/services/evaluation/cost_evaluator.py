from __future__ import annotations

import structlog
from dataclasses import dataclass, field

from src.services.analysis.model_registry import get_model_spec

logger = structlog.get_logger(__name__)


@dataclass
class CostResult:
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    avg_cost_per_test_usd: float
    cost_per_million_requests_usd: float
    model_breakdown: dict  # {model_name: {tokens: int, cost: float}}
    cost_score: float      # 0-100


class CostEvaluator:
    """
    Computes token-based cost estimates from execution traces and maps
    average cost-per-request to a 0–100 quality score.

    Score thresholds (average cost per request in USD):
        ≤ $0.001 → 90-100  (excellent)
        ≤ $0.010 → 70      (good)
        ≤ $0.050 → 50      (fair)
        ≤ $0.200 → 30      (poor)
        > $0.200 → 0-30    (very poor)

    Unknown models receive zero cost (conservative — no artificial penalty for
    self-hosted / uncatalogued models).
    """

    EXCELLENT = 0.001
    GOOD = 0.010
    FAIR = 0.050
    POOR = 0.200

    def evaluate(self, traces: list[dict]) -> CostResult:
        """
        Parameters
        ----------
        traces:
            Each dict may include:
            - ``model_calls`` (list) – each call: {model, input_tokens, output_tokens}
        """
        total_input = 0
        total_output = 0
        total_cost = 0.0
        model_data: dict[str, dict] = {}

        for trace in traces:
            for call in trace.get("model_calls", []):
                model = call.get("model") or "unknown"
                in_tok = int(call.get("input_tokens", 0))
                out_tok = int(call.get("output_tokens", 0))

                total_input += in_tok
                total_output += out_tok

                spec = get_model_spec(model)
                call_cost = 0.0
                if spec:
                    call_cost = (
                        in_tok / 1_000_000 * spec.cost_input_per_1m_tokens
                        + out_tok / 1_000_000 * spec.cost_output_per_1m_tokens
                    )
                total_cost += call_cost

                if model not in model_data:
                    model_data[model] = {"tokens": 0, "cost": 0.0}
                model_data[model]["tokens"] += in_tok + out_tok
                model_data[model]["cost"] += call_cost

        num_tests = max(1, len(traces))
        avg_cost = total_cost / num_tests
        cost_per_million = avg_cost * 1_000_000

        score = self._score_from_avg_cost(avg_cost)

        return CostResult(
            total_input_tokens=total_input,
            total_output_tokens=total_output,
            total_cost_usd=round(total_cost, 6),
            avg_cost_per_test_usd=round(avg_cost, 6),
            cost_per_million_requests_usd=round(cost_per_million, 2),
            model_breakdown={
                m: {"tokens": d["tokens"], "cost": round(d["cost"], 6)}
                for m, d in model_data.items()
            },
            cost_score=round(min(100.0, max(0.0, score)), 1),
        )

    # ── Private ───────────────────────────────────────────────────────────────

    def _score_from_avg_cost(self, avg_cost: float) -> float:
        """Map an average-cost-per-request (USD) to a 0–100 quality score."""
        if avg_cost <= self.EXCELLENT:
            return 90.0 + (self.EXCELLENT - avg_cost) / self.EXCELLENT * 10

        if avg_cost <= self.GOOD:
            return 70.0

        if avg_cost <= self.FAIR:
            return 50.0

        if avg_cost <= self.POOR:
            return 30.0

        return max(0.0, 30.0 - (avg_cost - self.POOR) * 50)
