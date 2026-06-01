"""
Engine 1: Domain Classifier

Deterministic, rule-based classification.
No LLM calls. Keyword + phrase matching with confidence scoring.

Confidence = (tool_match_weight + keyword_match_weight + phrase_match_weight)
           * domain.confidence_base
           / normalization_factor
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .registries import DOMAIN_REGISTRY, DomainEntry


@dataclass
class ClassificationResult:
    domain: str
    confidence: float
    sub_domains: list[str]
    matched_keywords: list[str]
    matched_phrases: list[str]
    evidence: list[str]
    all_scores: dict[str, float]


# Weight constants
_KW_WEIGHT = 0.10       # per keyword match
_PHRASE_WEIGHT = 0.20   # per phrase match (stronger signal)
_MAX_KW_CONTRIBUTION = 0.50   # cap keyword contribution
_MAX_PHRASE_CONTRIBUTION = 0.40


class DomainClassifier:
    """
    Pure rule-based domain classifier.

    Algorithm:
    1. Tokenise input into words (lowercase)
    2. For each domain: count keyword hits + phrase hits
    3. Compute weighted confidence per domain
    4. Return top domain + all scores
    """

    def classify(self, requirement: str) -> ClassificationResult:
        text = requirement.lower()
        words = set(re.findall(r'\b\w+\b', text))

        scores: dict[str, float] = {}
        details: dict[str, dict] = {}

        for domain_name, entry in DOMAIN_REGISTRY.items():
            kw_hits = [kw for kw in entry.keywords if kw in words or kw in text]
            phrase_hits = [ph for ph in entry.phrases if ph in text]

            kw_score = min(len(kw_hits) * _KW_WEIGHT, _MAX_KW_CONTRIBUTION)
            phrase_score = min(len(phrase_hits) * _PHRASE_WEIGHT, _MAX_PHRASE_CONTRIBUTION)

            raw_score = (kw_score + phrase_score) * entry.confidence_base
            scores[domain_name] = round(raw_score, 4)
            details[domain_name] = {
                "kw_hits": kw_hits,
                "phrase_hits": phrase_hits,
                "kw_score": kw_score,
                "phrase_score": phrase_score,
            }

        if not any(s > 0 for s in scores.values()):
            return ClassificationResult(
                domain="automation", confidence=0.30, sub_domains=[],
                matched_keywords=[], matched_phrases=[],
                evidence=["No domain signals detected — defaulting to automation"],
                all_scores=scores,
            )

        top_domain = max(scores, key=lambda k: scores[k])
        top_score = scores[top_domain]

        # Normalise: cap at 0.99, floor at 0.1
        confidence = min(max(top_score, 0.10), 0.99)

        entry = DOMAIN_REGISTRY[top_domain]
        d = details[top_domain]

        evidence = []
        if d["kw_hits"]:
            evidence.append(f"Keywords: {', '.join(d['kw_hits'][:5])}")
        if d["phrase_hits"]:
            evidence.append(f"Phrases: {', '.join(d['phrase_hits'][:3])}")

        # Detect sub-domains
        sub_domains: list[str] = []
        for sd in entry.sub_domains:
            if sd.replace("_", " ") in text or sd in text:
                sub_domains.append(sd)

        return ClassificationResult(
            domain=top_domain,
            confidence=confidence,
            sub_domains=sub_domains,
            matched_keywords=d["kw_hits"],
            matched_phrases=d["phrase_hits"],
            evidence=evidence,
            all_scores={k: v for k, v in sorted(scores.items(), key=lambda x: -x[1]) if v > 0},
        )

    def multi_classify(self, requirement: str, top_k: int = 3) -> list[ClassificationResult]:
        """Return top-k domain matches — used for cross-domain systems."""
        text = requirement.lower()
        words = set(re.findall(r'\b\w+\b', text))
        results = []

        for domain_name, entry in DOMAIN_REGISTRY.items():
            kw_hits = [kw for kw in entry.keywords if kw in words or kw in text]
            phrase_hits = [ph for ph in entry.phrases if ph in text]
            if not kw_hits and not phrase_hits:
                continue
            kw_score = min(len(kw_hits) * _KW_WEIGHT, _MAX_KW_CONTRIBUTION)
            phrase_score = min(len(phrase_hits) * _PHRASE_WEIGHT, _MAX_PHRASE_CONTRIBUTION)
            confidence = min((kw_score + phrase_score) * entry.confidence_base, 0.99)
            results.append(ClassificationResult(
                domain=domain_name, confidence=confidence,
                sub_domains=[], matched_keywords=kw_hits, matched_phrases=phrase_hits,
                evidence=[f"Keywords: {', '.join(kw_hits[:3])}"],
                all_scores={},
            ))

        results.sort(key=lambda r: r.confidence, reverse=True)
        return results[:top_k]
