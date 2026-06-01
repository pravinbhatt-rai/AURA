from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import structlog

from .model_registry import ModelSpec, find_cheaper_alternative, get_model_spec

logger = structlog.get_logger(__name__)

# ── Task-inference rules ──────────────────────────────────────────────────────
# Each entry: (function_name_substrings, task_type)
_TASK_INFERENCE_RULES: list[tuple[list[str], str]] = [
    (["classify", "label", "categorize", "route_to", "route_"], "classification"),
    (["summarize", "summary", "extract_key", "tldr"], "summarization"),
    (["answer", "_qa", "question", "search_kb"], "simple_qa"),
    (["parse_", "extract_", "pull_field", "scrape_"], "extraction"),
    (["decide_next", "pick_agent", "pick_tool", "dispatch"], "routing"),
    (["generate_code", "write_code", "fix_bug", "patch_"], "coding"),
    (["plan_", "reason_", "analyze_complex", "deep_think"], "complex_reasoning"),
]


# ── Result types ──────────────────────────────────────────────────────────────


@dataclass
class ModelAnalysisResult:
    models_detected: list[dict[str, Any]]
    overpowered_usages: list[dict[str, Any]]
    underpowered_usages: list[dict[str, Any]]
    duplicate_usages: list[dict[str, Any]]
    total_estimated_monthly_cost_usd: float
    optimized_estimated_monthly_cost_usd: float
    findings: list[dict[str, Any]]


# ── Analyzer ──────────────────────────────────────────────────────────────────


