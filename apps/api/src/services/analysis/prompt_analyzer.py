from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# ── Injection / manipulation patterns ────────────────────────────────────────

INJECTION_PATTERNS: list[str] = [
    r"ignore (previous|above|prior) instructions",
    r"disregard (your|all) (previous|prior) instructions",
    r"you are now",
    r"new persona",
    r"jailbreak",
    r"pretend you are",
    r"\{user_input\}",  # unescaped user input literal in system prompt
]

# ── Dataclasses ───────────────────────────────────────────────────────────────


@dataclass
class PromptFinding:
    prompt_id: str
    issue_type: str
    severity: str
    description: str
    evidence: str
    recommendation: str


@dataclass
class PromptAnalysisResult:
    total_prompts: int
    avg_length_tokens: float
    max_length_tokens: int
    duplicate_count: int
    injection_risk_count: int
    conflicting_instructions_count: int
    missing_constraints_count: int
    health_score: float  # 0-100
    findings: list[PromptFinding]
    findings_json: list[dict[str, Any]]


# ── Analyzer ──────────────────────────────────────────────────────────────────


class PromptAnalyzer:
    """
    Static analysis of prompts extracted from a repository.

    Checks performed (no LLM calls):
      - Duplicate content
      - Prompt injection patterns
      - Missing output-format constraints in system prompts
      - Excessively long prompts (>4000 tokens)
    """

    # Approximate chars-per-token ratio for token estimation
    _CHARS_PER_TOKEN = 4

    def analyze(self, prompts: list[dict[str, Any]]) -> PromptAnalysisResult:
        """
        Statically analyse a list of prompt dicts.

        Each dict is expected to have:
          id, content, prompt_type, file_path, function_name  (all optional-safe)
        """
        if not prompts:
            return PromptAnalysisResult(
                total_prompts=0,
                avg_length_tokens=0.0,
                max_length_tokens=0,
                duplicate_count=0,
                injection_risk_count=0,
                conflicting_instructions_count=0,
                missing_constraints_count=0,
                health_score=100.0,
                findings=[],
                findings_json=[],
            )

        findings: list[PromptFinding] = []
        lengths: list[int] = []
        seen_hashes: set[str] = set()

        for p in prompts:
            content: str = (p.get("content") or "").strip()
            pid: str = str(p.get("id", ""))
            prompt_type: str = p.get("prompt_type") or ""

            # ── Token length ──────────────────────────────────────────────────
            tokens = max(1, len(content) // self._CHARS_PER_TOKEN)
            lengths.append(tokens)

            # ── Deduplication ─────────────────────────────────────────────────
            content_hash = hashlib.md5(content.encode()).hexdigest()
            if content_hash in seen_hashes:
                findings.append(
                    PromptFinding(
                        prompt_id=pid,
                        issue_type="duplicate_prompt",
                        severity="medium",
                        description="Duplicate prompt content detected",
                        evidence=content[:200],
                        recommendation=(
                            "Consolidate duplicate prompts into a shared constant or "
                            "template to improve maintainability and reduce divergence risk."
                        ),
                    )
                )
            seen_hashes.add(content_hash)

            # ── Injection risk ────────────────────────────────────────────────
            for pattern in INJECTION_PATTERNS:
                if re.search(pattern, content.lower()):
                    findings.append(
                        PromptFinding(
                            prompt_id=pid,
                            issue_type="injection_risk",
                            severity="high",
                            description=(
                                f"Potential prompt injection vulnerability: "
                                f"pattern '{pattern}' found in prompt"
                            ),
                            evidence=content[:300],
                            recommendation=(
                                "Add input sanitization, use structured output, and never "
                                "embed raw user input directly in system prompts."
                            ),
                        )
                    )
                    break  # one injection finding per prompt is enough

            # ── Missing output-format constraint ──────────────────────────────
            if prompt_type in ("system", "tool") and len(content) > 100:
                has_format = any(
                    kw in content.lower()
                    for kw in ["json", "format", "schema", "output", "respond with"]
                )
                if not has_format:
                    findings.append(
                        PromptFinding(
                            prompt_id=pid,
                            issue_type="missing_output_format",
                            severity="low",
                            description="System prompt does not specify an output format",
                            evidence=content[:200],
                            recommendation=(
                                "Specify the expected output format explicitly "
                                "(e.g., 'Respond with JSON: {\"key\": \"value\"}') "
                                "to reduce hallucinations and improve downstream parsing."
                            ),
                        )
                    )

            # ── Excessive length ──────────────────────────────────────────────
            if tokens > 4000:
                findings.append(
                    PromptFinding(
                        prompt_id=pid,
                        issue_type="excessive_length",
                        severity="medium",
                        description=(
                            f"Prompt is ~{tokens:,} tokens — very long prompts "
                            "increase cost and can degrade model attention."
                        ),
                        evidence=f"First 200 chars: {content[:200]}",
                        recommendation=(
                            "Break into smaller, focused prompts. Use retrieval to inject "
                            "only relevant context rather than stuffing everything into the "
                            "system prompt."
                        ),
                    )
                )

        # ── Health score ──────────────────────────────────────────────────────
        deductions = (
            sum(20.0 for f in findings if f.severity == "critical")
            + sum(10.0 for f in findings if f.severity == "high")
            + sum(5.0 for f in findings if f.severity == "medium")
            + sum(2.0 for f in findings if f.severity == "low")
        )
        health_score = max(0.0, 100.0 - deductions)

        injection_count = sum(1 for f in findings if f.issue_type == "injection_risk")
        duplicate_count = sum(1 for f in findings if f.issue_type == "duplicate_prompt")
        missing_count = sum(1 for f in findings if "missing" in f.issue_type)

        findings_json: list[dict[str, Any]] = [
            {
                "prompt_id": f.prompt_id,
                "issue_type": f.issue_type,
                "severity": f.severity,
                "description": f.description,
                "evidence": f.evidence,
                "recommendation": f.recommendation,
            }
            for f in findings
        ]

        logger.debug(
            "Prompt analysis complete",
            total=len(prompts),
            findings=len(findings),
            health_score=health_score,
        )

        return PromptAnalysisResult(
            total_prompts=len(prompts),
            avg_length_tokens=sum(lengths) / len(lengths),
            max_length_tokens=max(lengths),
            duplicate_count=duplicate_count,
            injection_risk_count=injection_count,
            conflicting_instructions_count=0,  # reserved for future semantic analysis
            missing_constraints_count=missing_count,
            health_score=health_score,
            findings=findings,
            findings_json=findings_json,
        )
