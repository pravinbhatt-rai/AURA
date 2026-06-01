from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# ── Sensitive-data patterns in prompts ───────────────────────────────────────

_SENSITIVE_PATTERNS: dict[str, list[str]] = {
    "api_key_in_prompt": [
        r"api[_-]?key\s*[:=]\s*['\"][a-zA-Z0-9_\-]{8,}['\"]",
    ],
    "secret_in_prompt": [
        r"secret\s*[:=]\s*['\"][a-zA-Z0-9_\-]{8,}['\"]",
    ],
    "password_in_prompt": [
        r"password\s*[:=]\s*['\"][^'\"]{4,}['\"]",
    ],
    "hardcoded_token": [
        r"sk-[a-zA-Z0-9]{20,}",
        r"Bearer\s+[a-zA-Z0-9]{20,}",
        r"ghp_[a-zA-Z0-9]{36}",  # GitHub PAT
        r"xoxb-[a-zA-Z0-9\-]{50,}",  # Slack bot token
    ],
    "user_data_in_system_prompt": [
        r"\{user_",
        r"\{customer_",
        r"\{email\}",
        r"\{phone\}",
        r"\{ssn\}",
        r"\{address\}",
    ],
}

# ── Unsafe code-execution patterns in tool files ──────────────────────────────

_UNSAFE_TOOL_PATTERNS: list[str] = [
    r"subprocess\.(run|call|Popen|check_output|check_call)\s*\(",
    r"os\.system\s*\(",
    r"\beval\s*\(",
    r"\bexec\s*\(",
    r"__import__\s*\(",
    r"importlib\.import_module\s*\(",
    r"ctypes\.",
]

# Template-interpolation indicators that expose user input in system prompts
_USER_INPUT_TEMPLATE_INDICATORS: list[str] = [
    "{user",
    "{input",
    "{query",
    "{message",
    "{request",
    "${user",
    "%(user",
]


# ── Result type ───────────────────────────────────────────────────────────────


@dataclass
class SecurityAnalysisResult:
    injection_risks: list[dict[str, Any]]
    api_key_exposure_risks: list[dict[str, Any]]
    unsafe_tool_access: list[dict[str, Any]]
    sensitive_data_in_prompts: list[dict[str, Any]]
    privilege_escalation_risks: list[dict[str, Any]]
    overall_risk_level: str  # "low", "medium", "high", "critical"
    findings: list[dict[str, Any]]


# ── Analyzer ──────────────────────────────────────────────────────────────────


class SecurityAnalyzer:
    """
    Static security analysis of prompts and tool files.

    Checks performed (no LLM calls):
      - Hardcoded secrets / tokens in prompts
      - User-controlled input interpolated directly into system prompts
      - Dynamic code execution in tool implementations (subprocess, eval, exec, …)
    """

    def analyze(
        self,
        prompts: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        file_contents: dict[str, str],
    ) -> SecurityAnalysisResult:
        """
        Args:
            prompts: list of dicts with keys: id, content, file_path, prompt_type
            tools:   list of dicts with keys: id, name, file_path
            file_contents: {path: content} for all scanned files
        """
        injection_risks: list[dict[str, Any]] = []
        api_key_risks: list[dict[str, Any]] = []
        unsafe_tools: list[dict[str, Any]] = []
        sensitive_data: list[dict[str, Any]] = []
        findings: list[dict[str, Any]] = []

        # ── Prompt checks ─────────────────────────────────────────────────────
        for prompt in prompts:
            content: str = prompt.get("content") or ""
            path: str = prompt.get("file_path") or "unknown"

            # Sensitive data patterns
            for risk_type, patterns in _SENSITIVE_PATTERNS.items():
                for pattern in patterns:
                    if re.search(pattern, content, re.IGNORECASE):
                        sensitive_data.append(
                            {"file_path": path, "risk_type": risk_type}
                        )
                        if risk_type == "hardcoded_token":
                            api_key_risks.append(
                                {"file_path": path, "risk_type": risk_type}
                            )
                        severity = (
                            "critical"
                            if risk_type == "hardcoded_token"
                            else "high"
                        )
                        findings.append(
                            {
                                "category": "security",
                                "severity": severity,
                                "title": (
                                    f"Sensitive data in prompt: {risk_type.replace('_', ' ')}"
                                ),
                                "description": (
                                    f"Potential {risk_type.replace('_', ' ')} "
                                    f"found in prompt at {path}"
                                ),
                                "recommendation": (
                                    "Use environment variables for secrets. Never hardcode "
                                    "API keys, tokens, or PII in prompts or source files."
                                ),
                                "expected_improvement": "Eliminates credential leakage risk",
                                "file_path": path,
                            }
                        )
                        break  # one finding per risk_type per prompt

            # Prompt injection: user-controlled input in system prompt
            if "{" in content and any(
                indicator in content.lower()
                for indicator in _USER_INPUT_TEMPLATE_INDICATORS
            ):
                injection_risks.append(
                    {
                        "file_path": path,
                        "pattern": "unescaped user-controlled input in template",
                    }
                )
                findings.append(
                    {
                        "category": "security",
                        "severity": "high",
                        "title": "Prompt injection risk: user input in system prompt",
                        "description": (
                            f"System prompt at {path} directly interpolates "
                            "user-controlled values, enabling prompt injection attacks."
                        ),
                        "recommendation": (
                            "Separate user input from system prompts. "
                            "Validate and sanitize all user-supplied values. "
                            "Prefer structured tool calls over string interpolation."
                        ),
                        "expected_improvement": "Eliminates prompt injection attack surface",
                        "file_path": path,
                    }
                )

        # ── Tool / file checks ────────────────────────────────────────────────
        for fpath, content in file_contents.items():
            for pattern in _UNSAFE_TOOL_PATTERNS:
                if re.search(pattern, content):
                    unsafe_tools.append({"file_path": fpath, "pattern": pattern})
                    findings.append(
                        {
                            "category": "security",
                            "severity": "critical",
                            "title": f"Unsafe code execution in {fpath}",
                            "description": (
                                f"Pattern '{pattern}' found in {fpath} allows arbitrary "
                                "code execution — high privilege escalation risk."
                            ),
                            "recommendation": (
                                "Remove dynamic code execution. "
                                "Use explicit, typed tool functions with validated inputs. "
                                "If shell commands are required, use an allowlist approach."
                            ),
                            "expected_improvement": (
                                "Eliminates arbitrary code execution attack surface"
                            ),
                            "file_path": fpath,
                        }
                    )
                    break  # one finding per file for unsafe execution

        # ── Overall risk level ────────────────────────────────────────────────
        critical_count = sum(1 for f in findings if f.get("severity") == "critical")
        high_count = sum(1 for f in findings if f.get("severity") == "high")

        if critical_count > 0:
            risk_level = "critical"
        elif high_count > 2:
            risk_level = "high"
        elif high_count > 0 or len(findings) > 5:
            risk_level = "medium"
        elif findings:
            risk_level = "low"
        else:
            risk_level = "low"

        logger.debug(
            "Security analysis complete",
            findings=len(findings),
            risk_level=risk_level,
            injection_risks=len(injection_risks),
            unsafe_tools=len(unsafe_tools),
        )

        return SecurityAnalysisResult(
            injection_risks=injection_risks,
            api_key_exposure_risks=api_key_risks,
            unsafe_tool_access=unsafe_tools,
            sensitive_data_in_prompts=sensitive_data,
            privilege_escalation_risks=[],  # reserved: requires taint analysis
            overall_risk_level=risk_level,
            findings=findings,
        )
