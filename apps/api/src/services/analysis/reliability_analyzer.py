from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# ── Pattern groups ────────────────────────────────────────────────────────────

_LLM_CALL_INDICATORS: list[str] = [
    "openai", "anthropic", "llm", "chat.complete",
    "client.messages", "client.chat", "model.invoke",
    "generate(", "predict(",
]

_RETRY_INDICATORS: list[str] = [
    "retry", "tenacity", "max_retries", "@retry",
    "retry_count", "for attempt", "while retries",
]

_FALLBACK_INDICATORS: list[str] = [
    "fallback", "except ", "on_error", "default_response",
    "graceful", "on_failure", "except Exception",
]

_AGENT_CALL_INDICATORS: list[str] = [
    "llm", "agent.run", "agent.invoke", ".run(", ".invoke(",
]


# ── Result type ───────────────────────────────────────────────────────────────


@dataclass
class ReliabilityAnalysisResult:
    missing_retries: list[str]
    missing_timeouts: list[str]
    missing_fallbacks: list[str]
    single_points_of_failure: list[str]
    unprotected_tool_calls: list[str]
    missing_input_validation: list[str]
    reliability_score: float  # 0-100
    findings: list[dict[str, Any]]


# ── Analyzer ──────────────────────────────────────────────────────────────────


class ReliabilityAnalyzer:
    """
    Static reliability analysis of agent code.

    Checks performed (no LLM calls):
      - LLM calls without retry logic
      - Critical paths without fallback behaviour
      - Single-agent architectures with no redundancy
    """

    def analyze(
        self,
        tools: list[dict[str, Any]],
        agents: list[dict[str, Any]],
        file_contents: dict[str, str],
    ) -> ReliabilityAnalysisResult:
        """
        Args:
            tools:         list of tool dicts (id, name, file_path, …)
            agents:        list of agent dicts (name, properties)
            file_contents: {path: content_string}
        """
        findings: list[dict[str, Any]] = []
        missing_retries: list[str] = []
        missing_timeouts: list[str] = []
        missing_fallbacks: list[str] = []
        spof: list[str] = []

        # ── Per-file checks ───────────────────────────────────────────────────
        for path, content in file_contents.items():
            content_lower = content.lower()

            has_llm_call = any(ind in content_lower for ind in _LLM_CALL_INDICATORS)
            has_retry = any(ind in content_lower for ind in _RETRY_INDICATORS)
            has_fallback = any(ind in content_lower for ind in _FALLBACK_INDICATORS)
            has_critical_call = any(
                ind in content_lower for ind in _AGENT_CALL_INDICATORS
            )

            if has_llm_call and not has_retry:
                missing_retries.append(path)
                findings.append(
                    {
                        "category": "reliability",
                        "severity": "medium",
                        "title": f"LLM call without retry in {path}",
                        "description": (
                            "LLM API calls without retry logic fail on transient errors "
                            "(rate limits, timeouts). LLM APIs have ~1–3% transient error rates."
                        ),
                        "recommendation": (
                            "Wrap LLM calls with exponential backoff retry "
                            "(e.g., tenacity @retry with stop_after_attempt(3) "
                            "and wait_exponential())."
                        ),
                        "expected_improvement": "Reduces failure rate from ~3% to <0.01%",
                        "file_path": path,
                    }
                )

            if has_critical_call and not has_fallback:
                missing_fallbacks.append(path)
                findings.append(
                    {
                        "category": "reliability",
                        "severity": "low",
                        "title": f"No fallback behaviour in {path}",
                        "description": (
                            "Agent or LLM call has no explicit fallback when the primary "
                            "path fails — exceptions will propagate to the user."
                        ),
                        "recommendation": (
                            "Add graceful degradation: return a default response or "
                            "partial result instead of raising unhandled exceptions."
                        ),
                        "expected_improvement": "Improves user experience during partial failures",
                        "file_path": path,
                    }
                )

        # ── Architecture checks ───────────────────────────────────────────────
        if len(agents) == 1:
            agent_name: str = agents[0].get("name") or "main_agent"
            spof.append(agent_name)
            findings.append(
                {
                    "category": "reliability",
                    "severity": "low",
                    "title": "Single-agent architecture — no redundancy",
                    "description": (
                        f"Only one agent ({agent_name}) handles all tasks. "
                        "Any failure in this agent halts the entire system."
                    ),
                    "recommendation": (
                        "For production workloads, consider a supervisor agent "
                        "or a hot-standby fallback agent for critical paths."
                    ),
                    "expected_improvement": "Increases availability for critical use cases",
                }
            )

        # ── Score ─────────────────────────────────────────────────────────────
        penalty = len(findings) * 8
        reliability_score = max(0.0, 100.0 - penalty)

        logger.debug(
            "Reliability analysis complete",
            files_checked=len(file_contents),
            findings=len(findings),
            reliability_score=reliability_score,
        )

        return ReliabilityAnalysisResult(
            missing_retries=missing_retries,
            missing_timeouts=missing_timeouts,  # populated by ToolAnalyzer; empty here
            missing_fallbacks=missing_fallbacks,
            single_points_of_failure=spof,
            unprotected_tool_calls=[],  # reserved: requires call-graph analysis
            missing_input_validation=[],  # reserved: requires schema inspection
            reliability_score=reliability_score,
            findings=findings,
        )
