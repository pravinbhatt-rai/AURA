"""
Base extractor and shared code analysis utilities.

All extraction is purely static — reads AST and text, never executes code.
"""
from __future__ import annotations

import ast
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import structlog

from src.services.capabilities.taxonomy import SIGNAL_WEIGHTS, MAX_CONFIDENCE, MIN_CONFIDENCE

logger = structlog.get_logger(__name__)


# ── Evidence atom ─────────────────────────────────────────────────────────────

@dataclass
class Evidence:
    signal_type: str       # tool | import | class | function | keyword | prompt | dir | model
    signal_value: str      # the actual text that triggered detection
    source_file: str       # relative path
    source_line: int = 0
    source_symbol: str = ""   # function/class name if inside one
    weight: float = 0.0       # from SIGNAL_WEIGHTS

    def to_dict(self) -> dict:
        return {
            "signal_type": self.signal_type,
            "signal_value": self.signal_value,
            "source_file": self.source_file,
            "source_line": self.source_line,
            "source_symbol": self.source_symbol,
            "weight": round(self.weight, 3),
        }


# ── Parsed file representation ────────────────────────────────────────────────

@dataclass
class ParsedFile:
    path: str                              # relative path from repo root
    imports: list[str] = field(default_factory=list)
    from_imports: list[str] = field(default_factory=list)
    function_names: list[str] = field(default_factory=list)
    class_names: list[str] = field(default_factory=list)
    string_literals: list[str] = field(default_factory=list)  # prompt templates
    variable_names: list[str] = field(default_factory=list)
    call_names: list[str] = field(default_factory=list)        # function calls
    docstrings: list[str] = field(default_factory=list)
    type_annotations: list[str] = field(default_factory=list)
    fastapi_routes: list[str] = field(default_factory=list)
    pydantic_models: list[str] = field(default_factory=list)
    raw_text: str = ""
    parse_error: Optional[str] = None

    @property
    def all_names(self) -> list[str]:
        """All identifiers in the file for keyword matching."""
        return (
            self.imports + self.from_imports +
            self.function_names + self.class_names +
            self.variable_names + self.call_names
        )


# ── Repository analysis result ────────────────────────────────────────────────

@dataclass
class RepoAnalysis:
    repo_path: str
    files: list[ParsedFile] = field(default_factory=list)
    directory_names: list[str] = field(default_factory=list)
    config_files: dict[str, str] = field(default_factory=dict)  # filename → content
    requirements: list[str] = field(default_factory=list)
    total_files: int = 0
    parse_errors: int = 0


# ── Code analyzer ─────────────────────────────────────────────────────────────

SKIP_DIRS = frozenset({
    ".venv", "venv", ".env", "node_modules", "__pycache__",
    ".git", ".github", "dist", "build", "eggs", ".eggs",
    ".pytest_cache", ".mypy_cache", ".ruff_cache",
})

SKIP_FILES = frozenset({"__init__.py", "conftest.py", "setup.py"})


