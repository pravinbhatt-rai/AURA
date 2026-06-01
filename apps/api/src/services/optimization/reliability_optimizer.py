"""
Reliability Optimization — Phase B
Recommends retry strategies, fallbacks, and validation layers.
"""
from __future__ import annotations
import structlog
from dataclasses import dataclass, field

logger = structlog.get_logger(__name__)


@dataclass
class ReliabilityOptimizerResult:
    findings: list[dict]
    recommendations: list[dict]
    patches: list[dict]
    projected_reliability_gain_percent: float


class ReliabilityOptimizer:
    def analyze(
        self,
        tools: list[dict],
        file_contents: dict[str, str],
        evaluation_scores: list[dict],
    ) -> ReliabilityOptimizerResult:
        findings: list[dict] = []
        recommendations: list[dict] = []
        patches: list[dict] = []
        priority = 6

        reliability_score = next(
            (s["score"] for s in evaluation_scores if s.get("dimension") == "reliability"),
            None,
        )

        for tool in tools:
            name = tool.get("name", "unknown")
            path = tool.get("file_path") or tool.get("implementation_file", "")
            content = file_contents.get(path, "")

            has_retry = any(
                p in content for p in ["retry", "tenacity", "@retry", "max_retries"]
            )
            has_timeout = any(p in content for p in ["timeout", "time_limit"])

            if not has_retry:
                findings.append({
                    "category": "reliability",
                    "severity": "medium",
                    "title": f"Tool '{name}' missing retry logic",
                    "description": (
                        f"LLM/tool calls in {path} have no retry mechanism."
                    ),
                    "evidence": f"No retry pattern found in {path}",
                    "file_path": path,
                    "source": "static",
                    "metadata": {"tool_name": name},
                })
                recommendations.append({
                    "category": "reliability",
                    "priority": priority,
                    "title": f"Add exponential backoff retry to '{name}'",
                    "description": (
                        f"Wrap calls in {path} with tenacity retry decorator."
                    ),
                    "rationale": (
                        "API calls fail transiently ~2-3% of the time. "
                        "Retry with backoff recovers most failures automatically."
                    ),
                    "current_state": f"No retry logic on {name}",
                    "recommended_change": (
                        "Add @retry(stop=stop_after_attempt(3), "
                        "wait=wait_exponential(multiplier=1, min=1, max=10))"
                    ),
                    "expected_impact": (
                        "Reduces transient failure rate from ~3% to <0.01%"
                    ),
                    "effort_level": "low",
                    "confidence": 0.90,
                    "projected_reliability_gain_percent": 3.0,
                    "file_path": path,
                    "code_hint": (
                        f"from tenacity import retry, stop_after_attempt, wait_exponential\n\n"
                        f"@retry(stop=stop_after_attempt(3), "
                        f"wait=wait_exponential(multiplier=1, min=1, max=10))\n"
                        f"def {name}(...):"
                    ),
                    "metadata": {"tool_name": name},
                })
                patches.append({
                    "patch_type": "add_retry",
                    "file_path": path,
                    "description": f"Add retry decorator to {name}",
                    "before_code": f"def {name}(...):\n    # no retry",
                    "after_code": (
                        f"from tenacity import retry, stop_after_attempt, wait_exponential\n\n"
                        f"@retry(stop=stop_after_attempt(3), wait=wait_exponential())\n"
                        f"def {name}(...):"
                    ),
                    "estimated_lines_changed": 3,
                })
                priority += 1

            if not has_timeout:
                recommendations.append({
                    "category": "reliability",
                    "priority": priority,
                    "title": f"Add timeout to '{name}'",
                    "description": (
                        f"Add explicit timeout to prevent indefinite hangs in {path}."
                    ),
                    "rationale": (
                        "Without timeouts, a single slow API call can block "
                        "the entire agent indefinitely."
                    ),
                    "current_state": f"No timeout on {name}",
                    "recommended_change": (
                        "Add timeout=30.0 to HTTP calls; "
                        "use asyncio.wait_for(coro, timeout=30)"
                    ),
                    "expected_impact": "Caps worst-case latency; prevents agent hangs",
                    "effort_level": "low",
                    "confidence": 0.85,
                    "file_path": path,
                    "code_hint": (
                        f"# Add to {name}:\n"
                        f"# async with asyncio.timeout(30):\n"
                        f"#     result = await call()"
                    ),
                    "metadata": {},
                })
                priority += 1

        projected_gain = min(
            15.0,
            len([r for r in recommendations if r["category"] == "reliability"]) * 2.5,
        )
        return ReliabilityOptimizerResult(
            findings=findings,
            recommendations=recommendations,
            patches=patches,
            projected_reliability_gain_percent=round(projected_gain, 1),
        )