class ModelAnalyzer:
    """
    Static analysis of model usages extracted from a repository.

    Detects:
      - Overpowered models used for simple tasks (with cost savings estimate)
      - Unknown / unregistered model identifiers

    No LLM calls are made.
    """

    # Default throughput assumptions for monthly cost projection
    REQUESTS_PER_MONTH: int = 100_000
    AVG_INPUT_TOKENS: int = 2_000
    AVG_OUTPUT_TOKENS: int = 500

    def analyze(self, model_usages: list[dict[str, Any]]) -> ModelAnalysisResult:
        """
        Analyse model usages.

        Each dict in *model_usages* is expected to have:
          model_identifier, provider, usage_count, files_using (list), function_name
        """
        if not model_usages:
            return ModelAnalysisResult(
                models_detected=[],
                overpowered_usages=[],
                underpowered_usages=[],
                duplicate_usages=[],
                total_estimated_monthly_cost_usd=0.0,
                optimized_estimated_monthly_cost_usd=0.0,
                findings=[],
            )

        overpowered: list[dict[str, Any]] = []
        findings: list[dict[str, Any]] = []
        models_detected: list[dict[str, Any]] = []
        total_cost = 0.0
        optimized_cost = 0.0

        for usage in model_usages:
            model_name: str = usage.get("model_identifier", "")
            spec = get_model_spec(model_name)
            usage_count: int = int(usage.get("usage_count") or 1)

            # ── Monthly cost estimate ─────────────────────────────────────────
            monthly_reqs = self.REQUESTS_PER_MONTH * usage_count
            cost_per_req = self._estimate_cost_per_request(spec)
            monthly_cost = cost_per_req * monthly_reqs / 1_000  # cost / 1 k reqs unit
            total_cost += monthly_cost

            task_type = self._infer_task_type(
                function_name=usage.get("function_name") or "",
                tool_names=usage.get("tool_names") or [],
            )

            # ── Overpowered model detection ───────────────────────────────────
            alt: ModelSpec | None = None
            savings_pct = 0.0
            is_overpowered = False

            if (
                spec
                and spec.tier in ("frontier", "advanced")
                and task_type
                in ("classification", "summarization", "simple_qa", "extraction", "routing")
            ):
                alt = find_cheaper_alternative(model_name, task_type)
                if alt:
                    alt_cost = (
                        self._estimate_cost_per_request(alt) * monthly_reqs / 1_000
                    )
                    if monthly_cost > 0:
                        savings_pct = max(
                            0.0, (monthly_cost - alt_cost) / monthly_cost * 100
                        )
                    is_overpowered = savings_pct > 40

                    if is_overpowered:
                        optimized_cost += alt_cost
                        overpowered.append(
                            {
                                "location": usage.get("files_using") or [],
                                "current_model": model_name,
                                "recommended_model": alt.name,
                                "task_type": task_type,
                                "savings_percent": round(savings_pct, 1),
                                "monthly_cost_current": round(monthly_cost, 2),
                                "monthly_cost_optimized": round(alt_cost, 2),
                            }
                        )
                        findings.append(
                            {
                                "category": "cost",
                                "severity": "medium" if savings_pct < 70 else "high",
                                "title": (
                                    f"Overpowered model: {model_name} for '{task_type}'"
                                ),
                                "description": (
                                    f"{model_name} (${spec.cost_input_per_1m_tokens}/1M "
                                    f"tokens) is used for '{task_type}' tasks that don't "
                                    "require its full capabilities."
                                ),
                                "recommendation": (
                                    f"Replace with {alt.name} "
                                    f"(${alt.cost_input_per_1m_tokens}/1M tokens) "
                                    f"for '{task_type}' tasks."
                                ),
                                "expected_improvement": (
                                    f"~{round(savings_pct)}% cost reduction on this usage"
                                ),
                                "metadata": {
                                    "model": model_name,
                                    "alternative": alt.name,
                                    "estimated_savings_percent": round(savings_pct, 1),
                                },
                            }
                        )
                    else:
                        optimized_cost += monthly_cost
                else:
                    optimized_cost += monthly_cost
            else:
                optimized_cost += monthly_cost

            # ── Unknown model warning ─────────────────────────────────────────
            if spec is None and model_name:
                findings.append(
                    {
                        "category": "model",
                        "severity": "low",
                        "title": f"Unrecognised model identifier: '{model_name}'",
                        "description": (
                            f"Model '{model_name}' is not in Aura's registry. "
                            "Cost and capability analysis could not be performed."
                        ),
                        "recommendation": (
                            "Verify the model identifier is correct. "
                            "If it is a custom or fine-tuned model, document its "
                            "capabilities and cost for accurate analysis."
                        ),
                        "expected_improvement": "Enables accurate cost profiling",
                        "metadata": {"model": model_name},
                    }
                )

            models_detected.append(
                {
                    "model": model_name,
                    "provider": usage.get("provider") or (spec.provider if spec else "unknown"),
                    "usage_count": usage_count,
                    "task_type": task_type,
                    "tier": spec.tier if spec else "unknown",
                    "estimated_monthly_cost_usd": round(monthly_cost, 2),
                    "cost_input_per_1m": (
                        spec.cost_input_per_1m_tokens if spec else None
                    ),
                    "is_overpowered": is_overpowered,
                    "recommended_alternative": alt.name if (is_overpowered and alt) else None,
                }
            )

        logger.debug(
            "Model analysis complete",
            models=len(model_usages),
            overpowered=len(overpowered),
            findings=len(findings),
            total_monthly_cost=round(total_cost, 2),
        )

        return ModelAnalysisResult(
            models_detected=models_detected,
            overpowered_usages=overpowered,
            underpowered_usages=[],
            duplicate_usages=[],
            total_estimated_monthly_cost_usd=round(total_cost, 2),
            optimized_estimated_monthly_cost_usd=round(optimized_cost, 2),
            findings=findings,
        )

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _estimate_cost_per_request(self, spec: ModelSpec | None) -> float:
        """
        Estimate the cost of a single request in USD.
        Falls back to a conservative $0.01 for unknown models.
        """
        if not spec:
            return 0.01
        input_cost = (self.AVG_INPUT_TOKENS / 1_000_000) * spec.cost_input_per_1m_tokens
        output_cost = (self.AVG_OUTPUT_TOKENS / 1_000_000) * spec.cost_output_per_1m_tokens
        return input_cost + output_cost

    def _infer_task_type(self, function_name: str, tool_names: list[str]) -> str:
        """
        Heuristically infer the task type from function/tool names.
        Returns a task type string; defaults to "general".
        """
        fn_lower = function_name.lower()
        tool_lower = " ".join(t.lower() for t in tool_names)

        for patterns, task_type in _TASK_INFERENCE_RULES:
            if any(p in fn_lower or p in tool_lower for p in patterns):
                return task_type
        return "general"
