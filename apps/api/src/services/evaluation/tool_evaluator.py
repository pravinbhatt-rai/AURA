from __future__ import annotations

import structlog
from dataclasses import dataclass, field

logger = structlog.get_logger(__name__)


@dataclass
class ToolMetric:
    tool_name: str
    success_count: int
    failure_count: int
    avg_latency_ms: float
    max_latency_ms: float
    error_types: dict[str, int]
    tool_score: float  # 0-100


@dataclass
class ToolEvaluationResult:
    tool_metrics: list[ToolMetric]
    overall_tool_score: float  # 0-100
    worst_tools: list[str]     # tool names scoring below 70


class ToolEvaluator:
    """
    Aggregates raw tool-call observations into per-tool and overall metrics.

    Scoring per tool:
        tool_score = success_rate × 100 − latency_penalty
    where:
        latency_penalty = min(20, max_latency_ms / 1_000 × 5)

    Overall score is the mean of individual tool scores.
    ``worst_tools`` lists tools that scored below 70 (sorted ascending by score,
    limited to 3).
    """

    def evaluate(self, tool_calls: list[dict]) -> ToolEvaluationResult:
        """
        Parameters
        ----------
        tool_calls:
            Each dict may include:
            - ``tool_name``   (str)   – name of the tool called
            - ``success``     (bool)  – whether the call succeeded (default True)
            - ``latency_ms``  (float) – call latency in milliseconds
            - ``error_type``  (str)   – error category when ``success`` is False
        """
        tool_data: dict[str, dict] = {}

        for call in tool_calls:
            name = call.get("tool_name") or "unknown"
            if name not in tool_data:
                tool_data[name] = {
                    "successes": 0,
                    "failures": 0,
                    "latencies": [],
                    "errors": {},
                }

            d = tool_data[name]
            if call.get("success", True):
                d["successes"] += 1
            else:
                d["failures"] += 1
                err = call.get("error_type") or "unknown"
                d["errors"][err] = d["errors"].get(err, 0) + 1

            latency = call.get("latency_ms")
            if latency is not None:
                d["latencies"].append(float(latency))

        metrics: list[ToolMetric] = []
        for tool_name, d in tool_data.items():
            total_calls = d["successes"] + d["failures"]
            success_rate = d["successes"] / total_calls if total_calls > 0 else 1.0

            latencies = d["latencies"]
            avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
            max_latency = max(latencies) if latencies else 0.0

            latency_penalty = min(20.0, max_latency / 1_000 * 5)
            tool_score = max(0.0, success_rate * 100 - latency_penalty)

            metrics.append(
                ToolMetric(
                    tool_name=tool_name,
                    success_count=d["successes"],
                    failure_count=d["failures"],
                    avg_latency_ms=round(avg_latency, 1),
                    max_latency_ms=round(max_latency, 1),
                    error_types=dict(d["errors"]),
                    tool_score=round(tool_score, 1),
                )
            )

        overall_score = (
            sum(m.tool_score for m in metrics) / len(metrics)
            if metrics
            else 100.0
        )

        worst_tools = [
            m.tool_name
            for m in sorted(metrics, key=lambda x: x.tool_score)[:3]
            if m.tool_score < 70
        ]

        return ToolEvaluationResult(
            tool_metrics=metrics,
            overall_tool_score=round(overall_score, 1),
            worst_tools=worst_tools,
        )
