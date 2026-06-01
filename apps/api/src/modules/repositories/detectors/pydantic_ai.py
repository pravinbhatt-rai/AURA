from __future__ import annotations

import re
from typing import Optional

from ..parsers.base import ParsedFile
from .base import AgentInfo, BaseDetector, ToolInfo

# ─── Regex patterns ───────────────────────────────────────────────────────────

_RE_AGENT_DEF = re.compile(
    r"""(?P<var>[\w]+)\s*=\s*Agent\s*\(\s*(?P<kwargs>[^)]+)\)""",
    re.MULTILINE | re.DOTALL,
)
_RE_AGENT_MODEL = re.compile(
    r"""Agent\s*\(\s*['"](?P<model>[^'"]+)['"]""", re.MULTILINE
)
_RE_TOOL_DEC = re.compile(r"""@(?P<agent>[\w]+)\.tool\b""", re.MULTILINE)
_RE_SYSTEM_PROMPT_DEC = re.compile(
    r"""@(?P<agent>[\w]+)\.system_prompt\b""", re.MULTILINE
)
_RE_AGENT_RUN = re.compile(
    r"""(?P<agent>[\w]+)\.run(?:_sync)?\s*\(""", re.MULTILINE
)
_RE_RESULT_TYPE = re.compile(
    r"""result_type\s*=\s*(?P<type>[\w\[\]|]+)""", re.MULTILINE
)
_RE_DEPS_TYPE = re.compile(
    r"""deps_type\s*=\s*(?P<type>[\w\[\]|]+)""", re.MULTILINE
)
_RE_SYSTEM_PROMPT_INLINE = re.compile(
    r"""system_prompt\s*=\s*(?:f?['"](?P<prompt>[^'"]+)['"])""", re.MULTILINE
)
_RE_RETRIES = re.compile(r"""retries\s*=\s*(?P<n>\d+)""")
_RE_PYDANTIC_IMPORT = re.compile(r"""from\s+pydantic_ai\s+import""", re.MULTILINE)


class PydanticAIDetector(BaseDetector):
    framework_name = "pydantic_ai"

    def can_detect(self, parsed_files: list[ParsedFile]) -> bool:
        return self._find_import(parsed_files, "pydantic_ai")

    def detect_agents(self, parsed_files: list[ParsedFile]) -> list[AgentInfo]:
        agents: list[AgentInfo] = []
        relevant = self._files_with_import(parsed_files, "pydantic_ai")

        for pf in relevant:
            content = pf.content

            for m in _RE_AGENT_DEF.finditer(content):
                var_name = m.group("var")
                kwargs_str = m.group("kwargs")

                # Model is the first positional string arg
                model_m = _RE_AGENT_MODEL.search(content[m.start() : m.end()])
                model: Optional[str] = model_m.group("model") if model_m else None

                models = [model] if model else self._detect_models_in_file(pf)

                # Inline system prompt
                sys_prompt_m = _RE_SYSTEM_PROMPT_INLINE.search(kwargs_str)
                description: Optional[str] = None
                if sys_prompt_m:
                    description = sys_prompt_m.group("prompt")

                # Result type
                result_type_m = _RE_RESULT_TYPE.search(kwargs_str)
                result_type = result_type_m.group("type") if result_type_m else None

                # Dependencies type
                deps_type_m = _RE_DEPS_TYPE.search(kwargs_str)

                # Tools: @{var_name}.tool decorated functions
                tools: list[str] = []
                for tool_m in _RE_TOOL_DEC.finditer(content):
                    if tool_m.group("agent") == var_name:
                        # Find the function name on the next line
                        after = content[tool_m.end() :]
                        fn_m = re.search(r"""(?:async\s+)?def\s+(\w+)""", after[:200])
                        if fn_m:
                            tools.append(fn_m.group(1))

                # Check if this agent is actually run
                is_entry = any(
                    rm.group("agent") == var_name
                    for rm in _RE_AGENT_RUN.finditer(content)
                )

                desc_parts: list[str] = []
                if description:
                    desc_parts.append(f"System: {description[:100]}")
                if result_type:
                    desc_parts.append(f"Result type: {result_type}")

                agents.append(
                    AgentInfo(
                        name=var_name,
                        agent_type="workflow",
                        framework="pydantic_ai",
                        file_path=pf.path,
                        class_name=None,
                        tools=tools,
                        models=[m for m in models if m],
                        memory_systems=[],
                        description="; ".join(desc_parts) if desc_parts else None,
                        is_entry_point=is_entry,
                    )
                )

        return agents

    def detect_tools(self, parsed_files: list[ParsedFile]) -> list[ToolInfo]:
        tools: list[ToolInfo] = []
        relevant = self._files_with_import(parsed_files, "pydantic_ai")

        for pf in relevant:
            for func in pf.all_functions:
                if any(".tool" in d or "tool_plain" in d for d in func.decorators):
                    tools.append(
                        ToolInfo(
                            name=func.name,
                            tool_type="function",
                            description=func.docstring,
                            parameters=func.parameters,
                            return_type=func.return_type,
                            file_path=pf.path,
                            line_number=func.start_line,
                            framework="pydantic_ai",
                        )
                    )

        return tools

    def _detect_models_in_file(self, pf: ParsedFile) -> list[str]:
        MODEL_STRINGS = [
            "openai:gpt-4o", "openai:gpt-4", "openai:gpt-3.5",
            "anthropic:claude-3", "anthropic:claude-sonnet",
            "google-gla:gemini", "mistral:mistral",
            "gpt-4o", "gpt-4", "claude-3", "gemini",
        ]
        return list(dict.fromkeys(ms for ms in MODEL_STRINGS if ms in pf.content))
