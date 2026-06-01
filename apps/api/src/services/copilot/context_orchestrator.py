"""
Context Orchestrator
---------------------
Gathers context from ALL existing Aura engines.
Assembles a rich structured context for the Copilot to reason over.

This is what makes the Copilot intelligent — it reads from real data,
not from generic LLM knowledge.

Sources (in priority order per intent):
  1. Repository Tree Index    — structural understanding
  2. Knowledge Graph          — relationships + dependencies
  3. Repository Memory        — history + decisions
  4. Analysis Results         — findings + issues
  5. Evaluation Results       — scores + test outcomes
  6. Optimization Results     — improvement opportunities
  7. Observability Data       — runtime metrics
  8. Learning Engine          — accumulated patterns
  9. Agent DNA                — agent fingerprint
"""
from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from .intent_classifier import Intent

logger = structlog.get_logger(__name__)

MAX_CONTEXT_ITEMS = 10  # per source
CACHE_TTL_SECONDS = 120  # 2 minutes


class AssembledContext:
    """The gathered context for a question."""

    def __init__(self) -> None:
        self.repository_info: dict = {}
        self.tree_summary: str = ""
        self.architecture_role: str = ""
        self.agent_dna: dict = {}
        self.analysis_findings: list[dict] = []
        self.optimization_recs: list[dict] = []
        self.evaluation_scores: dict = {}
        self.memory_entries: list[dict] = []
        self.model_insights: list[dict] = []
        self.routing_rules: list[dict] = []
        self.prompt_patterns: list[dict] = []
        self.observability_metrics: dict = {}
        self.architecture_metrics: dict = {}
        self.knowledge_graph_summary: str = ""
        self.skills: list[dict] = []
        self.sources_used: list[str] = []

    def to_prompt_context(self, question: str, intent: str) -> str:
        """Format context into a structured prompt context block."""
        parts = [f"## Repository Context\n"]

        if self.repository_info:
            name = self.repository_info.get("name", "unknown")
            frameworks = ", ".join(self.repository_info.get("frameworks", []) or [])
            parts.append(f"**Repository:** {name}")
            if frameworks:
                parts.append(f"**Framework:** {frameworks}")

        if self.agent_dna:
            parts.append(f"**Agent Type:** {self.agent_dna.get('agent_type', 'unknown')}")
            parts.append(f"**Architecture Pattern:** {self.agent_dna.get('architecture_pattern', 'unknown')}")
            risk = self.agent_dna.get('risk_score', 0)
            if risk > 5:
                parts.append(f"**⚠️ Risk Score:** {risk:.1f}/10")

        if self.tree_summary:
            parts.append(f"\n**Structure:** {self.tree_summary}")

        if self.analysis_findings:
            parts.append("\n## Analysis Findings")
            for f in self.analysis_findings[:5]:
                sev = f.get("severity", "info").upper()
                parts.append(f"- [{sev}] {f.get('title', '')}: {f.get('description', '')[:150]}")

        if self.optimization_recs:
            parts.append("\n## Optimization Opportunities")
            for r in self.optimization_recs[:3]:
                savings = r.get("projected_cost_savings_percent")
                saving_str = f" (~{savings:.0f}% savings)" if savings else ""
                parts.append(f"- {r.get('title', '')}{saving_str}")

        if self.evaluation_scores:
            parts.append("\n## Evaluation Scores")
            for dim, score in self.evaluation_scores.items():
                parts.append(f"- {dim}: {score:.0f}/100")

        if self.model_insights:
            parts.append("\n## Model Usage")
            for m in self.model_insights[:3]:
                parts.append(f"- {m.get('model', '')}: {m.get('tier', '')} tier, ${m.get('cost_input_per_1m', 0):.2f}/1M tokens")

        if self.routing_rules:
            parts.append("\n## Routing Intelligence")
            for r in self.routing_rules[:3]:
                parts.append(f"- {r.get('task_type', '')} → {r.get('recommended_model', '')} (conf: {r.get('confidence', 0):.0%})")

        if self.memory_entries:
            parts.append("\n## Memory (Historical Context)")
            for m in self.memory_entries[:3]:
                parts.append(f"- [{m.get('layer', '')}] {m.get('content', '')[:150]}")

        if self.architecture_metrics:
            m = self.architecture_metrics
            if m.get("architecture_smells"):
                parts.append(f"\n**Architecture Smells:** {', '.join(m['architecture_smells'][:3])}")
            if m.get("bottlenecks"):
                parts.append(f"**Bottlenecks:** {', '.join(m['bottlenecks'][:3])}")

        return "\n".join(parts)


