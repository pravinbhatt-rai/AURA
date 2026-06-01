from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import structlog

from .model_registry import ModelSpec, get_model_spec

logger = structlog.get_logger(__name__)

# ── Throughput assumption ─────────────────────────────────────────────────────
_ASSUMED_REQUESTS_PER_DAY: int = 1_000


# ── Result type ───────────────────────────────────────────────────────────────


@dataclass
class CostAnalysisResult:
    cost_per_request_usd: float
    cost_per_day_usd: float
    cost_per_month_usd: float
    cost_per_million_requests_usd: float
    input_tokens_per_request: int
    output_tokens_per_request: int
    total_tokens_per_request: int
    token_breakdown: dict[str, Any]
    model_breakdown: list[dict[str, Any]]
    optimized_cost_per_request_usd: float
    potential_savings_percent: float


# ── Analyzer ──────────────────────────────────────────────────────────────────


class CostAnalyzer:
    """
    Estimates the cost per request and projected monthly/daily costs for the
    agent workload, based on statically detected prompts, tools, and models.

    No LLM calls are made.
    """

    # Average output tokens per request across agent use cases
    _AVG_OUTPUT_TOKENS: int = 500
    # Baseline conversational context per request (history + user message)
    _AVG_CONVERSATION_TOKENS: int = 800
    # Average tokens per tool definition (name + description + parameters)
    _AVG_TOOL_DEF_TOKENS: int = 150
    # Optimistic savings multiplier when switching to cheaper models
    _OPTIMISTIC_SAVINGS_FACTOR: float = 0.60

    def analyze(
        self,
        model_usages: list[dict[str, Any]],
        prompts: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> CostAnalysisResult:
        """
        Args:
            model_usages: list of dicts with keys: model_identifier
            prompts:      list of dicts with keys: content, prompt_type
            tools:        list of tool dicts (used to count tool definitions)
        """
        if not model_usages:
            return CostAnalysisResult(
                cost_per_request_usd=0.0,
                cost_per_day_usd=0.0,
                cost_per_month_usd=0.0,
                cost_per_million_requests_usd=0.0,
                input_tokens_per_request=0,
                output_tokens_per_request=0,
                total_tokens_per_request=0,
                token_breakdown={},
                model_breakdown=[],
                optimized_cost_per_request_usd=0.0,
                potential_savings_percent=0.0,
            )

        # ── Token composition ─────────────────────────────────────────────────
        system_prompt_tokens: int = sum(
            max(1, len(p.get("content") or "") // 4)
            for p in prompts
            if (p.get("prompt_type") or "") == "system"
        )
        tool_def_tokens: int = len(tools) * self._AVG_TOOL_DEF_TOKENS
        conversation_tokens: int = self._AVG_CONVERSATION_TOKENS
        input_tokens: int = system_prompt_tokens + tool_def_tokens + conversation_tokens
        output_tokens: int = self._AVG_OUTPUT_TOKENS

        token_breakdown: dict[str, Any] = {
            "system_prompts": system_prompt_tokens,
            "tool_definitions": tool_def_tokens,
            "conversation_context": conversation_tokens,
            "total_input": input_tokens,
            "estimated_output": output_tokens,
        }

        # ── Per-model cost breakdown ──────────────────────────────────────────
        model_breakdown: list[dict[str, Any]] = []
        total_cost = 0.0

        for usage in model_usages:
            model_name: str = usage.get("model_identifier") or ""
            spec: ModelSpec | None = get_model_spec(model_name)
            if not spec:
                continue

            req_cost = (
                input_tokens / 1_000_000 * spec.cost_input_per_1m_tokens
                + output_tokens / 1_000_000 * spec.cost_output_per_1m_tokens
            )
            total_cost += req_cost
            model_breakdown.append(
                {
                    "model": model_name,
                    "provider": spec.provider,
                    "cost_per_request": round(req_cost, 6),
                    "percentage": 0.0,  # filled below
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                }
            )

        # Fill percentage column
        for item in model_breakdown:
            item["percentage"] = round(
                item["cost_per_request"] / max(total_cost, 1e-9) * 100, 1
            )

        # Projected optimized cost (assuming ~60% savings on average via model right-sizing)
        optimized_cost = total_cost * (1 - self._OPTIMISTIC_SAVINGS_FACTOR)
        savings_pct = self._OPTIMISTIC_SAVINGS_FACTOR * 100 if total_cost > 0 else 0.0

        logger.debug(
            "Cost analysis complete",
            models=len(model_usages),
            input_tokens=input_tokens,
            cost_per_request=round(total_cost, 6),
            cost_per_month=round(total_cost * _ASSUMED_REQUESTS_PER_DAY * 30, 2),
        )

        return CostAnalysisResult(
            cost_per_request_usd=round(total_cost, 6),
            cost_per_day_usd=round(total_cost * _ASSUMED_REQUESTS_PER_DAY, 4),
            cost_per_month_usd=round(
                total_cost * _ASSUMED_REQUESTS_PER_DAY * 30, 2
            ),
            cost_per_million_requests_usd=round(total_cost * 1_000_000, 2),
            input_tokens_per_request=input_tokens,
            output_tokens_per_request=output_tokens,
            total_tokens_per_request=input_tokens + output_tokens,
            token_breakdown=token_breakdown,
            model_breakdown=model_breakdown,
            optimized_cost_per_request_usd=round(optimized_cost, 6),
            potential_savings_percent=round(savings_pct, 1),
        )
