"""
Executive Report Service
------------------------
Generates executive-level summaries for repositories.
Uses structured data from all engines — not just generic LLM output.
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from .context_orchestrator import ContextOrchestrator
from .local_model_client import LocalModelClient

logger = structlog.get_logger(__name__)

REPORT_PROMPTS = {
    "full": "Generate a comprehensive executive summary of this AI agent repository. Cover: overall health, key findings, main risks, top opportunities, and recommended next steps. Be specific and data-driven.",
    "architecture": "Summarize the architecture quality of this repository. Focus on: design patterns, complexity, dependencies, bottlenecks, and refactoring opportunities.",
    "cost": "Summarize the cost efficiency of this AI agent repository. Focus on: model costs, token usage, optimization opportunities, and estimated monthly savings.",
    "deployment": "Summarize the deployment health of this repository. Focus on: reliability, performance, incidents, and improvements.",
    "ai_health": "Summarize the AI system health — prompts, models, evaluations, hallucination risk, and reliability.",
}


class ExecutiveReportService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.context_orchestrator = ContextOrchestrator(session)
        self.llm = LocalModelClient.from_settings()

    async def generate(
        self,
        repository_id: UUID,
        report_type: str = "full",
    ) -> dict:
        """Generate an executive report. Returns structured report dict."""
        from .intent_classifier import Intent

        # Use a broad intent to gather all context
        broad_intent = Intent(
            intent_type="general",
            confidence=0.8,
            matched_keywords=[],
            secondary_intents=["architecture", "cost", "performance"],
        )
        # Override sources for full report
        all_sources = [
            "tree_index", "agent_dna", "analysis", "evaluation",
            "optimization", "memory", "model_intelligence", "routing_rules",
        ]

        ctx = await self.context_orchestrator.gather(repository_id, broad_intent, "executive summary")

        # Build structured report without LLM first
        findings = self._extract_key_findings(ctx)
        metrics = self._compute_metrics(ctx)
        top_recs = self._top_recommendations(ctx)

        # Generate narrative with LLM
        prompt_context = ctx.to_prompt_context("executive summary", report_type)
        prompt = f"{prompt_context}\n\n{REPORT_PROMPTS.get(report_type, REPORT_PROMPTS['full'])}"

        narrative, tokens = await self.llm.complete(prompt, max_tokens=800)

        # Store in DB
        from src.repositories.copilot_repository import CopilotRepository
        copilot_repo = CopilotRepository(self.session)
        repo_name = ctx.repository_info.get("name", "Unknown Repository")

        report = await copilot_repo.upsert_executive_report(
            repository_id,
            report_type,
            {
                "title": f"Executive Report: {repo_name}",
                "executive_summary": narrative[:500],
                "key_findings": findings,
                "metrics": metrics,
                "recommendations": top_recs,
                "model_used": self.llm.model,
            }
        )

        return {
            "id": str(report.id),
            "repository_id": str(repository_id),
            "report_type": report_type,
            "title": report.title,
            "executive_summary": report.executive_summary,
            "key_findings": report.key_findings,
            "metrics": report.metrics,
            "recommendations": report.recommendations,
            "generated_at": report.created_at.isoformat(),
        }

    def _extract_key_findings(self, ctx) -> list[dict]:
        findings = []
        for f in (ctx.analysis_findings or [])[:5]:
            findings.append({
                "severity": f.get("severity", "info"),
                "finding": f.get("title", ""),
                "evidence": f.get("description", "")[:200],
            })
        return findings

    def _compute_metrics(self, ctx) -> dict:
        metrics: dict = {}
        if ctx.evaluation_scores:
            metrics["evaluation_score"] = ctx.evaluation_scores.get("overall", 0)
            metrics["certification"] = ctx.evaluation_scores.get("certification", "none")
        if ctx.agent_dna:
            metrics["complexity_score"] = ctx.agent_dna.get("complexity_score", 0)
            metrics["risk_score"] = ctx.agent_dna.get("risk_score", 0)
        if ctx.optimization_recs:
            total_savings = sum(
                r.get("projected_cost_savings_percent", 0) or 0
                for r in ctx.optimization_recs
            )
            metrics["optimization_opportunities"] = len(ctx.optimization_recs)
            metrics["estimated_cost_savings_percent"] = round(total_savings / max(len(ctx.optimization_recs), 1), 1)
        return metrics

    def _top_recommendations(self, ctx) -> list[dict]:
        recs = []
        for r in (ctx.optimization_recs or [])[:5]:
            recs.append({
                "title": r.get("title", ""),
                "impact": r.get("projected_cost_savings_percent"),
                "priority": r.get("priority", 5),
            })
        return recs
