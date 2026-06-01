"""
Engine 2: Missing Requirement Detector
Engine 3: Question Generator
Engine 4: Question Prioritizer
Engine 5: Completeness Engine

All deterministic, no LLM needed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .requirement_taxonomy import (
    RequirementField, DomainBlueprint, SHARED_FIELDS,
    get_blueprint, get_downstream_requirements, extract_facts_from_text,
)


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 2: MISSING REQUIREMENT DETECTOR
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class MissingRequirement:
    field: RequirementField
    reason_missing: str
    is_blocking: bool          # blocks architecture generation
    priority_score: float      # 0-1, higher = ask sooner


@dataclass
class DetectionResult:
    missing: list[MissingRequirement]
    collected: dict[str, str]   # key → value already known
    skippable: list[str]        # keys that can be skipped (conditions met)
    critical_count: int
    optional_count: int


class MissingRequirementDetector:
    """
    Compares blueprint fields against collected requirements.
    Returns exactly what's missing, why, and how critical.
    """

    def detect(self, domain: str, collected: dict[str, str]) -> DetectionResult:
        blueprint = get_blueprint(domain)
        missing: list[MissingRequirement] = []
        skippable: list[str] = []

        for field_def in blueprint.fields:
            key = field_def.key

            # Already collected?
            if key in collected:
                continue

            # Check skip_if conditions
            should_skip = False
            for skip_key, skip_value in field_def.skip_if:
                if collected.get(skip_key) == skip_value:
                    skippable.append(key)
                    should_skip = True
                    break

            if should_skip:
                continue

            # Check if dependencies are met
            dep_unmet = [d for d in field_def.depends_on if d not in collected]
            if dep_unmet:
                # Can't ask yet — dependency not answered
                continue

            # It's missing and askable
            reason = f"Required for {field_def.category} architecture"
            if field_def.blocks:
                reason = f"Blocks: {', '.join(field_def.blocks)}"
            if field_def.is_critical:
                reason = f"[CRITICAL] {reason}"

            # Priority score = impact + blocking_weight + critical_bonus
            p_score = (
                field_def.impact_score * 0.50 +
                (0.30 if field_def.is_critical else 0.0) +
                (min(len(field_def.blocks) * 0.05, 0.20))
            )

            missing.append(MissingRequirement(
                field=field_def,
                reason_missing=reason,
                is_blocking=field_def.is_critical or len(field_def.blocks) > 0,
                priority_score=p_score,
            ))

        critical = sum(1 for m in missing if m.field.is_critical)
        optional = len(missing) - critical

        return DetectionResult(
            missing=missing,
            collected=collected,
            skippable=skippable,
            critical_count=critical,
            optional_count=optional,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 3: QUESTION GENERATOR
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class GeneratedQuestion:
    index: int
    req_key: str
    req_category: str
    question_text: str
    question_type: str
    options: list[str]
    option_labels: list[str]
    why_asking: str
    example_answer: str
    placeholder: str
    priority_score: float
    is_critical: bool
    blocks: list[str]
    total_count: int   # total questions in session


class QuestionGenerator:
    """
    Generates specific, actionable questions from missing requirements.

    Rules:
    1. Never generate vague questions ("What else do you want?")
    2. Every question has a reason (why_asking)
    3. Prefer multi-choice over free-text where possible
    4. Show options when available to reduce cognitive load
    """

    def generate(self, missing: list[MissingRequirement],
                 total: int) -> list[GeneratedQuestion]:
        questions = []
        for i, mr in enumerate(missing):
            f = mr.field
            questions.append(GeneratedQuestion(
                index=i + 1,
                req_key=f.key,
                req_category=f.category,
                question_text=f.question_text,
                question_type=f.question_type,
                options=f.options,
                option_labels=f.option_labels,
                why_asking=f.why_asking,
                example_answer=f.example_answer,
                placeholder=f.placeholder,
                priority_score=mr.priority_score,
                is_critical=f.is_critical,
                blocks=f.blocks,
                total_count=total,
            ))
        return questions

    def format_for_display(self, q: GeneratedQuestion) -> dict:
        """Format question for API response / UI display."""
        formatted = {
            "question_number": q.index,
            "total_questions": q.total_count,
            "req_key": q.req_key,
            "category": q.req_category,
            "question": q.question_text,
            "type": q.question_type,
            "why": q.why_asking,
            "is_critical": q.is_critical,
            "progress": f"Question {q.index} of {q.total_count}",
        }

        if q.options:
            formatted["choices"] = [
                {"value": v, "label": l}
                for v, l in zip(q.options, q.option_labels)
            ]
            if q.question_type in ("multi_choice",):
                formatted["hint"] = "Select all that apply"
            else:
                formatted["hint"] = "Choose one"

        if q.example_answer:
            formatted["example"] = f"e.g., {q.example_answer}"

        if q.placeholder:
            formatted["placeholder"] = q.placeholder

        if q.blocks:
            formatted["unblocks"] = q.blocks

        return formatted


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 4: QUESTION PRIORITIZER
# ═══════════════════════════════════════════════════════════════════════════════

class QuestionPrioritizer:
    """
    Sorts questions by priority so the most impactful questions come first.

    Priority formula:
      score = impact_weight * impact_score
            + critical_bonus
            + blocking_weight * blocks_count
            + category_weight[category]

    Category weights:
      business > security > integrations > workflow > deployment > ux
    """

    _CATEGORY_WEIGHTS: dict[str, float] = {
        "business": 0.20,
        "security": 0.18,
        "integrations": 0.15,
        "workflow": 0.12,
        "communication": 0.10,
        "deployment": 0.08,
        "ux": 0.03,
    }

    _IMPACT_WEIGHT = 0.40
    _CRITICAL_BONUS = 0.25
    _BLOCKS_WEIGHT = 0.05  # per blocked requirement

    def sort(self, missing: list[MissingRequirement]) -> list[MissingRequirement]:
        """Return missing requirements sorted by priority (highest first)."""

        def score(mr: MissingRequirement) -> float:
            f = mr.field
            s = (
                f.impact_score * self._IMPACT_WEIGHT +
                (self._CRITICAL_BONUS if f.is_critical else 0.0) +
                len(f.blocks) * self._BLOCKS_WEIGHT +
                self._CATEGORY_WEIGHTS.get(f.category, 0.05) +
                (0.10 if f.priority == 1 else 0.05 if f.priority == 2 else 0.0)
            )
            return s

        return sorted(missing, key=score, reverse=True)

    def trim_to_minimum(self, missing: list[MissingRequirement],
                        max_questions: int = 8) -> list[MissingRequirement]:
        """
        Minimise questions by capping at max_questions.
        Critical questions always included; optional trimmed.
        """
        critical = [m for m in missing if m.field.is_critical]
        optional = [m for m in missing if not m.field.is_critical]

        if len(critical) >= max_questions:
            return critical[:max_questions]

        remaining_slots = max_questions - len(critical)
        return critical + optional[:remaining_slots]


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 5: COMPLETENESS SCORING
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class CompletenessScore:
    overall: float          # 0-100
    by_category: dict[str, float]
    critical_missing: int
    optional_missing: int
    collected_count: int
    total_fields: int
    is_sufficient: bool     # can we generate architecture?
    missing_critical_keys: list[str]
    breakdown: dict


# Category weights for completeness (must sum to 1.0)
_COMPLETENESS_WEIGHTS: dict[str, float] = {
    "business": 0.25,
    "workflow": 0.20,
    "integrations": 0.20,
    "security": 0.15,
    "communication": 0.10,
    "deployment": 0.10,
}


class CompletenessEngine:
    """
    Computes how complete the collected requirements are.

    Formula:
      category_score = Σ(collected_field.impact) / Σ(all_fields.impact)
      overall = Σ(category_score * category_weight)

    Architecture generation requires:
      - All critical fields answered OR skipped
      - Overall score >= 60%
    """

    def score(self, domain: str, collected: dict[str, str],
              detection: DetectionResult) -> CompletenessScore:
        blueprint = get_blueprint(domain)

        # Group fields by category
        by_cat: dict[str, tuple[float, float]] = {}  # cat → (total_impact, collected_impact)

        for f in blueprint.fields:
            cat = f.category
            if cat not in by_cat:
                by_cat[cat] = (0.0, 0.0)
            total, coll = by_cat[cat]
            by_cat[cat] = (total + f.impact_score, coll)

        for f in blueprint.fields:
            if f.key in collected or f.key in detection.skippable:
                cat = f.category
                if cat in by_cat:
                    total, coll = by_cat[cat]
                    by_cat[cat] = (total, coll + f.impact_score)

        # Category scores
        cat_scores: dict[str, float] = {}
        for cat, (total, coll) in by_cat.items():
            cat_scores[cat] = round((coll / total * 100) if total > 0 else 100.0, 1)

        # Overall weighted score
        overall = 0.0
        total_weight = 0.0
        for cat, score_val in cat_scores.items():
            w = _COMPLETENESS_WEIGHTS.get(cat, 0.05)
            overall += score_val * w
            total_weight += w
        overall = round((overall / total_weight) if total_weight > 0 else 0.0, 1)

        # Bonus: if nothing is missing, push to 100
        if not detection.missing:
            overall = min(100.0, overall + 15.0)

        # Critical check
        missing_critical = [m for m in detection.missing if m.field.is_critical]
        is_sufficient = len(missing_critical) == 0 and overall >= 55.0

        breakdown = {
            "formula": "Σ(collected_field.impact / total_field.impact) × category_weight",
            "category_scores": cat_scores,
            "collected_fields": len(collected),
            "total_blueprint_fields": len(blueprint.fields),
        }

        return CompletenessScore(
            overall=overall,
            by_category=cat_scores,
            critical_missing=detection.critical_count,
            optional_missing=detection.optional_count,
            collected_count=len(collected),
            total_fields=len(blueprint.fields),
            is_sufficient=is_sufficient,
            missing_critical_keys=[m.field.key for m in missing_critical],
            breakdown=breakdown,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# ENGINE 6: REQUIREMENT MEMORY (Answer Parsing)
# ═══════════════════════════════════════════════════════════════════════════════

class AnswerParser:
    """
    Parses raw user answers into normalised requirement values.
    Handles free text, single choice, multi choice, yes/no.
    """

    def parse(self, raw_answer: str, field_def: RequirementField) -> tuple[str, list[str], float]:
        """
        Returns (parsed_value, parsed_values_list, confidence).
        """
        raw = raw_answer.strip().lower()
        confidence = 1.0

        if field_def.question_type == "yes_no":
            if raw in ("yes", "y", "true", "1", "yeah", "yep", "sure", "definitely"):
                return "yes", ["yes"], 1.0
            if raw in ("no", "n", "false", "0", "nope", "not", "nah"):
                return "no", ["no"], 1.0
            # Fuzzy
            if any(w in raw for w in ["yes", "correct", "definitely", "absolutely"]):
                return "yes", ["yes"], 0.85
            if any(w in raw for w in ["no", "not", "don't", "doesn't"]):
                return "no", ["no"], 0.85
            return raw, [raw], 0.60

        elif field_def.question_type == "single_choice":
            # Try to match against options
            for opt in field_def.options:
                if opt.lower() in raw or raw in opt.lower():
                    return opt, [opt], 1.0
            # Partial match
            for i, opt in enumerate(field_def.options):
                label = field_def.option_labels[i].lower() if i < len(field_def.option_labels) else ""
                if any(word in raw for word in opt.lower().split("_")) or (label and any(word in raw for word in label.split())):
                    return opt, [opt], 0.80
            return raw, [raw], 0.60

        elif field_def.question_type == "multi_choice":
            matched = []
            for opt in field_def.options:
                opt_words = opt.lower().replace("_", " ")
                if opt.lower() in raw or opt_words in raw:
                    matched.append(opt)
            if matched:
                return ",".join(matched), matched, 1.0
            # Fallback: check labels
            for i, opt in enumerate(field_def.options):
                label = field_def.option_labels[i].lower() if i < len(field_def.option_labels) else ""
                if label and any(lw in raw for lw in label.split() if len(lw) > 3):
                    if opt not in matched:
                        matched.append(opt)
            return ",".join(matched) if matched else raw, matched or [raw], 0.75

        else:  # free_text, number
            return raw, [raw], 1.0
