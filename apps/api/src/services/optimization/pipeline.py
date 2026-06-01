"""
Optimization Pipeline — main orchestrator.
Connects repository artifacts and analysis/evaluation results to all optimizers,
then persists findings, recommendations, patches, simulation, and scores.
"""
from __future__ import annotations

import structlog
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.optimization.models import OptimizationStatus
from src.repositories.optimization_repository import OptimizationRepository
from src.repositories.repository_repository import RepositoryRepository
from .model_optimizer import ModelOptimizer
from .prompt_optimizer import PromptOptimizer
from .routing_optimizer import RoutingOptimizer
from .reliability_optimizer import ReliabilityOptimizer
from .security_optimizer import SecurityOptimizer
from .cost_optimizer import CostOptimizer
from .simulation_engine import SimulationEngine

logger = structlog.get_logger(__name__)


class OptimizationPipeline:
    """
    Orchestrates the full optimization pipeline.

    Input sources:
    - Repository artifacts (models, prompts, tools, graph)
    - Analysis findings (if analysis_run_id provided)
    - Evaluation scores (if evaluation_run_id provided)

    Output:
    - Prioritized recommendations (specific, evidence-based, measurable)
    - Before/after simulation
    - Code-level patch suggestions
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.opt_repo = OptimizationRepository(session)
        self.repo_repo = RepositoryRepository(session)
        self.model_opt = ModelOptimizer()
        self.prompt_opt = PromptOptimizer()
        self.routing_opt = RoutingOptimizer()
        self.reliability_opt = ReliabilityOptimizer()
        self.security_opt = SecurityOptimizer()
        self.cost_opt = CostOptimizer()
        self.simulation = SimulationEngine()

    async def run(self, optimization_run_id: UUID) -> None:
        run = await self.opt_repo.get_by_id(optimization_run_id)
        if not run:
            logger.error("Optimization run not found", id=str(optimization_run_id))
            return

        log = logger.bind(
            run_id=str(optimization_run_id),
            repo_id=str(run.repository_id),
        )

        try:
            await self.opt_repo.update_status(
                optimization_run_id,
                OptimizationStatus.running,
                started_at=datetime.now(timezone.utc),
            )

            repo_id = run.repository_id

            # ── Fetch repository artifacts ─────────────────────────────────────
            model_usages = await self._get_model_usages(repo_id)
            prompts = await self._get_prompts(repo_id)
            tools = await self._get_tools(repo_id)
            frameworks = await self._get_frameworks(repo_id)
            graph_nodes = await self._get_graph_nodes(repo_id)
            graph_edges = await self._get_graph_edges(repo_id)
            file_contents = await self._get_file_contents(repo_id)

            # ── Fetch analysis/evaluation context ─────────────────────────────
            eval_scores = await self._get_eval_scores(run.evaluation_run_id)
            analysis_findings = await self._get_analysis_findings(run.analysis_run_id)

            log.info(
                "Running optimization analyzers",
                models=len(model_usages),
                prompts=len(prompts),
                tools=len(tools),
            )

            all_findings: list[dict] = []
            all_recommendations: list[dict] = []
            all_patches: list[dict] = []

            # ── Phase A: Model optimization ────────────────────────────────────
            model_result = self.model_opt.analyze(model_usages)
            all_findings.extend(model_result.findings)
            all_recommendations.extend(model_result.recommendations)
            all_patches.extend(model_result.patches)

            # ── Phase A: Prompt optimization ───────────────────────────────────
            prompt_result = self.prompt_opt.analyze(prompts)
            all_findings.extend(prompt_result.findings)
            all_recommendations.extend(prompt_result.recommendations)
            all_patches.extend(prompt_result.patches)

            # ── Phase A: Cost summary ──────────────────────────────────────────
            current_cost = self._extract_current_cost(eval_scores)
            cost_result = self.cost_opt.analyze(
                model_savings_percent=model_result.total_projected_savings_percent,
                prompt_savings_percent=prompt_result.total_savings_percent,
                current_cost_per_request=current_cost,
            )
            all_findings.extend(cost_result.findings)
            all_recommendations.extend(cost_result.recommendations)

            # ── Phase B: Routing optimization ─────────────────────────────────
            routing_result = self.routing_opt.analyze(graph_nodes, graph_edges, frameworks)
            all_findings.extend(routing_result.findings)
            all_recommendations.extend(routing_result.recommendations)

            # ── Phase B: Reliability optimization ─────────────────────────────
            reliability_result = self.reliability_opt.analyze(
                tools, file_contents, eval_scores
            )
            all_findings.extend(reliability_result.findings)
            all_recommendations.extend(reliability_result.recommendations)
            all_patches.extend(reliability_result.patches)

            # ── Phase B: Security optimization ────────────────────────────────
            security_score = next(
                (s["score"] for s in eval_scores if s.get("dimension") == "security"),
                None,
            )
            security_result = self.security_opt.analyze(
                prompts, tools, file_contents, security_score
            )
            all_findings.extend(security_result.findings)
            all_recommendations.extend(security_result.recommendations)
            all_patches.extend(security_result.patches)

            # ── Deduplicate and prioritize ────────────────────────────────────
            all_recommendations = self._prioritize(all_recommendations)

            # ── Persist findings, recommendations, patches ────────────────────
            finding_records: list = []
            if all_findings:
                finding_data = [
                    {
                        **f,
                        "optimization_run_id": str(optimization_run_id),
                        "repository_id": str(repo_id),
                    }
                    for f in all_findings
                ]
                finding_records = await self.opt_repo.bulk_create_findings(finding_data)

            if all_recommendations:
                rec_data = [
                    {**r, "optimization_run_id": str(optimization_run_id)}
                    for r in all_recommendations
                ]
                await self.opt_repo.bulk_create_recommendations(rec_data)

            if all_patches:
                patch_data = [
                    {**p, "optimization_run_id": str(optimization_run_id)}
                    for p in all_patches
                ]
                await self.opt_repo.bulk_create_patches(patch_data)

            # ── Simulation ────────────────────────────────────────────────────
            current_latency = self._extract_current_latency(eval_scores)
            current_reliability = (
                self._extract_score(eval_scores, "reliability") or 85.0
            )
            current_hallucination = max(
                0.0,
                100.0 - (self._extract_score(eval_scores, "hallucination") or 75.0),
            )
            current_overall = self._extract_score(eval_scores, "overall") or 70.0

            sim_result = self.simulation.simulate(
                cost_savings_percent=cost_result.total_projected_savings_percent,
                latency_reduction_percent=min(
                    40.0, routing_result.estimated_latency_reduction_percent
                ),
                reliability_gain_percent=reliability_result.projected_reliability_gain_percent,
                hallucination_reduction_percent=min(
                    10.0,
                    len([f for f in all_findings if f.get("category") == "prompt"]) * 2.0,
                ),
                current_cost_per_request=current_cost or 0.01,
                current_latency_ms=current_latency or 3000.0,
                current_reliability_percent=current_reliability,
                current_hallucination_percent=current_hallucination,
                current_overall_score=current_overall,
            )

            await self.opt_repo.upsert_simulation(
                optimization_run_id,
                {
                    "current_cost_per_request_usd": sim_result.current_cost_per_request_usd,
                    "optimized_cost_per_request_usd": sim_result.optimized_cost_per_request_usd,
                    "current_latency_ms": sim_result.current_latency_ms,
                    "optimized_latency_ms": sim_result.optimized_latency_ms,
                    "current_reliability_percent": sim_result.current_reliability_percent,
                    "optimized_reliability_percent": sim_result.optimized_reliability_percent,
                    "current_hallucination_percent": sim_result.current_hallucination_percent,
                    "optimized_hallucination_percent": sim_result.optimized_hallucination_percent,
                    "current_overall_score": sim_result.current_overall_score,
                    "optimized_overall_score": sim_result.optimized_overall_score,
                    "simulation_details": sim_result.simulation_details,
                    "confidence_score": sim_result.confidence_score,
                },
            )

            # ── Before/After ──────────────────────────────────────────────────
            top_wins = [
                r["title"] for r in all_recommendations[:3] if r.get("title")
            ]
            narrative = (
                f"Applying {len(all_recommendations)} optimizations could reduce costs by "
                f"~{round(cost_result.total_projected_savings_percent)}%, improve latency by "
                f"~{round(routing_result.estimated_latency_reduction_percent)}%, and raise the "
                f"Aura Score from {round(current_overall)} to "
                f"{round(sim_result.optimized_overall_score)}."
            )

            await self.opt_repo.upsert_before_after(
                optimization_run_id,
                {
                    "metrics": sim_result.metrics_for_display,
                    "narrative": narrative,
                    "top_wins": top_wins,
                },
            )

            # ── Scores ────────────────────────────────────────────────────────
            score_dims = {
                "model": len(model_result.recommendations) * 20.0,
                "prompt": len(prompt_result.optimizations) * 15.0,
                "routing": routing_result.estimated_latency_reduction_percent,
                "reliability": reliability_result.projected_reliability_gain_percent * 5.0,
                "security": len(security_result.findings) * 10.0,
                "cost": cost_result.total_projected_savings_percent,
            }
            scores_data = [
                {
                    "optimization_run_id": str(optimization_run_id),
                    "dimension": dim,
                    "opportunity_score": min(100.0, score),
                    "num_recommendations": len(
                        [r for r in all_recommendations if r.get("category") == dim]
                    ),
                }
                for dim, score in score_dims.items()
            ]
            await self.opt_repo.bulk_create_scores(scores_data)

            # ── Knowledge ─────────────────────────────────────────────────────
            for rec in all_recommendations[:5]:
                await self.opt_repo.create_knowledge_entry(
                    repo_id,
                    optimization_run_id,
                    {
                        "category": rec.get("category", "general"),
                        "pattern": rec.get("current_state", "")[:500],
                        "recommendation": rec.get("recommended_change", "")[:500],
                        "projected_savings_percent": rec.get(
                            "projected_cost_savings_percent"
                        ),
                        "confidence": rec.get("confidence", 0.7),
                        "framework": frameworks[0] if frameworks else None,
                        "metadata": rec.get("metadata", {}),
                    },
                )

            # ── Complete ──────────────────────────────────────────────────────
            high_impact = len([
                r
                for r in all_recommendations
                if r.get("projected_cost_savings_percent", 0) > 50
                or r.get("priority", 99) <= 2
            ])
            opportunity_score = min(
                100.0,
                len(all_recommendations) * 6.0 + len(all_findings) * 2.0,
            )

            await self.opt_repo.update_status(
                optimization_run_id,
                OptimizationStatus.completed,
                completed_at=datetime.now(timezone.utc),
                overall_opportunity_score=round(opportunity_score, 1),
                projected_cost_savings_percent=cost_result.total_projected_savings_percent,
                projected_latency_reduction_percent=(
                    routing_result.estimated_latency_reduction_percent
                ),
                projected_reliability_gain_percent=(
                    reliability_result.projected_reliability_gain_percent
                ),
                confidence_score=sim_result.confidence_score,
                total_recommendations=len(all_recommendations),
                high_impact_count=high_impact,
                estimated_monthly_savings_usd=cost_result.estimated_monthly_savings_usd,
                summary=narrative,
            )

            log.info(
                "Optimization completed",
                findings=len(all_findings),
                recommendations=len(all_recommendations),
                patches=len(all_patches),
                opportunity_score=round(opportunity_score, 1),
            )

        except Exception as exc:
            log.error("Optimization pipeline failed", error=str(exc), exc_info=True)
            await self.opt_repo.update_status(
                optimization_run_id,
                OptimizationStatus.failed,
                error=str(exc)[:2000],
            )

    # ── Data fetchers ─────────────────────────────────────────────────────────

    async def _get_model_usages(self, repo_id: UUID) -> list[dict]:
        records = await self.repo_repo.get_models(repo_id)
        return [
            {
                "model_identifier": r.model_identifier,
                "provider": r.provider,
                "usage_count": r.usage_count,
                "function_name": r.function_name or "",
                # RepositoryModelUsage stores file_id (UUID FK), not a string path.
                # Use the stringified file_id as a stable identifier; the security /
                # reliability optimizers that actually open file contents use
                # _get_file_contents() which keys by the real path.
                "file_path": str(r.file_id) if r.file_id else "unknown",
            }
            for r in records
        ]

    async def _get_prompts(self, repo_id: UUID) -> list[dict]:
        records = await self.repo_repo.get_prompts(repo_id, skip=0, limit=200)
        return [
            {
                "id": str(r.id),
                "content": r.content,
                "prompt_type": r.prompt_type,
                # RepositoryPrompt has file_id (UUID FK), not a string file_path.
                "file_path": str(r.file_id) if r.file_id else "unknown",
                "function_name": r.function_name,
            }
            for r in records
        ]

    async def _get_tools(self, repo_id: UUID) -> list[dict]:
        records = await self.repo_repo.get_tools(repo_id)
        return [
            {
                "name": r.name,
                "tool_type": r.tool_type,
                # implementation_file is a string path column on RepositoryTool
                "file_path": r.implementation_file or "unknown",
                "framework": r.framework,
            }
            for r in records
        ]

    async def _get_frameworks(self, repo_id: UUID) -> list[str]:
        repo = await self.repo_repo.get_by_id(repo_id)
        return (repo.detected_frameworks or []) if repo else []

    async def _get_graph_nodes(self, repo_id: UUID) -> list[dict]:
        nodes = await self.repo_repo.get_graph_nodes(repo_id)
        return [
            {
                "node_type": n.node_type,
                "label": n.label,
                "properties": n.properties or {},
            }
            for n in nodes
        ]

    async def _get_graph_edges(self, repo_id: UUID) -> list[dict]:
        edges = await self.repo_repo.get_graph_edges(repo_id)
        return [
            {
                "source_node_id": e.source_node_id,
                "target_node_id": e.target_node_id,
                "edge_type": e.edge_type,
            }
            for e in edges
        ]

    async def _get_file_contents(self, repo_id: UUID) -> dict[str, str]:
        files = await self.repo_repo.get_files(repo_id, skip=0, limit=300)
        return {
            f.path: f.content_preview or ""
            for f in files
            if f.content_preview
        }

    async def _get_eval_scores(self, eval_run_id) -> list[dict]:
        """Return evaluation scores as list[{dimension, score}] dicts."""
        if not eval_run_id:
            return []
        try:
            from src.repositories.evaluation_repository import EvaluationRepository

            eval_repo = EvaluationRepository(self.session)
            run = await eval_repo.get_with_all_reports(eval_run_id)
            if not run or not run.scores:
                return []
            return [
                {"dimension": s.dimension, "score": s.score}
                for s in run.scores
            ]
        except Exception as exc:
            logger.warning(
                "Could not load evaluation scores",
                eval_run_id=str(eval_run_id),
                error=str(exc),
            )
            return []

    async def _get_analysis_findings(self, analysis_run_id) -> list[dict]:
        """Return analysis findings as plain dicts."""
        if not analysis_run_id:
            return []
        try:
            from src.repositories.analysis_repository import AnalysisRepository

            analysis_repo = AnalysisRepository(self.session)
            findings = await analysis_repo.get_findings(analysis_run_id)
            return [
                {
                    "category": f.category,
                    "severity": f.severity,
                    "title": f.title,
                    "description": f.description,
                }
                for f in findings
            ]
        except Exception as exc:
            logger.warning(
                "Could not load analysis findings",
                analysis_run_id=str(analysis_run_id),
                error=str(exc),
            )
            return []

    def _extract_current_cost(self, eval_scores: list[dict]) -> float | None:
        # Cost-per-request data originates from the analysis engine, not eval scores.
        # Return None so the CostOptimizer uses its baseline default.
        return None

    def _extract_current_latency(self, eval_scores: list[dict]) -> float | None:
        # Latency baseline can be inferred from an "latency" eval dimension if present.
        latency_score = next(
            (s["score"] for s in eval_scores if s.get("dimension") == "latency"),
            None,
        )
        if latency_score is not None:
            # Score is 0-100; map to ms: score 100 → 500ms, score 0 → 10 000ms
            return round(500 + (100 - latency_score) * 95, 1)
        return None

    def _extract_score(self, eval_scores: list[dict], dimension: str) -> float | None:
        return next(
            (s["score"] for s in eval_scores if s.get("dimension") == dimension),
            None,
        )

    def _prioritize(self, recommendations: list[dict]) -> list[dict]:
        """Sort by priority, then deduplicate near-identical titles."""
        seen_titles: set[str] = set()
        unique: list[dict] = []
        for r in sorted(recommendations, key=lambda x: x.get("priority", 99)):
            title = r.get("title", "")[:100]
            if title not in seen_titles:
                seen_titles.add(title)
                unique.append(r)
        # Re-number priorities 1..N
        for i, r in enumerate(unique, 1):
            r["priority"] = i
        return unique[:30]  # cap at 30 recommendations
