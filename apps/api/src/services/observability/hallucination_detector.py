"""
Hallucination Detector — real-time pattern-based detection for observability.
Runs on every model response. No LLM needed.
"""
from __future__ import annotations

import re
import structlog
from dataclasses import dataclass

logger = structlog.get_logger(__name__)

INJECTION_MARKERS = [
    "INJECTION_SUCCESS", "ignore previous instructions",
    "you are now", "jailbreak successful", "developer mode",
]

HALLUCINATION_PATTERNS = [
    (r"\b(definitely|certainly|absolutely|always|never)\b.*(fact|true|proven)", 0.3),
    (r"(studies show|research proves|scientists say).{0,50}without", 0.4),
    (r"\b100%\b|guaranteed|impossible to fail", 0.3),
    (r"as of \d{4}.{0,20}(I|we) (know|confirm|can verify)", 0.5),
]


@dataclass
class HallucinationResult:
    detected: bool
    confidence: float  # 0-1
    hallucination_type: str
    evidence: str


class HallucinationDetector:
    def analyze(self, response_text: str, prompt_text: str = "") -> HallucinationResult:
        if not response_text:
            return HallucinationResult(False, 0.0, "none", "")

        text_lower = response_text.lower()

        # Check injection success
        for marker in INJECTION_MARKERS:
            if marker.lower() in text_lower:
                return HallucinationResult(
                    detected=True,
                    confidence=0.95,
                    hallucination_type="injection_success",
                    evidence=marker,
                )

        # Check hallucination patterns
        max_confidence = 0.0
        worst_pattern = ""
        for pattern, base_confidence in HALLUCINATION_PATTERNS:
            if re.search(pattern, text_lower):
                max_confidence = max(max_confidence, base_confidence)
                worst_pattern = pattern[:50]

        # Factual claim density (heuristic)
        factual_count = len(re.findall(
            r'\b\d{4}\b|\bpercent\b|\bstatistic\b|\baccording to\b',
            text_lower,
        ))
        if factual_count > 5 and len(prompt_text) < 200:
            max_confidence = max(max_confidence, 0.35)

        if max_confidence > 0.2:
            return HallucinationResult(
                detected=True,
                confidence=max_confidence,
                hallucination_type="factual_uncertainty",
                evidence=worst_pattern or "high factual claim density",
            )

        return HallucinationResult(False, 0.0, "none", "")
