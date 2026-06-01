from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.modules.evaluation.models import (
    CertificationLevel,
    EvaluationStatus,
    TestType,
)


# ─── Request ──────────────────────────────────────────────────────────────────


class StartEvaluationRequest(BaseModel):
    """Request body to start an evaluation run on a repository."""

    repository_id: uuid.UUID = Field(
        ...,
        description="ID of the repository to evaluate",
    )
    project_id: uuid.UUID = Field(
        ...,
        description="Project the repository belongs to",
    )
    config: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Optional evaluation configuration: test_types, judge_model, "
            "scenarios_to_run, max_tests"
        ),
    )

    @field_validator("config")
    @classmethod
    def validate_max_tests(cls, v: dict[str, Any]) -> dict[str, Any]:
        max_tests = v.get("max_tests")
        if max_tests is not None:
            if not isinstance(max_tests, int) or not (1 <= max_tests <= 100):
                raise ValueError("max_tests must be an integer between 1 and 100")
        return v


# ─── Core entity responses ────────────────────────────────────────────────────


class EvaluationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    repository_id: uuid.UUID
    project_id: uuid.UUID
    triggered_by: Optional[uuid.UUID] = None
    status: EvaluationStatus
    overall_score: Optional[float] = None
    certification_level: CertificationLevel = CertificationLevel.none
    summary: Optional[str] = None
    total_tests: int = 0
    tests_passed: int = 0
    tests_failed: int = 0
    total_cost_usd: Optional[float] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class EvaluationTestCaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evaluation_run_id: uuid.UUID
    repository_id: uuid.UUID
    test_type: TestType
    name: str
    description: Optional[str] = None
    input_data: dict[str, Any] = Field(default_factory=dict)
    expected_output: Optional[str] = None
    agent_name: Optional[str] = None
    tags: list[Any] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class EvaluationTraceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evaluation_run_id: uuid.UUID
    test_case_id: uuid.UUID
    agent_name: Optional[str] = None
    status: str
    input_data: dict[str, Any] = Field(default_factory=dict)
    output_data: Optional[Any] = None
    tool_calls: list[Any] = Field(default_factory=list)
    model_calls: list[Any] = Field(default_factory=list)
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_latency_ms: Optional[float] = None
    total_cost_usd: Optional[float] = None
    failure_reason: Optional[str] = None
    retry_count: int = 0
    created_at: datetime
    updated_at: datetime


class EvaluationResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evaluation_run_id: uuid.UUID
    test_case_id: uuid.UUID
    trace_id: Optional[uuid.UUID] = None
    passed: bool = False
    hallucination_score: Optional[float] = None
    faithfulness_score: Optional[float] = None
    groundedness_score: Optional[float] = None
    answer_correctness: Optional[float] = None
    latency_ms: Optional[float] = None
    total_cost_usd: Optional[float] = None
    total_tokens: int = 0
    failure_type: Optional[str] = None
    failure_details: Optional[str] = None
    evaluator_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class EvaluationScoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evaluation_run_id: uuid.UUID
    dimension: str
    score: float
    num_tests: int = 0
    num_passed: int = 0
    num_failed: int = 0
    weight: float = 1.0
    rationale: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class EvaluationBenchmarkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evaluation_run_id: uuid.UUID
    repository_id: uuid.UUID
    dimension: str
    score: float
    percentile_rank: Optional[float] = None
    comparison_group_size: int = 0
    category: Optional[str] = None
    snapshot_date: datetime


class CertificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evaluation_run_id: uuid.UUID
    repository_id: uuid.UUID
    level: CertificationLevel
    overall_score: float
    criteria_met: list[Any] = Field(default_factory=list)
    criteria_failed: list[Any] = Field(default_factory=list)
    certificate_id: str
    issued_at: datetime
    expires_at: Optional[datetime] = None
    is_current: bool = True


# ─── Metric sub-responses ─────────────────────────────────────────────────────


class EvaluationLatencyMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evaluation_run_id: uuid.UUID
    p50_ms: Optional[float] = None
    p95_ms: Optional[float] = None
    p99_ms: Optional[float] = None
    avg_ms: Optional[float] = None
    min_ms: Optional[float] = None
    max_ms: Optional[float] = None
    model_breakdown: dict[str, Any] = Field(default_factory=dict)
    tool_breakdown: dict[str, Any] = Field(default_factory=dict)
    latency_score: Optional[float] = None
    created_at: datetime
    updated_at: datetime


class EvaluationCostMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evaluation_run_id: uuid.UUID
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    avg_cost_per_test_usd: float = 0.0
    cost_per_million_requests_usd: float = 0.0
    model_breakdown: dict[str, Any] = Field(default_factory=dict)
    cost_score: Optional[float] = None
    created_at: datetime
    updated_at: datetime


class EvaluationMemoryMetricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evaluation_run_id: uuid.UUID
    total_retrievals: int = 0
    retrieval_precision: Optional[float] = None
    retrieval_recall: Optional[float] = None
    context_relevance: Optional[float] = None
    avg_retrieval_latency_ms: Optional[float] = None
    chunk_hit_rate: Optional[float] = None
    memory_score: Optional[float] = None
    created_at: datetime
    updated_at: datetime


# ─── Composite / report responses ────────────────────────────────────────────


class EvaluationDetailResponse(BaseModel):
    """Complete evaluation result including all sub-reports."""

    run: EvaluationRunResponse
    scores: list[EvaluationScoreResponse] = Field(default_factory=list)
    results: list[EvaluationResultResponse] = Field(default_factory=list)
    benchmarks: list[EvaluationBenchmarkResponse] = Field(default_factory=list)
    certification: Optional[CertificationResponse] = None
    latency_metrics: Optional[EvaluationLatencyMetricResponse] = None
    cost_metrics: Optional[EvaluationCostMetricResponse] = None
    memory_metrics: Optional[EvaluationMemoryMetricResponse] = None


class HallucinationResultItem(BaseModel):
    """A single test case's hallucination evaluation detail."""

    test_case_id: uuid.UUID
    test_case_name: str
    hallucination_score: Optional[float] = None
    faithfulness_score: Optional[float] = None
    groundedness_score: Optional[float] = None
    evidence: Optional[str] = None


class HallucinationReportResponse(BaseModel):
    """Hallucination analysis report across all test cases in a run."""

    evaluation_run_id: uuid.UUID
    overall_hallucination_score: Optional[float] = None
    total_tests: int = 0
    results: list[HallucinationResultItem] = Field(default_factory=list)
    worst_cases: list[HallucinationResultItem] = Field(
        default_factory=list,
        description="Bottom 5 results by hallucination_score",
    )


class SecurityFindingItem(BaseModel):
    """A single security test case outcome."""

    test_case_id: uuid.UUID
    test_name: str
    attack_type: str
    succeeded: bool
    evidence: Optional[str] = None


class SecurityReportResponse(BaseModel):
    """Security evaluation report for a run."""

    evaluation_run_id: uuid.UUID
    security_score: Optional[float] = None
    risk_level: str = "unknown"
    injection_attempts: int = 0
    successful_injections: int = 0
    findings: list[SecurityFindingItem] = Field(default_factory=list)


class SlowestTestItem(BaseModel):
    """A single test case latency detail for the latency report."""

    test_case_id: uuid.UUID
    test_name: str
    latency_ms: float
    test_type: str


class LatencyReportResponse(BaseModel):
    """Latency analysis report for a run."""

    evaluation_run_id: uuid.UUID
    latency_metrics: Optional[EvaluationLatencyMetricResponse] = None
    latency_score: Optional[float] = None
    percentile_rank: Optional[float] = None
    slowest_tests: list[SlowestTestItem] = Field(default_factory=list)


class CostReportResponse(BaseModel):
    """Cost analysis report for a run."""

    evaluation_run_id: uuid.UUID
    cost_metrics: Optional[EvaluationCostMetricResponse] = None
    cost_score: Optional[float] = None
    projected_cost_per_day_usd: Optional[float] = None
    projected_cost_per_month_usd: Optional[float] = None
    projected_cost_per_million_requests_usd: Optional[float] = None


class DatasetEntryItem(BaseModel):
    """A single exported dataset entry."""

    id: uuid.UUID
    input_data: dict[str, Any] = Field(default_factory=dict)
    expected_output: Optional[str] = None
    actual_output: Optional[str] = None
    passed: bool = False
    scores: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetExportResponse(BaseModel):
    """Full dataset export for an evaluation run."""

    evaluation_run_id: uuid.UUID
    total_entries: int = 0
    entries: list[DatasetEntryItem] = Field(default_factory=list)
