"""
Batch 45: Launch Readiness API

GET  /launch/health       Run all health checks + get status
GET  /launch/readiness    Get readiness score (0-100) with grade
POST /launch/run-tests    Run all 5 E2E test scenarios
GET  /launch/report       Full launch report (health + score + tests + dead features)
GET  /launch/e2e-results  Get results of last E2E test run
"""
from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.deps import get_current_active_user, get_session
from src.modules.users.models import User

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/launch", tags=["Launch Readiness"])

# Cache last test results in memory
_last_test_results: list = []


@router.get("/health")
async def get_health(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Run all health checks and return live status."""
    from src.services.launch.health_engine import run_full_health_check
    score = await run_full_health_check(session)

    checks_by_category: dict = {}
    for c in score.checks:
        checks_by_category.setdefault(c.category, []).append({
            "name": c.name, "status": c.status,
            "latency_ms": c.latency_ms, "message": c.message,
        })

    return {
        "overall_status": "healthy" if score.launch_ready else "degraded" if score.total_score >= 60 else "unhealthy",
        "score": score.total_score,
        "grade": score.grade,
        "launch_ready": score.launch_ready,
        "checks": checks_by_category,
        "critical_failures": score.critical_failures,
        "warnings": score.warnings[:5],
        "timestamp": score.timestamp,
    }


@router.get("/readiness")
async def get_readiness(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Get platform readiness score with breakdown."""
    from src.services.launch.health_engine import run_full_health_check
    score = await run_full_health_check(session)

    return {
        "score": score.total_score,
        "grade": score.grade,
        "launch_ready": score.launch_ready,
        "category_scores": score.category_scores,
        "critical_failures": score.critical_failures,
        "recommendations": score.recommendations,
        "summary": f"Platform readiness: {score.total_score:.0f}/100 ({score.grade}). {'READY TO LAUNCH' if score.launch_ready else 'NOT READY — see recommendations'}",
        "timestamp": score.timestamp,
    }


@router.post("/run-tests", status_code=status.HTTP_201_CREATED)
async def run_e2e_tests(
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Run all 5 E2E test scenarios and return results."""
    from src.services.launch.health_engine import E2ETestRunner
    global _last_test_results
    runner = E2ETestRunner()
    results = runner.run_all()
    _last_test_results = results

    passed = sum(1 for r in results if r.passed)
    total = len(results)
    total_latency = sum(r.latency_ms for r in results)

    return {
        "passed": passed, "failed": total - passed, "total": total,
        "pass_rate_pct": round(passed / total * 100, 1),
        "total_latency_ms": round(total_latency, 1),
        "results": [
            {"scenario": r.scenario, "passed": r.passed,
             "steps_passed": r.steps_passed, "steps_total": r.steps_total,
             "latency_ms": r.latency_ms, "details": r.details[:3],
             "error": r.error}
            for r in results
        ],
        "verdict": "LAUNCH READY" if passed == total else f"NEEDS FIXES: {total - passed} scenario(s) failed",
    }


@router.get("/report")
async def get_launch_report(
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Full launch report: health + readiness + dead features + recommendations."""
    from src.services.launch.health_engine import (
        run_full_health_check, E2ETestRunner, DeadFeatureScanner
    )

    # Health + Readiness
    score = await run_full_health_check(session)

    # Dead feature scan
    scanner = DeadFeatureScanner()
    dead_features = await scanner.scan(session)

    # E2E summary (from last run or quick run)
    e2e_summary = {"passed": 0, "total": 5, "run": False}
    if _last_test_results:
        e2e_summary = {
            "passed": sum(1 for r in _last_test_results if r.passed),
            "total": len(_last_test_results), "run": True,
        }

    return {
        "generated_at": score.timestamp,
        "readiness": {
            "score": score.total_score, "grade": score.grade,
            "launch_ready": score.launch_ready,
            "category_scores": score.category_scores,
        },
        "health_summary": {
            "total_checks": len(score.checks),
            "passed": sum(1 for c in score.checks if c.status == "pass"),
            "warnings": sum(1 for c in score.checks if c.status == "warn"),
            "failed": sum(1 for c in score.checks if c.status == "fail"),
            "critical_failures": score.critical_failures,
        },
        "e2e_tests": e2e_summary,
        "platform_status": {
            "working_systems": dead_features.working_systems,
            "partial_systems": dead_features.partial_systems,
            "seeding_needed": dead_features.seeding_needed,
            "integration_gaps": dead_features.integration_gaps,
        },
        "recommendations": score.recommendations + dead_features.recommendations,
        "verdict": (
            "🟢 READY TO LAUNCH" if score.launch_ready and not score.critical_failures
            else "🟡 NEARLY READY" if score.total_score >= 70
            else "🔴 NOT READY"
        ),
        "next_steps": [
            "Run: POST /launch/run-tests to validate all E2E scenarios",
            "Seed all systems via their /seed endpoints",
            "Deploy a test agent and verify the full flow",
            "Check /sandbox/profiles/seed, /tools/seed, /fabric/regions/seed",
        ] if not score.launch_ready else [
            "All critical systems operational",
            "Run E2E tests: POST /launch/run-tests",
            "Deploy a real agent and test the full flow",
            "Monitor /launch/health for ongoing status",
        ],
    }
