"""
Optimization Signal Extractor — connects observability data to the optimization engine.
Scans completed traces for patterns that indicate optimization opportunities.
"""
from __future__ import annotations

import structlog
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


@dataclass
class OptimizationSignal:
    signal_type: str
    severity: str
    description: str
    affected_component: str
    current_value: str | None
    recommended_value: str | None
    estimated_savings_percent: float | None
    confidence: float


class OptimizationSignalExtractor:
    """
    Analyzes completed execution data and extracts optimization signals.
    Called async after trace completion.
    """

    def extract(self, trace_data: dict, spans: list[dict]) -> list[OptimizationSignal]:
        signals: list[OptimizationSignal] = []

        signals.extend(self._check_expensive_models(spans))
        signals.extend(self._check_slow_tools(spans))
        signals.extend(self._check_redundant_tool_calls(spans))
        signals.extend(self._check_high_token_usage(trace_data))
        signals.extend(self._check_parallel_opportunities(spans))

        return signals

    def _check_expensive_models(self, spans: list[dict]) -> list[OptimizationSignal]:
        signals = []
        try:
            from src.services.analysis.model_registry import get_model_spec, find_cheaper_alternative
        except Exception:
            return signals

        for span in spans:
            if span.get("kind") != "model":
                continue
            model = span.get("model")
            if not model:
                continue
            spec = get_model_spec(model)
            if not spec or spec.tier not in ("frontier", "advanced"):
                continue
            alt = find_cheaper_alternative(model, "general")
            if not alt:
                continue
            savings = max(0, (spec.cost_input_per_1m_tokens - alt.cost_input_per_1m_tokens) / spec.cost_input_per_1m_tokens * 100)
            if savings >= 40:
                signals.append(OptimizationSignal(
                    signal_type="expensive_model",
                    severity="high" if savings > 70 else "medium",
                    description=f"{model} called in execution — consider {alt.name} for ~{round(savings)}% cost reduction",
                    affected_component=span.get("name", "model_call"),
                    current_value=model,
                    recommended_value=alt.name,
                    estimated_savings_percent=round(savings, 1),
                    confidence=0.75,
                ))
        return signals

    def _check_slow_tools(self, spans: list[dict]) -> list[OptimizationSignal]:
        signals = []
        for span in spans:
            if span.get("kind") != "tool":
                continue
            duration = span.get("duration_ms", 0) or 0
            if duration > 5000:  # > 5 seconds
                signals.append(OptimizationSignal(
                    signal_type="slow_tool",
                    severity="high" if duration > 10000 else "medium",
                    description=f"Tool '{span.get('tool_name')}' took {duration:.0f}ms — add caching or parallel execution",
                    affected_component=span.get("tool_name", "unknown_tool"),
                    current_value=f"{duration:.0f}ms",
                    recommended_value="< 2000ms with caching",
                    estimated_savings_percent=None,
                    confidence=0.85,
                ))
        return signals

    def _check_redundant_tool_calls(self, spans: list[dict]) -> list[OptimizationSignal]:
        signals = []
        tool_calls: dict[str, int] = {}
        for span in spans:
            if span.get("kind") == "tool" and span.get("tool_name"):
                name = span["tool_name"]
                tool_calls[name] = tool_calls.get(name, 0) + 1
        for tool_name, count in tool_calls.items():
            if count >= 3:
                signals.append(OptimizationSignal(
                    signal_type="redundant_calls",
                    severity="medium",
                    description=f"Tool '{tool_name}' called {count} times — consider caching results",
                    affected_component=tool_name,
                    current_value=f"{count} calls",
                    recommended_value="1 call with cached result",
                    estimated_savings_percent=round((count - 1) / count * 100, 1),
                    confidence=0.70,
                ))
        return signals

    def _check_high_token_usage(self, trace_data: dict) -> list[OptimizationSignal]:
        signals = []
        total = trace_data.get("total_input_tokens", 0) + trace_data.get("total_output_tokens", 0)
        if total > 50_000:
            signals.append(OptimizationSignal(
                signal_type="oversized_prompt",
                severity="high" if total > 100_000 else "medium",
                description=f"Execution used {total:,} tokens — review system prompts and context size",
                affected_component="prompt_context",
                current_value=f"{total:,} tokens",
                recommended_value="< 10,000 tokens",
                estimated_savings_percent=round((1 - 10000 / total) * 100, 1) if total > 0 else None,
                confidence=0.80,
            ))
        return signals

    def _check_parallel_opportunities(self, spans: list[dict]) -> list[OptimizationSignal]:
        signals = []
        sequential_tools = [s for s in spans if s.get("kind") == "tool" and not s.get("parent_span_id")]
        if len(sequential_tools) >= 3:
            signals.append(OptimizationSignal(
                signal_type="poor_routing",
                severity="low",
                description=f"{len(sequential_tools)} tools run sequentially — parallelize independent calls",
                affected_component="routing",
                current_value=f"{len(sequential_tools)} sequential",
                recommended_value="parallel execution",
                estimated_savings_percent=round((1 - 1 / len(sequential_tools)) * 50, 1),
                confidence=0.65,
            ))
        return signals
