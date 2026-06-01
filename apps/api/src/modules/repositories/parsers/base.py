from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional


class Language(str, Enum):
    PYTHON = "python"
    TYPESCRIPT = "typescript"
    JAVASCRIPT = "javascript"
    JSON = "json"
    YAML = "yaml"
    MARKDOWN = "markdown"
    TOML = "toml"
    DOCKERFILE = "dockerfile"
    SHELL = "shell"
    UNKNOWN = "unknown"


# Alias kept for backwards-compat if anything references CodeEntity
CodeEntity = Any


@dataclass
class FunctionInfo:
    name: str
    qualified_name: str
    start_line: int
    end_line: int
    signature: Optional[str]
    docstring: Optional[str]
    return_type: Optional[str]
    is_async: bool
    is_method: bool
    parent_class: Optional[str]
    decorators: list[str] = field(default_factory=list)
    parameters: list[dict[str, Any]] = field(default_factory=list)
    content_hash: str = ""


@dataclass
class ClassInfo:
    name: str
    qualified_name: str
    start_line: int
    end_line: int
    docstring: Optional[str]
    base_classes: list[str] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    methods: list[FunctionInfo] = field(default_factory=list)
    content_hash: str = ""


@dataclass
class ImportInfo:
    module: str
    names: list[str]  # imported names (empty = wildcard or module-level)
    alias: Optional[str]
    is_from: bool
    line_number: int


@dataclass
class ParsedFile:
    path: str
    language: Language
    content: str
    content_hash: str
    line_count: int
    size_bytes: int
    functions: list[FunctionInfo] = field(default_factory=list)
    classes: list[ClassInfo] = field(default_factory=list)
    imports: list[ImportInfo] = field(default_factory=list)
    exports: list[str] = field(default_factory=list)
    error: Optional[str] = None  # if parsing failed, contains error message

    @property
    def all_functions(self) -> list[FunctionInfo]:
        """Flatten all functions including class methods."""
        funcs = list(self.functions)
        for cls in self.classes:
            funcs.extend(cls.methods)
        return funcs


class BaseParser:
    """Base class for all language parsers."""

    supported_extensions: set[str] = set()
    language: Language = Language.UNKNOWN

    def can_parse(self, path: str) -> bool:
        ext = Path(path).suffix.lower()
        return ext in self.supported_extensions

    def parse(self, path: str, content: str) -> ParsedFile:
        raise NotImplementedError

    def _compute_hash(self, content: str) -> str:
        return hashlib.sha256(content.encode()).hexdigest()
