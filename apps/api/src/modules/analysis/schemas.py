from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from src.modules.analysis.models import AnalysisStatus, FindingCategory, FindingSeverity


# ─── Request ──────────────────────────────────────────────────────────────────


class StartAnalysisRequest(BaseModel):
    """Request body to start an analysis run on a repository."""

    repository_id: uuid.UUID = Field(
        ...,
        description="ID of the repository to analyse",
    )
    project_id: uuid.UUID = Field(
        ...,
        description="Project the repository belongs to",
    )
    settings: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional analysis configuration overrides (e.g. which analyzers to run)",
    )


# ─── Sub-report responses ─────────────────────────────────────────────────────


class CostReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    estimated_cost_per_request_usd: Optional[float] = None
    estimated_cost_per_day_usd: Optional[float] = None
    estimated_cost_per_month_usd: Optional[float] = None
    estimated_cost_per_million_requests_usd: Optional[float] = None
    input_tokens_per_request: Optional[int] = None
    output_tokens_per_request: Optional[int] = None
    total_tokens_per_request: Optional[int] = None
    token_breakdown: dict[str, Any] = Field(default_factory=dict)
    model_breakdown: list[dict[str, Any]] = Field(default_factory=list)
    optimized_cost_per_request_usd: Optional[float] = None
    potential_savings_percent: Optional[float] = None
    raw_data: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class LatencyReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    estimated_total_latency_ms: Optional[float] = None
    model_latency_ms: Optional[float] = None
    tool_latency_ms: Optional[float] = None
    agent_communication_latency_ms: Optional[float] = None
    parallel_execution_opportunities: int = 0
    execution_stages: list[dict[str, Any]] = Field(default_factory=list)
    optimized_latency_ms: Optional[float] = None
    latency_reduction_percent: Optional[float] = None
    bottlenecks: list[Any] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class PromptReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    total_prompts_found: int = 0
    avg_prompt_length_tokens: Optional[float] = None
    max_prompt_length_tokens: Optional[int] = None
    duplicate_prompts_count: int = 0
    conflicting_instructions_count: int = 0
    injection_risk_count: int = 0
    missing_constraints_count: int = 0
    health_score: Optional[float] = None
    findings_json: list[Any] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ModelReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    models_detected: list[dict[str, Any]] = Field(default_factory=list)
    overpowered_usages: list[dict[str, Any]] = Field(default_factory=list)
    underpowered_usages: list[dict[str, Any]] = Field(default_factory=list)
    duplicate_usages: list[dict[str, Any]] = Field(default_factory=list)
    total_estimated_monthly_cost_usd: Optional[float] = None
    optimized_estimated_monthly_cost_usd: Optional[float] = None
    created_at: datetime
    updated_at: datetime


class ToolReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    total_tools_found: int = 0
    unused_tools: list[Any] = Field(default_factory=list)
    duplicate_tools: list[Any] = Field(default_factory=list)
    missing_retry_logic: list[Any] = Field(default_factory=list)
    missing_timeout: list[Any] = Field(default_factory=list)
    missing_error_handling: list[Any] = Field(default_factory=list)
    external_api_calls: list[Any] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class MemoryReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    rag_systems_found: list[Any] = Field(default_factory=list)
    vector_dbs_detected: list[Any] = Field(default_factory=list)
    chunk_size_issues: list[Any] = Field(default_factory=list)
    context_waste_findings: list[Any] = Field(default_factory=list)
    memory_system_types: list[Any] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class SecurityReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    injection_risks: list[dict[str, Any]] = Field(default_factory=list)
    api_key_exposure_risks: list[Any] = Field(default_factory=list)
    unsafe_tool_access: list[Any] = Field(default_factory=list)
    sensitive_data_in_prompts: list[Any] = Field(default_factory=list)
    privilege_escalation_risks: list[Any] = Field(default_factory=list)
    overall_risk_level: str = "unknown"
    created_at: datetime
    updated_at: datetime


class ReliabilityReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    missing_retries: list[Any] = Field(default_factory=list)
    missing_timeouts: list[Any] = Field(default_factory=list)
    missing_fallbacks: list[Any] = Field(default_factory=list)
    single_points_of_failure: list[Any] = Field(default_factory=list)
    unprotected_tool_calls: list[Any] = Field(default_factory=list)
    missing_input_validation: list[Any] = Field(default_factory=list)
    reliability_score: Optional[float] = None
    created_at: datetime
    updated_at: datetime


# ─── Core entity responses ────────────────────────────────────────────────────


class AnalysisRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: uuid.UUID
    project_id: uuid.UUID
    triggered_by: Optional[uuid.UUID] = None
    status: AnalysisStatus
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    analysis_version: str = "1.0"
    overall_score: Optional[float] = None
    summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class FindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    repository_id: uuid.UUID
    category: FindingCategory
    severity: FindingSeverity
    title: str
    description: str
    evidence: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    recommendation: str
    expected_improvement: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    is_resolved: bool = False
    created_at: datetime
    updated_at: datetime


class ScoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    dimension: str
    score: float
    max_score: float = 100.0
    weight: float = 1.0
    rationale: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class RecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    finding_id: Optional[uuid.UUID] = None
    priority: int
    category: FindingCategory
    title: str
    description: str
    action_steps: list[str] = Field(default_factory=list)
    expected_improvement: str
    effort_level: str
    impact_level: str
    estimated_cost_savings_percent: Optional[float] = None
    estimated_latency_reduction_ms: Optional[float] = None
    created_at: datetime
    updated_at: datetime


# ─── Composite responses ──────────────────────────────────────────────────────


class BeforeAfterImprovement(BaseModel):
    """A single dimension's before/after improvement projection."""

    dimension: str
    current_value: float
    projected_value: float
    improvement_percent: float
    key_change: str


class BeforeAfterResponse(BaseModel):
    """Side-by-side before/after projection for a completed analysis run."""

    repository_id: uuid.UUID
    analysis_run_id: uuid.UUID
    current: dict[str, Any] = Field(
        description="Current state: latency_ms, cost_per_request_usd, reliability_score, overall_score"
    )
    projected: dict[str, Any] = Field(
        description="Optimised state with the same keys as current"
    )
    improvements: list[BeforeAfterImprovement] = Field(default_factory=list)


class AnalysisDetailResponse(BaseModel):
    """Complete analysis result including all sub-reports."""

    run: AnalysisRunResponse
    scores: list[ScoreResponse] = Field(default_factory=list)
    findings: list[FindingResponse] = Field(default_factory=list)
    recommendations: list[RecommendationResponse] = Field(default_factory=list)
    cost_report: Optional[CostReportResponse] = None
    latency_report: Optional[LatencyReportResponse] = None
    prompt_report: Optional[PromptReportResponse] = None
    model_report: Optional[ModelReportResponse] = None
    tool_report: Optional[ToolReportResponse] = None
    memory_report: Optional[MemoryReportResponse] = None
    security_report: Optional[SecurityReportResponse] = None
    reliability_report: Optional[ReliabilityReportResponse] = None
    before_after: Optional[BeforeAfterResponse] = None
