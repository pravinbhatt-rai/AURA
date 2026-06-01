from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict

from src.modules.learning.models import AgentType, PatternCategory


# ─── Agent DNA ────────────────────────────────────────────────────────────────


class AgentDNAResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: uuid.UUID
    project_id: Optional[uuid.UUID]
    agent_type: AgentType
    framework: str
    architecture_pattern: str
    memory_strategy: Optional[str]
    tool_strategy: Optional[str]
    routing_strategy: Optional[str]
    models: list[Any]
    tools: list[Any]
    complexity_score: float
    risk_score: float
    analysis_score: Optional[float]
    evaluation_score: Optional[float]
    agent_count: int
    tool_count: int
    prompt_count: int
    features: dict[str, Any]
    computed_at: datetime
    created_at: datetime
    updated_at: datetime
    # Derived
    model_count: int = 0

    @classmethod
    def from_orm_with_derived(cls, obj: object) -> AgentDNAResponse:
        instance = cls.model_validate(obj)
        instance.model_count = len(instance.models) if instance.models else 0
        return instance


# ─── Patterns ─────────────────────────────────────────────────────────────────


class PatternResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: PatternCategory
    name: str
    description: str
    occurrence_count: int
    success_rate: float
    confidence: float
    frameworks: list[Any]
    agent_types: list[Any]
    is_antipattern: bool
    last_seen_at: datetime


# ─── Model Intelligence ───────────────────────────────────────────────────────


class ModelIntelligenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    model_identifier: str
    provider: str
    sample_count: int
    avg_latency_ms: float
    p95_latency_ms: float
    avg_cost_per_1k_tokens_usd: float
    observed_cost_input_per_1m: Optional[float]
    observed_cost_output_per_1m: Optional[float]
    hallucination_rate: float
    success_rate: float
    retry_rate: float
    timeout_rate: float
    best_for_tasks: list[Any]
    worst_for_tasks: list[Any]
    last_updated: datetime


# ─── Routing Rules ────────────────────────────────────────────────────────────


class RoutingRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_type: str
    recommended_model: str
    alternative_models: list[Any]
    confidence: float
    avg_cost_savings_vs_gpt4o: Optional[float]
    avg_quality_score: Optional[float]
    rationale: str


# ─── Recommendations ─────────────────────────────────────────────────────────


class LearningRecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: PatternCategory
    priority: int
    title: str
    description: str
    rationale: str
    supporting_evidence: list[Any]
    confidence: float
    estimated_cost_savings_percent: Optional[float]
    estimated_latency_reduction_percent: Optional[float]
    was_applied: bool
    outcome_score: Optional[float]


# ─── Intelligence Query ───────────────────────────────────────────────────────


class IntelligenceQueryRequest(BaseModel):
    question: str
    project_id: Optional[uuid.UUID] = None


class IntelligenceQueryResponse(BaseModel):
    question: str
    answer: str
    supporting_data: list[dict[str, Any]]
    confidence: float
