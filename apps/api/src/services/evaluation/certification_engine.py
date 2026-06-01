from __future__ import annotations

import secrets
import string
import structlog
from datetime import datetime, timezone, timedelta
from uuid import UUID

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Display constants
# ---------------------------------------------------------------------------
LEVEL_EMOJI: dict[str, str] = {
    "elite":    "🏆",
    "platinum": "💎",
    "gold":     "🥇",
    "silver":   "🥈",
    "bronze":   "🥉",
    "none":     "—",
}

LEVEL_DESCRIPTION: dict[str, str] = {
    "elite": (
        "Elite-grade agent. Exceptional across all evaluation dimensions. "
        "Production-ready at scale."
    ),
    "platinum": (
        "Platinum-grade agent. Highly reliable and secure. "
        "Production-ready."
    ),
    "gold": (
        "Gold-grade agent. Strong performance with minor areas for improvement."
    ),
    "silver": (
        "Silver-grade agent. Solid foundation with measurable improvement opportunities."
    ),
    "bronze": (
        "Bronze-grade agent. Functional but requires improvements before "
        "production deployment."
    ),
    "none": (
        "Not certified. Significant improvements needed before production deployment."
    ),
}

# Certifications are valid for 90 days; "none" level has no expiry
_VALIDITY_DAYS = 90


class CertificationEngine:
    """
    Issues Aura certification records after a successful evaluation run.

    Certificate IDs follow the format:
        AURA-<LEVEL>-<YYYY>-<8 random alphanumeric chars>
    e.g.  AURA-GOLD-2026-X3F7KQ2A
    """

    def generate_certificate_id(self, level: str) -> str:
        """Return a unique, human-readable certificate identifier."""
        alphabet = string.ascii_uppercase + string.digits
        suffix = "".join(secrets.choice(alphabet) for _ in range(8))
        year = datetime.now(timezone.utc).year
        return f"AURA-{level.upper()}-{year}-{suffix}"

    def issue_certification(
        self,
        level: str,
        overall_score: float,
        criteria_met: list[str],
        criteria_failed: list[str],
    ) -> dict:
        """
        Build the certification payload.

        Returns
        -------
        A dict suitable for persistence via EvaluationRepository.upsert_certification.
        Keys: level, overall_score, criteria_met, criteria_failed, certificate_id,
              issued_at, expires_at, description, emoji.
        """
        certificate_id = self.generate_certificate_id(level)
        issued_at = datetime.now(timezone.utc)
        expires_at = (
            issued_at + timedelta(days=_VALIDITY_DAYS)
            if level != "none"
            else None
        )

        return {
            "level": level,
            "overall_score": overall_score,
            "criteria_met": criteria_met,
            "criteria_failed": criteria_failed,
            "certificate_id": certificate_id,
            "issued_at": issued_at,
            "expires_at": expires_at,
            "description": LEVEL_DESCRIPTION.get(level, ""),
            "emoji": LEVEL_EMOJI.get(level, ""),
        }
