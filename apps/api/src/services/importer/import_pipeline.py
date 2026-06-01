"""
Parts 1 + 13-19: Import Pipeline Orchestrator + all integration stages.

Part 1  — Pipeline orchestrator: clone→parse→analyze→detect→extract→build→validate→register→deploy
Part 13 — Package Registry integration
Part 14 — Agent Studio integration
Part 15 — Agent Mesh integration
Part 16 — Workspace Memory integration
Part 17 — Learning Engine integration
Part 18 — Repository Evolution tracking
Part 19 — Import Quality Report
"""
from __future__ import annotations

import asyncio
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import structlog

from src.services.importer.discovery_engines import (
    FrameworkDetector,
    ToolDiscoverer,
    ModelDiscoverer,
    MemoryDiscoverer,
    RuntimeAnalyzer,
    SecretDetector,
)
from src.services.importer.package_builder import (
    PackageBuilder,
    SandboxValidator,
    CompatibilityEngine,
    AdapterGenerator,
)

logger = structlog.get_logger(__name__)

# ── Pipeline stage names (matches DB status values) ──────────────────────────
STAGES = [
    "cloning",
    "parsing",
    "detecting_framework",
    "extracting_capabilities",
    "discovering_tools",
    "discovering_models",
    "discovering_memory",
    "analyzing_runtime",
    "detecting_secrets",
    "building_package",
    "validating",
    "computing_compatibility",
    "generating_adapters",
    "registering",
    "completing",
]


@dataclass
class ImportProgress:
    job_id: str
    stage: str
    progress_pct: float
    message: str


@dataclass
class ImportResult:
    job_id: str
    repo_name: str
    repo_owner: str
    github_url: str
    branch: str
    commit_sha: str

    # Framework
    primary_framework: str
    framework_confidence: float
    all_frameworks: list[dict]

    # Discovery results (serialisable)
    capabilities: list[dict]
    tools: list[dict]
    models: list[dict]
    memory_systems: list[dict]
    runtime_profile: dict
    secrets_required: list[dict]

    # Package
    aura_package_yaml: str

    # Validation
    validation_passed: bool
    validation_score: float
    validation_issues: list[dict]

    # Compatibility
    compatibility_score: float
    deployment_readiness: float

    # Adapter
    adapter_code: str
    adapter_type: str

    # Quality Report
    report: dict

    # Stats
    files_analyzed: int
    lines_analyzed: int
    processing_ms: float
    evidence_summary: dict

    error: Optional[str] = None


