"""
Evidence Engine
---------------
Extracts citations and evidence from the assembled context.
Every Copilot answer is backed by evidence — no unsupported claims.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .context_orchestrator import AssembledContext


@dataclass
class Evidence:
    source: str          # "analysis_finding", "optimization_rec", "evaluation_score", etc.
    title: str
    content: str
    citation: str        # human-readable reference e.g. "Analysis Finding #3"
    relevance_score: float  # 0-1
    file_path: str | None = None
    metadata: dict = field(default_factory=dict)


class EvidenceEngine:
    """
    Extracts ranked evidence from assembled context.
    Called after ContextOrchestrator, before LLM call.
    """

    def extract(
        self,
        ctx: AssembledContext,
        intent_type: str,
        question: str,
    ) -> list[Evidence]:
        evidence: list[Evidence] = []
        q = question.lower()

        # Extract from analysis findings
        for i, f in enumerate(ctx.analysis_findings):
            relevance = self._relevance(q, f.get("title", "") + " " + f.get("description", ""))
            if relevance > 0.2:
                evidence.append(Evidence(
                    source="analysis_finding",
                    title=f.get("title", "Analysis Finding"),
                    content=f.get("description", ""),
                    citation=f"Analysis Finding ({f.get('severity', 'info').upper()})",
                    relevance_score=relevance,
                    file_path=f.get("file_path"),
                    metadata={"severity": f.get("severity"), "category": f.get("category")},
                ))

        # Extract from optimization recommendations
        for r in ctx.optimization_recs:
            relevance = self._relevance(q, r.get("title", "") + " " + r.get("description", ""))
            if relevance > 0.15:
                evidence.append(Evidence(
                    source="optimization_recommendation",
                    title=r.get("title", "Optimization Opportunity"),
                    content=r.get("description", ""),
                    citation=f"Optimization Recommendation (priority {r.get('priority', '?')})",
                    relevance_score=relevance,
                    metadata={"savings": r.get("projected_cost_savings_percent")},
                ))

        # Extract from memory
        for m in ctx.memory_entries:
            relevance = self._relevance(q, m.get("content", ""))
            if relevance > 0.2:
                evidence.append(Evidence(
                    source="repository_memory",
                    title=f"Repository Memory: {m.get('key', '')}",
                    content=m.get("content", ""),
                    citation=f"Memory [{m.get('layer', 'general')}]",
                    relevance_score=relevance,
                    metadata={"layer": m.get("layer")},
                ))

        # Intent-specific evidence
        if intent_type == "cost":
            for m in ctx.model_insights:
                evidence.append(Evidence(
                    source="model_intelligence",
                    title=f"Model: {m.get('model', '')}",
                    content=f"${m.get('cost_input_per_1m', 0):.2f}/1M input tokens, hallucination rate: {m.get('hallucination_rate', 0):.1%}",
                    citation=f"Model Registry: {m.get('model', '')}",
                    relevance_score=0.8,
                ))
            for r in ctx.routing_rules[:2]:
                evidence.append(Evidence(
                    source="routing_intelligence",
                    title=f"Routing: {r.get('task_type', '')} → {r.get('recommended_model', '')}",
                    content=r.get("rationale", ""),
                    citation=f"Routing Rule (confidence {r.get('confidence', 0):.0%})",
                    relevance_score=0.75,
                ))

        if intent_type == "architecture" and ctx.agent_dna:
            dna = ctx.agent_dna
            evidence.append(Evidence(
                source="agent_dna",
                title=f"Agent DNA: {dna.get('agent_type', '')} ({dna.get('framework', '')})",
                content=f"Architecture pattern: {dna.get('architecture_pattern', '')}. Complexity: {dna.get('complexity_score', 0):.1f}/10. Risk: {dna.get('risk_score', 0):.1f}/10.",
                citation="Agent DNA Analysis",
                relevance_score=0.9,
            ))

        if intent_type == "performance" and ctx.architecture_metrics:
            m = ctx.architecture_metrics
            evidence.append(Evidence(
                source="architecture_metrics",
                title="Architecture Metrics",
                content=f"Complexity: {m.get('complexity_score', 0):.1f}/10. Bottlenecks: {', '.join(m.get('bottlenecks', [])[:3])}",
                citation="Architecture Analysis",
                relevance_score=0.85,
            ))

        # Sort by relevance desc, cap at 5
        evidence.sort(key=lambda x: -x.relevance_score)
        return evidence[:5]

    def to_prompt_citations(self, evidence: list[Evidence]) -> str:
        """Format evidence as citation block for the LLM prompt."""
        if not evidence:
            return ""
        lines = ["## Evidence Sources"]
        for i, e in enumerate(evidence, 1):
            lines.append(f"\n[{i}] **{e.citation}**")
            lines.append(f"    {e.content[:200]}")
            if e.file_path:
                lines.append(f"    File: `{e.file_path}`")
        return "\n".join(lines)

    def _relevance(self, question: str, text: str) -> float:
        """Simple word overlap relevance score."""
        if not text:
            return 0.0
        q_words = set(question.lower().split())
        t_words = set(text.lower().split())
        # Remove common stopwords
        stopwords = {"the", "a", "an", "is", "are", "what", "how", "why", "which"}
        q_words -= stopwords
        if not q_words:
            return 0.3
        overlap = len(q_words & t_words)
        return round(min(overlap / len(q_words), 1.0), 2)
