"""
Intent Classifier
-----------------
Classifies natural language questions into structured intents.
Pure rule-based — zero LLM calls. Fast and deterministic.

The intent drives which data sources the ContextOrchestrator queries.
"""
from __future__ import annotations

from dataclasses import dataclass

INTENT_PATTERNS: dict[str, list[str]] = {
    "architecture": [
        "architecture", "structure", "design", "pattern", "dependency", "how is",
        "how does it", "explain", "overview", "what is", "describe",
        "where is", "find", "locate", "which file", "which module",
    ],
    "performance": [
        "slow", "latency", "performance", "speed", "fast", "timeout", "bottleneck",
        "why is it slow", "p95", "p99", "response time", "throughput",
    ],
    "cost": [
        "cost", "expensive", "token", "price", "billing", "spend", "budget",
        "how much", "cheaper", "save money", "reduce cost", "roi",
    ],
    "prompt_quality": [
        "prompt", "instruction", "system message", "template", "prompt injection",
        "prompt quality", "which prompt", "bad prompt",
    ],
    "hallucination": [
        "hallucin", "fabricat", "wrong answer", "incorrect", "made up", "false",
        "inaccurate", "why did it say", "why did the agent",
    ],
    "model": [
        "model", "gpt", "claude", "gemini", "llm", "which model", "best model",
        "model selection", "model cost", "model quality",
    ],
    "tool": [
        "tool", "function", "capability", "plugin", "api call", "tool failure",
        "tool error", "tool latency",
    ],
    "deployment": [
        "deploy", "deployment", "production", "release", "rollback", "version",
        "outage", "incident", "why is it failing", "endpoint",
    ],
    "optimization": [
        "optim", "improve", "refactor", "better", "suggestion", "recommend",
        "fix", "opportunity", "what should i change",
    ],
    "security": [
        "security", "injection", "vulnerability", "unsafe", "attack", "exploit",
        "secret", "credential", "api key leak",
    ],
    "memory": [
        "memory", "retrieval", "rag", "vector", "context", "remember", "store",
        "knowledge base",
    ],
    "general": [],  # fallback
}

COPILOT_KEYWORDS = {
    "architecture": 0,
    "performance": 1,
    "cost": 2,
    "prompt_quality": 3,
    "hallucination": 4,
    "model": 5,
    "tool": 6,
    "deployment": 7,
    "optimization": 8,
    "security": 9,
    "memory": 10,
    "general": 11,
}


@dataclass
class Intent:
    intent_type: str
    confidence: float
    matched_keywords: list[str]
    secondary_intents: list[str]


class IntentClassifier:
    """
    Rule-based intent classifier.
    Returns the primary intent + secondary intents with confidence scores.
    """

    def classify(self, question: str) -> Intent:
        q = question.lower()
        scores: dict[str, float] = {}
        matched: dict[str, list[str]] = {}

        for intent, keywords in INTENT_PATTERNS.items():
            if not keywords:
                continue
            hits = [kw for kw in keywords if kw in q]
            if hits:
                # More specific keywords (longer) get higher weight
                score = sum(len(kw) * 0.1 + 0.3 for kw in hits)
                scores[intent] = round(min(score, 1.0), 2)
                matched[intent] = hits

        if not scores:
            return Intent(
                intent_type="general",
                confidence=0.4,
                matched_keywords=[],
                secondary_intents=[],
            )

        # Sort by score descending
        ranked = sorted(scores.items(), key=lambda x: -x[1])
        primary_intent, primary_score = ranked[0]
        secondary = [i for i, _ in ranked[1:3]]

        return Intent(
            intent_type=primary_intent,
            confidence=primary_score,
            matched_keywords=matched.get(primary_intent, []),
            secondary_intents=secondary,
        )

    def get_context_sources(self, intent: Intent) -> list[str]:
        """Return ordered list of data sources to query for this intent."""
        source_map: dict[str, list[str]] = {
            "architecture":   ["tree_index", "knowledge_graph", "agent_dna", "memory"],
            "performance":    ["observability", "evaluation", "optimization", "analysis"],
            "cost":           ["optimization", "analysis", "evaluation", "model_intelligence"],
            "prompt_quality": ["analysis", "evaluation", "prompt_patterns", "memory"],
            "hallucination":  ["evaluation", "analysis", "prompt_patterns", "observability"],
            "model":          ["model_intelligence", "analysis", "optimization", "routing_rules"],
            "tool":           ["analysis", "knowledge_graph", "observability", "evaluation"],
            "deployment":     ["deployment", "observability", "memory", "evaluation"],
            "optimization":   ["optimization", "analysis", "learning_engine", "model_intelligence"],
            "security":       ["analysis", "prompt_patterns", "memory", "knowledge_graph"],
            "memory":         ["knowledge_graph", "tree_index", "analysis", "memory"],
            "general":        ["tree_index", "memory", "analysis", "agent_dna"],
        }
        sources = source_map.get(intent.intent_type, source_map["general"])
        # Always include memory as a background source
        if "memory" not in sources:
            sources.append("memory")
        return sources
