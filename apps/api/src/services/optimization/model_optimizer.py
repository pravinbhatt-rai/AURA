"""
Model Optimization — Phase A (MVP)
Analyzes model usage vs task type, recommends cheaper/faster alternatives.
Uses MODEL_REGISTRY from analysis engine.
"""
from __future__ import annotations
import structlog
from dataclasses import dataclass, field
from src.services.analysis.model_registry import get_model_spec, find_cheaper_alternative

logger = structlog.get_logger(__name__)

TASK_INFERENCE = {
    # function_name_keywords → task_type
    "classify": "classification",
    "label": "classification",
    "route": "classification",
    "categorize": "classification",
    "summarize": "summarization",
    "summary": "summarization",
    "brief": "summarization",
    "extract": "extraction",
    "parse": "extraction",
    "search": "simple_qa",
    "answer": "simple_qa",
    "code": "coding",
    "generate_code": "coding",
    "reason": "complex_reasoning",
    "plan": "complex_reasoning",
    "analyze": "complex_reasoning",
}

TASK_SUITABLE_FOR_MINI = {"classification", "summarization", "extraction", "simple_qa", "routing"}


@dataclass
class ModelOptimization:
    current_model: str
    recommended_model: str
    task_type: str
    file_path: str
    function_name: str
    current_cost_per_1m: float
    recommended_cost_per_1m: float
    savings_percent: float
    confidence: float
    rationale: str
    code_hint: str


@dataclass
class ModelOptimizerResult:
    optimizations: list[ModelOptimization]
    total_projected_savings_percent: float
    findings: list[dict]
    recommendations: list[dict]
    patches: list[dict]


class ModelOptimizer:
    """
    Analyzes model usage patterns and recommends cheaper alternatives.
    Only recommends downgrades when the task type clearly does NOT require frontier capabilities.
    """

    def analyze(self, model_usages: list[dict]) -> ModelOptimizerResult:
        """
        model_usages: list of dicts from repo_repo.get_models():
          {model_identifier, provider, usage_count, function_name, file_path}
        """
        optimizations: list[ModelOptimization] = []
        findings: list[dict] = []
        recommendations: list[dict] = []
        patches: list[dict] = []

        for usage in model_usages:
            model_name = usage.get("model_identifier", "")
            if not model_name:
                continue

            current_spec = get_model_spec(model_name)
            if not current_spec:
                continue

            fn_name = (usage.get("function_name") or "").lower()
            task_type = self._infer_task(fn_name)

            if task_type not in TASK_SUITABLE_FOR_MINI:
                continue  # don't recommend downgrade for complex tasks

            if current_spec.tier not in ("frontier", "advanced"):
                continue  # already using an efficient model

            alt = find_cheaper_alternative(model_name, task_type)
            if not alt:
                continue

            savings = max(
                0,
                (current_spec.cost_input_per_1m_tokens - alt.cost_input_per_1m_tokens)
                / current_spec.cost_input_per_1m_tokens
                * 100,
            )
            if savings < 40:
                continue  # not worth recommending for < 40% savings

            file_path = usage.get("file_path", "unknown")
            opt = ModelOptimization(
                current_model=model_name,
                recommended_model=alt.name,
                task_type=task_type,
                file_path=file_path,
                function_name=usage.get("function_name", ""),
                current_cost_per_1m=current_spec.cost_input_per_1m_tokens,
                recommended_cost_per_1m=alt.cost_input_per_1m_tokens,
                savings_percent=round(savings, 1),
                confidence=0.85,
                rationale=(
                    f"'{fn_name}' is a {task_type} task that does not require "
                    f"{current_spec.tier}-tier capabilities. "
                    f"{alt.name} achieves comparable quality at {round(savings)}% lower cost."
                ),
                code_hint=self._build_code_hint(model_name, alt.name, file_path),
            )
            optimizations.append(opt)

            findings.append({
                "category": "model",
                "severity": "high" if savings > 70 else "medium",
                "title": f"Overpowered model: {model_name} for {task_type}",
                "description": (
                    f"{model_name} (${current_spec.cost_input_per_1m_tokens}/1M tokens) "
                    f"is used for '{task_type}' tasks."
                ),
                "evidence": f"Function: {fn_name} in {file_path}",
                "file_path": file_path,
                "current_value": model_name,
                "source": "static",
                "metadata": {"savings_percent": savings, "alternative": alt.name},
            })

            recommendations.append({
                "category": "model",
                "priority": 1 if savings > 70 else 2,
                "title": f"Replace {model_name} → {alt.name} for {task_type}",
                "description": f"Switch to {alt.name} for {task_type} tasks in {file_path}",
                "rationale": opt.rationale,
                "current_state": (
                    f"Using {model_name} (${current_spec.cost_input_per_1m_tokens}/1M input tokens)"
                ),
                "recommended_change": (
                    f"Replace with {alt.name} (${alt.cost_input_per_1m_tokens}/1M input tokens)"
                ),
                "expected_impact": (
                    f"~{round(savings)}% cost reduction on this usage with negligible quality "
                    f"impact for {task_type}"
                ),
                "effort_level": "low",
                "confidence": opt.confidence,
                "projected_cost_savings_percent": savings,
                "file_path": file_path,
                "code_hint": opt.code_hint,
                "metadata": {"from_model": model_name, "to_model": alt.name, "task_type": task_type},
            })

            patches.append({
                "patch_type": "model_swap",
                "file_path": file_path,
                "description": f"Swap {model_name} → {alt.name} in {fn_name}",
                "before_code": f'model="{model_name}"',
                "after_code": f'model="{alt.name}"',
                "estimated_lines_changed": 1,
            })

        total_savings = (
            sum(o.savings_percent for o in optimizations) / len(optimizations)
            if optimizations
            else 0.0
        )

        return ModelOptimizerResult(
            optimizations=optimizations,
            total_projected_savings_percent=round(total_savings, 1),
            findings=findings,
            recommendations=recommendations,
            patches=patches,
        )

    def _infer_task(self, fn_name: str) -> str:
        for keyword, task in TASK_INFERENCE.items():
            if keyword in fn_name:
                return task
        return "general"

    def _build_code_hint(self, old_model: str, new_model: str, file_path: str) -> str:
        return (
            f"# In {file_path}, replace:\n"
            f'#   model="{old_model}"\n'
            f"# With:\n"
            f'#   model="{new_model}"  # ~{round((1 - 0.15 / 2.5) * 100)}% cheaper for simple tasks\n'
            f"# Validate output quality on your test cases before deploying."
        )
