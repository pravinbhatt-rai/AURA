"""Model Mapper — identifies LLM models used and their implied capabilities."""
from __future__ import annotations

import re
from collections import defaultdict

from src.services.capabilities.taxonomy import KNOWN_MODELS, SIGNAL_WEIGHTS
from .base import BaseExtractor, DetectedItem, Evidence, RepoAnalysis, compute_confidence


# Additional patterns for model detection in config files / strings
_MODEL_STRING_PATTERNS = [
    r'model\s*=\s*["\']([^"\']+)["\']',
    r'model_name\s*=\s*["\']([^"\']+)["\']',
    r'"model"\s*:\s*"([^"]+)"',
    r'model_id\s*=\s*["\']([^"\']+)["\']',
    r'llm\s*=\s*["\']([^"\']+)["\']',
]


def _normalise_model(name: str) -> str | None:
    """Map raw model name to a known key."""
    name_lower = name.lower()
    # Exact match first
    for known in KNOWN_MODELS:
        if known.lower() == name_lower:
            return known
    # Prefix match
    for known in KNOWN_MODELS:
        if name_lower.startswith(known.lower()):
            return known
        if known.lower() in name_lower:
            return known
    return None


class ModelMapper(BaseExtractor):

    def extract(self, analysis: RepoAnalysis) -> list[DetectedItem]:
        evidence_map: dict[str, list[Evidence]] = defaultdict(list)

        for f in analysis.files:
            combined = f.raw_text + " ".join(f.string_literals)

            # Scan all model patterns
            for pattern in _MODEL_STRING_PATTERNS:
                for m in re.finditer(pattern, combined, re.IGNORECASE):
                    raw_name = m.group(1)
                    normalised = _normalise_model(raw_name)
                    if normalised:
                        evidence_map[normalised].append(Evidence(
                            signal_type="keyword",
                            signal_value=raw_name,
                            source_file=f.path,
                            weight=SIGNAL_WEIGHTS["model"],
                        ))

            # Check imports (openai, anthropic, google.generativeai)
            for imp in f.imports + f.from_imports:
                if "openai" in imp.lower():
                    evidence_map["gpt-4o"].append(Evidence(
                        signal_type="import", signal_value=imp, source_file=f.path,
                        weight=SIGNAL_WEIGHTS["import"] * 0.5))
                elif "anthropic" in imp.lower():
                    evidence_map["claude-3"].append(Evidence(
                        signal_type="import", signal_value=imp, source_file=f.path,
                        weight=SIGNAL_WEIGHTS["import"] * 0.5))
                elif "google.generativeai" in imp.lower() or "vertexai" in imp.lower():
                    evidence_map["gemini-1.5"].append(Evidence(
                        signal_type="import", signal_value=imp, source_file=f.path,
                        weight=SIGNAL_WEIGHTS["import"] * 0.5))

        # Scan config files
        for cfg_name, cfg_content in analysis.config_files.items():
            for pattern in _MODEL_STRING_PATTERNS:
                for m in re.finditer(pattern, cfg_content, re.IGNORECASE):
                    raw_name = m.group(1)
                    normalised = _normalise_model(raw_name)
                    if normalised:
                        evidence_map[normalised].append(Evidence(
                            signal_type="keyword",
                            signal_value=raw_name,
                            source_file=cfg_name,
                            weight=SIGNAL_WEIGHTS["model"] * 1.5,  # config is higher signal
                        ))

        items: list[DetectedItem] = []
        for model_name, evidences in evidence_map.items():
            seen = set()
            unique: list[Evidence] = []
            for ev in evidences:
                k = (ev.signal_value.lower(), ev.source_file)
                if k not in seen:
                    seen.add(k)
                    unique.append(ev)
            confidence = compute_confidence(unique, base=0.70)
            implied = KNOWN_MODELS.get(model_name, {}).get("capabilities", [])
            items.append(DetectedItem(
                name=model_name,
                confidence=confidence,
                evidence=unique[:6],
                extra={
                    "model_name": model_name,
                    "implied_capabilities": implied,
                },
            ))

        items.sort(key=lambda x: x.confidence, reverse=True)
        return items
