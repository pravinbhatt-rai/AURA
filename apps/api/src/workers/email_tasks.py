from __future__ import annotations

import asyncio
import logging

import structlog

from src.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


def _run_async(coro: object) -> object:
    """Run an async coroutine in a Celery task context."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, coro)  # type: ignore[arg-type]
                return future.result()
        else:
            return loop.run_until_complete(coro)  # type: ignore[arg-type]
    except RuntimeError:
        return asyncio.run(coro)  # type: ignore[arg-type]


@celery_app.task(
    name="src.workers.email_tasks.send_verification_email_task",
    bind=True,
    max_retries=3,
    default_retry_delay=60,  # 1 minute
    queue="emails",
)
def send_verification_email_task(self: object, email: str, token: str) -> dict[str, bool]:
    """Celery task to send email verification link."""
    from src.utils.email import email_service

    async def _send() -> bool:
        return await email_service.send_verification_email(email=email, token=token)

    try:
        result = _run_async(_send())
        if not result:
            raise Exception("Email send returned False")
        logger.info("Verification email sent", email=email)
        return {"success": True}
    except Exception as exc:
        logger.error("Failed to send verification email", email=email, error=str(exc))
        try:
            raise self.retry(exc=exc)  # type: ignore[attr-defined]
        except self.MaxRetriesExceededError:  # type: ignore[attr-defined]
            logger.error("Max retries exceeded for verification email", email=email)
            return {"success": False}


@celery_app.task(
    name="src.workers.email_tasks.send_password_reset_email_task",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    queue="emails",
)
def send_password_reset_email_task(self: object, email: str, token: str) -> dict[str, bool]:
    """Celery task to send password reset email."""
    from src.utils.email import email_service

    async def _send() -> bool:
        return await email_service.send_password_reset_email(email=email, token=token)

    try:
        result = _run_async(_send())
        if not result:
            raise Exception("Email send returned False")
        logger.info("Password reset email sent", email=email)
        return {"success": True}
    except Exception as exc:
        logger.error("Failed to send password reset email", email=email, error=str(exc))
        try:
            raise self.retry(exc=exc)  # type: ignore[attr-defined]
        except self.MaxRetriesExceededError:  # type: ignore[attr-defined]
            logger.error("Max retries exceeded for password reset email", email=email)
            return {"success": False}


@celery_app.task(
    name="src.workers.email_tasks.send_welcome_email_task",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    queue="emails",
)
def send_welcome_email_task(self: object, email: str, name: str) -> dict[str, bool]:
    """Celery task to send welcome email after email verification."""
    from src.utils.email import email_service

    async def _send() -> bool:
        return await email_service.send_welcome_email(email=email, name=name)

    try:
        result = _run_async(_send())
        if not result:
            raise Exception("Email send returned False")
        logger.info("Welcome email sent", email=email)
        return {"success": True}
    except Exception as exc:
        logger.error("Failed to send welcome email", email=email, error=str(exc))
        try:
            raise self.retry(exc=exc)  # type: ignore[attr-defined]
        except self.MaxRetriesExceededError:  # type: ignore[attr-defined]
            logger.error("Max retries exceeded for welcome email", email=email)
            return {"success": False}


@celery_app.task(
    name="src.workers.email_tasks.cleanup_expired_tokens_task",
    queue="maintenance",
)
def cleanup_expired_tokens_task() -> dict[str, int]:
    """
    Periodic maintenance task: delete expired refresh tokens from the database.
    Runs every 6 hours via Celery Beat.
    """
    from src.core.database.session import get_db_session
    from src.repositories.auth_repository import RefreshTokenRepository

    async def _cleanup() -> int:
        async with get_db_session() as session:
            repo = RefreshTokenRepository(session)
            count = await repo.cleanup_expired_tokens()
            return count

    try:
        count = _run_async(_cleanup())
        logger.info("Expired tokens cleaned up", count=count)
        return {"deleted_count": count}
    except Exception as exc:
        logger.error("Failed to cleanup expired tokens", error=str(exc))
        return {"deleted_count": 0, "error": str(exc)}
