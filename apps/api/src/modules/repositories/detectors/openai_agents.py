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
_RE_NAME_ARG = re.compile(r"""name\s*=\s*['"](?P<name>[^'"]+)['"]""")
_RE_INSTRUCTIONS_ARG = re.compile(
    r"""instructions\s*=\s*(?:f?['"](?P<instr>[^'"]+)['"]|(?P<var>[\w]+))""",
    re.DOTALL,
)
_RE_TOOLS_ARG = re.compile(r"""tools\s*=\s*\[(?P<tools>[^\]]*)\]""", re.DOTALL)
_RE_MODEL_ARG = re.compile(r"""model\s*=\s*['"](?P<model>[^'"]+)['"]""")
_RE_HANDOFF = re.compile(r"""handoff\s*\(\s*(?P<target>[\w]+)""", re.MULTILINE)
_RE_RUNNER_RUN = re.compile(r"""Runner\.run(?:_sync)?\s*\(""", re.MULTILINE)
_RE_FUNC_TOOL = re.compile(r"""@function_tool\b""", re.MULTILINE)
_RE_ASSISTANT = re.compile(
    r"""client\.beta\.assistants\.create\s*\((?P<kwargs>[^)]+)\)""",
    re.MULTILINE | re.DOTALL,
)
_RE_ASSISTANT_NAME = re.compile(r"""name\s*=\s*['"](?P<name>[^'"]+)['"]""")
_RE_HANDOFF_DEC = re.compile(r"""@handoff\b|handoffs\s*=\s*\[""", re.MULTILINE)


class OpenAIAgentsDetector(BaseDetector):
    framework_name = "openai_agents"

    def can_detect(self, parsed_files: list[ParsedFile]) -> bool:
        # OpenAI Agents SDK: `from agents import ...`
        # or `from openai import OpenAI` + assistants API usage
        has_agents_sdk = self._find_import(parsed_files, "agents")
        has_assistants = self._find_import(parsed_files, "openai") and any(
            "beta.assistants" in pf.content for pf in parsed_files
        )
        return has_agents_sdk or has_assistants

    def detect_agents(self, parsed_files: list[ParsedFile]) -> list[AgentInfo]:
        agents: list[AgentInfo] = []

        # ── OpenAI Agents SDK (agents package) ────────────────────────────────
        sdk_files = self._files_with_import(parsed_files, "agents")
        for pf in sdk_files:
            content = pf.content

            for m in _RE_AGENT_DEF.finditer(content):
                kwargs_str = m.group("kwargs")

                name_m = _RE_NAME_ARG.search(kwargs_str)
                agent_name = name_m.group("name") if name_m else self._file_stem(pf.path)

                instr_m = _RE_INSTRUCTIONS_ARG.search(kwargs_str)
                description: Optional[str] = None
                if instr_m:
                    description = instr_m.group("instr") or instr_m.group("var")

                model_m = _RE_MODEL_ARG.search(kwargs_str)
                models = [model_m.group("model")] if model_m else self._detect_models_in_file(pf)

                tools_m = _RE_TOOLS_ARG.search(kwargs_str)
                tools: list[str] = []
                if tools_m:
                    raw_tools = tools_m.group("tools")
                    tools = [
                        t.strip().strip("'\"")
                        for t in raw_tools.split(",")
                        if t.strip()
                    ]

                handoffs: list[str] = []
                for hm in _RE_HANDOFF.finditer(content):
                    handoffs.append(hm.group("target"))

                is_entry = bool(_RE_RUNNER_RUN.search(content))

                memory_systems: list[str] = []
                if "memory" in content.lower():
                    memory_systems.append("custom_memory")

                agents.append(
                    AgentInfo(
                        name=agent_name,
                        agent_type="assistant",
                        framework="openai_agents",
                        file_path=pf.path,
                        class_name=None,
                        tools=tools,
                        models=models,
                        memory_systems=memory_systems,
                        description=description,
                        is_entry_point=is_entry,
                    )
                )

        # ── Assistants API (beta) ─────────────────────────────────────────────
        assistants_files = [
            pf for pf in parsed_files
            if self._find_import([pf], "openai") and "beta.assistants" in pf.content
        ]
        for pf in assistants_files:
            for m in _RE_ASSISTANT.finditer(pf.content):
                kwargs_str = m.group("kwargs")
                name_m = _RE_ASSISTANT_NAME.search(kwargs_str)
                agent_name = name_m.group("name") if name_m else self._file_stem(pf.path)
                model_m = _RE_MODEL_ARG.search(kwargs_str)
                models = [model_m.group("model")] if model_m else self._detect_models_in_file(pf)

                agents.append(
                    AgentInfo(
                        name=agent_name,
                        agent_type="assistant",
                        framework="openai_agents",
                        file_path=pf.path,
                        class_name=None,
                        tools=[],
                        models=models,
                        memory_systems=[],
                        description=f"OpenAI Assistants API agent: {agent_name}",
                        is_entry_point=False,
                    )
                )

        return agents

    def detect_tools(self, parsed_files: list[ParsedFile]) -> list[ToolInfo]:
        tools: list[ToolInfo] = []
        relevant = self._files_with_import(parsed_files, "agents")

        for pf in relevant:
            for func in pf.all_functions:
                if any("function_tool" in d for d in func.decorators):
                    tools.append(
                        ToolInfo(
                            name=func.name,
                            tool_type="function",
                            description=func.docstring,
                            parameters=func.parameters,
                            return_type=func.return_type,
                            file_path=pf.path,
                            line_number=func.start_line,
                            framework="openai_agents",
                        )
                    )

        return tools

    # ─── Helpers ─────────────────────────────────────────────────────────────

    def _file_stem(self, path: str) -> str:
        import os
        return os.path.splitext(os.path.basename(path))[0]

    def _detect_models_in_file(self, pf: ParsedFile) -> list[str]:
        MODEL_STRINGS = [
            "gpt-4o", "gpt-4", "gpt-3.5", "o1-", "o3-",
            "claude-3", "claude-sonnet", "gemini", "mistral",
        ]
        return [ms for ms in MODEL_STRINGS if ms in pf.content]