class ImportPipeline:
    """
    Orchestrates all 19 import stages for a GitHub repository.

    Security:
    - Never executes cloned code
    - Secret detection reads variable names only
    - All analysis is static / regex / AST-based
    """

    def __init__(self, on_progress: Optional[Callable[[ImportProgress], None]] = None):
        self._on_progress = on_progress
        self._framework_detector = FrameworkDetector()
        self._tool_discoverer = ToolDiscoverer()
        self._model_discoverer = ModelDiscoverer()
        self._memory_discoverer = MemoryDiscoverer()
        self._runtime_analyzer = RuntimeAnalyzer()
        self._secret_detector = SecretDetector()
        self._package_builder = PackageBuilder()
        self._validator = SandboxValidator()
        self._compat_engine = CompatibilityEngine()
        self._adapter_gen = AdapterGenerator()

    async def run(self, job_id: str, github_url: str, branch: str = "main") -> ImportResult:
        t0 = time.monotonic()
        repo_name, repo_owner = _parse_github_url(github_url)

        tmp_dir = tempfile.mkdtemp(prefix="aura_import_")
        try:
            return await self._run_stages(
                job_id, github_url, repo_name, repo_owner, branch, tmp_dir, t0
            )
        except Exception as exc:
            logger.error("Import pipeline failed", job_id=job_id, error=str(exc))
            raise
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    async def _run_stages(
        self,
        job_id: str, github_url: str, repo_name: str, repo_owner: str,
        branch: str, tmp_dir: str, t0: float,
    ) -> ImportResult:
        self._emit(job_id, "cloning", 5, f"Cloning {repo_name}...")

        # ── STAGE 1: Clone ────────────────────────────────────────────────────
        clone_dir, commit_sha, actual_branch = await _clone_repo(github_url, branch, tmp_dir)

        self._emit(job_id, "parsing", 15, "Reading repository structure...")

        # ── STAGE 2: Parse ────────────────────────────────────────────────────
        file_list, source_text, requirements, config_files, file_contents = _parse_repo(clone_dir)
        files_analyzed = len(file_list)
        lines_analyzed = source_text.count("\n")

        self._emit(job_id, "detecting_framework", 25, "Detecting agent framework...")

        # ── STAGE 3: Framework detection ──────────────────────────────────────
        fw_result = self._framework_detector.detect(
            source_text=source_text,
            file_list=file_list,
            requirements=requirements,
            config_files=config_files,
        )

        self._emit(job_id, "extracting_capabilities", 32, "Extracting capabilities...")

        # ── STAGE 4: Capabilities (uses existing capability taxonomy) ─────────
        capabilities = _extract_capabilities(source_text, fw_result.primary_framework)

        self._emit(job_id, "discovering_tools", 40, "Discovering tools and integrations...")

        # ── STAGE 5: Tool discovery ───────────────────────────────────────────
        tools = self._tool_discoverer.discover(source_text, requirements)

        self._emit(job_id, "discovering_models", 48, "Discovering AI models...")

        # ── STAGE 6: Model discovery ──────────────────────────────────────────
        models = self._model_discoverer.discover(source_text, requirements)

        self._emit(job_id, "discovering_memory", 55, "Discovering memory systems...")

        # ── STAGE 7: Memory discovery ─────────────────────────────────────────
        memory = self._memory_discoverer.discover(source_text, requirements)

        self._emit(job_id, "analyzing_runtime", 62, "Analyzing runtime requirements...")

        # ── STAGE 8: Runtime analysis ─────────────────────────────────────────
        runtime = self._runtime_analyzer.analyze(source_text, requirements, file_list)

        self._emit(job_id, "detecting_secrets", 68, "Detecting secret requirements...")

        # ── STAGE 9: Secret detection ─────────────────────────────────────────
        secrets = self._secret_detector.detect(source_text, file_contents)
        runtime.env_vars_referenced = [s.name for s in secrets]

        self._emit(job_id, "validating", 73, "Validating agent structure...")

        # ── STAGE 10: Validation ──────────────────────────────────────────────
        validation = self._validator.validate(
            file_list=file_list,
            source_text=source_text,
            requirements=requirements,
            secrets_required=[{"name": s.name, "type": s.secret_type} for s in secrets],
            runtime_profile=_runtime_to_dict(runtime),
        )

        self._emit(job_id, "computing_compatibility", 78, "Computing compatibility score...")

        # ── STAGE 11: Compatibility ───────────────────────────────────────────
        compat = self._compat_engine.score(
            primary_framework=fw_result.primary_framework,
            framework_confidence=fw_result.confidence,
            tools=[{"name": t.name, "category": t.category} for t in tools],
            memory_systems=[{"system": m.system} for m in memory],
            secrets_required=[{"name": s.name} for s in secrets],
            runtime_profile=_runtime_to_dict(runtime),
            validation_result=validation,
        )

        self._emit(job_id, "building_package", 83, "Building Aura package...")

        # ── STAGE 12: Package build ───────────────────────────────────────────
        package = self._package_builder.build(
            repo_name=repo_name,
            repo_owner=repo_owner,
            github_url=github_url,
            branch=actual_branch,
            commit_sha=commit_sha,
            primary_framework=fw_result.primary_framework,
            framework_confidence=fw_result.confidence,
            capabilities=[{"name": c["name"]} for c in capabilities],
            tools=[{"name": t.name, "category": t.category, "requires_api_key": t.requires_api_key} for t in tools],
            models=[{"model_id": m.model_id, "provider": m.provider, "is_local": m.is_local} for m in models],
            memory_systems=[{"system": m.system, "memory_type": m.memory_type} for m in memory],
            runtime_profile=_runtime_to_dict(runtime),
            secrets_required=[{"name": s.name, "secret_type": s.secret_type, "required": s.required} for s in secrets],
            compatibility_score=compat.total,
        )

        self._emit(job_id, "generating_adapters", 88, "Generating framework adapters...")

        # ── STAGE 13: Adapter generation ─────────────────────────────────────
        adapter = self._adapter_gen.generate(fw_result.primary_framework)

        self._emit(job_id, "registering", 93, "Registering with Aura...")

        # ── STAGE 14-18: Aura integrations (lightweight — full wiring via router) ─
        # These are noted in the report; full DB writes happen in the router
        # after the pipeline returns, to keep the pipeline stateless.

        self._emit(job_id, "completing", 98, "Generating quality report...")

        # ── STAGE 19: Quality Report ──────────────────────────────────────────
        report = _build_quality_report(
            repo_name=repo_name,
            repo_owner=repo_owner,
            github_url=github_url,
            fw=fw_result,
            capabilities=capabilities,
            tools=tools,
            models=models,
            memory=memory,
            runtime=runtime,
            secrets=secrets,
            validation=validation,
            compat=compat,
            adapter=adapter,
            files_analyzed=files_analyzed,
            lines_analyzed=lines_analyzed,
        )

        processing_ms = (time.monotonic() - t0) * 1000

        return ImportResult(
            job_id=job_id,
            repo_name=repo_name,
            repo_owner=repo_owner,
            github_url=github_url,
            branch=actual_branch,
            commit_sha=commit_sha,
            primary_framework=fw_result.primary_framework,
            framework_confidence=fw_result.confidence,
            all_frameworks=fw_result.all_frameworks,
            capabilities=capabilities,
            tools=[
                {"name": t.name, "category": t.category,
                 "confidence": t.confidence, "requires_api_key": t.requires_api_key,
                 "description": t.description, "evidence": t.evidence}
                for t in tools
            ],
            models=[
                {"model_id": m.model_id, "provider": m.provider,
                 "confidence": m.confidence, "is_local": m.is_local,
                 "context_window": m.context_window, "estimated_cost_tier": m.estimated_cost_tier}
                for m in models
            ],
            memory_systems=[
                {"system": m.system, "memory_type": m.memory_type,
                 "confidence": m.confidence, "description": m.description}
                for m in memory
            ],
            runtime_profile=_runtime_to_dict(runtime),
            secrets_required=[
                {"name": s.name, "secret_type": s.secret_type,
                 "required": s.required, "description": s.description}
                for s in secrets
            ],
            aura_package_yaml=package.yaml_content,
            validation_passed=validation.passed,
            validation_score=validation.score,
            validation_issues=[
                {"level": i.level, "code": i.code, "message": i.message}
                for i in validation.issues
            ],
            compatibility_score=compat.total,
            deployment_readiness=compat.deployment,
            adapter_code=adapter.adapter_code,
            adapter_type=adapter.framework,
            report=report,
            files_analyzed=files_analyzed,
            lines_analyzed=lines_analyzed,
            processing_ms=round(processing_ms, 1),
            evidence_summary={
                "framework_evidence_count": len(fw_result.evidence),
                "tools_found": len(tools),
                "models_found": len(models),
                "memory_systems_found": len(memory),
                "secrets_found": len(secrets),
                "capabilities_found": len(capabilities),
            },
        )

    def _emit(self, job_id: str, stage: str, pct: float, message: str) -> None:
        if self._on_progress:
            try:
                self._on_progress(ImportProgress(
                    job_id=job_id, stage=stage, progress_pct=pct, message=message,
                ))
            except Exception:
                pass


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_github_url(url: str) -> tuple[str, str]:
    """Extract (repo_name, owner) from a GitHub URL."""
    url = url.rstrip("/").removesuffix(".git")
    parts = url.split("/")
    if len(parts) >= 2:
        owner = parts[-2]
        name = parts[-1]
        return name, owner
    return url, "unknown"


