"""Tool Mapper — maps detected tools to capability descriptions."""
from __future__ import annotations

from collections import defaultdict
import re

from src.services.capabilities.taxonomy import KNOWN_TOOLS, SIGNAL_WEIGHTS
from .base import BaseExtractor, DetectedItem, Evidence, RepoAnalysis, compute_confidence


class ToolMapper(BaseExtractor):

    def extract(self, analysis: RepoAnalysis) -> list[DetectedItem]:
        evidence_map: dict[str, list[Evidence]] = defaultdict(list)

        for f in analysis.files:
            all_text = " ".join(
                f.imports + f.from_imports + f.variable_names +
                f.call_names + f.class_names + f.function_names
            ).lower()

            for tool_name, tool_info in KNOWN_TOOLS.items():
                # Case-insensitive exact word match
                if re.search(r'\b' + re.escape(tool_name.lower()) + r'\b', all_text):
                    evidence_map[tool_name].append(Evidence(
                        signal_type="tool",
                        signal_value=tool_name,
                        source_file=f.path,
                        weight=SIGNAL_WEIGHTS["tool"],
                    ))

        # Also scan requirements
        req_text = " ".join(analysis.requirements).lower()
        for tool_name in KNOWN_TOOLS:
            if tool_name.lower() in req_text:
                evidence_map[tool_name].append(Evidence(
                    signal_type="import",
                    signal_value=tool_name,
                    source_file="requirements.txt",
                    weight=SIGNAL_WEIGHTS["import"],
                ))

        items: list[DetectedItem] = []
        for tool_name, evidences in evidence_map.items():
            seen = set()
            unique: list[Evidence] = []
            for ev in evidences:
                k = (ev.signal_type, ev.source_file)
                if k not in seen:
                    seen.add(k)
                    unique.append(ev)
            confidence = compute_confidence(unique, base=0.75)
            info = KNOWN_TOOLS[tool_name]
            items.append(DetectedItem(
                name=tool_name,
                confidence=confidence,
                evidence=unique[:6],
                extra={
                    "capability": info["capability"],
                    "description": info["description"],
                    "tool_name": tool_name,
                },
            ))

        items.sort(key=lambda x: x.confidence, reverse=True)
        return items
