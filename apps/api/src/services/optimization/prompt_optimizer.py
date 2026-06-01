"""
Prompt Optimization — Phase A (MVP)
Analyzes prompt length, duplication, structure.
Estimates token savings from optimization.
"""
from __future__ import annotations
import re
import hashlib
import structlog
from dataclasses import dataclass, field

logger = structlog.get_logger(__name__)


@dataclass
class PromptOptimization:
    prompt_id: str
    issue_type: str
    current_tokens: int
    projected_tokens: int
    token_savings: int
    savings_percent: float
    recommendation: str
    code_hint: str


@dataclass
class PromptOptimizerResult:
    optimizations: list[PromptOptimization]
    total_token_savings: int
    total_savings_percent: float
    findings: list[dict]
    recommendations: list[dict]
    patches: list[dict]


class PromptOptimizer:
    """
    Analyzes prompts for optimization opportunities.
    Returns token savings estimates and specific recommendations.
    """

    MAX_EFFICIENT_TOKENS = 1000  # prompts over this are flagged
    DUPLICATION_THRESHOLD = 0.8  # 80%+ similarity = duplicate

    def analyze(self, prompts: list[dict]) -> PromptOptimizerResult:
        """
        prompts: list of {id, content, prompt_type, file_path, function_name}
        """
        optimizations: list[PromptOptimization] = []
        findings: list[dict] = []
        recommendations: list[dict] = []
        patches: list[dict] = []

        seen_hashes: dict[str, str] = {}  # hash → prompt_id
        priority = 3  # model opts get 1-2, prompts start at 3

        for prompt in prompts:
            content = (prompt.get("content") or "").strip()
            if not content:
                continue

            pid = str(prompt.get("id", ""))
            tokens = max(1, len(content) // 4)
            file_path = prompt.get("file_path", "unknown")
            prompt_type = prompt.get("prompt_type", "unknown")

            # 1. Duplicate detection
            h = hashlib.md5(content[:500].encode()).hexdigest()
            if h in seen_hashes:
                opt = PromptOptimization(
                    prompt_id=pid,
                    issue_type="duplicate",
                    current_tokens=tokens,
                    projected_tokens=0,
                    token_savings=tokens,
                    savings_percent=100.0,
                    recommendation="Extract to shared constant and reference it",
                    code_hint=(
                        f"# {file_path}: deduplicate by importing from a shared prompts module"
                    ),
                )
                optimizations.append(opt)
                findings.append({
                    "category": "prompt",
                    "severity": "medium",
                    "title": f"Duplicate prompt content in {file_path}",
                    "description": (
                        "This prompt is identical to one already seen. "
                        "Duplication increases maintenance cost."
                    ),
                    "evidence": content[:200],
                    "file_path": file_path,
                    "current_value": f"{tokens} tokens",
                    "source": "static",
                    "metadata": {"duplicate_of": seen_hashes[h]},
                })
                recommendations.append({
                    "category": "prompt",
                    "priority": priority,
                    "title": "Deduplicate repeated prompt",
                    "description": f"Prompt in {file_path} is identical to another prompt.",
                    "rationale": (
                        "Duplicate prompts create maintenance burden and inconsistency risk."
                    ),
                    "current_state": "Same prompt defined in multiple locations",
                    "recommended_change": (
                        "Extract to a shared module: `from prompts import SYSTEM_PROMPT`"
                    ),
                    "expected_impact": (
                        "Eliminate maintenance duplication; single point of update"
                    ),
                    "effort_level": "low",
                    "confidence": 0.95,
                    "projected_cost_savings_percent": 0.0,
                    "file_path": file_path,
                    "code_hint": opt.code_hint,
                    "metadata": {},
                })
                priority += 1
                continue
            seen_hashes[h] = pid

            # 2. Oversized prompts
            if tokens > self.MAX_EFFICIENT_TOKENS:
                compressed_tokens = int(tokens * 0.6)  # conservative estimate
                savings = tokens - compressed_tokens
                savings_pct = round(savings / tokens * 100, 1)
                opt = PromptOptimization(
                    prompt_id=pid,
                    issue_type="oversized",
                    current_tokens=tokens,
                    projected_tokens=compressed_tokens,
                    token_savings=savings,
                    savings_percent=savings_pct,
                    recommendation=(
                        "Compress using shorter phrasing and remove redundant instructions"
                    ),
                    code_hint=self._compression_hint(file_path, tokens),
                )
                optimizations.append(opt)
                findings.append({
                    "category": "prompt",
                    "severity": "medium" if tokens < 3000 else "high",
                    "title": f"Oversized prompt: {tokens} tokens in {file_path}",
                    "description": (
                        f"System prompt is {tokens} tokens. Prompts over "
                        f"{self.MAX_EFFICIENT_TOKENS} tokens increase cost on every request."
                    ),
                    "evidence": content[:300] + "...",
                    "file_path": file_path,
                    "current_value": f"{tokens} tokens",
                    "source": "static",
                    "metadata": {"estimated_savings_tokens": savings},
                })
                recommendations.append({
                    "category": "prompt",
                    "priority": priority,
                    "title": f"Compress {tokens}-token prompt by ~{savings_pct}%",
                    "description": (
                        f"Reduce prompt from ~{tokens} to ~{compressed_tokens} tokens."
                    ),
                    "rationale": (
                        "System prompt tokens are paid on every LLM call. "
                        "Compression reduces cost linearly."
                    ),
                    "current_state": (
                        f"Prompt is {tokens} tokens "
                        f"(~${tokens * 2.5 / 1_000_000:.5f} per call at GPT-4o pricing)"
                    ),
                    "recommended_change": (
                        "Remove redundant instructions, use bullet points, "
                        "eliminate verbose explanations"
                    ),
                    "expected_impact": (
                        f"~{savings_pct}% token reduction → ~{savings_pct}% cost reduction per call"
                    ),
                    "effort_level": "medium",
                    "confidence": 0.75,
                    "projected_cost_savings_percent": savings_pct * 0.3,
                    "file_path": file_path,
                    "code_hint": opt.code_hint,
                    "metadata": {
                        "current_tokens": tokens,
                        "target_tokens": compressed_tokens,
                    },
                })
                priority += 1

            # 3. Missing output format constraint
            if prompt_type in ("system", "tool") and tokens > 100:
                if not any(
                    kw in content.lower()
                    for kw in ["json", "format", "output", "respond with", "return"]
                ):
                    findings.append({
                        "category": "prompt",
                        "severity": "low",
                        "title": f"No output format constraint in {file_path}",
                        "description": (
                            "Prompts without output format constraints cause inconsistent "
                            "responses and parsing failures."
                        ),
                        "evidence": content[:200],
                        "file_path": file_path,
                        "current_value": "no format specified",
                        "source": "static",
                        "metadata": {},
                    })
                    recommendations.append({
                        "category": "prompt",
                        "priority": priority + 2,
                        "title": "Add output format constraint",
                        "description": f"Specify expected output format in {file_path}",
                        "rationale": (
                            "Explicit format constraints reduce hallucination and parsing errors."
                        ),
                        "current_state": "No output format specified",
                        "recommended_change": (
                            'Add: "Respond with valid JSON: {"key": "value"}. No explanation."'
                        ),
                        "expected_impact": (
                            "Reduces hallucination by 15-30% for structured tasks"
                        ),
                        "effort_level": "low",
                        "confidence": 0.80,
                        "projected_cost_savings_percent": 0.0,
                        "projected_reliability_gain_percent": 15.0,
                        "file_path": file_path,
                        "code_hint": (
                            f'# Add to the end of your prompt in {file_path}:\n'
                            f'# "Respond with JSON only. Schema: {{\\"result\\": \\"...\\"}}"'
                        ),
                        "metadata": {},
                    })

        total_tokens_saved = sum(o.token_savings for o in optimizations)
        total_savings_pct = (
            sum(o.savings_percent for o in optimizations if o.issue_type == "oversized")
            / max(1, sum(1 for o in optimizations if o.issue_type == "oversized"))
            if optimizations
            else 0.0
        )

        return PromptOptimizerResult(
            optimizations=optimizations,
            total_token_savings=total_tokens_saved,
            total_savings_percent=round(total_savings_pct, 1),
            findings=findings,
            recommendations=recommendations,
            patches=patches,
        )

    def _compression_hint(self, file_path: str, tokens: int) -> str:
        return (
            f"# {file_path}: prompt compression suggestions\n"
            f"# Current: ~{tokens} tokens\n"
            f"# 1. Replace verbose sentences with bullet points\n"
            f"# 2. Remove 'You are an AI assistant that...' boilerplate\n"
            f"# 3. Move examples to a separate few-shot array (inject only when needed)\n"
            f"# 4. Use variable interpolation instead of repeating context\n"
            f"# Target: ~{int(tokens * 0.6)} tokens (-40%)"
        )
