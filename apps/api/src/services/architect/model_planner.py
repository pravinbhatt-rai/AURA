"""
Engine 5: Model Planner

Assigns optimal models to agent roles.
Multi-factor: quality, cost, latency, local availability.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .registries import CAPABILITY_REGISTRY, MODEL_REGISTRY, ModelEntry


@dataclass
class ModelAssignment:
    role: str
    capabilities: list[str]
    primary_model: str
    fallback_model: str
    model_details: dict
    fallback_details: dict
    reasoning: str
    estimated_cost_per_1k_requests_usd: float


@dataclass
class ModelPlan:
    assignments: list[ModelAssignment]
    total_estimated_cost_per_1k_usd: float
    local_model_available: bool
    model_summary: list[dict]
    cost_optimisation_tips: list[str]


# Role → recommended model logic
# Higher quality needed = expensive models; routing/classification = cheap
_ROLE_QUALITY_MAP: dict[str, str] = {
    "orchestrator": "best",
    "planner": "best",
    "researcher": "great",
    "analyst": "great",
    "coder": "best",
    "reviewer": "best",
    "executor": "good",
    "classifier": "good",
    "notifier": "good",
    "retriever": "good",
    "monitor": "good",
}

# Capability set → agent role
_CAPABILITIES_TO_ROLE: list[tuple[list[str], str]] = [
    (["code_generation", "code_review", "debugging"], "coder"),
    (["market_analysis", "signal_generation", "forecasting"], "analyst"),
    (["web_search", "information_retrieval", "summarization", "citation_generation"], "researcher"),
    (["customer_support", "question_answering"], "support_agent"),
    (["scheduling", "notifications", "email_processing"], "coordinator"),
    (["monitoring", "deployment", "security_scanning"], "ops_agent"),
    (["data_analysis", "data_visualization", "reporting"], "data_analyst"),
    (["content_generation", "seo_optimization"], "content_agent"),
    (["speech_to_text", "text_to_speech"], "voice_agent"),
    (["patient_management", "document_processing"], "document_agent"),
]

# Average tokens per request by role (for cost estimation)
_ROLE_TOKENS: dict[str, int] = {
    "coder": 4000, "analyst": 3000, "researcher": 5000,
    "support_agent": 1000, "coordinator": 500, "ops_agent": 1500,
    "data_analyst": 2500, "content_agent": 3500, "voice_agent": 500,
    "document_agent": 4000, "default": 1500,
}


class ModelPlanner:

    def plan(self, capabilities: list[str], prefer_local: bool = False,
             cost_sensitive: bool = False) -> ModelPlan:
        # Determine agent roles from capabilities
        roles = self._detect_roles(capabilities)
        if not roles:
            roles = [("general_agent", capabilities)]

        assignments = []
        total_cost = 0.0
        tips = []

        for role_name, role_caps in roles:
            quality_needed = _ROLE_QUALITY_MAP.get(role_name, "good")

            # Pick best model
            primary = self._pick_model(quality_needed, prefer_local, cost_sensitive)
            fallback = self._pick_fallback(primary, cost_sensitive)

            # Cost estimate
            tokens = _ROLE_TOKENS.get(role_name, 1500)
            primary_model = MODEL_REGISTRY[primary]
            cost_per_1k = (
                (tokens / 1_000_000) * primary_model.cost_per_1m_input +
                (tokens * 0.4 / 1_000_000) * primary_model.cost_per_1m_output
            ) * 1000  # per 1k requests
            total_cost += cost_per_1k

            # Build reasoning
            reasons = []
            if quality_needed == "best":
                reasons.append(f"{role_name} requires highest reasoning quality")
            if primary_model.local:
                reasons.append("local model — zero API cost")
            if primary_model.cost_per_1m_input < 1.0:
                reasons.append(f"cost-efficient at ${primary_model.cost_per_1m_input}/M tokens")

            assignments.append(ModelAssignment(
                role=role_name,
                capabilities=role_caps,
                primary_model=primary,
                fallback_model=fallback,
                model_details=self._model_dict(primary),
                fallback_details=self._model_dict(fallback),
                reasoning="; ".join(reasons) or f"optimal for {quality_needed} quality tasks",
                estimated_cost_per_1k_requests_usd=round(cost_per_1k, 4),
            ))

        # Cost tips
        expensive_roles = [a for a in assignments if a.estimated_cost_per_1k_requests_usd > 0.5]
        if expensive_roles:
            tips.append(f"Switch {expensive_roles[0].role} to gpt-4o-mini to cut costs by ~80%")
        if not any(MODEL_REGISTRY[a.primary_model].local for a in assignments):
            tips.append("Add a local model (gemma3:4b via Ollama) for offline/cost-zero fallback")

        all_models = list({a.primary_model for a in assignments} | {a.fallback_model for a in assignments})
        local_available = any(MODEL_REGISTRY.get(m, None) and MODEL_REGISTRY[m].local for m in all_models)

        return ModelPlan(
            assignments=assignments,
            total_estimated_cost_per_1k_usd=round(total_cost, 4),
            local_model_available=local_available,
            model_summary=[{"model": m, **self._model_dict(m)} for m in all_models if m in MODEL_REGISTRY],
            cost_optimisation_tips=tips,
        )

    def _detect_roles(self, capabilities: list[str]) -> list[tuple[str, list[str]]]:
        cap_set = set(capabilities)
        assigned: set[str] = set()
        roles: list[tuple[str, list[str]]] = []

        for role_caps, role_name in _CAPABILITIES_TO_ROLE:
            matched = [c for c in role_caps if c in cap_set]
            if len(matched) >= max(1, len(role_caps) // 2):
                unassigned = [c for c in matched if c not in assigned]
                if unassigned:
                    roles.append((role_name, matched))
                    assigned.update(matched)

        # Remaining caps → general agent
        remaining = [c for c in capabilities if c not in assigned]
        if remaining:
            roles.append(("general_agent", remaining))

        return roles

    def _pick_model(self, quality: str, prefer_local: bool, cost_sensitive: bool) -> str:
        candidates = list(MODEL_REGISTRY.values())

        if prefer_local:
            local = [m for m in candidates if m.local and m.quality_tier in ("good", "great", "best")]
            if local:
                return local[0].id

        if cost_sensitive:
            cheap = [m for m in candidates if m.cost_per_1m_input < 0.5 and not m.local]
            if cheap:
                return sorted(cheap, key=lambda m: m.cost_per_1m_input)[0].id

        tier_map = {"best": ["best", "great"], "great": ["great", "best", "good"], "good": ["good", "great"]}
        tiers = tier_map.get(quality, ["good"])

        for tier in tiers:
            matches = [m for m in candidates if m.quality_tier == tier and not m.local]
            if matches:
                return min(matches, key=lambda m: m.cost_per_1m_input).id

        return "gpt-4o-mini"  # safe default

    def _pick_fallback(self, primary_id: str, cost_sensitive: bool) -> str:
        primary = MODEL_REGISTRY.get(primary_id)
        if not primary:
            return "gpt-4o-mini"
        if primary.id == "gpt-4o-mini":
            return "claude-3-haiku"
        if primary.cost_per_1m_input > 2.0:
            return "gpt-4o-mini"
        return "gemma3:4b"

    def _model_dict(self, model_id: str) -> dict:
        m = MODEL_REGISTRY.get(model_id)
        if not m:
            return {"id": model_id}
        return {
            "id": m.id, "name": m.name, "provider": m.provider,
            "context_window": m.context_window,
            "cost_per_1m_input": m.cost_per_1m_input,
            "cost_per_1m_output": m.cost_per_1m_output,
            "latency_tier": m.latency_tier,
            "quality_tier": m.quality_tier,
            "local": m.local,
        }
