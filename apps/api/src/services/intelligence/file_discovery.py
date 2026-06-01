from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Generator

import structlog

logger = structlog.get_logger(__name__)

DEFAULT_IGNORE_PATTERNS: list[str] = [
    "node_modules", ".git", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", "dist", "build", ".next",
    ".turbo", "out", ".cache", "coverage", "htmlcov",
    ".venv", "venv", "env", ".env",
    "*.egg-info", ".eggs", "*.pyc", "*.pyo",
    ".DS_Store", "Thumbs.db",
]

LANGUAGE_MAP: dict[str, str] = {
    ".py": "python", ".pyx": "python", ".pyi": "python",
    ".ts": "typescript", ".tsx": "typescript",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript",
    ".json": "json", ".jsonc": "json",
    ".yaml": "yaml", ".yml": "yaml",
    ".md": "markdown", ".mdx": "markdown",
    ".toml": "toml",
    ".env": "env", ".env.example": "env",
    "Dockerfile": "dockerfile",
    ".sh": "shell", ".bash": "shell", ".zsh": "shell",
    ".txt": "text",
    ".html": "html", ".htm": "html",
    ".css": "css", ".scss": "css",
    ".rs": "rust",
    ".go": "go",
    ".java": "java",
}

AGENT_INDICATORS = {
    "agent", "crew", "workflow", "pipeline", "graph",
    "chain", "runner", "orchestrat", "planner", "supervisor",
    "task", "tool", "memory",
}

CONFIG_FILENAMES = {
    "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt",
    "package.json", "tsconfig.json", "next.config.ts", "next.config.js",
    "docker-compose.yml", "docker-compose.yaml", "Dockerfile",
    ".env.example", "config.yaml", "config.yml", "config.json",
}

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


class FileDiscovery:
    def __init__(self, ignore_patterns: list[str] | None = None) -> None:
        self.ignore_patterns = ignore_patterns or DEFAULT_IGNORE_PATTERNS

    def discover(self, root_path: str) -> Generator[dict, None, None]:
        root = Path(root_path).resolve()
        for dirpath, dirnames, filenames in os.walk(root):
            # Prune ignored directories in-place
            dirnames[:] = [
                d for d in dirnames
                if not self._is_ignored_name(d)
            ]
            rel_dir = Path(dirpath).relative_to(root)

            for filename in filenames:
                abs_path = Path(dirpath) / filename
                rel_path = str(rel_dir / filename) if str(rel_dir) != "." else filename

                if self._is_ignored_name(filename):
                    continue
                if not abs_path.is_file():
                    continue

                try:
                    size = abs_path.stat().st_size
                except OSError:
                    continue

                if size > MAX_FILE_SIZE_BYTES:
                    logger.debug("Skipping oversized file", path=rel_path, size_bytes=size)
                    continue

                language = self.detect_language(filename)
                file_type = self.categorize_file(rel_path, language)

                yield {
                    "absolute_path": str(abs_path),
                    "relative_path": rel_path,
                    "filename": filename,
                    "language": language,
                    "file_type": file_type,
                    "size_bytes": size,
                }

    def read_content(self, absolute_path: str) -> str | None:
        try:
            with open(absolute_path, encoding="utf-8", errors="replace") as f:
                return f.read()
        except Exception as exc:
            logger.warning("Failed to read file", path=absolute_path, error=str(exc))
            return None

    def compute_hash(self, content: str) -> str:
        return hashlib.sha256(content.encode()).hexdigest()

    def detect_language(self, filename: str) -> str:
        p = Path(filename)
        # Check by full filename first (e.g. "Dockerfile")
        if p.name in LANGUAGE_MAP:
            return LANGUAGE_MAP[p.name]
        # Then by extension
        ext = p.suffix.lower()
        return LANGUAGE_MAP.get(ext, "unknown")

    def categorize_file(self, path: str, language: str) -> str:
        lower = path.lower()
        filename = Path(path).name.lower()

        if filename in {n.lower() for n in CONFIG_FILENAMES}:
            return "config"
        if any(p in lower for p in ("/test/", "/tests/", "_test.", "test_", ".test.", ".spec.")):
            return "test"
        if language == "markdown" or lower.endswith(".txt"):
            return "doc"
        if any(ind in lower for ind in AGENT_INDICATORS):
            return "agent"
        if language in ("json", "yaml", "toml", "env"):
            return "config"
        if "tool" in lower or "function" in lower:
            return "tool"
        if "prompt" in lower or "instruction" in lower:
            return "prompt"
        if language in ("python", "typescript", "javascript"):
            return "source"
        return "other"

    def _is_ignored_name(self, name: str) -> bool:
        return name in self.ignore_patterns or name.startswith(".")

    def get_statistics(self, files: list[dict]) -> dict:
        by_language: dict[str, int] = {}
        by_type: dict[str, int] = {}
        total_bytes = 0

        for f in files:
            lang = f.get("language", "unknown")
            ftype = f.get("file_type", "other")
            by_language[lang] = by_language.get(lang, 0) + 1
            by_type[ftype] = by_type.get(ftype, 0) + 1
            total_bytes += f.get("size_bytes", 0)

        primary_language = max(
            (k for k in by_language if k != "unknown"),
            key=lambda k: by_language[k],
            default="unknown",
        )

        return {
            "total_files": len(files),
            "primary_language": primary_language,
            "by_language": by_language,
            "by_type": by_type,
            "total_bytes": total_bytes,
            "total_lines_estimated": total_bytes // 35,
        }
