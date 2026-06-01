from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from src.core.config import get_settings

_settings = get_settings()

# ─── Create Celery app ───────────────────────────────────────────────────────────

celery_app = Celery(
    "aura",
    broker=_settings.CELERY_BROKER_URL,
    backend=_settings.CELERY_RESULT_BACKEND,
    include=[
        "src.workers.email_tasks",
        "src.workers.repository_tasks",
        "src.workers.analysis_tasks",
        "src.workers.evaluation_tasks",
        "src.workers.optimization_tasks",
        "src.workers.deployment_tasks",
        "src.workers.observability_tasks",
        "src.workers.learning_tasks",
        "src.workers.reasoning_tasks",
        "src.workers.copilot_tasks",
        "src.workers.runtime_tasks",
        "src.workers.capabilities_tasks",
        "src.workers.studio_tasks",
        "src.workers.cloud_tasks",
    ],
)

# ─── Configuration ───────────────────────────────────────────────────────────────

celery_app.conf.update(
    # Serialization
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    # Timezone
    timezone="UTC",
    enable_utc=True,
    # Task behavior
    task_always_eager=_settings.CELERY_TASK_ALWAYS_EAGER,
    task_eager_propagates=True,  # Raise exceptions in eager mode
    task_acks_late=True,  # Acknowledge after task completes (safer)
    task_reject_on_worker_lost=True,
    # Retry settings
    task_max_retries=3,
    # Result expiry
    result_expires=3600,  # 1 hour
    # Worker settings
    worker_prefetch_multiplier=1,  # Process one task at a time per worker
    worker_max_tasks_per_child=1000,  # Restart worker after 1000 tasks
    # Routing
    task_default_queue="default",
    task_queues={
        "default": {"exchange": "default", "routing_key": "default"},
        "emails": {"exchange": "emails", "routing_key": "emails"},
        "maintenance": {"exchange": "maintenance", "routing_key": "maintenance"},
        "repository_processing": {
            "exchange": "repository_processing",
            "routing_key": "repository_processing",
        },
        "embeddings": {"exchange": "embeddings", "routing_key": "embeddings"},
        "analysis": {"exchange": "analysis", "routing_key": "analysis"},
        "evaluation": {"exchange": "evaluation", "routing_key": "evaluation"},
        "optimization": {"exchange": "optimization", "routing_key": "optimization"},
        "deployments": {"exchange": "deployments", "routing_key": "deployments"},
        "observability": {"exchange": "observability", "routing_key": "observability"},
        "learning": {"exchange": "learning", "routing_key": "learning"},
        "reasoning": {"exchange": "reasoning", "routing_key": "reasoning"},
        "copilot": {"exchange": "copilot", "routing_key": "copilot"},
        "registry": {"exchange": "registry", "routing_key": "registry"},
    },
    task_routes={
        "src.workers.email_tasks.*": {"queue": "emails"},
        "src.workers.email_tasks.cleanup_expired_tokens_task": {"queue": "maintenance"},
        "repository.pipeline.*": {"queue": "repository_processing"},
        "repository.embeddings.*": {"queue": "embeddings"},
        "repository.cleanup": {"queue": "default"},
        "analysis.run": {"queue": "analysis"},
        "analysis.cleanup": {"queue": "maintenance"},
        "evaluation.run": {"queue": "evaluation"},
        "evaluation.cleanup": {"queue": "maintenance"},
        "optimization.run": {"queue": "optimization"},
        "deployment.build_and_deploy": {"queue": "deployments"},
        "deployment.rollback": {"queue": "deployments"},
        "obs.aggregate_trace": {"queue": "observability"},
        "obs.cleanup_old_traces": {"queue": "maintenance"},
        "learn.compute_agent_dna": {"queue": "learning"},
        "learn.seed_routing_rules": {"queue": "learning"},
        "learn.compute_similarity": {"queue": "learning"},
        "reason.build_tree": {"queue": "reasoning"},
        "copilot.generate_report": {"queue": "copilot"},
    },
)

# ─── Periodic Tasks (Celery Beat) ─────────────────────────────────────────────────

celery_app.conf.beat_schedule = {
    "cleanup-expired-tokens": {
        "task": "src.workers.email_tasks.cleanup_expired_tokens_task",
        "schedule": crontab(minute=0, hour="*/6"),
        "options": {"queue": "maintenance"},
    },
    "cleanup-old-analyses": {
        "task": "analysis.cleanup",
        "schedule": crontab(minute=0, hour=3),  # 3 AM daily
        "options": {"queue": "maintenance"},
    },
}
