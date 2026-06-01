from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.analysis.models import AnalysisStatus
from src.repositories.analysis_repository import AnalysisRepository
from src.repositories.repository_repository import RepositoryRepository

from .cost_analyzer import CostAnalyzer
from .model_analyzer import ModelAnalyzer
from .prompt_analyzer import PromptAnalyzer
from .recommendation_engine import Recommendation, RecommendationEngine
from .reliability_analyzer import ReliabilityAnalyzer
from .scorer import ScoringEngine
from .security_analyzer import SecurityAnalyzer
from .tool_analyzer import ToolAnalyzer

logger = structlog.get_logger(__name__)


class AnalysisPipeline:
    """
    Orchestrates the full agent analysis pipeline.

    Execution order:
      1. Fetch repository artefacts (prompts, models, tools, agents, file contents)
      2. Run all static analysers in sequence
      3. Persist all findings, scores, recommendations, and sub-reports
      4. Mark the AnalysisRun as completed (or failed on exception)

    No LLM calls are made — all analysis is static / rule-based.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.analysis_repo = AnalysisRepository(session)
        self.repo_repo = RepositoryRepository(session)

    # ── Public entry point ────────────────────────────────────────────────────

    async def run(self, analysis_run_id: UUID) -> None:
        """
        Execute the full analysis pipeline for an existing AnalysisRun record.

        The run is expected to be in *pending* state.  On error, status is
        updated to *failed* and the exception message is stored on the run.
        """
        run = await self.analysis_repo.get_by_id(analysis_run_id)
        if not run:
            logger.error("Analysis run not found", id=str(analysis_run_id))
            return

        log = logger.bind(
            run_id=str(analysis_run_id),
            repo_id=str(run.repository_id),
        )

        try:
            await self.analysis_repo.update_status(
                analysis_run_id,
                AnalysisStatus.running,
                started_at=datetime.now(timezone.utc),
            )

            repo_id: UUID = run.repository_id

            # ── 1. Fetch artefacts ────────────────────────────────────────────
            log.info("Fetching repository artefacts")
            prompts = await self._get_prompts(repo_id)
            models = await self._get_models(repo_id)
            tools = await self._get_tools(repo_id)
            agents = await self._get_agents(repo_id)
            file_contents = await self._get_file_contents(repo_id)

            log.info(
                "Artefacts fetched",
                prompts=len(prompts),
                models=len(models),
                tools=len(tools),
                agents=len(agents),
                files=len(file_contents),
            )

            # ── 2. Run analysers ──────────────────────────────────────────────
            log.info("Running prompt analysis")
            prompt_result = PromptAnalyzer().analyze(prompts)

            log.info("Running model analysis")
            model_result = ModelAnalyzer().analyze(models)

            log.info("Running tool analysis")
            tool_result = ToolAnalyzer().analyze(tools, file_contents)

            log.info("Running security analysis")
            security_result = SecurityAnalyzer().analyze(prompts, tools, file_contents)

            log.info("Running reliability analysis")
            reliability_result = ReliabilityAnalyzer().analyze(
                tools, agents, file_contents
            )

            log.info("Running cost analysis")
            cost_result = CostAnalyzer().analyze(models, prompts, tools)

            # ── 3. Aggregate findings ─────────────────────────────────────────
            all_findings: list[dict[str, Any]] = []
            all_findings.extend(prompt_result.findings_json)
            all_findings.extend(model_result.findings)
            all_findings.extend(tool_result.findings)
            all_findings.extend(security_result.findings)
            all_findings.extend(reliability_result.findings)

            # ── 4. Persist findings ───────────────────────────────────────────
            if all_findings:
                findings_data = [
                    {
                        "analysis_run_id": str(analysis_run_id),
                        "repository_id": str(repo_id),
                        "category": f.get("category", "general"),
                        "severity": f.get("severity", "info"),
                        "title": f.get("title", ""),
                        "description": f.get("description", ""),
                        "evidence": f.get("evidence", ""),
                        "file_path": f.get("file_path"),
                        "line_number": f.get("line_number"),
                        "recommendation": f.get("recommendation", ""),
                        "expected_improvement": f.get("expected_improvement", ""),
                        "metadata": f.get("metadata") or {},
                    }
                    for f in all_findings
                ]
                await self.analysis_repo.bulk_create_findings(findings_data)

            # ── 5. Scores ─────────────────────────────────────────────────────
            log.info("Calculating scores")
            tool_issues_count = len(tool_result.missing_retry) + len(
                tool_result.missing_timeout
            )
            scores, overall_score = ScoringEngine().calculate_scores(
                security_findings=security_result.findings,
                reliability_score=reliability_result.reliability_score,
                cost_savings_percent=cost_result.potential_savings_percent,
                prompt_health_score=prompt_result.health_score,
                model_overpowered_count=len(model_result.overpowered_usages),
                tool_issues_count=tool_issues_count,
            )
            await self.analysis_repo.bulk_create_scores(
                [
                    {
                        "analysis_run_id": str(analysis_run_id),
                        "dimension": s.dimension,
                        "score": s.score,
                        "weight": s.weight,
                        "rationale": s.rationale,
                    }
                    for s in scores
                ]
            )

            # ── 6. Recommendations ────────────────────────────────────────────
            log.info("Generating recommendations")
            recs: list[Recommendation] = RecommendationEngine().generate(all_findings)
            if recs:
                await self.analysis_repo.bulk_create_recommendations(
                    [
                        {
                            "analysis_run_id": str(analysis_run_id),
                            "priority": r.priority,
                            "category": r.category,
                            "title": r.title,
                            "description": r.description,
                            "action_steps": r.action_steps,
                            "expected_improvement": r.expected_improvement,
                            "effort_level": r.effort_level,
                            "impact_level": r.impact_level,
                            "estimated_cost_savings_percent": r.estimated_cost_savings_percent,
                            "estimated_latency_reduction_ms": r.estimated_latency_reduction_ms,
                        }
                        for r in recs
                    ]
                )

            # ── 7. Sub-reports ────────────────────────────────────────────────
            await self.analysis_repo.upsert_cost_report(
                analysis_run_id,
                {
                    "estimated_cost_per_request_usd": cost_result.cost_per_request_usd,
                    "estimated_cost_per_day_usd": cost_result.cost_per_day_usd,
                    "estimated_cost_per_month_usd": cost_result.cost_per_month_usd,
                    "estimated_cost_per_million_requests_usd": cost_result.cost_per_million_requests_usd,
                    "input_tokens_per_request": cost_result.input_tokens_per_request,
                    "output_tokens_per_request": cost_result.output_tokens_per_request,
                    "total_tokens_per_request": cost_result.total_tokens_per_request,
                    "token_breakdown": cost_result.token_breakdown,
                    "model_breakdown": cost_result.model_breakdown,
                    "optimized_cost_per_request_usd": cost_result.optimized_cost_per_request_usd,
                    "potential_savings_percent": cost_result.potential_savings_percent,
                },
            )

            await self.analysis_repo.upsert_prompt_report(
                analysis_run_id,
                {
                    "total_prompts_found": prompt_result.total_prompts,
                    "avg_prompt_length_tokens": prompt_result.avg_length_tokens,
                    "max_prompt_length_tokens": prompt_result.max_length_tokens,
                    "duplicate_prompts_count": prompt_result.duplicate_count,
                    "injection_risk_count": prompt_result.injection_risk_count,
                    "conflicting_instructions_count": prompt_result.conflicting_instructions_count,
                    "missing_constraints_count": prompt_result.missing_constraints_count,
                    "health_score": prompt_result.health_score,
                    "findings_json": prompt_result.findings_json,
                },
            )

            await self.analysis_repo.upsert_model_report(
                analysis_run_id,
                {
                    "models_detected": model_result.models_detected,
                    "overpowered_usages": model_result.overpowered_usages,
                    "underpowered_usages": model_result.underpowered_usages,
                    "duplicate_usages": model_result.duplicate_usages,
                    "total_estimated_monthly_cost_usd": model_result.total_estimated_monthly_cost_usd,
                    "optimized_estimated_monthly_cost_usd": model_result.optimized_estimated_monthly_cost_usd,
                },
            )

            await self.analysis_repo.upsert_tool_report(
                analysis_run_id,
                {
                    "total_tools_found": tool_result.total_tools,
                    "unused_tools": tool_result.unused_tools,
                    "duplicate_tools": tool_result.duplicate_tools,
                    "missing_retry_logic": tool_result.missing_retry,
                    "missing_timeout": tool_result.missing_timeout,
                    "missing_error_handling": tool_result.missing_error_handling,
                    "external_api_calls": tool_result.external_api_calls,
                },
            )

            await self.analysis_repo.upsert_security_report(
                analysis_run_id,
                {
                    "injection_risks": security_result.injection_risks,
                    "api_key_exposure_risks": security_result.api_key_exposure_risks,
                    "unsafe_tool_access": security_result.unsafe_tool_access,
                    "sensitive_data_in_prompts": security_result.sensitive_data_in_prompts,
                    "privilege_escalation_risks": security_result.privilege_escalation_risks,
                    "overall_risk_level": security_result.overall_risk_level,
                },
            )

            await self.analysis_repo.upsert_reliability_report(
                analysis_run_id,
                {
                    "missing_retries": reliability_result.missing_retries,
                    "missing_timeouts": reliability_result.missing_timeouts,
                    "missing_fallbacks": reliability_result.missing_fallbacks,
                    "single_points_of_failure": reliability_result.single_points_of_failure,
                    "unprotected_tool_calls": reliability_result.unprotected_tool_calls,
                    "missing_input_validation": reliability_result.missing_input_validation,
                    "reliability_score": reliability_result.reliability_score,
                },
            )

            # ── 8. Finalise ───────────────────────────────────────────────────
            summary = self._build_summary(overall_score, all_findings, recs)
            await self.analysis_repo.update_status(
                analysis_run_id,
                AnalysisStatus.completed,
                completed_at=datetime.now(timezone.utc),
                overall_score=overall_score,
                summary=summary,
            )

            log.info(
                "Analysis pipeline completed",
                overall_score=overall_score,
                total_findings=len(all_findings),
                recommendations=len(recs),
            )

        except Exception as exc:
            log.error(
                "Analysis pipeline failed",
                error=str(exc),
                exc_info=True,
            )
            await self.analysis_repo.update_status(
                analysis_run_id,
                AnalysisStatus.failed,
                error=str(exc)[:2000],
            )

    # ── Data fetchers ─────────────────────────────────────────────────────────

    async def _get_prompts(self, repo_id: UUID) -> list[dict[str, Any]]:
        records = await self.repo_repo.get_prompts(repo_id, skip=0, limit=500)
        return [
            {
                "id": str(r.id),
                "content": r.content,
                "prompt_type": r.prompt_type,
                # RepositoryPrompt stores file_id (UUID FK), not a path string.
                # We record it as a display string for findings if available.
                "file_path": (
                    f"file:{r.file_id}" if r.file_id else None
                ),
                "function_name": r.function_name,
            }
            for r in records
        ]

    async def _get_models(self, repo_id: UUID) -> list[dict[str, Any]]:
        records = await self.repo_repo.get_models(repo_id)
        return [
            {
                "model_identifier": r.model_identifier,
                "provider": r.provider,
                "usage_count": r.usage_count,
                "files_using": [],
                "function_name": r.function_name,
                "tool_names": [],
            }
            for r in records
        ]

    async def _get_tools(self, repo_id: UUID) -> list[dict[str, Any]]:
        records = await self.repo_repo.get_tools(repo_id)
        return [
            {
                "id": str(r.id),
                "name": r.name,
                "tool_type": r.tool_type,
                "description": r.description,
                "file_path": r.implementation_file,
                "line_number": r.line_number,
                "framework": r.framework,
            }
            for r in records
        ]

    async def _get_agents(self, repo_id: UUID) -> list[dict[str, Any]]:
        nodes = await self.repo_repo.get_graph_nodes(repo_id, node_type="agent")
        return [
            {"name": n.label, "properties": n.properties}
            for n in nodes
        ]

    async def _get_file_contents(self, repo_id: UUID) -> dict[str, str]:
        files = await self.repo_repo.get_files(repo_id, skip=0, limit=500)
        return {
            f.path: f.content_preview or ""
            for f in files
            if f.content_preview
        }

    # ── Summary builder ───────────────────────────────────────────────────────

    @staticmethod
    def _build_summary(
        score: float,
        findings: list[dict[str, Any]],
        recs: list[Recommendation],
    ) -> str:
        """Build a one-line human-readable summary for the analysis run."""
        critical = sum(1 for f in findings if f.get("severity") == "critical")
        high = sum(1 for f in findings if f.get("severity") == "high")

        grade = (
            "A" if score >= 90
            else "B" if score >= 80
            else "C" if score >= 70
            else "D" if score >= 60
            else "F"
        )

        top_rec = recs[0].title if recs else "No actionable recommendations found"

        return (
            f"Aura Score: {score}/100 (Grade {grade}). "
            f"Found {len(findings)} issues "
            f"({critical} critical, {high} high). "
            f"Top recommendation: {top_rec}."
        )
