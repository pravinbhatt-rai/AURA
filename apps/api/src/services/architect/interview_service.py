"""
Engine 9: Architect Interview Service

State machine that orchestrates the requirement collection process.

States:
  collecting      → Initial state, extracting facts from text
  question_pending → Waiting for user to answer current question
  complete        → All critical requirements collected
  finalized       → Blueprint generated

Transitions:
  collecting     → question_pending  (when missing reqs detected)
  collecting     → complete          (when nothing critical missing)
  question_pending → question_pending (after answer, more questions remain)
  question_pending → complete         (after answer, nothing critical left)
  complete       → finalized          (after /finalize called)
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import structlog

from .domain_classifier import DomainClassifier
from .missing_detector import (
    AnswerParser, CompletenessEngine, MissingRequirementDetector,
    QuestionGenerator, QuestionPrioritizer,
)
from .requirement_taxonomy import extract_facts_from_text, get_blueprint
from .pipeline import ArchitectPipeline

logger = structlog.get_logger(__name__)

MAX_QUESTIONS = 6  # Maximum questions to ask per session


@dataclass
class InterviewState:
    interview_id: str
    session_id: str
    domain: str
    initial_requirement: str
    state: str  # collecting | question_pending | complete | finalized
    collected: dict[str, str]  # key → value
    questions_queue: list[dict]  # ordered questions
    current_question_index: int
    questions_asked: int
    questions_skipped: int
    completeness: float
    critical_missing: int
    optional_missing: int
    blueprint_id: Optional[str] = None


@dataclass
class InterviewStartResult:
    interview_id: str
    state: str
    domain: str
    domain_confidence: float
    extracted_facts: dict[str, str]
    completeness: float
    critical_missing: int
    first_question: Optional[dict] = None
    total_questions: int = 0
    message: str = ""
    ready_to_finalize: bool = False


@dataclass
class AnswerResult:
    interview_id: str
    state: str
    answered_key: str
    parsed_value: str
    completeness: float
    critical_missing: int
    next_question: Optional[dict] = None
    questions_remaining: int = 0
    message: str = ""
    ready_to_finalize: bool = False


@dataclass
class FinalizeResult:
    interview_id: str
    blueprint: dict
    completeness: float
    score: dict
    validation: dict
    message: str


class ArchitectInterviewService:
    """
    Orchestrates the full requirement collection lifecycle.

    Design principles:
    - Start: extract facts from text immediately
    - Questions: only ask what's truly missing
    - Answers: parse + store + re-evaluate what's still needed
    - Finalize: run full architecture pipeline
    """

    def __init__(self) -> None:
        self._classifier = DomainClassifier()
        self._detector = MissingRequirementDetector()
        self._generator = QuestionGenerator()
        self._prioritizer = QuestionPrioritizer()
        self._completeness_engine = CompletenessEngine()
        self._answer_parser = AnswerParser()
        self._architect = ArchitectPipeline()

    # ── Start interview ───────────────────────────────────────────────────────

    def start(self, requirement: str, initial_context: dict = None) -> InterviewStartResult:
        """
        Step 1: Classify domain, extract facts, detect missing, plan questions.
        Returns first question or signals ready-to-finalize if complete.
        """
        t0 = time.monotonic()

        # 1. Classify domain
        classification = self._classifier.classify(requirement)
        domain = classification.domain

        # 2. Extract facts from requirement text
        facts = extract_facts_from_text(requirement, domain)
        if initial_context:
            facts.update(initial_context)

        # 3. Detect missing requirements
        detection = self._detector.detect(domain, facts)

        # 4. Prioritize and trim
        prioritized = self._prioritizer.sort(detection.missing)
        trimmed = self._prioritizer.trim_to_minimum(prioritized, MAX_QUESTIONS)

        # 5. Generate questions
        questions = self._generator.generate(trimmed, len(trimmed))
        formatted_questions = [self._generator.format_for_display(q) for q in questions]

        # 6. Completeness
        completeness = self._completeness_engine.score(domain, facts, detection)

        interview_id = str(uuid.uuid4())

        logger.info(
            "Interview started",
            interview_id=interview_id,
            domain=domain,
            facts_extracted=len(facts),
            questions_planned=len(trimmed),
            completeness=completeness.overall,
        )

        first_question = formatted_questions[0] if formatted_questions else None
        ready = completeness.is_sufficient and not trimmed

        msg = ""
        if ready:
            msg = f"✓ Enough information collected ({completeness.overall:.0f}% complete). Ready to generate architecture."
        elif first_question:
            msg = f"I need a few details to design the best architecture for your {domain.replace('_', ' ')} system."

        return InterviewStartResult(
            interview_id=interview_id,
            state="complete" if ready else "question_pending",
            domain=domain,
            domain_confidence=classification.confidence,
            extracted_facts=facts,
            completeness=completeness.overall,
            critical_missing=completeness.critical_missing,
            first_question=first_question,
            total_questions=len(trimmed),
            message=msg,
            ready_to_finalize=ready,
        )

    # ── Process answer ────────────────────────────────────────────────────────

    def answer(
        self,
        interview_id: str,
        domain: str,
        collected: dict[str, str],
        questions_queue: list[dict],
        current_index: int,
        answered_key: str,
        raw_answer: str,
    ) -> AnswerResult:
        """
        Step 2+: Process an answer, update collected reqs, get next question.
        """
        blueprint = get_blueprint(domain)

        # Find field definition for the answered question
        field_def = next((f for f in blueprint.fields if f.key == answered_key), None)
        if not field_def:
            # Unknown key — store as-is
            parsed_value = raw_answer
            updated = {**collected, answered_key: raw_answer}
        else:
            # Parse answer
            parsed_value, parsed_values, confidence = self._answer_parser.parse(raw_answer, field_def)
            updated = {**collected, answered_key: parsed_value}

            # Check if this answer reveals new requirements (triggers)
            for trigger_key in field_def.triggers:
                if trigger_key not in updated:
                    # These will be detected in next detection pass
                    pass

        # Re-detect what's still missing with updated requirements
        detection = self._detector.detect(domain, updated)
        prioritized = self._prioritizer.sort(detection.missing)
        trimmed = self._prioritizer.trim_to_minimum(prioritized, MAX_QUESTIONS)

        # Generate remaining questions
        remaining_questions = self._generator.generate(trimmed, len(questions_queue))
        formatted = [self._generator.format_for_display(q) for q in remaining_questions]

        # Update question indices
        for i, fq in enumerate(formatted):
            fq["question_number"] = current_index + 2 + i  # +2: current+1, 0-indexed+1
            fq["total_questions"] = current_index + 1 + len(formatted)

        # Completeness
        completeness = self._completeness_engine.score(domain, updated, detection)

        next_q = formatted[0] if formatted else None
        ready = completeness.is_sufficient

        msg = ""
        if ready:
            msg = f"✓ Requirement collection complete ({completeness.overall:.0f}%). Ready to generate architecture."
        elif next_q:
            msg = f"Got it. {len(formatted)} more question{'s' if len(formatted) > 1 else ''} to go."

        logger.info(
            "Answer processed",
            interview_id=interview_id,
            answered_key=answered_key,
            parsed_value=parsed_value[:50] if parsed_value else "",
            completeness=completeness.overall,
            remaining=len(formatted),
        )

        return AnswerResult(
            interview_id=interview_id,
            state="complete" if ready else "question_pending",
            answered_key=answered_key,
            parsed_value=parsed_value,
            completeness=completeness.overall,
            critical_missing=completeness.critical_missing,
            next_question=next_q,
            questions_remaining=len(formatted),
            message=msg,
            ready_to_finalize=ready,
        )

    # ── Finalize ──────────────────────────────────────────────────────────────

    def finalize(
        self,
        interview_id: str,
        domain: str,
        initial_requirement: str,
        collected: dict[str, str],
    ) -> FinalizeResult:
        """
        Step 3: Run full architecture generation with all collected requirements.
        """
        # Enrich the requirement text with collected facts
        enriched_requirement = self._enrich_requirement(initial_requirement, collected)

        # Run the architect pipeline
        result = self._architect.design(
            requirement=enriched_requirement,
            prefer_local="local" in collected.get("model_preference", ""),
            cost_sensitive=collected.get("budget", "") == "low",
        )

        bp = result.blueprint
        sc = result.score
        val = result.validation

        logger.info(
            "Interview finalized",
            interview_id=interview_id,
            domain=domain,
            collected_facts=len(collected),
            blueprint_score=sc.overall,
            processing_ms=result.processing_ms,
        )

        return FinalizeResult(
            interview_id=interview_id,
            blueprint={
                "title": bp.title,
                "domain": bp.domain,
                "capabilities": bp.capabilities,
                "tools": bp.tools,
                "memory_architecture": bp.memory_architecture,
                "model_assignments": bp.model_assignments,
                "workflows": bp.workflows,
                "agents": bp.agents,
                "cost_estimate": bp.cost_estimate,
                "scale_estimate": bp.scale_estimate,
                "collected_requirements": collected,
            },
            completeness=100.0,
            score={
                "overall": sc.overall, "grade": sc.grade,
                "cost": sc.cost, "scalability": sc.scalability,
                "reliability": sc.reliability, "security": sc.security,
            },
            validation={
                "passed": val.passed,
                "error_count": val.error_count,
                "warning_count": val.warning_count,
                "findings": [
                    {"severity": f.severity, "message": f.message}
                    for f in val.findings[:5]
                ],
            },
            message=f"✓ Architecture generated! Design score: {sc.overall:.0f}/100 ({sc.grade})",
        )

    # ── Private helpers ───────────────────────────────────────────────────────

    def _enrich_requirement(self, original: str, collected: dict[str, str]) -> str:
        """Append collected facts to original requirement for better architecture."""
        additions = []
        key_map = {
            "calendar_provider": "calendar provider",
            "notification_channels": "notifications via",
            "payment_provider": "payment via",
            "auth_method": "authentication using",
            "clinic_type": "clinic setup",
            "asset_class": "trading assets",
            "broker": "broker",
            "cloud_provider": "deployed on",
            "scale_users": "expected users",
        }
        for key, label in key_map.items():
            if key in collected:
                val = collected[key].replace("_", " ")
                additions.append(f"{label}: {val}")

        if additions:
            return f"{original}. Technical details: {'; '.join(additions)}."
        return original
