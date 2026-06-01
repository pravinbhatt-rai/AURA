"""
Capability Extractor — detects high-level capabilities from static analysis.

Signal priority (highest → lowest):
  1. Tool imports (Tavily import → web_search)
  2. Package dependencies (yfinance in requirements → market_analysis)
  3. Class names (ResearchAgent → research)
  4. Function names (search_web → web_search)
  5. Prompt template keywords (in string literals)
  6. Directory names
  7. Raw keyword matching (lowest weight)
"""
from __future__ import annotations

from collections import defaultdict

from src.services.capabilities.taxonomy import (
    TAXONOMY, SIGNAL_WEIGHTS, get_lookups,
)
from .base import BaseExtractor, DetectedItem, Evidence, RepoAnalysis, compute_confidence


class CapabilityExtractor(BaseExtractor):

    def __init__(self) -> None:
        super().__init__()
        self._lookups = get_lookups()

    def extract(self, analysis: RepoAnalysis) -> list[DetectedItem]:
        """
        Returns list of DetectedItem with name=capability_name, confidence, and evidence.
        Deterministic, no randomness, no LLM calls.
        """
        # capability_name → list[Evidence]
        evidence_map: dict[str, list[Evidence]] = defaultdict(list)

        # ── 1. Requirements/dependencies ─────────────────────────────────────
        for req_line in analysis.requirements:
            pkg = req_line.split(">=")[0].split("==")[0].split("[")[0].strip().lower().replace("-", "_")
            for imp, caps in self._lookups["import"].items():
                if pkg == imp.replace("-", "_") or pkg in imp:
                    for cap in caps:
                        evidence_map[cap].append(Evidence(
                            signal_type="import",
                            signal_value=req_line[:80],
                            source_file="requirements.txt",
                            weight=SIGNAL_WEIGHTS["import"],
                        ))

        for f in analysis.files:
            # ── 2. Imports ──────────────────────────────────────────────────
            for imp in f.imports + f.from_imports:
                imp_lower = imp.lower().replace("-", "_")
                for signal, caps in self._lookups["import"].items():
                    if signal.replace("-", "_") in imp_lower or imp_lower.startswith(signal.replace("-", "_")):
                        for cap in caps:
                            evidence_map[cap].append(Evidence(
                                signal_type="import",
                                signal_value=imp[:80],
                                source_file=f.path,
                                weight=SIGNAL_WEIGHTS["import"],
                            ))

            # ── 3. Tool names in variables/calls ───────────────────────────
            from src.services.capabilities.taxonomy import KNOWN_TOOLS
            all_names_text = " ".join(f.variable_names + f.call_names + f.imports + f.from_imports).lower()
            for tool_name, tool_info in KNOWN_TOOLS.items():
                if tool_name.lower() in all_names_text:
                    cap = tool_info["capability"]
                    evidence_map[cap].append(Evidence(
                        signal_type="tool",
                        signal_value=tool_name,
                        source_file=f.path,
                        weight=SIGNAL_WEIGHTS["tool"],
                    ))

            # ── 4. Class names ─────────────────────────────────────────────
            for cls_name in f.class_names:
                for signal, caps in self._lookups["class"].items():
                    if self._name_contains_any(cls_name, [signal]):
                        for cap in caps:
                            evidence_map[cap].append(Evidence(
                                signal_type="class",
                                signal_value=cls_name,
                                source_file=f.path,
                                weight=SIGNAL_WEIGHTS["class"],
                            ))

            # ── 5. Function names ──────────────────────────────────────────
            for fn_name in f.function_names:
                for signal, caps in self._lookups["function"].items():
                    if self._name_contains_any(fn_name, [signal]):
                        for cap in caps:
                            evidence_map[cap].append(Evidence(
                                signal_type="function",
                                signal_value=fn_name,
                                source_file=f.path,
                                weight=SIGNAL_WEIGHTS["function"],
                            ))

            # ── 6. Prompt templates ─────────────────────────────────────────
            for literal in f.string_literals:
                for entry in TAXONOMY:
                    for phrase in entry.prompt_signals:
                        if phrase.lower() in literal.lower():
                            evidence_map[entry.name].append(Evidence(
                                signal_type="prompt",
                                signal_value=phrase,
                                source_file=f.path,
                                source_symbol=literal[:100],
                                weight=SIGNAL_WEIGHTS["prompt"],
                            ))
                            break

            # ── 7. Keyword matching in identifiers ─────────────────────────
            all_words = " ".join(
                w
                for n in f.function_names + f.class_names + f.variable_names
                for w in self._words_from_snake(n)
            )
            for signal, caps in self._lookups["keyword"].items():
                if f" {signal} " in f" {all_words} ":
                    for cap in caps:
                        # Avoid adding weak keyword evidence if we already have strong evidence
                        if len(evidence_map[cap]) < 3:
                            evidence_map[cap].append(Evidence(
                                signal_type="keyword",
                                signal_value=signal,
                                source_file=f.path,
                                weight=SIGNAL_WEIGHTS["keyword"],
                            ))

        # ── 8. Directory names ──────────────────────────────────────────────
        for dir_name in analysis.directory_names:
            for entry in TAXONOMY:
                if dir_name.lower() in (s.lower() for s in entry.dir_signals):
                    evidence_map[entry.name].append(Evidence(
                        signal_type="dir",
                        signal_value=dir_name,
                        source_file="<directory>",
                        weight=SIGNAL_WEIGHTS["dir"],
                    ))

        # ── Build DetectedItems with confidence ─────────────────────────────
        items: list[DetectedItem] = []
        taxonomy_by_name = self._lookups["by_name"]

        for cap_name, evidences in evidence_map.items():
            if not evidences:
                continue
            entry = taxonomy_by_name.get(cap_name)
            base = entry.confidence_base if entry else 0.5
            # Deduplicate evidence
            seen = set()
            unique_ev: list[Evidence] = []
            for ev in evidences:
                key = (ev.signal_type, ev.signal_value)
                if key not in seen:
                    seen.add(key)
                    unique_ev.append(ev)
            confidence = compute_confidence(unique_ev, base=base)
            if confidence >= 0.15:  # min threshold
                items.append(DetectedItem(
                    name=cap_name,
                    confidence=confidence,
                    evidence=unique_ev[:10],
                    extra={
                        "category": entry.category if entry else "capability",
                        "display_name": entry.display_name if entry else cap_name.replace("_", " ").title(),
                        "parent": entry.parent if entry else None,
                    },
                ))

        # Sort by confidence descending
        items.sort(key=lambda x: x.confidence, reverse=True)
        return items
