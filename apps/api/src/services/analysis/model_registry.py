from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ModelSpec:
    name: str
    provider: str  # "openai", "anthropic", "google", "mistral", "meta", "local"
    cost_input_per_1m_tokens: float  # USD
    cost_output_per_1m_tokens: float  # USD
    context_window: int
    max_output_tokens: int
    avg_latency_ms: int  # typical first-token latency
    reasoning_score: float  # 0-1 (MMLU or similar normalized)
    coding_score: float  # 0-1 (HumanEval normalized)
    tool_calling_score: float  # 0-1
    supports_vision: bool
    supports_function_calling: bool
    tier: str  # "frontier", "advanced", "standard", "mini", "local"
    best_for: list[str]  # ["coding", "reasoning", "summarization", "classification", ...]


MODEL_REGISTRY: dict[str, ModelSpec] = {
    # ── OpenAI ────────────────────────────────────────────────────────────────
    "gpt-4o": ModelSpec(
        name="gpt-4o",
        provider="openai",
        cost_input_per_1m_tokens=2.50,
        cost_output_per_1m_tokens=10.00,
        context_window=128000,
        max_output_tokens=16384,
        avg_latency_ms=800,
        reasoning_score=0.88,
        coding_score=0.90,
        tool_calling_score=0.95,
        supports_vision=True,
        supports_function_calling=True,
        tier="advanced",
        best_for=["complex_reasoning", "coding", "tool_use", "multimodal"],
    ),
    "gpt-4o-mini": ModelSpec(
        name="gpt-4o-mini",
        provider="openai",
        cost_input_per_1m_tokens=0.15,
        cost_output_per_1m_tokens=0.60,
        context_window=128000,
        max_output_tokens=16384,
        avg_latency_ms=400,
        reasoning_score=0.82,
        coding_score=0.82,
        tool_calling_score=0.88,
        supports_vision=True,
        supports_function_calling=True,
        tier="mini",
        best_for=["classification", "summarization", "simple_qa", "extraction"],
    ),
    "o1": ModelSpec(
        name="o1",
        provider="openai",
        cost_input_per_1m_tokens=15.00,
        cost_output_per_1m_tokens=60.00,
        context_window=128000,
        max_output_tokens=32768,
        avg_latency_ms=10000,
        reasoning_score=0.97,
        coding_score=0.96,
        tool_calling_score=0.85,
        supports_vision=True,
        supports_function_calling=True,
        tier="frontier",
        best_for=["hard_math", "complex_planning", "scientific_reasoning"],
    ),
    "o3-mini": ModelSpec(
        name="o3-mini",
        provider="openai",
        cost_input_per_1m_tokens=1.10,
        cost_output_per_1m_tokens=4.40,
        context_window=128000,
        max_output_tokens=65536,
        avg_latency_ms=5000,
        reasoning_score=0.93,
        coding_score=0.94,
        tool_calling_score=0.88,
        supports_vision=False,
        supports_function_calling=True,
        tier="advanced",
        best_for=["coding", "math", "reasoning_tasks"],
    ),
    # ── Anthropic ─────────────────────────────────────────────────────────────
    "claude-3-5-sonnet-20241022": ModelSpec(
        name="claude-3-5-sonnet-20241022",
        provider="anthropic",
        cost_input_per_1m_tokens=3.00,
        cost_output_per_1m_tokens=15.00,
        context_window=200000,
        max_output_tokens=8192,
        avg_latency_ms=700,
        reasoning_score=0.90,
        coding_score=0.92,
        tool_calling_score=0.93,
        supports_vision=True,
        supports_function_calling=True,
        tier="advanced",
        best_for=["coding", "analysis", "writing", "tool_use"],
    ),
    "claude-3-5-haiku-20241022": ModelSpec(
        name="claude-3-5-haiku-20241022",
        provider="anthropic",
        cost_input_per_1m_tokens=0.80,
        cost_output_per_1m_tokens=4.00,
        context_window=200000,
        max_output_tokens=8192,
        avg_latency_ms=300,
        reasoning_score=0.82,
        coding_score=0.83,
        tool_calling_score=0.87,
        supports_vision=True,
        supports_function_calling=True,
        tier="mini",
        best_for=["classification", "extraction", "summarization", "fast_responses"],
    ),
    "claude-opus-4": ModelSpec(
        name="claude-opus-4",
        provider="anthropic",
        cost_input_per_1m_tokens=15.00,
        cost_output_per_1m_tokens=75.00,
        context_window=200000,
        max_output_tokens=32000,
        avg_latency_ms=2000,
        reasoning_score=0.96,
        coding_score=0.95,
        tool_calling_score=0.96,
        supports_vision=True,
        supports_function_calling=True,
        tier="frontier",
        best_for=["hard_reasoning", "complex_coding", "deep_analysis"],
    ),
    # ── Google ────────────────────────────────────────────────────────────────
    "gemini-2.0-flash": ModelSpec(
        name="gemini-2.0-flash",
        provider="google",
        cost_input_per_1m_tokens=0.10,
        cost_output_per_1m_tokens=0.40,
        context_window=1048576,
        max_output_tokens=8192,
        avg_latency_ms=250,
        reasoning_score=0.84,
        coding_score=0.82,
        tool_calling_score=0.88,
        supports_vision=True,
        supports_function_calling=True,
        tier="mini",
        best_for=["high_volume", "summarization", "classification", "low_latency"],
    ),
    "gemini-2.0-pro": ModelSpec(
        name="gemini-2.0-pro",
        provider="google",
        cost_input_per_1m_tokens=1.25,
        cost_output_per_1m_tokens=10.00,
        context_window=1048576,
        max_output_tokens=8192,
        avg_latency_ms=600,
        reasoning_score=0.89,
        coding_score=0.87,
        tool_calling_score=0.90,
        supports_vision=True,
        supports_function_calling=True,
        tier="advanced",
        best_for=["long_context", "multimodal", "reasoning"],
    ),
    # ── Mistral ───────────────────────────────────────────────────────────────
    "mistral-large-latest": ModelSpec(
        name="mistral-large-latest",
        provider="mistral",
        cost_input_per_1m_tokens=2.00,
        cost_output_per_1m_tokens=6.00,
        context_window=128000,
        max_output_tokens=8192,
        avg_latency_ms=600,
        reasoning_score=0.84,
        coding_score=0.85,
        tool_calling_score=0.88,
        supports_vision=False,
        supports_function_calling=True,
        tier="advanced",
        best_for=["coding", "reasoning", "multilingual"],
    ),
    "mistral-small-latest": ModelSpec(
        name="mistral-small-latest",
        provider="mistral",
        cost_input_per_1m_tokens=0.10,
        cost_output_per_1m_tokens=0.30,
        context_window=32000,
        max_output_tokens=8192,
        avg_latency_ms=200,
        reasoning_score=0.76,
        coding_score=0.76,
        tool_calling_score=0.80,
        supports_vision=False,
        supports_function_calling=True,
        tier="mini",
        best_for=["classification", "simple_qa", "cost_sensitive"],
    ),
}

