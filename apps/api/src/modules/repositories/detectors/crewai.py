from __future__ import annotations

import re
from typing import Optional

from ..parsers.base import ParsedFile
from .base import AgentInfo, BaseDetector, ToolInfo

# ─── Regex patterns ───────────────────────────────────────────────────────────

_RE_AGENT_DEF = re.compile(
    r"""Agent\s*\(\s*(?P<kwargs>[^)]+)\)""",
    re.MULTILINE | re.DOTALL,
)
_RE_TASK_DEF = re.compile(
    r"""Task\s*\(\s*(?P<kwargs>[^)]+)\)""",
    re.MULTILINE | re.DOTALL,
)
_RE_CREW_DEF = re.compile(
    r"""Crew\s*\(\s*(?P<kwargs>[^)]+)\)""",
    re.MULTILINE | re.DOTALL,
)
_RE_KV = re.compile(
    r"""(?P<key>\w+)\s*=\s*(?P<value>(?:f?['"]{3}.*?['"]{3}|f?['"][^'"]*['"]|[\w.]+))""",
    re.DOTALL,
)
_RE_CREW_BASE = re.compile(r"""@CrewBase""", re.MULTILINE)
_RE_AGENT_DEC = re.compile(r"""@agent\b""", re.MULTILINE)
_RE_TASK_DEC = re.compile(r"""@task\b""", re.MULTILINE)
_RE_CREW_DEC = re.compile(r"""@crew\b""", re.MULTILINE)
_RE_PROCESS = re.compile(r"""Process\.(sequential|hierarchical)""", re.IGNORECASE)
_RE_TOOLS_ARG = re.compile(r"""tools\s*=\s*\[([^\]]+)\]""", re.MULTILINE)
_RE_ROLE = re.compile(r"""role\s*=\s*['"]([^'"]+)['"]""", re.MULTILINE)
_RE_GOAL = re.compile(r"""goal\s*=\s*['"]([^'"]+)['"]""", re.MULTILINE)
_RE_BACKSTORY = re.compile(r"""backstory\s*=\s*(?:f?['"]([^'"]+)['"])""", re.MULTILINE)
_RE_CLASS_WITH_CREWBASE = re.compile(
    r"""@CrewBase\s+class\s+(?P<name>\w+)""", re.MULTILINE
)


def _extract_str_value(val: str) -> str:
    """Strip quotes from a string value."""
    val = val.strip()
    if val.startswith(('"""', "'''")):
        return val[3:-3].strip()
    if val.startswith(('"', "'")):
        return val[1:-1].strip()
    return val


class CrewAIDetector(BaseDetector):
    framework_name = "crewai"

    def can_detect(self, parsed_files: list[ParsedFile]) -> bool:
        return self._find_import(parsed_files, "crewai")

    def detect_agents(self, parsed_files: list[ParsedFile]) -> list[AgentInfo]:
        agents: list[AgentInfo] = []
        relevant = self._files_with_import(parsed_files, "crewai")

        for pf in relevant:
            content = pf.content

            # Check if this file defines crews
            is_crewbase = bool(_RE_CREW_BASE.search(content))
            has_crew_def = bool(_RE_CREW_DEF.search(content))

            if not has_crew_def and not is_crewbase:
                continue

            # Extract process type
            process_m = _RE_PROCESS.search(content)
            process_type = process_m.group(1).lower() if process_m else "sequential"

            # Extract all Agent() instantiations
            sub_agents: list[str] = []
            for m in _RE_AGENT_DEF.finditer(content):
                kwargs_str = m.group("kwargs")
                role_m = _RE_ROLE.search(kwargs_str)
                role = _extract_str_value(role_m.group(1)) if role_m else "unnamed"
                sub_agents.append(role)

            # Tools across all agents
            tools: list[str] = []
            for m in _RE_TOOLS_ARG.finditer(content):
                inner = m.group(1)
                for t in inner.split(","):
                    t = t.strip().strip("'\"")
                    if t:
                        tools.append(t)

            # Models
            models = self._detect_models_in_file(pf)

            # Memory systems
            memory_systems: list[str] = []
            if "memory=True" in content or "memory = True" in content:
                memory_systems.append("crewai_memory")
            if "embedder" in content:
                memory_systems.append("embedder")

            # Crew name
            crew_class_m = _RE_CLASS_WITH_CREWBASE.search(content)
            if crew_class_m:
                agent_name = crew_class_m.group("name")
                class_name: Optional[str] = agent_name
            else:
                import os
                agent_name = os.path.splitext(os.path.basename(pf.path))[0]
                class_name = None

            description_parts: list[str] = []
            if sub_agents:
                description_parts.append(f"Agents: {', '.join(sub_agents)}")
            description_parts.append(f"Process: {process_type}")

            agents.append(
                AgentInfo(
                    name=agent_name,
                    agent_type="crew",
                    framework="crewai",
                    file_path=pf.path,
                    class_name=class_name,
                    tools=list(dict.fromkeys(tools)),
                    models=models,
                    memory_systems=memory_systems,
                    description="; ".join(description_parts),
                    is_entry_point=has_crew_def,
                )
            )

        return agents

    def detect_tools(self, parsed_files: list[ParsedFile]) -> list[ToolInfo]:
        tools: list[ToolInfo] = []
        relevant = self._files_with_import(parsed_files, "crewai")

        for pf in relevant:
            for func in pf.all_functions:
                # CrewAI tools: @tool decorator or BaseTool subclass methods
                is_tool = any(
                    "tool" in d.lower() or "crewai" in d.lower()
                    for d in func.decorators
                )
                if is_tool:
                    tools.append(
                        ToolInfo(
                            name=func.name,
                            tool_type="function",
                            description=func.docstring,
                            parameters=func.parameters,
                            return_type=func.return_type,
                            file_path=pf.path,
                            line_number=func.start_line,
                            framework="crewai",
                        )
                    )

            # Check for BaseTool subclasses
            for cls in pf.classes:
                if "BaseTool" in cls.base_classes or "Tool" in cls.base_classes:
                    # _run method is the tool implementation
                    for method in cls.methods:
                        if method.name in ("_run", "run"):
                            tools.append(
                                ToolInfo(
                                    name=cls.name,
                                    tool_type="class",
                                    description=cls.docstring or method.docstring,
                                    parameters=method.parameters,
                                    return_type=method.return_type,
                                    file_path=pf.path,
                                    line_number=cls.start_line,
                                    framework="crewai",
                                )
                            )

        return tools

    # ─── Helpers ─────────────────────────────────────────────────────────────

    def _detect_models_in_file(self, pf: ParsedFile) -> list[str]:
        MODEL_STRINGS = [
            "gpt-4o", "gpt-4", "gpt-3.5", "claude-3", "claude-sonnet",
            "gemini", "mistral", "llama", "o1-", "o3-",
        ]
        return [ms for ms in MODEL_STRINGS if ms in pf.content]
