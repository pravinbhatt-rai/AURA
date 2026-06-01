from __future__ import annotations

import structlog
from dataclasses import dataclass, field

logger = structlog.get_logger(__name__)


@dataclass
class LatencyResult:
    p50_ms: float
    p95_ms: float
    p99_ms: float
    avg_ms: float
    min_ms: float
    max_ms: float
    model_breakdown: dict[str, float]   # model_name → avg_latency_ms
    tool_breakdown: dict[str, float]    # tool_name  → avg_latency_ms
    latency_score: float                # 0-100


class LatencyEvaluator:
    """
    Computes latency percentiles from execution traces and maps them to a
    0–100 quality score using p95 as the primary driver.

    Score thresholds (p95 latency):
        ≤ 2 000 ms → 90-100  (excellent)
        ≤ 5 000 ms → 70-90   (good)
        ≤ 10 000 ms → 50-70  (fair)
        ≤ 20 000 ms → 30-50  (poor)
        > 20 000 ms → 0-30   (very poor)
    """

    EXCELLENT_MS = 2_000
    GOOD_MS = 5_000
    FAIR_MS = 10_000
    POOR_MS = 20_000

    def evaluate(self, traces: list[dict]) -> LatencyResult:
        """
        Parameters
        ----------
        traces:
            Each dict may include:
            - ``total_latency_ms`` (float) – end-to-end latency for the trace
            - ``model_calls``      (list)  – list of {model, latency_ms}
            - ``tool_calls``       (list)  – list of {tool_name, latency_ms}
        """
        latencies = [
            float(t["total_latency_ms"])
            for t in traces
            if t.get("total_latency_ms") is not None
        ]

        if not latencies:
            return LatencyResult(
                p50_ms=0.0,
                p95_ms=0.0,
                p99_ms=0.0,
                avg_ms=0.0,
                min_ms=0.0,
                max_ms=0.0,
                model_breakdown={},
                tool_breakdown={},
                latency_score=80.0,  # neutral default when no data
            )

        latencies_sorted = sorted(latencies)
        n = len(latencies_sorted)

        p50 = latencies_sorted[int(n * 0.50)]
        p95 = latencies_sorted[min(int(n * 0.95), n - 1)]
        p99 = latencies_sorted[min(int(n * 0.99), n - 1)]

        # ── Model breakdown ───────────────────────────────────────────────────
        model_latencies: dict[str, list[float]] = {}
        for trace in traces:
            for call in trace.get("model_calls", []):
                model = call.get("model") or "unknown"
                lat = call.get("latency_ms")
                if lat is not None:
                    model_latencies.setdefault(model, []).append(float(lat))

        model_breakdown = {
            m: round(sum(lats) / len(lats), 1)
            for m, lats in model_latencies.items()
            if lats
        }

        # ── Tool breakdown ────────────────────────────────────────────────────
        tool_latencies: dict[str, list[float]] = {}
        for trace in traces:
            for call in trace.get("tool_calls", []):
                tool = call.get("tool_name") or "unknown"
                lat = call.get("latency_ms")
                if lat is not None:
                    tool_latencies.setdefault(tool, []).append(float(lat))

        tool_breakdown = {
            t: round(sum(lats) / len(lats), 1)
            for t, lats in tool_latencies.items()
            if lats
        }

        # ── Score ─────────────────────────────────────────────────────────────
        score = self._score_from_p95(p95)

        return LatencyResult(
            p50_ms=round(p50, 1),
            p95_ms=round(p95, 1),
            p99_ms=round(p99, 1),
            avg_ms=round(sum(latencies) / len(latencies), 1),
            min_ms=round(min(latencies), 1),
            max_ms=round(max(latencies), 1),
            model_breakdown=model_breakdown,
            tool_breakdown=tool_breakdown,
            latency_score=round(min(100.0, max(0.0, score)), 1),
        )

    # ── Private ───────────────────────────────────────────────────────────────

    def _score_from_p95(self, p95: float) -> float:
        """Map a p95 latency value to a 0–100 quality score."""
        if p95 <= self.EXCELLENT_MS:
            # Linear from 90 (at EXCELLENT) to 100 (at 0)
            return 90.0 + (self.EXCELLENT_MS - p95) / self.EXCELLENT_MS * 10

        if p95 <= self.GOOD_MS:
            span = self.GOOD_MS - self.EXCELLENT_MS
            return 70.0 + (self.GOOD_MS - p95) / span * 20

        if p95 <= self.FAIR_MS:
            span = self.FAIR_MS - self.GOOD_MS
            return 50.0 + (self.FAIR_MS - p95) / span * 20

        if p95 <= self.POOR_MS:
            span = self.POOR_MS - self.FAIR_MS
            return 30.0 + (self.POOR_MS - p95) / span * 20

        # Very poor: score drops below 30 as latency keeps climbing
        return max(0.0, 30.0 - (p95 - self.POOR_MS) / 5_000 * 10)
