from __future__ import annotations

import base64
import hashlib
import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


def _get_fernet():
    """Build Fernet key from the application SECRET_KEY."""
    from cryptography.fernet import Fernet
    from src.core.config import get_settings

    key_bytes = hashlib.sha256(get_settings().SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key_bytes))


class SecretsService:
    """
    Encrypts agent secrets (API keys, credentials) with Fernet (AES-128-CBC + HMAC).
    Secrets are stored encrypted; the raw value is never returned via the API.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def encrypt(self, plaintext: str) -> str:
        return _get_fernet().encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        return _get_fernet().decrypt(ciphertext.encode()).decode()

    async def set_secret(
        self,
        deployment_id: UUID,
        key_name: str,
        value: str,
        description: str | None = None,
    ) -> dict:
        from src.repositories.deployment_repository import DeploymentRepository
        from src.modules.deployments.models import RuntimeSecret
        from sqlalchemy import update
        from datetime import datetime, timezone

        repo = DeploymentRepository(self.session)
        encrypted = self.encrypt(value)
        existing = await repo.get_secret_by_key(deployment_id, key_name)

        if existing:
            await self.session.execute(
                update(RuntimeSecret)
                .where(RuntimeSecret.id == existing.id)
                .values(
                    encrypted_value=encrypted,
                    description=description if description is not None else existing.description,
                    last_rotated_at=datetime.now(timezone.utc),
                )
            )
            await self.session.commit()
            return {"key_name": key_name, "updated": True}

        await repo.create_secret(deployment_id, key_name, encrypted, description)
        return {"key_name": key_name, "created": True}

    async def get_decrypted_secrets(self, deployment_id: UUID) -> dict[str, str]:
        """Returns all secrets decrypted. Used only by the runtime backend, never the API."""
        from src.repositories.deployment_repository import DeploymentRepository
        repo = DeploymentRepository(self.session)
        secrets = await repo.get_secrets(deployment_id)
        return {s.key_name: self.decrypt(s.encrypted_value) for s in secrets}
