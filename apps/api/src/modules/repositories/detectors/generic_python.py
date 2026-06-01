from __future__ import annotations

import re
from typing import Optional

from ..parsers.base import ParsedFile
from .base import AgentInfo, BaseDetector, ToolInfo

# Heuristic: classes that have LLM-calling methods
_LLM_CALL_PATTERNS = [
    "openai", "anthropic", "litellm", "langchain",
    "cohere", "mistral", "huggingface", "together",
    "completion(", "chat.completions", "generate(", "invoke(",
    "ChatOpenAI", "ChatAnthropic", "ChatGoogleGenerativeAI",
    "AzureChatOpenAI", "BedrockChat",
]
_AGENT_METHOD_NAMES = {
    "run", "execute", "process", "invoke", "call", "step",
    "chat", "respond", "think", "act", "plan", "observe",
}
_AGENT_NAME_INDICATORS = {
    "agent", "assistant", "bot", "advisor", "coach",
    "planner", "executor", "orchestrator", "worker",
    "crew", "workflow", "pipeline", "chain",
}

_RE_LLM_CALL = re.compile(
    r"""(?:openai|anthropic|litellm|langchain|cohere|llm|model|client)\s*\.\s*
    (?:chat|complete|generate|invoke|create|run|call|predict)\s*\(""",
    re.VERBOSE | re.IGNORECASE,
)
_RE_COMPLETION_CALL = re.compile(
    r"""(?:create|complete|generate|chat_complete)\s*\(\s*(?:model\s*=\s*)?['"](?P<model>[^'"]+)['"]""",
    re.MULTILINE,
)


def _has_llm_usage(content: str) -> bool:
    """Return True if content appears to make LLM calls."""
    for pat in _LLM_CALL_PATTERNS:
        if pat.lower() in content.lower():
            return True
    return bool(_RE_LLM_CALL.search(content))


def _is_agent_class_name(name: str) -> bool:
    """Heuristic: class name suggests it's an agent."""
    name_lower = name.lower()
    return any(ind in name_lower for ind in _AGENT_NAME_INDICATORS)


def _class_has_agent_methods(methods: list) -> bool:
    """Heuristic: class has at least one agent-like method."""
    method_names = {m.name.lower() for m in methods}
    return bool(method_names & _AGENT_METHOD_NAMES)


class GenericPythonDetector(BaseDetector):
    """
    Generic detector for Python agent-like patterns not covered by
    specific framework detectors. Uses heuristics to identify classes
    and functions that wrap LLM calls.
    """

    framework_name = "custom"

    def can_detect(self, parsed_files: list[ParsedFile]) -> bool:
        """Always run as a fallback, but only on Python files with LLM usage."""
        return any(
            _has_llm_usage(pf.content)
            for pf in parsed_files
            if pf.language.value == "python"
        )

    def detect_agents(self, parsed_files: list[ParsedFile]) -> list[AgentInfo]:
        agents: list[AgentInfo] = []

        for pf in parsed_files:
            if pf.language.value != "python":
                continue
            if not _has_llm_usage(pf.content):
                continue

            for cls in pf.classes:
                # Skip classes already detected by specific frameworks
                # (they will have framework-specific base classes)
                already_covered = any(
                    base in (
                        "Agent", "BaseTool", "Tool", "StateGraph",
                        "Crew", "CrewBase", "Runner",
                    )
                    for base in cls.base_classes
                )
                if already_covered:
                    continue

                if not (_is_agent_class_name(cls.name) or _class_has_agent_methods(cls.methods)):
                    continue

                # Check class body has LLM usage
                class_content = "\n".join(
                    m.signature or "" for m in cls.methods
                ) + (pf.content[pf.content.find(f"class {cls.name}"):] or "")

                if not _has_llm_usage(class_content[:3000]):
                    continue

                # Determine tools (methods that look like tool calls)
                tool_methods: list[str] = []
                agent_methods: list[str] = []
                for method in cls.methods:
                    if method.name.startswith("_"):
                        continue
                    if method.name.lower() in _AGENT_METHOD_NAMES:
                        agent_methods.append(method.name)
                    elif "tool" in method.name.lower() or "call" in method.name.lower():
                        tool_methods.append(method.name)

                models = self._detect_models_in_file(pf)

                agents.append(
                    AgentInfo(
                        name=cls.name,
                        agent_type="custom",
                        framework="custom",
                        file_path=pf.path,
                        class_name=cls.name,
                        tools=tool_methods,
                        models=models,
                        memory_systems=[],
                        description=cls.docstring,
                        is_entry_point=bool(agent_methods),
                    )
                )

        return agents

    def detect_tools(self, parsed_files: list[ParsedFile]) -> list[ToolInfo]:
        """Detect standalone tool-like functions (not attached to known frameworks)."""
        tools: list[ToolInfo] = []

        for pf in parsed_files:
            if pf.language.value != "python":
                continue

            for func in pf.functions:
                if func.name.startswith("_"):
                    continue
                # Heuristic: decorated with @tool or name suggests tool
                is_tool_decorated = any(
                    "tool" in d.lower() for d in func.decorators
                )
                is_tool_named = (
                    "tool" in func.name.lower()
                    or "search" in func.name.lower()
                    or "fetch" in func.name.lower()
                    or "retrieve" in func.name.lower()
                )
                if not (is_tool_decorated or is_tool_named):
                    continue
                # Must not be a simple utility (should have some parameters)
                if not func.parameters:
                    continue

                tools.append(
                    ToolInfo(
                        name=func.name,
                        tool_type="function",
                        description=func.docstring,
                        parameters=func.parameters,
                        return_type=func.return_type,
                        file_path=pf.path,
                        line_number=func.start_line,
                        framework="custom",
                    )
                )

        return tools

    def _detect_models_in_file(self, pf: ParsedFile) -> list[str]:
        MODEL_STRINGS = [
            "gpt-4o", "gpt-4", "gpt-3.5-turbo", "claude-3-5-sonnet",
            "claude-3-opus", "claude-3-haiku", "claude-sonnet",
            "gemini-1.5-pro", "gemini-1.5-flash", "gemini-2.0",
            "mistral-large", "mistral-medium", "mistral-small",
            "llama", "mixtral", "qwen", "phi-",
            "o1-", "o3-",
        ]
        found: list[str] = []
        for ms in MODEL_STRINGS:
            if ms in pf.content:
                found.append(ms)
        return found