class ContextOrchestrator:
    """
    Gathers context from all Aura engines for a given question.
    Returns an AssembledContext ready for the LLM.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def gather(
        self,
        repository_id: UUID,
        intent: Intent,
        question: str,
    ) -> AssembledContext:
        ctx = AssembledContext()
        sources = intent.get_context_sources(intent) if hasattr(intent, "get_context_sources") else []

        # Always get repository base info
        await self._load_repository_info(ctx, repository_id)

        # Load based on intent sources
        source_loaders = {
            "tree_index":       self._load_tree_index,
            "knowledge_graph":  self._load_knowledge_graph,
            "agent_dna":        self._load_agent_dna,
            "analysis":         self._load_analysis,
            "evaluation":       self._load_evaluation,
            "optimization":     self._load_optimization,
            "memory":           self._load_memory,
            "model_intelligence": self._load_model_intelligence,
            "routing_rules":    self._load_routing_rules,
            "prompt_patterns":  self._load_prompt_patterns,
            "observability":    self._load_observability,
            "learning_engine":  self._load_learning,
            "deployment":       self._load_deployment,
        }

        for source in sources:
            loader = source_loaders.get(source)
            if loader:
                try:
                    await loader(ctx, repository_id)
                    ctx.sources_used.append(source)
                except Exception as exc:
                    logger.debug(f"Context source {source} failed (non-fatal)", error=str(exc))

        return ctx

    # ── Loaders ─────────────────────────────────────────────────────────────

    async def _load_repository_info(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.repository_repository import RepositoryRepository
        repo = await RepositoryRepository(self.session).get_by_id(repo_id)
        if repo:
            ctx.repository_info = {
                "name": repo.name,
                "frameworks": repo.detected_frameworks or [],
                "file_count": repo.file_count,
                "primary_language": repo.primary_language,
                "architecture_summary": repo.architecture_summary,
            }

    async def _load_agent_dna(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.learning_repository import LearningRepository
        dna = await LearningRepository(self.session).get_agent_dna(repo_id)
        if dna:
            ctx.agent_dna = {
                "agent_type": dna.agent_type,
                "framework": dna.framework,
                "architecture_pattern": dna.architecture_pattern,
                "memory_strategy": dna.memory_strategy,
                "tool_strategy": dna.tool_strategy,
                "complexity_score": dna.complexity_score,
                "risk_score": dna.risk_score,
                "models": dna.models or [],
                "tools": dna.tools or [],
            }

    async def _load_tree_index(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.reasoning_repository import ReasoningRepository
        reason_repo = ReasoningRepository(self.session)
        nodes = await reason_repo.get_tree_nodes(repo_id)
        if nodes:
            agent_nodes = [n for n in nodes if n.node_type == "agent"]
            tool_nodes = [n for n in nodes if n.node_type == "tool"]
            ctx.tree_summary = (
                f"{len(nodes)} nodes — "
                f"{len(agent_nodes)} agents, {len(tool_nodes)} tools"
            )

    async def _load_knowledge_graph(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.repository_repository import RepositoryRepository
        repo_repo = RepositoryRepository(self.session)
        nodes = await repo_repo.get_graph_nodes(repo_id)
        agent_nodes = [n for n in nodes if n.node_type == "agent"]
        ctx.knowledge_graph_summary = (
            f"{len(nodes)} graph nodes, {len(agent_nodes)} agent nodes"
        )

    async def _load_analysis(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.analysis_repository import AnalysisRepository
        analysis_repo = AnalysisRepository(self.session)
        # Get the latest analysis run for this repository
        runs = await analysis_repo.get_by_repository(repo_id, skip=0, limit=1)
        if runs:
            run = runs[0]
            findings = await analysis_repo.get_findings(run.id)
            ctx.analysis_findings = [
                {
                    "category": f.category,
                    "severity": f.severity,
                    "title": f.title,
                    "description": f.description[:200],
                    "file_path": f.file_path,
                }
                for f in findings[:MAX_CONTEXT_ITEMS]
            ]

    async def _load_evaluation(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.evaluation_repository import EvaluationRepository
        eval_repo = EvaluationRepository(self.session)
        runs = await eval_repo.get_by_repository(repo_id, skip=0, limit=1)
        if runs:
            run = runs[0]
            scores = await eval_repo.get_by_id(run.id)
            if scores:
                ctx.evaluation_scores = {
                    "overall": run.overall_score or 0,
                    "certification": run.certification_level or "none",
                    "tests_passed": run.tests_passed,
                    "tests_total": run.total_tests,
                }

    async def _load_optimization(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.optimization_repository import OptimizationRepository
        opt_repo = OptimizationRepository(self.session)
        runs = await opt_repo.get_by_repository(repo_id, skip=0, limit=1)
        if runs:
            run = runs[0]
            recs = await opt_repo.get_recommendations(run.id, priority_max=5)
            ctx.optimization_recs = [
                {
                    "title": r.title,
                    "category": r.category,
                    "priority": r.priority,
                    "projected_cost_savings_percent": r.projected_cost_savings_percent,
                    "confidence": r.confidence,
                    "description": r.description[:150],
                }
                for r in recs[:5]
            ]

    async def _load_memory(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.reasoning_repository import ReasoningRepository
        reason_repo = ReasoningRepository(self.session)
        entries = await reason_repo.get_memory(repo_id)
        ctx.memory_entries = [
            {
                "layer": e.layer,
                "key": e.key,
                "content": e.content[:200],
                "importance": e.importance,
            }
            for e in sorted(entries, key=lambda x: -x.importance)[:5]
        ]

    async def _load_model_intelligence(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.learning_repository import LearningRepository
        learn_repo = LearningRepository(self.session)
        models = await learn_repo.get_model_intelligence()
        ctx.model_insights = [
            {
                "model": m.model_identifier,
                "provider": m.provider,
                "tier": "frontier" if (m.observed_cost_input_per_1m or 0) > 2 else "standard",
                "cost_input_per_1m": m.observed_cost_input_per_1m or m.avg_cost_per_1k_tokens_usd * 1000,
                "hallucination_rate": m.hallucination_rate,
                "success_rate": m.success_rate,
            }
            for m in models[:5]
        ]

    async def _load_routing_rules(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.learning_repository import LearningRepository
        learn_repo = LearningRepository(self.session)
        rules = await learn_repo.get_routing_rules()
        ctx.routing_rules = [
            {
                "task_type": r.task_type,
                "recommended_model": r.recommended_model,
                "confidence": r.confidence,
                "savings": r.avg_cost_savings_vs_gpt4o,
                "rationale": r.rationale[:100] if r.rationale else "",
            }
            for r in rules[:5]
        ]

    async def _load_prompt_patterns(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.repository_repository import RepositoryRepository
        repo_repo = RepositoryRepository(self.session)
        prompts = await repo_repo.get_prompts(repo_id, skip=0, limit=5)
        ctx.prompt_patterns = [
            {
                "prompt_type": p.prompt_type,
                "content_preview": (p.content or "")[:100],
                "token_count": max(1, len(p.content or "") // 4),
            }
            for p in prompts[:5]
        ]

    async def _load_observability(self, ctx: AssembledContext, repo_id: UUID) -> None:
        pass  # Future: query obs_traces + obs_metrics for this repo's deployments

    async def _load_learning(self, ctx: AssembledContext, repo_id: UUID) -> None:
        from src.repositories.learning_repository import LearningRepository
        learn_repo = LearningRepository(self.session)
        dna = await learn_repo.get_agent_dna(repo_id)
        if dna and dna.agent_type:
            patterns = await learn_repo.get_top_patterns_for_type(dna.agent_type)
            ctx.skills = [
                {"name": p.name, "success_rate": p.success_rate, "confidence": p.confidence}
                for p in patterns[:3]
            ]

    async def _load_deployment(self, ctx: AssembledContext, repo_id: UUID) -> None:
        pass  # Future: query deployments + deployment_logs for this repo
