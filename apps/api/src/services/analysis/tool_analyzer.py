from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# ── Detection patterns ────────────────────────────────────────────────────────

_RETRY_PATTERNS: list[str] = [
    r"@retry\b",
    r"\btenacity\b",
    r"\bbackoff\b",
    r"\bmax_retries\b",
    r"\bretry_count\b",
    r"\bRetry\b",
    r"for\s+attempt",
    r"while\s+retries",
]

_TIMEOUT_PATTERNS: list[str] = [
    r"\btimeout\s*=",
    r"\btimeout\s*:",
    r"\btime_limit\b",
    r"\bmax_duration\b",
    r"asyncio\.wait_for\b",
    r"signal\.alarm\b",
    r"\.timeout\(",
]

_ERROR_HANDLING_PATTERNS: list[str] = [
    r"\btry\s*:",
    r"except\s+\w",
    r"\.on_error\b",
    r"\bfallback\b",
    r"on_failure",
]

# ── Result type ───────────────────────────────────────────────────────────────


@dataclass
class ToolAnalysisResult:
    total_tools: int
    unused_tools: list[dict[str, Any]]
    duplicate_tools: list[dict[str, Any]]
    missing_retry: list[str]
    missing_timeout: list[str]
    missing_error_handling: list[str]
    external_api_calls: list[str]
    findings: list[dict[str, Any]]


# ── Analyzer ──────────────────────────────────────────────────────────────────


class ToolAnalyzer:
    """
    Static analysis of tools extracted from a repository.

    Checks per tool (no LLM calls):
      - Missing retry logic
      - Missing timeout handling

    Error-handling absence is tracked but not raised as a finding by default
    (too noisy — many tools use caller-level error handling).
    """

    def analyze(
        self,
        tools: list[dict[str, Any]],
        parsed_file_contents: dict[str, str],
    ) -> ToolAnalysisResult:
        """
        Analyse tools for reliability patterns.

        Args:
            tools: list of dicts with keys:
                   id, name, tool_type, description, file_path, line_number, framework
            parsed_file_contents: {relative_path: file_content_string}
        """
        if not tools:
            return ToolAnalysisResult(
                total_tools=0,
                unused_tools=[],
                duplicate_tools=[],
                missing_retry=[],
                missing_timeout=[],
                missing_error_handling=[],
                external_api_calls=[],
                findings=[],
            )

        missing_retry: list[str] = []
        missing_timeout: list[str] = []
        missing_error_handling: list[str] = []
        findings: list[dict[str, Any]] = []

        for tool in tools:
            name: str = tool.get("name") or "unknown_tool"
            path: str = tool.get("file_path") or ""
            content: str = parsed_file_contents.get(path, "")

            has_retry = any(re.search(p, content) for p in _RETRY_PATTERNS)
            has_timeout = any(re.search(p, content) for p in _TIMEOUT_PATTERNS)
            has_error = any(re.search(p, content) for p in _ERROR_HANDLING_PATTERNS)

            if not has_retry:
                missing_retry.append(name)
                findings.append(
                    {
                        "category": "reliability",
                        "severity": "medium",
                        "title": f"Tool '{name}' missing retry logic",
                        "description": (
                            f"Tool at {path or '<unknown>'} has no retry mechanism. "
                            "External calls without retries cause silent failures on "
                            "transient errors (rate limits, network blips)."
                        ),
                        "recommendation": (
                            "Add retry with exponential backoff using tenacity: "
                            "@retry(stop=stop_after_attempt(3), "
                            "wait=wait_exponential(multiplier=1, min=1, max=10))"
                        ),
                        "expected_improvement": "Reduces transient failure rate by ~90%",
                        "file_path": path or None,
                    }
                )

            if not has_timeout:
                missing_timeout.append(name)
                findings.append(
                    {
                        "category": "reliability",
                        "severity": "medium",
                        "title": f"Tool '{name}' missing timeout",
                        "description": (
                            f"Tool at {path or '<unknown>'} has no explicit timeout. "
                            "This can cause the agent to hang indefinitely on slow "
                            "or unresponsive external services."
                        ),
                        "recommendation": (
                            "Add explicit timeout: "
                            "httpx.get(url, timeout=30.0) "
                            "or asyncio.wait_for(coro, timeout=30.0)"
                        ),
                        "expected_improvement": "Prevents infinite hangs, improves reliability",
                        "file_path": path or None,
                    }
                )

            if not has_error:
                missing_error_handling.append(name)
                # Not raised as a finding — error handling is often at the caller level

        logger.debug(
            "Tool analysis complete",
            total=len(tools),
            missing_retry=len(missing_retry),
            missing_timeout=len(missing_timeout),
            findings=len(findings),
        )

        return ToolAnalysisResult(
            total_tools=len(tools),
            unused_tools=[],  # reserved: requires call-graph analysis
            duplicate_tools=[],  # reserved: requires semantic deduplication
            missing_retry=missing_retry,
            missing_timeout=missing_timeout,
            missing_error_handling=missing_error_handling,
            external_api_calls=[],  # reserved: requires import / URL pattern scanning
            findings=findings,
        )
