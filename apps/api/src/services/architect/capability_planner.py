"""
Engine 2: Capability Planner

Maps domain + requirement text → prioritised capability list.
Builds capability dependency graph.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .registries import CAPABILITY_REGISTRY, DOMAIN_REGISTRY, CapabilityEntry


@dataclass
class CapabilityPlan:
    capabilities: list[str]             # ordered by priority
    capability_details: list[dict]      # full details per capability
    capability_graph: list[dict]        # dependency edges
    evidence: dict[str, list[str]]      # cap → evidence list
    required_count: int = 0
    optional_count: int = 0


class CapabilityPlanner:
    """
    Deterministic capability selection.

    Priority:
    1. Domain default capabilities (always included)
    2. Text keyword signals from requirement
    3. Dependency resolution (deps of selected caps)
    """

    # Keyword → capability signals from requirement text
    _KEYWORD_CAP_MAP: dict[str, list[str]] = {
        "search": ["web_search", "information_retrieval"],
        "find": ["web_search", "information_retrieval"],
        "research": ["web_search", "information_retrieval", "summarization"],
        "schedule": ["scheduling"], "book": ["scheduling"], "appointment": ["scheduling"],
        "remind": ["notifications"], "alert": ["notifications"], "notify": ["notifications"],
        "email": ["email_processing", "notifications"],
        "analyze": ["data_analysis"], "analytics": ["data_analysis"],
        "report": ["reporting", "data_analysis"],
        "chart": ["data_visualization"], "visualize": ["data_visualization"],
        "forecast": ["forecasting"], "predict": ["forecasting"],
        "code": ["code_generation"], "program": ["code_generation"],
        "review": ["code_review"], "debug": ["debugging"],
        "test": ["testing"],
        "monitor": ["monitoring"], "alert": ["monitoring"],
        "deploy": ["deployment"],
        "trade": ["market_analysis", "signal_generation"],
        "market": ["market_analysis"],
        "risk": ["risk_management"],
        "support": ["customer_support"], "ticket": ["customer_support"],
        "document": ["document_processing"], "pdf": ["document_processing"],
        "content": ["content_generation"], "write": ["content_generation"],
        "seo": ["seo_optimization"],
        "voice": ["speech_to_text", "text_to_speech"],
        "speech": ["speech_to_text"], "transcribe": ["speech_to_text"],
        "patient": ["patient_management", "scheduling"],
        "security": ["security_scanning"], "scan": ["security_scanning"],
        "chat": ["customer_support", "question_answering"],
        "answer": ["question_answering"], "faq": ["question_answering"],
        "summarize": ["summarization"], "summary": ["summarization"],
        "cite": ["citation_generation"], "reference": ["citation_generation"],
    }

    def plan(self, domain: str, requirement: str) -> CapabilityPlan:
        text = requirement.lower()
        words = re.findall(r'\b\w+\b', text)

        selected: dict[str, list[str]] = {}  # cap → evidence

        # 1. Domain defaults
        domain_entry = DOMAIN_REGISTRY.get(domain)
        if domain_entry:
            for cap in domain_entry.default_capabilities:
                selected.setdefault(cap, []).append(f"domain_default:{domain}")

        # 2. Keyword signals
        for word in words:
            for kw, caps in self._KEYWORD_CAP_MAP.items():
                if kw in word or word == kw:
                    for cap in caps:
                        selected.setdefault(cap, []).append(f"keyword:{word}")

        # 3. Phrase signals
        phrase_cap_map = {
            "customer support": ["customer_support", "knowledge_retrieval"],
            "market analysis": ["market_analysis", "data_analysis"],
            "code review": ["code_review"],
            "content generation": ["content_generation"],
            "data pipeline": ["data_analysis", "reporting"],
            "patient record": ["patient_management", "document_processing"],
            "voice assistant": ["speech_to_text", "text_to_speech", "question_answering"],
        }
        for phrase, caps in phrase_cap_map.items():
            if phrase in text:
                for cap in caps:
                    selected.setdefault(cap, []).append(f"phrase:{phrase}")

        # 4. Dependency resolution
        resolved = dict(selected)
        for cap in list(selected.keys()):
            entry = CAPABILITY_REGISTRY.get(cap)
            if entry:
                for dep in entry.depends_on:
                    if dep not in resolved:
                        resolved[dep] = [f"dependency_of:{cap}"]

        # 5. Filter to known capabilities
        final = {k: v for k, v in resolved.items() if k in CAPABILITY_REGISTRY}

        # 6. Sort: domain defaults first, then by evidence count
        def priority(cap: str) -> int:
            evs = final[cap]
            domain_default = sum(1 for e in evs if "domain_default" in e)
            keyword = sum(1 for e in evs if "keyword" in e)
            phrase = sum(1 for e in evs if "phrase" in e)
            return domain_default * 10 + phrase * 3 + keyword

        sorted_caps = sorted(final.keys(), key=priority, reverse=True)

        # 7. Build capability graph (dependency edges)
        graph: list[dict] = []
        for cap in sorted_caps:
            entry = CAPABILITY_REGISTRY.get(cap)
            if entry:
                for dep in entry.depends_on:
                    if dep in final:
                        graph.append({"from": dep, "to": cap, "type": "depends_on"})

        # 8. Build details
        details = []
        for cap in sorted_caps:
            entry = CAPABILITY_REGISTRY.get(cap)
            if entry:
                details.append({
                    "name": cap,
                    "display_name": entry.display_name,
                    "category": entry.category,
                    "description": entry.description,
                    "complexity": entry.complexity,
                    "cost_tier": entry.cost_tier,
                    "evidence": final[cap],
                })

        return CapabilityPlan(
            capabilities=sorted_caps,
            capability_details=details,
            capability_graph=graph,
            evidence=final,
            required_count=len(sorted_caps),
        )
