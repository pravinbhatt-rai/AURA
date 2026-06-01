"""
Agent Architect Pipeline — orchestrates all 10 engines.

Entry point: ArchitectPipeline.design(requirement)

Processing time: typically 5-50ms (no LLM calls in base flow)
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

from .architecture_generator import ArchitectureBlueprint, ArchitectureGenerator
from .capability_planner import CapabilityPlanner
from .design_scorer import DesignScore, DesignScorer
from .domain_classifier import DomainClassifier
from .memory_planner import MemoryPlanner
from .model_planner import ModelPlanner
from .tool_planner import ToolPlanner
from .validator import ArchitectureValidator, ValidationResult
from .workflow_planner import WorkflowPlanner


@dataclass
class ArchitectResult:
    session_id: str
    requirement: str
    blueprint: ArchitectureBlueprint
    validation: ValidationResult
    score: DesignScore
    processing_ms: float
    engine_timings: dict[str, float]


class ArchitectPipeline:
    """
    Runs all 10 engines in sequence.
    Total processing: deterministic, typically < 50ms.
    No LLM calls required.
    """

    def __init__(self) -> None:
        self._classifier = DomainClassifier()
        self._capability_planner = CapabilityPlanner()
        self._tool_planner = ToolPlanner()
        self._memory_planner = MemoryPlanner()
        self._model_planner = ModelPlanner()
        self._workflow_planner = WorkflowPlanner()
        self._generator = ArchitectureGenerator()
        self._validator = ArchitectureValidator()
        self._scorer = DesignScorer()

    def design(
        self,
        requirement: str,
        prefer_local: bool = False,
        prefer_open_source: bool = False,
        cost_sensitive: bool = False,
        require_human_approval: bool = False,
        session_id: Optional[str] = None,
    ) -> ArchitectResult:
        t0 = time.monotonic()
        timings: dict[str, float] = {}
        sid = session_id or str(uuid.uuid4())

        def _t(name: str, fn):
            ts = time.monotonic()
            result = fn()
            timings[name] = round((time.monotonic() - ts) * 1000, 2)
            return result

        # Engine 1: Domain Classification
        classification = _t("domain_classifier", lambda: self._classifier.classify(requirement))

        # Engine 2: Capability Planning
        cap_plan = _t("capability_planner", lambda: self._capability_planner.plan(
            classification.domain, requirement))

        # Engine 3: Tool Planning
        tool_plan = _t("tool_planner", lambda: self._tool_planner.plan(
            cap_plan.capabilities,
            prefer_free=cost_sensitive,
            prefer_open_source=prefer_open_source,
            prefer_local=prefer_local,
        ))

        # Engine 4: Memory Planning
        memory_plan = _t("memory_planner", lambda: self._memory_planner.plan(
            classification.domain, cap_plan.capabilities))

        # Engine 5: Model Planning
        model_plan = _t("model_planner", lambda: self._model_planner.plan(
            cap_plan.capabilities,
            prefer_local=prefer_local,
            cost_sensitive=cost_sensitive,
        ))

        # Engine 6: Workflow Planning
        workflow_plan = _t("workflow_planner", lambda: self._workflow_planner.plan(
            classification.domain, cap_plan.capabilities, require_human_approval))

        # Engine 7: Architecture Generation
        blueprint = _t("architecture_generator", lambda: self._generator.generate(
            requirement, classification, cap_plan, tool_plan,
            memory_plan, model_plan, workflow_plan,
        ))

        # Engine 8: Validation
        validation = _t("validator", lambda: self._validator.validate(blueprint))

        # Engine 9: Scoring
        score = _t("design_scorer", lambda: self._scorer.score(blueprint, validation))

        total_ms = round((time.monotonic() - t0) * 1000, 2)

        return ArchitectResult(
            session_id=sid,
            requirement=requirement,
            blueprint=blueprint,
            validation=validation,
            score=score,
            processing_ms=total_ms,
            engine_timings=timings,
        )


# Fix missing Optional import
from typing import Optional
