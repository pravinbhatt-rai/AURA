"""Memory System Detector — identifies memory backends used by agents."""
from __future__ import annotations

from collections import defaultdict

from src.services.capabilities.taxonomy import MEMORY_SIGNALS, SIGNAL_WEIGHTS
from .base import BaseExtractor, DetectedItem, Evidence, RepoAnalysis, compute_confidence


class MemoryDetector(BaseExtractor):

    def extract(self, analysis: RepoAnalysis) -> list[DetectedItem]:
        evidence_map: dict[str, list[Evidence]] = defaultdict(list)

        # Check requirements for memory-related packages
        req_text = " ".join(analysis.requirements).lower()
        for mem_type, signals in MEMORY_SIGNALS.items():
            for imp in signals["imports"]:
                if imp.lower() in req_text:
                    evidence_map[mem_type].append(Evidence(
                        signal_type="import",
                        signal_value=imp,
                        source_file="requirements.txt",
                        weight=SIGNAL_WEIGHTS["import"],
                    ))

        for f in analysis.files:
            all_imports = " ".join(f.imports + f.from_imports).lower()
            all_classes = " ".join(f.class_names).lower()
            all_calls = " ".join(f.call_names).lower()
            all_text = (all_imports + " " + all_classes + " " + all_calls).lower()

            for mem_type, signals in MEMORY_SIGNALS.items():
                # Import detection
                for imp in signals["imports"]:
                    if imp.lower() in all_imports:
                        evidence_map[mem_type].append(Evidence(
                            signal_type="import",
                            signal_value=imp,
                            source_file=f.path,
                            weight=SIGNAL_WEIGHTS["import"],
                        ))

                # Class name detection
                for cls in signals["classes"]:
                    if cls.lower() in all_text:
                        evidence_map[mem_type].append(Evidence(
                            signal_type="class",
                            signal_value=cls,
                            source_file=f.path,
                            weight=SIGNAL_WEIGHTS["class"],
                        ))

                # Keyword detection
                for kw in signals["keywords"]:
                    if kw.lower() in all_text:
                        evidence_map[mem_type].append(Evidence(
                            signal_type="keyword",
                            signal_value=kw,
                            source_file=f.path,
                            weight=SIGNAL_WEIGHTS["keyword"],
                        ))

        items: list[DetectedItem] = []
        for mem_type, evidences in evidence_map.items():
            if not evidences:
                continue
            seen = set()
            unique: list[Evidence] = []
            for ev in evidences:
                k = (ev.signal_type, ev.signal_value)
                if k not in seen:
                    seen.add(k)
                    unique.append(ev)
            confidence = compute_confidence(unique, base=0.65)
            if confidence >= 0.20:
                items.append(DetectedItem(
                    name=mem_type,
                    confidence=confidence,
                    evidence=unique[:8],
                    extra={
                        "display_name": mem_type.replace("_", " ").title(),
                        "memory_type": mem_type,
                    },
                ))

        items.sort(key=lambda x: x.confidence, reverse=True)
        return items
