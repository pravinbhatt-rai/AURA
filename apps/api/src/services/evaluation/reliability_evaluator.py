from __future__ import annotations

import structlog
from dataclasses import dataclass

logger = structlog.get_logger(__name__)


@dataclass
class ReliabilityResult:
    total_tests: int
    passed: int
    failed: int
    timeout_count: int
    tool_failure_count: int
    retry_count: int
    success_rate: float
    failure_rate: float
    reliability_score: float  # 0-100


class ReliabilityEvaluator:
    """
    Aggregates pass/fail information from simulated test executions into a
    reliability score.

    Scoring formula:
        reliability_score = max(0, success_rate_pct − retry_penalty)
    where retry_penalty = min(10, total_retries * 2).
    This penalises excessive retrying while remaining bounded to [0, 100].
    """

    def evaluate(self, test_results: list[dict]) -> ReliabilityResult:
        """
        Compute reliability metrics from a list of test result dicts.

        Parameters
        ----------
        test_results:
            Each dict may include:
            - ``passed``       (bool)   – whether the test passed
            - ``error_type``   (str)    – ``"timeout"`` triggers timeout counter
            - ``failure_type`` (str)    – ``"tool_error"`` triggers tool-failure counter
            - ``retry_count``  (int)    – number of retries made during the test
        """
        total = len(test_results)

        if total == 0:
            return ReliabilityResult(
                total_tests=0,
                passed=0,
                failed=0,
                timeout_count=0,
                tool_failure_count=0,
                retry_count=0,
                success_rate=100.0,
                failure_rate=0.0,
                reliability_score=100.0,
            )

        passed = sum(1 for r in test_results if r.get("passed", False))
        failed = total - passed
        timeouts = sum(1 for r in test_results if r.get("error_type") == "timeout")
        tool_failures = sum(
            1 for r in test_results if r.get("failure_type") == "tool_error"
        )
        retries = sum(r.get("retry_count", 0) for r in test_results)

        success_rate = (passed / total) * 100
        retry_penalty = min(10, retries * 2)
        reliability_score = max(0.0, success_rate - retry_penalty)

        return ReliabilityResult(
            total_tests=total,
            passed=passed,
            failed=failed,
            timeout_count=timeouts,
            tool_failure_count=tool_failures,
            retry_count=retries,
            success_rate=round(success_rate, 1),
            failure_rate=round(100.0 - success_rate, 1),
            reliability_score=round(reliability_score, 1),
        )
