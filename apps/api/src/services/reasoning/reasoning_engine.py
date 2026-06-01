"""
Repository Reasoning Engine
----------------------------
Answers natural language questions about repositories using structure-first reasoning.

Execution flow:
  Question → Intent Detection → Tree Navigation → Graph Traversal
  → Memory Retrieval → Context Assembly → Evidence → Answer

Philosophy: NO RAG. NO vector similarity as primary mechanism.
Primary signals: Repository Tree + Knowledge Graph + Memory.
Vectors used only as fallback tiebreaker.
"""
from __future__ import annotations

import re
import time
import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

# Intent → structural signals
INTENT_MAP = {
    "locate": {
        "keywords": ["where", "find", "locate", "which file", "what file", "path"],
        "strategy": "tree_search",
    },
    "explain": {
        "keywords": ["what is", "what does", "explain", "how does", "describe", "what are"],
        "strategy": "node_detail",
    },
    "diagnose": {
        "keywords": ["why", "cause", "reason", "slow", "failing", "error", "issue", "problem"],
        "strategy": "dependency_trace",
    },
    "cost": {
        "keywords": ["expensive", "cost", "token", "price", "billing", "model", "cheap"],
        "strategy": "model_search",
    },
    "architecture": {
        "keywords": ["architecture", "structure", "design", "pattern", "how built", "dependency"],
        "strategy": "graph_traverse",
    },
    "memory": {
        "keywords": ["memory", "remember", "history", "previous", "past", "decided", "why chosen"],
        "strategy": "memory_search",
    },
    "security": {
        "keywords": ["security", "injection", "vulnerability", "unsafe", "attack", "risk"],
        "strategy": "security_scan",
    },
    "performance": {
        "keywords": ["latency", "slow", "bottleneck", "performance", "fast", "speed", "timeout"],
        "strategy": "performance_trace",
    },
}

CONCEPT_EXTRACTORS = {
    "auth": ["authentication", "authorization", "login", "jwt", "session"],
    "deploy": ["deployment", "docker", "container", "k8s", "production"],
    "billing": ["billing", "payment", "stripe", "cost", "invoice"],
    "model": ["gpt", "claude", "gemini", "llm", "model", "openai", "anthropic"],
    "tool": ["tool", "function", "capability", "plugin"],
    "agent": ["agent", "crew", "workflow", "langgraph"],
    "database": ["database", "postgres", "redis", "sql", "query"],
    "api": ["api", "endpoint", "rest", "route", "http"],
}


