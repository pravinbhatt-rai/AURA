from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..parsers.base import ParsedFile


@dataclass
class AgentInfo:
    name: str
    agent_type: str  # "graph", "crew", "assistant", "workflow", "custom"
    framework: str   # "langgraph", "crewai", "openai_agents", "pydantic_ai", "custom"
    file_path: str
    class_name: Optional[str] = None
    tools: list[str] = field(default_factory=list)
    models: list[str] = field(default_factory=list)
    memory_systems: list[str] = field(default_factory=list)
    description: Optional[str] = None
    is_entry_point: bool = False


@dataclass
class ToolInfo:
    name: str
    tool_type: str  # "function", "api", "retrieval", "code_exec", "custom"
    description: Optional[str]
    parameters: list[dict[str, object]] = field(default_factory=list)
    return_type: Optional[str] = None
    file_path: str = ""
    line_number: Optional[int] = None
    framework: Optional[str] = None


@dataclass
class ModelUsage:
    model_identifier: str
    provider: str
    context_window: Optional[int]
    usage_type: str  # "chat", "embedding", "completion", "vision"
    file_path: str
    line_number: Optional[int] = None
    function_name: Optional[str] = None


@dataclass
class PromptInfo:
    name: Optional[str]
    prompt_type: str  # "system", "user", "template", "instruction", "few_shot"
    content: str
    file_path: str
    line_number: Optional[int] = None
    function_name: Optional[str] = None
    class_name: Optional[str] = None
    model_used: Optional[str] = None
    template_variables: list[str] = field(default_factory=list)


class BaseDetector:
    """Base class for all agent framework detectors."""

    framework_name: str = "unknown"

    def can_detect(self, parsed_files: list[ParsedFile]) -> bool:
        """Return True if this framework is present in the codebase."""
        raise NotImplementedError

    def detect_agents(self, parsed_files: list[ParsedFile]) -> list[AgentInfo]:
        """Detect agents defined using this framework."""
        raise NotImplementedError

    def detect_tools(self, parsed_files: list[ParsedFile]) -> list[ToolInfo]:
        """Detect tools defined using this framework."""
        raise NotImplementedError

    def _find_import(self, parsed_files: list[ParsedFile], module: str) -> bool:
        """Check if any file imports from the given module (substring match)."""
        for pf in parsed_files:
            for imp in pf.imports:
                if module in imp.module:
                    return True
        return False

    def _files_with_import(
        self, parsed_files: list[ParsedFile], module: str
    ) -> list[ParsedFile]:
        """Return all files that import from the given module."""
        result: list[ParsedFile] = []
        for pf in parsed_files:
            for imp in pf.imports:
                if module in imp.module:
                    result.append(pf)
                    break
        return result

    def _find_in_content(self, parsed_files: list[ParsedFile], pattern: str) -> list[ParsedFile]:
        """Return all files whose content contains the given substring."""
        return [pf for pf in parsed_files if pattern in pf.content]
