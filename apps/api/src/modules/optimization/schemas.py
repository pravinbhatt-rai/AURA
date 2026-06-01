from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


# ─── Request ──────────────────────────────────────────────────────────────────


class StartOptimizationRequest(BaseModel):
    repository_id: uuid.UUID
    project_id: uuid.UUID
    analysis_run_id: Optional[uuid.UUID] = None
    evaluation_run_id: Optional[uuid.UUID] = None
    config: dict = {}


# ─── Response schemas ─────────────────────────────────────────────────────────


class OptimizationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    repository_id: uuid.UUID
    triggered_by: Optional[uuid.UUID]
    analysis_run_id: Optional[uuid.UUID]
    evaluation_run_id: Optional[uuid.UUID]
    status: str
    overall_opportunity_score: Optional[float]
    projected_cost_savings_percent: Optional[float]
    projected_latency_reduction_percent: Optional[float]
    projected_reliability_gain_percent: Optional[float]
    projected_hallucination_reduction_percent: Optional[float]
    confidence_score: Optional[float]
    total_recommendations: int
    high_impact_count: int
    estimated_monthly_savings_usd: Optional[float]
    summary: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    error: Optional[str]
    created_at: datetime
    updated_at: datetime


class OptimizationFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    optimization_run_id: uuid.UUID
    repository_id: uuid.UUID
    category: str
    severity: str
    title: str
    description: str
    evidence: str
    file_path: Optional[str]
    line_number: Optional[int]
    current_value: Optional[str]
    source: str
    metadata: Any
    created_at: datetime
    updated_at: datetime


class OptimizationRecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    optimization_run_id: uuid.UUID
    finding_id: Optional[uuid.UUID]
    category: str
    priority: int
    title: str
    description: str
    rationale: str
    current_state: str
    recommended_change: str
    expected_impact: str
    effort_level: str
    confidence: float
    projected_cost_savings_percent: Optional[float]
    projected_latency_reduction_ms: Optional[float]
    projected_reliability_gain_percent: Optional[float]
    file_path: Optional[str]
    code_hint: Optional[str]
    metadata: Any
    created_at: datetime
    updated_at: datetime


class SimulationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    optimization_run_id: uuid.UUID
    current_cost_per_request_usd: Optional[float]
    optimized_cost_per_request_usd: Optional[float]
    current_latency_ms: Optional[float]
    optimized_latency_ms: Optional[float]
    current_reliability_percent: Optional[float]
    optimized_reliability_percent: Optional[float]
    current_hallucination_percent: Optional[float]
    optimized_hallucination_percent: Optional[float]
    current_overall_score: Optional[float]
    optimized_overall_score: Optional[float]
    simulation_details: Any
    confidence_score: float
    created_at: datetime
    updated_at: datetime


class OptimizationScoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    optimization_run_id: uuid.UUID
    dimension: str
    opportunity_score: float
    current_score: Optional[float]
    projected_score: Optional[float]
    num_recommendations: int
    rationale: Optional[str]
    created_at: datetime
    updated_at: datetime


class PatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    optimization_run_id: uuid.UUID
    recommendation_id: Optional[uuid.UUID]
    patch_type: str
    file_path: str
    description: str
    before_code: str
    after_code: str
    is_applicable: bool
    estimated_lines_changed: int
    created_at: datetime
    updated_at: datetime


class BeforeAfterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    optimization_run_id: uuid.UUID
    metrics: Any
    narrative: str
    top_wins: Any
    created_at: datetime
    updated_at: datetime


class OptimizationDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    run: OptimizationRunResponse
    findings: list[OptimizationFindingResponse]
    recommendations: list[OptimizationRecommendationResponse]
    simulation: Optional[SimulationResponse]
    scores: list[OptimizationScoreResponse]
    before_after: Optional[BeforeAfterResponse]