class CodeAnalyzer:
    """
    Static AST analyzer. Parses Python files, extracts all identifiers,
    imports, string literals (prompt templates), FastAPI routes, etc.
    """

    def analyze_repo(self, repo_path: str, max_files: int = 200) -> RepoAnalysis:
        root = Path(repo_path)
        analysis = RepoAnalysis(repo_path=repo_path)

        # Collect directory names (signal source)
        analysis.directory_names = [
            p.name for p in root.iterdir()
            if p.is_dir() and p.name not in SKIP_DIRS
        ]

        # Read requirements
        analysis.requirements = self._read_requirements(root)

        # Read config files
        for cfg_name in ("langgraph.json", "crew.yaml", ".crewai", "agent.yaml",
                         "config.yaml", "config.json", "pyproject.toml"):
            cfg_path = root / cfg_name
            if cfg_path.exists():
                try:
                    analysis.config_files[cfg_name] = cfg_path.read_text(encoding="utf-8", errors="ignore")[:10_000]
                except Exception:
                    pass

        # Parse Python files
        py_files = self._collect_py_files(root, max_files)
        analysis.total_files = len(py_files)

        for fpath in py_files:
            parsed = self._parse_file(fpath, root)
            if parsed.parse_error:
                analysis.parse_errors += 1
            analysis.files.append(parsed)

        logger.debug(
            "Repo analysis complete",
            files=analysis.total_files,
            parse_errors=analysis.parse_errors,
            dirs=len(analysis.directory_names),
        )
        return analysis

    def _collect_py_files(self, root: Path, max_files: int) -> list[Path]:
        files: list[Path] = []
        for p in root.rglob("*.py"):
            parts = set(p.relative_to(root).parts)
            if parts & SKIP_DIRS:
                continue
            if p.name in SKIP_FILES:
                continue
            files.append(p)
            if len(files) >= max_files:
                break
        # Prioritise top-level files for signal quality
        return sorted(files, key=lambda p: len(p.parts))

    def _parse_file(self, fpath: Path, root: Path) -> ParsedFile:
        rel = str(fpath.relative_to(root))
        result = ParsedFile(path=rel)

        try:
            text = fpath.read_text(encoding="utf-8", errors="ignore")
        except Exception as exc:
            result.parse_error = str(exc)
            return result

        result.raw_text = text[:50_000]  # cap to 50k chars

        try:
            tree = ast.parse(text, filename=str(fpath))
            self._extract_from_ast(tree, result)
        except SyntaxError as exc:
            result.parse_error = str(exc)
            # Still extract via regex on raw text
            self._extract_via_regex(text, result)

        return result

    def _extract_from_ast(self, tree: ast.AST, result: ParsedFile) -> None:
        for node in ast.walk(tree):
            # Imports
            if isinstance(node, ast.Import):
                for alias in node.names:
                    result.imports.append(alias.name)

            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    result.from_imports.append(node.module)
                    # Also add full dotted paths for each name
                    for alias in node.names:
                        result.from_imports.append(f"{node.module}.{alias.name}")

            # Function definitions
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                result.function_names.append(node.name)
                # Extract docstring
                ds = ast.get_docstring(node)
                if ds:
                    result.docstrings.append(ds[:500])
                # Return annotation
                if node.returns:
                    ann = ast.unparse(node.returns) if hasattr(ast, "unparse") else ""
                    if ann:
                        result.type_annotations.append(ann)

            # Class definitions
            elif isinstance(node, ast.ClassDef):
                result.class_names.append(node.name)
                ds = ast.get_docstring(node)
                if ds:
                    result.docstrings.append(ds[:500])
                # Check base classes for Pydantic models
                for base in node.bases:
                    base_name = ast.unparse(base) if hasattr(ast, "unparse") else ""
                    if "BaseModel" in base_name or "TypedDict" in base_name:
                        result.pydantic_models.append(node.name)

            # String literals (prompt templates, system messages)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                val = node.value.strip()
                if len(val) > 30 and len(val) < 5000:
                    result.string_literals.append(val)

            # Function calls
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    result.call_names.append(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    result.call_names.append(node.func.attr)
                    # Detect FastAPI routes
                    if node.func.attr in ("get", "post", "put", "delete", "patch"):
                        for arg in node.args:
                            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                                result.fastapi_routes.append(arg.value)

            # Variable assignments (for tool names, agent names)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        result.variable_names.append(target.id)

    def _extract_via_regex(self, text: str, result: ParsedFile) -> None:
        """Fallback regex extraction when AST parse fails."""
        result.imports += re.findall(r'^import\s+([\w.]+)', text, re.MULTILINE)
        result.from_imports += re.findall(r'^from\s+([\w.]+)\s+import', text, re.MULTILINE)
        result.function_names += re.findall(r'def\s+(\w+)\s*\(', text)
        result.class_names += re.findall(r'class\s+(\w+)\s*[:\(]', text)

    def _read_requirements(self, root: Path) -> list[str]:
        lines: list[str] = []
        for fname in ("requirements.txt", "requirements-dev.txt", "pyproject.toml", "setup.cfg"):
            f = root / fname
            if f.exists():
                try:
                    for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
                        line = line.strip()
                        if line and not line.startswith("#"):
                            lines.append(line)
                except Exception:
                    pass
        return lines


# ── Base extractor ────────────────────────────────────────────────────────────

@dataclass
class DetectedItem:
    name: str
    confidence: float
    evidence: list[Evidence] = field(default_factory=list)
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "confidence": round(self.confidence, 3),
            "evidence": [e.to_dict() for e in self.evidence[:10]],
            **self.extra,
        }


def compute_confidence(evidence: list[Evidence], base: float = 0.5) -> float:
    """
    Compute confidence from evidence list.
    Uses diminishing returns: each additional piece adds less.
    """
    if not evidence:
        return 0.0
    total = base
    for ev in evidence:
        total += ev.weight * (0.9 ** (evidence.index(ev)))
    return max(MIN_CONFIDENCE, min(MAX_CONFIDENCE, total))


class BaseExtractor(ABC):
    """Abstract base for all capability extractors."""

    def __init__(self) -> None:
        self._analyzer = CodeAnalyzer()

    @abstractmethod
    def extract(self, analysis: RepoAnalysis) -> list[DetectedItem]:
        """Extract items from the repo analysis. Pure, deterministic."""

    def _words_from_snake(self, name: str) -> list[str]:
        """Split snake_case and camelCase into words."""
        # snake_case
        parts = name.lower().split("_")
        # camelCase
        camel_parts = re.sub(r'([A-Z])', r'_\1', name).lower().split("_")
        return list(set(parts + [p for p in camel_parts if p]))

    def _name_contains_any(self, name: str, keywords: list[str]) -> Optional[str]:
        name_lower = name.lower()
        words = self._words_from_snake(name)
        for kw in keywords:
            kw_lower = kw.lower()
            if kw_lower in name_lower or kw_lower in words:
                return kw
        return None

    def _text_contains_any(self, text: str, phrases: list[str]) -> Optional[str]:
        text_lower = text.lower()
        for phrase in phrases:
            if phrase.lower() in text_lower:
                return phrase
        return None
