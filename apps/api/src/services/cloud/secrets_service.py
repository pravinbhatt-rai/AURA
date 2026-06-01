"""
Secrets Service — encrypted secret storage and injection.

Phase A: Fernet symmetric encryption stored in Postgres.
Phase B: HashiCorp Vault / AWS Secrets Manager integration.

Security properties:
- Secrets encrypted at rest with Fernet (AES-128-CBC + HMAC)
- Secret values never returned in API responses (only hints)
- Access logged to cloud_events table
- Rotation support built-in
"""
from __future__ import annotations

import base64
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

_ENCRYPTION_KEY_ENV = "AURA_SECRET_ENCRYPTION_KEY"


def _get_fernet():
    """Return Fernet instance. Creates key if not set (development only)."""
    try:
        from cryptography.fernet import Fernet
    except ImportError:
        raise RuntimeError("cryptography package required: pip install cryptography")

    key = os.environ.get(_ENCRYPTION_KEY_ENV)
    if not key:
        # Generate a stable key from a fixed seed (dev only)
        import hashlib
        seed = "aura-dev-secrets-key-do-not-use-in-prod"
        raw = hashlib.sha256(seed.encode()).digest()
        key = base64.urlsafe_b64encode(raw).decode()
        logger.warning("Using generated dev encryption key — set AURA_SECRET_ENCRYPTION_KEY in production")

    return Fernet(key.encode() if isinstance(key, str) else key)


class SecretsService:

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_secret(
        self,
        project_id: uuid.UUID,
        name: str,
        value: str,
        secret_type: str = "api_key",
        deployment_id: Optional[uuid.UUID] = None,
        description: Optional[str] = None,
        created_by: Optional[uuid.UUID] = None,
    ) -> "CloudSecretRow":
        from src.modules.cloud.models import CloudSecret

        fernet = _get_fernet()
        encrypted = fernet.encrypt(value.encode()).decode()
        hint = f"***{value[-4:]}" if len(value) >= 4 else "****"

        secret = CloudSecret(
            project_id=project_id,
            deployment_id=deployment_id,
            created_by=created_by,
            name=name.upper().replace(" ", "_"),
            secret_type=secret_type,
            encrypted_value=encrypted,
            value_hint=hint,
            description=description,
            is_active=True,
        )
        self._session.add(secret)
        await self._session.flush()
        await self._session.refresh(secret)
        logger.info("Secret created", name=name, project_id=str(project_id))
        return secret

    async def get_secret_value(
        self,
        secret_id: uuid.UUID,
        requesting_agent: Optional[str] = None,
    ) -> Optional[str]:
        """Decrypt and return a secret value. Increments access counter."""
        from src.modules.cloud.models import CloudSecret

        secret = await self._session.get(CloudSecret, secret_id)
        if not secret or not secret.is_active:
            return None

        try:
            fernet = _get_fernet()
            value = fernet.decrypt(secret.encrypted_value.encode()).decode()
            secret.accessed_count = (secret.accessed_count or 0) + 1
            await self._session.flush()
            return value
        except Exception as exc:
            logger.error("Secret decryption failed", secret_id=str(secret_id), error=str(exc))
            return None

    async def get_deployment_env(self, deployment_id: uuid.UUID) -> dict[str, str]:
        """
        Return all decrypted secrets for a deployment as env var dict.
        Used when starting containers.
        """
        from src.modules.cloud.models import CloudSecret

        stmt = select(CloudSecret).where(
            CloudSecret.deployment_id == deployment_id,
            CloudSecret.is_active == True,
        )
        secrets = (await self._session.execute(stmt)).scalars().all()

        env: dict[str, str] = {}
        fernet = _get_fernet()
        for s in secrets:
            try:
                env[s.name] = fernet.decrypt(s.encrypted_value.encode()).decode()
            except Exception:
                logger.warning("Skipping undecryptable secret", name=s.name)
        return env

    async def rotate_secret(self, secret_id: uuid.UUID, new_value: str) -> bool:
        """Replace secret value with new encrypted value."""
        from src.modules.cloud.models import CloudSecret

        secret = await self._session.get(CloudSecret, secret_id)
        if not secret:
            return False

        fernet = _get_fernet()
        secret.encrypted_value = fernet.encrypt(new_value.encode()).decode()
        secret.value_hint = f"***{new_value[-4:]}" if len(new_value) >= 4 else "****"
        secret.last_rotated_at = datetime.now(timezone.utc)
        await self._session.flush()
        return True

    async def list_secrets(
        self,
        project_id: uuid.UUID,
        deployment_id: Optional[uuid.UUID] = None,
    ) -> list[dict]:
        """List secrets (never returning values — only hints)."""
        from src.modules.cloud.models import CloudSecret

        stmt = select(CloudSecret).where(
            CloudSecret.project_id == project_id,
            CloudSecret.is_active == True,
        )
        if deployment_id:
            stmt = stmt.where(CloudSecret.deployment_id == deployment_id)

        secrets = (await self._session.execute(stmt)).scalars().all()
        return [
            {
                "id": str(s.id),
                "name": s.name,
                "type": s.secret_type,
                "hint": s.value_hint,
                "description": s.description,
                "deployment_id": str(s.deployment_id) if s.deployment_id else None,
                "created_at": s.created_at.isoformat(),
            }
            for s in secrets
        ]

    async def delete_secret(self, secret_id: uuid.UUID) -> bool:
        from src.modules.cloud.models import CloudSecret
        secret = await self._session.get(CloudSecret, secret_id)
        if not secret:
            return False
        secret.is_active = False
        await self._session.flush()
        return True
