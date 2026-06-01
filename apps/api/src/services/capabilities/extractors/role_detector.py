"""Role Detector — identifies agent roles within a repository."""
from __future__ import annotations

from collections import defaultdict

from src.services.capabilities.taxonomy import ROLE_SIGNALS, SIGNAL_WEIGHTS
from .base import BaseExtractor, DetectedItem, Evidence, RepoAnalysis, compute_confidence


class RoleDetector(BaseExtractor):

    def extract(self, analysis: RepoAnalysis) -> list[DetectedItem]:
        evidence_map: dict[str, list[Evidence]] = defaultdict(list)

        for f in analysis.files:
            for role_type, signals in ROLE_SIGNALS.items():
                # Class name matching
                for cls_name in f.class_names:
                    for pattern in signals["class_patterns"]:
                        if pattern.lower() in cls_name.lower():
                            evidence_map[role_type].append(Evidence(
                                signal_type="class",
                                signal_value=cls_name,
                                source_file=f.path,
                                weight=SIGNAL_WEIGHTS["class"],
                            ))

                # Variable/function keyword matching
                all_names = " ".join(
                    f.function_names + f.class_names + f.variable_names
                ).lower()
                for kw in signals["keywords"]:
                    if kw in all_names:
                        evidence_map[role_type].append(Evidence(
                            signal_type="keyword",
                            signal_value=kw,
                            source_file=f.path,
                            weight=SIGNAL_WEIGHTS["keyword"],
                        ))

                # Prompt signal matching
                for literal in f.string_literals:
                    for phrase in signals["prompt_signals"]:
                        if phrase.lower() in literal.lower():
                            evidence_map[role_type].append(Evidence(
                                signal_type="prompt",
                                signal_value=phrase,
                                source_file=f.path,
                                source_symbol=literal[:100],
                                weight=SIGNAL_WEIGHTS["prompt"],
                            ))

                # Role name in string literals / variable names
                for role_name in signals["role_names"]:
                    if role_name in " ".join(f.variable_names + f.string_literals[:20]).lower():
                        evidence_map[role_type].append(Evidence(
                            signal_type="keyword",
                            signal_value=role_name,
                            source_file=f.path,
                            weight=SIGNAL_WEIGHTS["keyword"],
                        ))

        items: list[DetectedItem] = []
        for role_type, evidences in evidence_map.items():
            if not evidences:
                continue
            seen = set()
            unique: list[Evidence] = []
            for ev in evidences:
                k = (ev.signal_type, ev.signal_value)
                if k not in seen:
                    seen.add(k)
                    unique.append(ev)
            confidence = compute_confidence(unique, base=0.6)
            if confidence >= 0.2:
                items.append(DetectedItem(
                    name=role_type,
                    confidence=confidence,
                    evidence=unique[:8],
                    extra={
                        "role_type": role_type,
                        "display_name": role_type.replace("_", " ").title(),
                    },
                ))

        items.sort(key=lambda x: x.confidence, reverse=True)
        return items
