"""
Capability Extraction Pipeline — orchestrates all extractors.

Runs purely statically. Never executes any agent code. Never calls an LLM.
All results are deterministic given the same repository state.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import structlog

from .extractors.base import CodeAnalyzer, DetectedItem, RepoAnalysis
from .extractors.capability_extractor import CapabilityExtractor
from .extractors.workflow_extractor import WorkflowExtractor
from .extractors.role_detector import RoleDetector
from .extractors.io_extractor import IOExtractor
from .extractors.memory_detector import MemoryDetector
from .extractors.tool_mapper import ToolMapper
from .extractors.model_mapper import ModelMapper
from .fingerprint import FingerprintGenerator

logger = structlog.get_logger(__name__)


@dataclass
class ExtractionResult:
    repository_id: str
    run_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    capabilities: list[DetectedItem] = field(default_factory=list)
    skills: list[DetectedItem] = field(default_factory=list)
    workflows: list[DetectedItem] = field(default_factory=list)
    roles: list[DetectedItem] = field(default_factory=list)
    inputs: list[DetectedItem] = field(default_factory=list)
    outputs: list[DetectedItem] = field(default_factory=list)
    tools: list[DetectedItem] = field(default_factory=list)
    models: list[DetectedItem] = field(default_factory=list)
    memory_systems: list[DetectedItem] = field(default_factory=list)

    fingerprint: Optional[dict] = None
    primary_domain: Optional[str] = None

    files_analyzed: int = 0
    signals_found: int = 0
    duration_ms: float = 0.0
    error: Optional[str] = None


class CapabilityPipeline:
    """
    Single entry point for all capability extraction.

    Usage:
        pipeline = CapabilityPipeline()
        result = pipeline.run(repository_id="...", repo_path="/path/to/repo")
    """

    def __init__(self) -> None:
        self._analyzer = CodeAnalyzer()
        self._cap_extractor = CapabilityExtractor()
        self._workflow_extractor = WorkflowExtractor()
        self._role_detector = RoleDetector()
        self._io_extractor = IOExtractor()
        self._memory_detector = MemoryDetector()
        self._tool_mapper = ToolMapper()
        self._model_mapper = ModelMapper()
        self._fingerprint_gen = FingerprintGenerator()

    def run(self, repository_id: str, repo_path: str) -> ExtractionResult:
        """
        Full extraction pipeline. Deterministic, LLM-free.
        Runs all extractors in sequence and assembles the result.
        """
        t0 = time.monotonic()
        result = ExtractionResult(repository_id=repository_id)

        if not Path(repo_path).exists():
            result.error = f"Repository path does not exist: {repo_path}"
            return result

        try:
            # ── 1. Static code analysis ───────────────────────────────────────
            logger.info("Starting capability extraction", repo_path=repo_path)
            analysis: RepoAnalysis = self._analyzer.analyze_repo(repo_path)
            result.files_analyzed = analysis.total_files

            # ── 2. Capability extraction ──────────────────────────────────────
            all_items = self._cap_extractor.extract(analysis)

            # Separate capabilities (non-domain, non-skill) from skills
            result.capabilities = [
                i for i in all_items
                if i.extra.get("category") in ("capability", None)
                and not i.extra.get("category") == "domain"
            ]
            result.skills = [
                i for i in all_items
                if i.extra.get("category") == "skill"
            ]

            # ── 3. Workflow extraction ─────────────────────────────────────────
            result.workflows = self._workflow_extractor.extract(analysis)

            # ── 4. Role detection ──────────────────────────────────────────────
            result.roles = self._role_detector.extract(analysis)

            # ── 5. I/O discovery ───────────────────────────────────────────────
            io_items = self._io_extractor.extract(analysis)
            result.inputs = [i for i in io_items if i.extra.get("io_direction") == "input"]
            result.outputs = [i for i in io_items if i.extra.get("io_direction") == "output"]

            # ── 6. Tool mapping ────────────────────────────────────────────────
            result.tools = self._tool_mapper.extract(analysis)

            # ── 7. Model mapping ───────────────────────────────────────────────
            result.models = self._model_mapper.extract(analysis)

            # ── 8. Memory detection ────────────────────────────────────────────
            result.memory_systems = self._memory_detector.extract(analysis)

            # ── 9. Domain inference ────────────────────────────────────────────
            result.primary_domain = self._infer_domain(result)

            # ── 10. Fingerprint ────────────────────────────────────────────────
            result.fingerprint = self._fingerprint_gen.generate(result)

            # ── Metrics ────────────────────────────────────────────────────────
            result.signals_found = sum(
                len(i.evidence) for items in [
                    result.capabilities, result.skills, result.workflows,
                    result.tools, result.models,
                ] for i in items
            )
            result.duration_ms = round((time.monotonic() - t0) * 1000, 1)

            logger.info(
                "Capability extraction complete",
                repository_id=repository_id,
                capabilities=len(result.capabilities),
                skills=len(result.skills),
                workflows=len(result.workflows),
                roles=len(result.roles),
                tools=len(result.tools),
                models=len(result.models),
                memory=len(result.memory_systems),
                duration_ms=result.duration_ms,
            )

        except Exception as exc:
            result.error = str(exc)
            result.duration_ms = round((time.monotonic() - t0) * 1000, 1)
            logger.error("Capability extraction failed", error=str(exc), repo_path=repo_path)

        return result

    def _infer_domain(self, result: ExtractionResult) -> Optional[str]:
        """Infer the primary domain from detected capabilities."""
        domain_scores: dict[str, float] = {}

        from src.services.capabilities.taxonomy import TAXONOMY, get_lookups
        lookups = get_lookups()

        for cap in result.capabilities:
            entry = lookups["by_name"].get(cap.name)
            if entry and entry.parent:
                domain_entry = lookups["by_name"].get(entry.parent)
                if domain_entry and domain_entry.category == "domain":
                    domain_scores[entry.parent] = domain_scores.get(entry.parent, 0) + cap.confidence

        if not domain_scores:
            return None
        return max(domain_scores, key=lambda k: domain_scores[k])