class RepositoryReasoningEngine:
    """
    Structure-first reasoning engine.
    Answers questions by navigating the repository tree and knowledge graph.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def answer(
        self,
        question: str,
        repository_id: UUID,
        max_depth: int = 3,
    ) -> dict:
        """
        Answer a natural language question about a repository.
        Returns {intent, answer, evidence, confidence, latency_ms}.
        """
        start = time.monotonic()
        question_lower = question.lower()

        # 1. Detect intent
        intent, strategy = self._detect_intent(question_lower)

        # 2. Extract concepts from question
        concepts = self._extract_concepts(question_lower)

        # 3. Execute strategy
        evidence = []
        answer = ""
        confidence = 0.5

        if strategy == "tree_search":
            answer, evidence, confidence = await self._tree_search(
                repository_id, concepts, question_lower
            )
        elif strategy == "node_detail":
            answer, evidence, confidence = await self._explain_nodes(
                repository_id, concepts, question_lower
            )
        elif strategy == "dependency_trace":
            answer, evidence, confidence = await self._trace_dependencies(
                repository_id, concepts, question_lower
            )
        elif strategy == "model_search":
            answer, evidence, confidence = await self._find_models(
                repository_id, question_lower
            )
        elif strategy == "graph_traverse":
            answer, evidence, confidence = await self._traverse_architecture(
                repository_id, concepts
            )
        elif strategy == "memory_search":
            answer, evidence, confidence = await self._search_memory(
                repository_id, concepts, question_lower
            )
        elif strategy == "security_scan":
            answer, evidence, confidence = await self._security_scan(repository_id)
        elif strategy == "performance_trace":
            answer, evidence, confidence = await self._performance_trace(
                repository_id, concepts
            )
        else:
            answer, evidence, confidence = await self._general_search(
                repository_id, concepts, question_lower
            )

        if not answer:
            answer = await self._fallback_answer(repository_id, question_lower, concepts)
            confidence = 0.4

        latency_ms = (time.monotonic() - start) * 1000

        # 4. Log session
        await self._log_session(
            repository_id, question, intent, answer, evidence, confidence, latency_ms
        )

        return {
            "intent": intent,
            "answer": answer,
            "evidence": evidence[:5],
            "confidence": round(confidence, 2),
            "latency_ms": round(latency_ms, 1),
        }

    # ── Strategy implementations ──────────────────────────────────────────────

    async def _tree_search(
        self, repo_id: UUID, concepts: list[str], question: str
    ) -> tuple[str, list[dict], float]:
        """Find nodes matching the query concepts."""
        from src.repositories.reasoning_repository import ReasoningRepository
        reason_repo = ReasoningRepository(self.session)

        # Search node index for matching key concepts
        nodes = await reason_repo.search_node_index(repo_id, concepts, limit=5)
        evidence = []

        if not nodes:
            # Fall back to tree nodes by name
            tree_nodes = await reason_repo.get_tree_nodes(repo_id)
            matched = [
                n for n in tree_nodes
                if any(c in (n.name or "").lower() or c in (n.qualified_name or "").lower()
                       for c in concepts)
            ][:5]
            for n in matched:
                evidence.append({
                    "node_type": n.node_type,
                    "name": n.name,
                    "qualified_name": n.qualified_name,
                    "file_path": n.file_path,
                    "relevance": 0.7,
                })
        else:
            for ni in nodes:
                tree_node = await reason_repo.get_node_by_id(ni.tree_node_id) if hasattr(reason_repo, 'get_node_by_id') else None
                evidence.append({
                    "summary": ni.summary,
                    "purpose": ni.purpose,
                    "architecture_role": ni.architecture_role,
                    "key_concepts": ni.key_concepts,
                    "relevance": ni.confidence_score,
                })

        if not evidence:
            return "", [], 0.3

        locations = [e.get("qualified_name") or e.get("summary", "")[:50] for e in evidence]
        answer = (
            f"Found {len(evidence)} relevant location(s) for '{' '.join(concepts)}':\n"
            + "\n".join(f"• {loc}" for loc in locations[:3])
        )

        return answer, evidence, 0.75

    async def _explain_nodes(
        self, repo_id: UUID, concepts: list[str], question: str
    ) -> tuple[str, list[dict], float]:
        """Explain what nodes matching the query do."""
        from src.repositories.reasoning_repository import ReasoningRepository
        reason_repo = ReasoningRepository(self.session)

        nodes = await reason_repo.search_node_index(repo_id, concepts, limit=3)
        if not nodes:
            return "", [], 0.3

        evidence = [
            {
                "summary": n.summary,
                "purpose": n.purpose,
                "key_concepts": n.key_concepts,
                "architecture_role": n.architecture_role,
            }
            for n in nodes
        ]

        answer_parts = []
        for n in nodes[:3]:
            if n.summary:
                answer_parts.append(n.summary)
            if n.purpose:
                answer_parts.append(f"Purpose: {n.purpose}")

        answer = "\n".join(answer_parts) or "No detailed information available for this query."
        return answer, evidence, 0.80

    async def _trace_dependencies(
        self, repo_id: UUID, concepts: list[str], question: str
    ) -> tuple[str, list[dict], float]:
        """Diagnose issues by tracing dependency chains."""
        from src.repositories.reasoning_repository import ReasoningRepository
        from src.repositories.observability_repository import ObservabilityRepository

        reason_repo = ReasoningRepository(self.session)

        # Check architecture metrics for bottlenecks
        metrics = await reason_repo.get_architecture_metrics(repo_id)
        evidence = []

        if metrics and metrics.bottlenecks:
            evidence = [{"bottleneck": b, "type": "architecture"} for b in metrics.bottlenecks[:3]]

        # Search memory for known issues
        memory_entries = []
        try:
            from src.services.reasoning.memory_service import RepositoryMemoryService
            mem_svc = RepositoryMemoryService(self.session)
            memory_entries = await mem_svc.recall(repo_id, query_concepts=concepts, min_importance=6)
            evidence.extend([{"memory": m["content"][:200], "source": m["source"]} for m in memory_entries[:2]])
        except Exception:
            pass

        if not evidence:
            # Search node index
            nodes = await reason_repo.search_node_index(repo_id, concepts)
            if nodes:
                evidence = [{"summary": n.summary, "key_concepts": n.key_concepts} for n in nodes[:3]]

        if not evidence:
            return "", [], 0.3

        # Build diagnostic answer
        answer_parts = []
        if metrics and metrics.circular_deps_count > 0:
            answer_parts.append(f"⚠️ {metrics.circular_deps_count} circular dependencies detected")
        if memory_entries:
            answer_parts.append(f"Memory: {memory_entries[0]['content'][:200]}")
        if nodes := [e for e in evidence if "summary" in e]:
            answer_parts.append(f"Related code: {nodes[0]['summary']}")

        answer = "\n".join(answer_parts) or "No specific diagnosis found. Review architecture metrics."
        return answer, evidence, 0.70

    async def _find_models(
        self, repo_id: UUID, question: str
    ) -> tuple[str, list[dict], float]:
        """Find model usage and cost information."""
        from src.repositories.repository_repository import RepositoryRepository
        from src.services.analysis.model_registry import get_model_spec

        repo_repo = RepositoryRepository(self.session)
        model_usages = await repo_repo.get_models(repo_id)

        if not model_usages:
            return "No model usage detected in this repository.", [], 0.5

        evidence = []
        answer_lines = [f"Found {len(model_usages)} model(s) in use:"]

        total_cost = 0.0
        for usage in model_usages:
            spec = get_model_spec(usage.model_identifier)
            cost_info = ""
            if spec:
                cost_info = f"${spec.cost_input_per_1m_tokens}/1M input tokens"
                total_cost += spec.cost_input_per_1m_tokens * (usage.usage_count or 1)
            answer_lines.append(f"• {usage.model_identifier} ({cost_info})")
            evidence.append({
                "model": usage.model_identifier,
                "provider": usage.provider,
                "usage_count": usage.usage_count,
                "cost_info": cost_info,
            })

        if "expensive" in question or "cost" in question:
            most_expensive = max(model_usages, key=lambda m: m.usage_count or 0, default=None)
            if most_expensive:
                spec = get_model_spec(most_expensive.model_identifier)
                if spec and spec.tier in ("frontier", "advanced"):
                    answer_lines.append(
                        f"\n💡 {most_expensive.model_identifier} is a {spec.tier}-tier model. "
                        f"Consider alternatives for simple tasks."
                    )

        return "\n".join(answer_lines), evidence, 0.85

    async def _traverse_architecture(
        self, repo_id: UUID, concepts: list[str]
    ) -> tuple[str, list[dict], float]:
        """Traverse the architecture graph to explain structure."""
        from src.repositories.reasoning_repository import ReasoningRepository

        reason_repo = ReasoningRepository(self.session)

        tree_nodes = await reason_repo.get_tree_nodes(repo_id)
        metrics = await reason_repo.get_architecture_metrics(repo_id)

        agent_nodes = [n for n in tree_nodes if n.node_type == "agent"]
        tool_nodes = [n for n in tree_nodes if n.node_type == "tool"]

        answer_parts = [f"Repository architecture overview:"]

        if agent_nodes:
            answer_parts.append(f"• {len(agent_nodes)} agent(s): {', '.join(n.name for n in agent_nodes[:3])}")
        if tool_nodes:
            answer_parts.append(f"• {len(tool_nodes)} tool(s): {', '.join(n.name for n in tool_nodes[:5])}")
        if metrics:
            answer_parts.append(f"• {metrics.total_nodes} total nodes, depth {metrics.max_depth}")
            if metrics.circular_deps_count > 0:
                answer_parts.append(f"• ⚠️ {metrics.circular_deps_count} circular dependencies")
            if metrics.architecture_smells:
                answer_parts.append(f"• Architecture smells: {', '.join(metrics.architecture_smells[:2])}")

        evidence = [
            {"type": "agents", "count": len(agent_nodes), "names": [n.name for n in agent_nodes]},
            {"type": "tools", "count": len(tool_nodes), "names": [n.name for n in tool_nodes]},
        ]

        return "\n".join(answer_parts), evidence, 0.75

    async def _search_memory(
        self, repo_id: UUID, concepts: list[str], question: str
    ) -> tuple[str, list[dict], float]:
        """Search repository memory for historical context."""
        from src.services.reasoning.memory_service import RepositoryMemoryService

        mem_svc = RepositoryMemoryService(self.session)
        entries = await mem_svc.recall(repo_id, query_concepts=concepts or ["history"])

        if not entries:
            return "No memory entries found for this repository yet.", [], 0.4

        evidence = [{"layer": e["layer"], "content": e["content"][:200]} for e in entries[:5]]
        answer = f"Retrieved {len(entries)} memory entries:\n" + "\n".join(
            f"[{e['layer']}] {e['content'][:150]}" for e in entries[:3]
        )
        return answer, evidence, 0.80

    async def _security_scan(self, repo_id: UUID) -> tuple[str, list[dict], float]:
        """Check for known security issues from analysis and memory."""
        from src.repositories.reasoning_repository import ReasoningRepository
        from src.services.reasoning.memory_service import RepositoryMemoryService

        mem_svc = RepositoryMemoryService(self.session)
        sec_memories = await mem_svc.recall(repo_id, query_concepts=["security", "injection", "vulnerability"])

        reason_repo = ReasoningRepository(self.session)
        nodes = await reason_repo.search_node_index(repo_id, ["security", "auth", "injection"])

        evidence = []
        answer_parts = []

        if sec_memories:
            for m in sec_memories[:3]:
                evidence.append({"type": "memory", "content": m["content"][:200]})
                answer_parts.append(f"Known issue: {m['content'][:150]}")

        if nodes:
            for n in nodes[:2]:
                if "injection" in " ".join(n.key_concepts or []) or "security" in " ".join(n.key_concepts or []):
                    evidence.append({"type": "code", "summary": n.summary})
                    answer_parts.append(f"Security-relevant code: {n.summary}")

        if not answer_parts:
            return "No specific security issues found in memory. Run Analysis Engine for a full scan.", [], 0.5

        return "\n".join(answer_parts), evidence, 0.75

    async def _performance_trace(
        self, repo_id: UUID, concepts: list[str]
    ) -> tuple[str, list[dict], float]:
        """Trace performance bottlenecks."""
        from src.repositories.reasoning_repository import ReasoningRepository

        reason_repo = ReasoningRepository(self.session)
        metrics = await reason_repo.get_architecture_metrics(repo_id)

        evidence = []
        answer_parts = []

        if metrics:
            if metrics.bottlenecks:
                evidence = [{"bottleneck": b} for b in metrics.bottlenecks[:5]]
                answer_parts.append(f"Detected bottlenecks: {', '.join(metrics.bottlenecks[:3])}")
            if metrics.complexity_score > 7:
                answer_parts.append(f"High complexity score ({metrics.complexity_score:.1f}/10) may contribute to latency")
            if metrics.avg_fan_out > 5:
                answer_parts.append(f"High average fan-out ({metrics.avg_fan_out:.1f}) suggests excessive coupling")

        # Check for sequential tool chains from architecture
        tool_nodes = await reason_repo.get_tree_nodes(repo_id, node_type="tool")
        if len(tool_nodes) > 3:
            answer_parts.append(f"Found {len(tool_nodes)} tools — sequential execution could be parallelized")
            evidence.append({"tools": len(tool_nodes), "recommendation": "Consider parallel tool execution"})

        if not answer_parts:
            return "No specific performance bottlenecks detected in the current analysis.", [], 0.5

        return "\n".join(answer_parts), evidence, 0.72

    async def _general_search(
        self, repo_id: UUID, concepts: list[str], question: str
    ) -> tuple[str, list[dict], float]:
        """General fallback search combining tree + memory."""
        from src.repositories.reasoning_repository import ReasoningRepository

        reason_repo = ReasoningRepository(self.session)
        nodes = await reason_repo.search_node_index(repo_id, concepts or ["main"], limit=5)

        if nodes:
            evidence = [{"summary": n.summary, "purpose": n.purpose} for n in nodes[:3]]
            answer = "\n".join(
                f"• {n.summary}" + (f" — {n.purpose}" if n.purpose else "")
                for n in nodes[:3]
            )
            return answer, evidence, 0.60
        return "", [], 0.3

    async def _fallback_answer(
        self, repo_id: UUID, question: str, concepts: list[str]
    ) -> str:
        """Last resort — return repository overview."""
        from src.repositories.repository_repository import RepositoryRepository
        repo_repo = RepositoryRepository(self.session)
        repo = await repo_repo.get_by_id(repo_id)
        if not repo:
            return "Repository not found."
        return (
            f"Repository '{repo.name}' uses {repo.detected_frameworks or ['unknown']} framework(s) "
            f"with {repo.file_count} files. "
            f"Run the Tree Indexer for detailed structural analysis."
        )

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _detect_intent(self, question: str) -> tuple[str, str]:
        for intent, config in INTENT_MAP.items():
            if any(kw in question for kw in config["keywords"]):
                return intent, config["strategy"]
        return "general", "general_search"

    def _extract_concepts(self, question: str) -> list[str]:
        concepts = []
        for concept, keywords in CONCEPT_EXTRACTORS.items():
            if any(kw in question for kw in keywords):
                concepts.append(concept)
        # Also extract non-stopword nouns from the question
        stopwords = {"what", "where", "how", "why", "which", "does", "is", "are", "the", "a", "an", "in", "of"}
        words = [w for w in re.findall(r'\b[a-z]{3,}\b', question) if w not in stopwords]
        concepts.extend(words[:3])
        return list(dict.fromkeys(concepts))[:5]  # deduplicated, max 5

    async def _log_session(
        self,
        repo_id: UUID,
        question: str,
        intent: str,
        answer: str,
        evidence: list[dict],
        confidence: float,
        latency_ms: float,
    ) -> None:
        try:
            from src.repositories.reasoning_repository import ReasoningRepository
            reason_repo = ReasoningRepository(self.session)
            await reason_repo.log_reasoning_session({
                "repository_id": str(repo_id),
                "question": question,
                "intent": intent,
                "answer": answer[:2000],
                "evidence": evidence[:5],
                "traversal_path": [],
                "confidence": confidence,
                "latency_ms": latency_ms,
            })
        except Exception as exc:
            logger.warning("Failed to log reasoning session", error=str(exc))
