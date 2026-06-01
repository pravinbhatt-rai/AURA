from __future__ import annotations

import structlog
from dataclasses import dataclass, field

logger = structlog.get_logger(__name__)


@dataclass
class MemoryResult:
    total_retrievals: int
    retrieval_precision: float   # 0-100
    retrieval_recall: float      # 0-100
    context_relevance: float     # 0-100
    avg_retrieval_latency_ms: float
    chunk_hit_rate: float        # 0-100
    memory_score: float          # 0-100


class MemoryEvaluator:
    """
    Evaluates memory / RAG system performance from retrieval traces.

    When memory-retrieval data is not present (most simulated runs), falls back
    to a neutral default score of 75.0 across all dimensions so that the
    absence of a memory system does not disproportionately penalise the overall
    evaluation score.

    Scoring:
        memory_score = 0.4 × precision + 0.3 × recall + 0.3 × context_relevance

    All input dimensions are expected on the 0–100 scale.
    """

    DEFAULT_SCORE = 75.0

    def evaluate(self, memory_traces: list[dict]) -> MemoryResult:
        """
        Parameters
        ----------
        memory_traces:
            Each dict may include:
            - ``retrieved``   (bool)  – whether a retrieval was attempted
            - ``relevant``    (bool)  – whether the retrieved chunk was relevant
            - ``latency_ms``  (float) – retrieval latency
            - ``precision``   (float) – per-retrieval precision (0-1)
            - ``recall``      (float) – per-retrieval recall (0-1)
        """
        if not memory_traces:
            return MemoryResult(
                total_retrievals=0,
                retrieval_precision=self.DEFAULT_SCORE,
                retrieval_recall=self.DEFAULT_SCORE,
                context_relevance=self.DEFAULT_SCORE,
                avg_retrieval_latency_ms=0.0,
                chunk_hit_rate=self.DEFAULT_SCORE,
                memory_score=self.DEFAULT_SCORE,
            )

        total = len(memory_traces)
        hit_count = sum(1 for t in memory_traces if t.get("relevant", False))
        latencies = [
            float(t["latency_ms"])
            for t in memory_traces
            if t.get("latency_ms") is not None
        ]

        # Aggregate precision / recall from per-trace values (if present)
        precision_values = [
            float(t["precision"]) * 100
            for t in memory_traces
            if t.get("precision") is not None
        ]
        recall_values = [
            float(t["recall"]) * 100
            for t in memory_traces
            if t.get("recall") is not None
        ]

        retrieval_precision = (
            sum(precision_values) / len(precision_values)
            if precision_values
            else self.DEFAULT_SCORE
        )
        retrieval_recall = (
            sum(recall_values) / len(recall_values)
            if recall_values
            else self.DEFAULT_SCORE
        )
        chunk_hit_rate = (hit_count / total) * 100 if total > 0 else self.DEFAULT_SCORE
        # Context relevance approximated as the geometric mean of precision and recall
        context_relevance = (retrieval_precision * retrieval_recall) ** 0.5
        avg_latency = sum(latencies) / len(latencies) if latencies else 0.0

        memory_score = (
            0.4 * retrieval_precision
            + 0.3 * retrieval_recall
            + 0.3 * context_relevance
        )
        memory_score = min(100.0, max(0.0, memory_score))

        return MemoryResult(
            total_retrievals=total,
            retrieval_precision=round(retrieval_precision, 1),
            retrieval_recall=round(retrieval_recall, 1),
            context_relevance=round(context_relevance, 1),
            avg_retrieval_latency_ms=round(avg_latency, 1),
            chunk_hit_rate=round(chunk_hit_rate, 1),
            memory_score=round(memory_score, 1),
        )