# Aliases / common variant names → canonical registry key
MODEL_ALIASES: dict[str, str] = {
    "gpt-4o-2024-11-20": "gpt-4o",
    "gpt-4o-2024-08-06": "gpt-4o",
    "gpt-4-turbo": "gpt-4o",
    "claude-3-5-sonnet": "claude-3-5-sonnet-20241022",
    "claude-sonnet-4": "claude-3-5-sonnet-20241022",
    "claude-haiku": "claude-3-5-haiku-20241022",
    "gemini-flash": "gemini-2.0-flash",
    "gemini-pro": "gemini-2.0-pro",
}

# Task types suitable for cost-optimised tiers
_TASK_SUITABLE_TIERS: dict[str, list[str]] = {
    "classification": ["mini"],
    "summarization": ["mini", "standard"],
    "simple_qa": ["mini"],
    "extraction": ["mini", "standard"],
    "routing": ["mini"],
    "general": ["mini", "standard", "advanced"],
    "coding": ["advanced"],
    "complex_reasoning": ["advanced", "frontier"],
}


def get_model_spec(model_name: str) -> ModelSpec | None:
    """Return a ModelSpec for a model name, resolving aliases. Returns None if unknown."""
    canonical = MODEL_ALIASES.get(model_name.lower(), model_name.lower())
    return MODEL_REGISTRY.get(canonical) or MODEL_REGISTRY.get(model_name)


def find_cheaper_alternative(model_name: str, task_type: str = "general") -> ModelSpec | None:
    """
    Find the cheapest model suitable for *task_type* that costs less than the
    current model. Prefers the same provider; falls back cross-provider if needed.
    Returns None when no cheaper suitable alternative exists.
    """
    current = get_model_spec(model_name)
    if not current:
        return None

    acceptable_tiers = _TASK_SUITABLE_TIERS.get(task_type, ["mini", "standard", "advanced"])

    # Same-provider candidates first
    candidates = [
        spec for spec in MODEL_REGISTRY.values()
        if spec.tier in acceptable_tiers
        and spec.cost_input_per_1m_tokens < current.cost_input_per_1m_tokens
        and spec.provider == current.provider
    ]

    # Widen to cross-provider if no same-provider option
    if not candidates:
        candidates = [
            spec for spec in MODEL_REGISTRY.values()
            if spec.tier in acceptable_tiers
            and spec.cost_input_per_1m_tokens < current.cost_input_per_1m_tokens
        ]

    return min(candidates, key=lambda s: s.cost_input_per_1m_tokens) if candidates else None
