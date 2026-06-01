"""
Cost Optimization — aggregates savings across all optimizers.
"""
from __future__ import annotations
import structlog
from dataclasses import dataclass

logger = structlog.get_logger(__name__)


@dataclass
class CostOptimizerResult:
    model_savings_percent: float
    prompt_savings_percent: float
    total_projected_savings_percent: float
    estimated_monthly_savings_usd: float
    findings: list[dict]
    recommendations: list[dict]


class CostOptimizer:
    BASELINE_MONTHLY_REQUESTS = 100_000
    AVG_COST_PER_REQUEST_USD = 0.01

    def analyze(
        self,
        model_savings_percent: float,
        prompt_savings_percent: float,
        current_cost_per_request: float | None,
    ) -> CostOptimizerResult:
        total_savings = min(
            90.0,
            model_savings_percent * 0.6 + prompt_savings_percent * 0.4,
        )
        baseline = current_cost_per_request or self.AVG_COST_PER_REQUEST_USD
        monthly_cost = baseline * self.BASELINE_MONTHLY_REQUESTS
        monthly_savings = monthly_cost * total_savings / 100

        findings: list[dict] = []
        recommendations: list[dict] = []

        if total_savings > 30:
            findings.append({
                "category": "cost",
                "severity": "high" if total_savings > 60 else "medium",
                "title": f"~{round(total_savings)}% cost reduction opportunity identified",
                "description": (
                    f"Model and prompt optimizations can reduce costs from "
                    f"${baseline:.5f} to "
                    f"${baseline * (1 - total_savings / 100):.5f} per request."
                ),
                "evidence": (
                    f"Model savings: {model_savings_percent:.1f}%, "
                    f"Prompt savings: {prompt_savings_percent:.1f}%"
                ),
                "source": "analysis",
                "metadata": {
                    "baseline_cost": baseline,
                    "projected_cost": baseline * (1 - total_savings / 100),
                },
            })
            recommendations.append({
                "category": "cost",
                "priority": 1,
                "title": f"Apply cost optimizations for ~{round(total_savings)}% savings",
                "description": (
                    f"Estimated ${monthly_savings:.2f}/month savings at "
                    f"{self.BASELINE_MONTHLY_REQUESTS:,} requests/month."
                ),
                "rationale": (
                    "Model downgrades for non-complex tasks and prompt compression "
                    "reduce cost linearly with usage."
                ),
                "current_state": (
                    f"~${baseline:.5f}/request "
                    f"(~${monthly_cost:.2f}/month at "
                    f"{self.BASELINE_MONTHLY_REQUESTS:,} req/month)"
                ),
                "recommended_change": (
                    "Apply model and prompt optimizations listed in this report"
                ),
                "expected_impact": (
                    f"~${monthly_savings:.2f}/month savings "
                    f"(~{round(total_savings)}% reduction)"
                ),
                "effort_level": "low" if total_savings < 50 else "medium",
                "confidence": 0.75,
                "projected_cost_savings_percent": total_savings,
                "metadata": {"monthly_savings_usd": round(monthly_savings, 2)},
            })

        return CostOptimizerResult(
            model_savings_percent=model_savings_percent,
            prompt_savings_percent=prompt_savings_percent,
            total_projected_savings_percent=round(total_savings, 1),
            estimated_monthly_savings_usd=round(monthly_savings, 2),
            findings=findings,
            recommendations=recommendations,
        )
