"""
Security Optimization
Recommends hardening for injection risks, secret exposure, unsafe tools.
"""
from __future__ import annotations
import re
import structlog
from dataclasses import dataclass

logger = structlog.get_logger(__name__)


@dataclass
class SecurityOptimizerResult:
    findings: list[dict]
    recommendations: list[dict]
    patches: list[dict]
    projected_security_gain_percent: float


class SecurityOptimizer:
    UNSAFE_PATTERNS = [
        (r"subprocess\.(run|call|Popen)", "arbitrary subprocess execution"),
        (r"\beval\(", "dynamic code evaluation"),
        (r"\bexec\(", "dynamic code execution"),
        (r"os\.system\(", "OS command execution"),
    ]

    def analyze(
        self,
        prompts: list[dict],
        tools: list[dict],
        file_contents: dict[str, str],
        security_score: float | None,
    ) -> SecurityOptimizerResult:
        findings: list[dict] = []
        recommendations: list[dict] = []
        patches: list[dict] = []
        priority = 1

        # Scan for unsafe patterns in tool files
        for path, content in file_contents.items():
            for pattern, description in self.UNSAFE_PATTERNS:
                match = re.search(pattern, content)
                if match:
                    findings.append({
                        "category": "security",
                        "severity": "critical",
                        "title": f"Unsafe pattern in {path}: {description}",
                        "description": (
                            f"Found '{description}' which enables arbitrary "
                            "code/command execution."
                        ),
                        "evidence": match.group()[:100],
                        "file_path": path,
                        "source": "static",
                        "metadata": {"pattern": pattern},
                    })
                    recommendations.append({
                        "category": "security",
                        "priority": priority,
                        "title": f"Remove {description} from {path}",
                        "description": (
                            "Replace dynamic execution with explicit, typed tool functions."
                        ),
                        "rationale": (
                            "Arbitrary code execution enables agent privilege escalation attacks."
                        ),
                        "current_state": f"Uses {description}",
                        "recommended_change": (
                            "Replace with explicit tool functions with validated, typed inputs"
                        ),
                        "expected_impact": "Eliminates code execution attack surface",
                        "effort_level": "high",
                        "confidence": 0.95,
                        "projected_reliability_gain_percent": 0.0,
                        "file_path": path,
                        "code_hint": (
                            f"# Replace {pattern} with explicit function:\n"
                            f"# def do_specific_thing(param: str) -> str:\n"
                            f"#     return specific_safe_operation(param)"
                        ),
                        "metadata": {},
                    })
                    priority += 1

        # Check prompts for injection vulnerability
        for p in prompts:
            content = p.get("content", "")
            if "{" in content and any(
                kw in content for kw in ["{user", "{input", "{query", "{message"]
            ):
                path = p.get("file_path", "unknown")
                findings.append({
                    "category": "security",
                    "severity": "high",
                    "title": f"Prompt injection risk in {path}",
                    "description": (
                        "System prompt directly interpolates user-controlled values."
                    ),
                    "evidence": content[:200],
                    "file_path": path,
                    "source": "static",
                    "metadata": {},
                })
                recommendations.append({
                    "category": "security",
                    "priority": priority,
                    "title": "Separate user input from system prompt",
                    "description": (
                        f"In {path}, move user content to the human message, "
                        "not the system prompt."
                    ),
                    "rationale": (
                        "Prompt injection via system prompt allows full instruction override."
                    ),
                    "current_state": (
                        "User input embedded in system prompt via string interpolation"
                    ),
                    "recommended_change": (
                        'Use separate message roles: system="fixed instructions", '
                        'human=f"{user_input}"'
                    ),
                    "expected_impact": (
                        "Eliminates prompt injection attack surface via system prompt"
                    ),
                    "effort_level": "low",
                    "confidence": 0.90,
                    "file_path": path,
                    "code_hint": (
                        '# Before: system_prompt = f"You help users. User said: {user_input}"\n'
                        "# After:\n"
                        "# messages = [\n"
                        '#   {"role": "system", "content": "You help users."},\n'
                        '#   {"role": "user", "content": user_input}\n'
                        "# ]"
                    ),
                    "metadata": {},
                })
                priority += 1

        gain = min(30.0, len(findings) * 5.0)
        return SecurityOptimizerResult(
            findings=findings,
            recommendations=recommendations,
            patches=patches,
            projected_security_gain_percent=round(gain, 1),
        )