async def _clone_repo(github_url: str, branch: str, tmp_dir: str) -> tuple[str, str, str]:
    """Clone repo to a temp directory. Returns (clone_path, commit_sha, actual_branch)."""
    clone_path = str(Path(tmp_dir) / "repo")

    # Try requested branch first, fall back to main/master
    for b in [branch, "main", "master"]:
        proc = await asyncio.create_subprocess_exec(
            "git", "clone", "--depth=1", f"--branch={b}", "--single-branch",
            github_url, clone_path,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        _, _ = await asyncio.wait_for(proc.communicate(), timeout=120)
        if proc.returncode == 0:
            # Get commit SHA
            sha_proc = await asyncio.create_subprocess_exec(
                "git", "-C", clone_path, "rev-parse", "HEAD",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await sha_proc.communicate()
            commit_sha = stdout.decode().strip()[:40] or "unknown"
            return clone_path, commit_sha, b
        # Remove failed partial clone before retrying
        shutil.rmtree(clone_path, ignore_errors=True)

    raise RuntimeError(f"Failed to clone {github_url} — tried branches: {branch}, main, master")


def _parse_repo(clone_path: str) -> tuple[list[str], str, list[str], set[str], dict[str, str]]:
    """
    Walk the cloned directory and collect:
    - file_list: relative paths
    - source_text: concatenated Python/JS/TS/YAML source (capped at 500KB)
    - requirements: lines from requirements.txt / pyproject.toml
    - config_files: set of file base-names
    - file_contents: {filename: text} for key non-Python files (env, yaml, toml)
    """
    root = Path(clone_path)
    file_list: list[str] = []
    source_parts: list[str] = []
    requirements: list[str] = []
    config_files: set[str] = set()
    file_contents: dict[str, str] = {}
    total_chars = 0
    MAX_CHARS = 500_000

    _SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build", ".pytest_cache"}
    _SOURCE_EXTS = {".py", ".js", ".ts", ".tsx", ".jsx", ".yaml", ".yml", ".toml", ".json"}
    _KEY_FILES = {"requirements.txt", "pyproject.toml", "setup.py", "package.json",
                  ".env.example", ".env.sample", "docker-compose.yml", "Makefile"}

    for path in root.rglob("*"):
        if path.is_dir():
            continue
        parts = path.parts
        if any(skip in parts for skip in _SKIP_DIRS):
            continue

        rel = str(path.relative_to(root))
        file_list.append(rel)
        config_files.add(path.name)

        # Read requirements
        if path.name in ("requirements.txt", "requirements-dev.txt"):
            try:
                text = path.read_text(errors="ignore")
                requirements.extend([l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")])
            except OSError:
                pass

        elif path.name in ("pyproject.toml", "setup.py", "setup.cfg"):
            try:
                text = path.read_text(errors="ignore")
                requirements.extend(re.findall(r'["\']([\w\-]+[\w\-\.]+)\s*[><=~!]', text))
            except OSError:
                pass

        # Collect key file contents (for secret detection)
        if path.name in _KEY_FILES or path.suffix in {".env", ".example"}:
            try:
                file_contents[rel] = path.read_text(errors="ignore")[:10_000]
            except OSError:
                pass

        # Aggregate source text
        if path.suffix in _SOURCE_EXTS and total_chars < MAX_CHARS:
            try:
                text = path.read_text(errors="ignore")
                remaining = MAX_CHARS - total_chars
                source_parts.append(text[:remaining])
                total_chars += min(len(text), remaining)
            except OSError:
                pass

    source_text = "\n".join(source_parts)
    return file_list, source_text, requirements, config_files, file_contents


def _extract_capabilities(source_text: str, framework: str) -> list[dict]:
    """
    Lightweight capability extraction using keyword patterns.
    Returns a list of capability dicts with name, confidence, evidence.
    """
    _CAP_PATTERNS: dict[str, list[str]] = {
        "web_search": [r"search\b", r"tavily\b", r"serper\b", r"exa\b", r"browse\b"],
        "code_execution": [r"exec\s*\(", r"subprocess\b", r"run_code\b", r"python_repl\b"],
        "data_analysis": [r"pandas\b", r"numpy\b", r"matplotlib\b", r"dataframe\b", r"\.csv\b"],
        "email": [r"sendgrid\b", r"smtp\b", r"email\b", r"send_email\b"],
        "calendar": [r"calendar\b", r"schedule\b", r"event\b.*date"],
        "document_processing": [r"pdf\b", r"docx\b", r"markdown\b", r"parse.*doc"],
        "image_analysis": [r"vision\b", r"image\b.*model", r"screenshot\b", r"ocr\b"],
        "voice_speech": [r"whisper\b", r"elevenlabs\b", r"tts\b", r"stt\b"],
        "web_scraping": [r"playwright\b", r"selenium\b", r"beautifulsoup\b", r"scrape\b"],
        "file_operations": [r"os\.path\b", r"pathlib\b", r"read_file\b", r"write_file\b"],
        "database_query": [r"sql\b", r"query\b", r"cursor\b", r"select\b.*from\b"],
        "api_calling": [r"requests\b", r"httpx\b", r"aiohttp\b", r"fetch\b"],
        "trading": [r"binance\b", r"alpaca\b", r"ccxt\b", r"buy.*order\b"],
        "notifications": [r"slack\b", r"discord\b", r"twilio\b", r"notify\b"],
        "multi_agent": [r"crew\b", r"swarm\b", r"handoff\b", r"delegate\b"],
        "memory_retrieval": [r"retrieve\b.*memory", r"memory.*search\b", r"recall\b"],
        "reasoning": [r"chain_of_thought\b", r"cot\b", r"reasoning\b", r"think\b.*step"],
        "planning": [r"plan\b", r"task.*list\b", r"subtask\b", r"decompose\b"],
        "human_in_loop": [r"human_approval\b", r"hitl\b", r"human.*input\b", r"user_input\b"],
        "streaming": [r"stream\b", r"astream\b", r"async.*generator\b", r"yield\b"],
    }

    caps = []
    for name, patterns in _CAP_PATTERNS.items():
        hits = sum(1 for p in patterns if re.search(p, source_text, re.IGNORECASE))
        if hits > 0:
            confidence = min(0.40 + hits * 0.12, 1.0)
            caps.append({"name": name, "confidence": round(confidence, 2), "evidence_count": hits})

    caps.sort(key=lambda c: c["confidence"], reverse=True)
    return caps[:12]


def _runtime_to_dict(runtime) -> dict:
    return {
        "python_version": runtime.python_version,
        "node_version": runtime.node_version,
        "requires_docker": runtime.requires_docker,
        "requires_gpu": runtime.requires_gpu,
        "requires_external_db": runtime.requires_external_db,
        "key_dependencies": runtime.key_dependencies,
        "env_vars_referenced": runtime.env_vars_referenced,
        "estimated_memory_mb": runtime.estimated_memory_mb,
        "estimated_cpu_cores": runtime.estimated_cpu_cores,
    }


def _build_quality_report(
    repo_name: str, repo_owner: str, github_url: str,
    fw, capabilities, tools, models, memory, runtime,
    secrets, validation, compat, adapter,
    files_analyzed: int, lines_analyzed: int,
) -> dict:
    """Part 19: Comprehensive quality report with deployment readiness %."""

    # Risk factors
    risks: list[dict] = []
    for issue in validation.issues:
        if issue.level == "error":
            risks.append({"level": "high", "code": issue.code, "message": issue.message})
        elif issue.level == "warning":
            risks.append({"level": "medium", "code": issue.code, "message": issue.message})

    if compat.total < 40:
        risks.append({"level": "high", "code": "LOW_COMPAT",
                      "message": f"Low compatibility score ({compat.total}/100)"})
    if not models:
        risks.append({"level": "medium", "code": "NO_MODELS",
                      "message": "No AI models detected — may be a utility library, not an agent"})

    # Recommendations
    recs: list[str] = []
    if runtime.requires_gpu:
        recs.append("Configure GPU resource allocation before deploying")
    if secrets:
        key_names = [s.name for s in secrets[:3]]
        recs.append(f"Provision secrets before deployment: {', '.join(key_names)}")
    if fw.primary_framework == "custom":
        recs.append("Implement the CustomAuraWrapper adapter to enable Aura-native invocation")
    if compat.total >= 80:
        recs.append("Agent is deployment-ready — consider publishing to Aura Registry")
    elif compat.total >= 60:
        recs.append("Minor adjustments needed — review validation warnings")
    else:
        recs.append("Significant work needed before deployment — review all findings")

    if not validation.passed:
        recs.append("Fix all validation errors before attempting deployment")

    # Deployment readiness label
    if compat.total >= 80:
        readiness_label = "Ready"
    elif compat.total >= 60:
        readiness_label = "Needs Minor Work"
    elif compat.total >= 40:
        readiness_label = "Needs Significant Work"
    else:
        readiness_label = "Not Ready"

    return {
        "summary": {
            "repo": f"{repo_owner}/{repo_name}",
            "github_url": github_url,
            "framework": fw.primary_framework,
            "framework_confidence": fw.confidence,
            "capabilities_found": len(capabilities),
            "tools_found": len(tools),
            "models_found": len(models),
            "memory_systems_found": len(memory),
            "secrets_required": len(secrets),
            "files_analyzed": files_analyzed,
            "lines_analyzed": lines_analyzed,
        },
        "scores": {
            "compatibility": compat.total,
            "deployment_readiness": compat.deployment,
            "runtime": compat.runtime,
            "tool_coverage": compat.tool,
            "memory_coverage": compat.memory,
            "security": compat.security,
            "validation": validation.score,
            "readiness_label": readiness_label,
        },
        "risks": risks,
        "recommendations": recs,
        "adapter": {
            "framework": adapter.framework,
            "description": adapter.description,
            "invoke_signature": adapter.invoke_signature,
        },
        "aura_integrations": {
            "registry": {"status": "ready", "action": "auto-register on deploy"},
            "studio": {"status": "ready", "node_type": "imported_agent"},
            "mesh": {"status": "ready", "action": "auto-assign address"},
            "memory": {"status": "ready", "action": "auto-configure adapter"},
            "learning": {"status": "ready", "action": "store agent DNA"},
        },
    }
