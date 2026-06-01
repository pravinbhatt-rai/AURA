"""
Copilot Service — The Brain
----------------------------
Orchestrates the full Copilot pipeline:
  1. Classify intent
  2. Gather context from all engines
  3. Extract evidence
  4. Call local LLM (Ollama) with structured context
  5. Parse and return grounded answer

This is what makes Aura Copilot different from a generic chatbot:
the LLM receives REAL repository data, not just the question.
"""
from __future__ import annotations

import time
import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from .intent_classifier import IntentClassifier
from .context_orchestrator import ContextOrchestrator
from .evidence_engine import EvidenceEngine
from .local_model_client import LocalModelClient

logger = structlog.get_logger(__name__)

INTENT_PROMPT_PREFIXES = {
    "architecture":   "Explain the architecture of this repository based on the context below.",
    "performance":    "Diagnose performance issues in this repository based on the context below.",
    "cost":           "Analyze cost and token usage for this repository based on the context below.",
    "prompt_quality": "Review prompt quality and identify issues based on the context below.",
    "hallucination":  "Analyze hallucination risks based on the evaluation and prompt data below.",
    "model":          "Recommend optimal model selection based on the data below.",
    "tool":           "Analyze tool usage and identify issues based on the context below.",
    "deployment":     "Diagnose deployment issues based on the observability data below.",
    "optimization":   "Identify top optimization opportunities based on the data below.",
    "security":       "Identify security issues and risks based on the analysis data below.",
    "memory":         "Explain the memory and retrieval system based on the context below.",
    "general":        "Answer this question about the repository based on the context below.",
}


class CopilotService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.intent_classifier = IntentClassifier()
        self.context_orchestrator = ContextOrchestrator(session)
        self.evidence_engine = EvidenceEngine()
        self.llm = LocalModelClient.from_settings()

    async def chat(
        self,
        question: str,
        repository_id: UUID | None = None,
        session_id: UUID | None = None,
        conversation_history: list[dict] | None = None,
        model: str | None = None,
    ) -> dict:
        """
        Main Copilot chat method.
        Returns: {answer, intent, confidence, evidence, recommendations, latency_ms, tokens_used}
        """
        start = time.monotonic()
        if model:
            self.llm.model = model

        # 1. Classify intent
        intent = self.intent_classifier.classify(question)
        logger.info("Intent classified",
                    intent=intent.intent_type,
                    confidence=intent.confidence,
                    keywords=intent.matched_keywords[:3])

        # 2. Gather context
        ctx = None
        if repository_id:
            ctx = await self.context_orchestrator.gather(repository_id, intent, question)

        # 3. Extract evidence
        evidence_items = []
        if ctx:
            evidence_items = self.evidence_engine.extract(ctx, intent.intent_type, question)

        # 4. Build LLM prompt
        prompt = self._build_prompt(
            question=question,
            intent=intent.intent_type,
            ctx=ctx,
            evidence=evidence_items,
            history=conversation_history or [],
        )

        # 5. Call LLM
        answer, tokens_used = await self.llm.complete(
            user_message=prompt,
            temperature=0.3,
            max_tokens=1500,
        )

        # 6. Extract recommendations from analysis
        recommendations = self._extract_recommendations(ctx, intent.intent_type)

        latency_ms = (time.monotonic() - start) * 1000

        return {
            "answer": answer,
            "intent": intent.intent_type,
            "confidence": min(intent.confidence + 0.1, 1.0),  # slight boost for grounded answers
            "evidence": [
                {
                    "source": e.source,
                    "title": e.title,
                    "content": e.content[:300],
                    "citation": e.citation,
                    "relevance_score": e.relevance_score,
                    "file_path": e.file_path,
                }
                for e in evidence_items
            ],
            "recommendations": recommendations,
            "latency_ms": round(latency_ms, 1),
            "tokens_used": tokens_used,
            "model_used": self.llm.model,
            "sources_used": ctx.sources_used if ctx else [],
        }

    def _build_prompt(
        self,
        question: str,
        intent: str,
        ctx,
        evidence: list,
        history: list[dict],
    ) -> str:
        parts = []

        # Include last 3 messages of conversation history
        if history:
            recent = history[-6:]  # last 3 Q&A pairs
            parts.append("## Previous Conversation")
            for msg in recent:
                role = "User" if msg.get("role") == "user" else "Aura"
                parts.append(f"**{role}:** {msg.get('content', '')[:300]}")
            parts.append("")

        # Add repository context
        if ctx:
            parts.append(ctx.to_prompt_context(question, intent))
            parts.append("")

        # Add evidence citations
        if evidence:
            parts.append(self.evidence_engine.to_prompt_citations(evidence))
            parts.append("")

        # Add intent-specific instruction
        prefix = INTENT_PROMPT_PREFIXES.get(intent, INTENT_PROMPT_PREFIXES["general"])
        parts.append(f"## Your Task\n{prefix}")
        parts.append("")
        parts.append(f"## User Question\n{question}")

        if not ctx:
            parts.append(
                "\n*Note: No repository context available. "
                "To get repository-specific answers, import and analyze a repository first.*"
            )

        return "\n".join(parts)

    def _extract_recommendations(self, ctx, intent: str) -> list[dict]:
        """Extract top recommendations relevant to the intent."""
        if not ctx:
            return []
        recs = []

        for opt in (ctx.optimization_recs or [])[:3]:
            recs.append({
                "title": opt.get("title", ""),
                "action": opt.get("description", ""),
                "impact": f"~{opt.get('projected_cost_savings_percent', 0):.0f}% cost savings" if opt.get("projected_cost_savings_percent") else "performance improvement",
                "confidence": opt.get("confidence", 0.7),
            })

        # Intent-specific recommendations
        if intent == "model" and ctx.routing_rules:
            for rule in ctx.routing_rules[:2]:
                recs.append({
                    "title": f"Use {rule.get('recommended_model', '')} for {rule.get('task_type', '')} tasks",
                    "action": rule.get("rationale", ""),
                    "impact": f"~{rule.get('savings', 0):.0f}% cost reduction" if rule.get("savings") else "cost optimization",
                    "confidence": rule.get("confidence", 0.7),
                })

        return recs[:5]
