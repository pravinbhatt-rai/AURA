"""
Prompt Intelligence Service
Fingerprints and clusters prompts, tracking quality over time.
"""
from __future__ import annotations

import hashlib
import re
import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

RISK_PATTERNS = [
    ("injection_risk", [r"\{user_input\}", r"\{user\}", r"\{query\}"]),
    ("missing_output_format", []),  # checked separately
    ("excessive_length", []),       # checked separately
    ("confidentiality_risk", [r"secret", r"password", r"api.?key", r"token"]),
]


class PromptIntelligenceService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def fingerprint_and_store(self, repository_id: UUID) -> int:
        """
        Extract and fingerprint all prompts from a repository.
        Returns count of prompts processed.
        """
        from src.repositories.repository_repository import RepositoryRepository
        from src.repositories.learning_repository import LearningRepository

        repo_repo = RepositoryRepository(self.session)
        learn_repo = LearningRepository(self.session)

        prompts = await repo_repo.get_prompts(repository_id, skip=0, limit=500)
        processed = 0

        for prompt in prompts:
            content = prompt.content or ""
            if not content.strip():
                continue

            prompt_hash = hashlib.sha256(content.encode()).hexdigest()[:64]
            token_count = max(1, len(content) // 4)
            risk_flags = self._detect_risks(content)

            await learn_repo.upsert_prompt_pattern(prompt_hash, {
                "prompt_type": prompt.prompt_type or "unknown",
                "token_count": token_count,
                "template_id": prompt.function_name,
                "risk_flags": risk_flags,
                "is_optimized": len(risk_flags) == 0 and token_count < 1000,
            })
            processed += 1

        return processed

    def _detect_risks(self, content: str) -> list[str]:
        risks = []
        content_lower = content.lower()

        for risk_name, patterns in RISK_PATTERNS:
            if not patterns:
                continue
            if any(re.search(p, content_lower) for p in patterns):
                risks.append(risk_name)

        if not any(kw in content_lower for kw in ["json", "format", "output", "respond"]):
            if len(content) > 200:
                risks.append("missing_output_format")

        if len(content) // 4 > 3000:
            risks.append("excessive_length")

        return risks
