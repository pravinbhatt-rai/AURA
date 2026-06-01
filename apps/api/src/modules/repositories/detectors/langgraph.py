from __future__ import annotations

import re
from typing import Optional

from ..parsers.base import ParsedFile
from .base import AgentInfo, BaseDetector, ToolInfo

# Patterns for LangGraph detection
_RE_STATEGRAPH_INST = re.compile(
    r"""(?:StateGraph|MessageGraph|CompiledGraph)\s*\(""", re.MULTILINE
)
_RE_ADD_NODE = re.compile(
    r"""\.add_node\s*\(\s*['"](?P<name>[^'"]+)['"]\s*,\s*(?P<fn>[\w.]+)""", re.MULTILINE
)
_RE_ADD_EDGE = re.compile(
    r"""\.add_edge\s*\(\s*['"](?P<src>[^'"]+)['"]\s*,\s*['"](?P<dst>[^'"]+)['"]""",
    re.MULTILINE,
)
_RE_ADD_COND_EDGES = re.compile(
    r"""\.add_conditional_edges\s*\(\s*['"](?P<src>[^'"]+)['"]""", re.MULTILINE
)
_RE_GRAPH_COMPILE = re.compile(r"""\.compile\s*\(""", re.MULTILINE)
_RE_SET_ENTRY = re.compile(r"""\.set_entry_point\s*\(\s*['"](?P<name>[^'"]+)['"]""", re.MULTILINE)
_RE_TYPED_DICT = re.compile(
    r"""class\s+(?P<name>\w+)\s*\(\s*TypedDict\s*\)""", re.MULTILINE
)
_RE_GRAPH_VAR = re.compile(
    r"""(?P<var>[\w]+)\s*=\s*StateGraph\s*\(""", re.MULTILINE
)
_RE_CHECKPOINTER = re.compile(
    r"""checkpointer\s*=|MemorySaver|SqliteSaver|PostgresSaver""", re.MULTILINE
)


class LangGraphDetector(BaseDetector):
    framework_name = "langgraph"

    def can_detect(self, parsed_files: list[ParsedFile]) -> bool:
        return self._find_import(parsed_files, "langgraph")

    def detect_agents(self, parsed_files: list[ParsedFile]) -> list[AgentInfo]:
        agents: list[AgentInfo] = []
        relevant = self._files_with_import(parsed_files, "langgraph")

        for pf in relevant:
            content = pf.content

            # Skip if no StateGraph instantiation
            if not _RE_STATEGRAPH_INST.search(content):
                continue

            # Find graph variable name
            graph_var_m = _RE_GRAPH_VAR.search(content)
            graph_var = graph_var_m.group("var") if graph_var_m else "graph"

            # Collect nodes
            nodes: list[str] = []
            for m in _RE_ADD_NODE.finditer(content):
                nodes.append(m.group("name"))

            # Collect state schemas (TypedDict subclasses)
            state_schemas: list[str] = []
            for m in _RE_TYPED_DICT.finditer(content):
                state_schemas.append(m.group("name"))

            # Entry point
            entry_m = _RE_SET_ENTRY.search(content)
            entry_point = entry_m.group("name") if entry_m else (nodes[0] if nodes else None)

            # Conditional routing
            conditional_nodes: list[str] = []
            for m in _RE_ADD_COND_EDGES.finditer(content):
                conditional_nodes.append(m.group("src"))

            # Memory / checkpointing
            memory_systems: list[str] = []
            if _RE_CHECKPOINTER.search(content):
                memory_systems.append("langgraph_checkpointer")
            if "MemorySaver" in content:
                memory_systems.append("MemorySaver")
            if "SqliteSaver" in content:
                memory_systems.append("SqliteSaver")
            if "PostgresSaver" in content:
                memory_systems.append("PostgresSaver")

            # Build agent name from file
            import os
            agent_name = os.path.splitext(os.path.basename(pf.path))[0]
            if entry_point:
                agent_name = f"{agent_name}::{entry_point}"

            # Detect tools referenced in node functions
            tools = self._extract_tool_names(content, nodes, parsed_files)

            is_entry = _RE_GRAPH_COMPILE.search(content) is not None

            description_parts: list[str] = []
            if state_schemas:
                description_parts.append(f"State: {', '.join(state_schemas)}")
            if nodes:
                description_parts.append(f"Nodes: {', '.join(nodes)}")
            if conditional_nodes:
                description_parts.append(f"Conditional routing from: {', '.join(conditional_nodes)}")

            agents.append(
                AgentInfo(
                    name=agent_name,
                    agent_type="graph",
                    framework="langgraph",
                    file_path=pf.path,
                    class_name=None,
                    tools=tools,
                    models=self._detect_models_in_file(pf),
                    memory_systems=memory_systems,
                    description="; ".join(description_parts) if description_parts else None,
                    is_entry_point=is_entry,
                )
            )

        return agents

    def detect_tools(self, parsed_files: list[ParsedFile]) -> list[ToolInfo]:
        tools: list[ToolInfo] = []
        relevant = self._files_with_import(parsed_files, "langgraph")

        for pf in relevant:
            # LangGraph tools come from langchain tools or @tool decorators
            for func in pf.all_functions:
                if "@tool" in func.decorators or any(
                    "tool" in d.lower() for d in func.decorators
                ):
                    tools.append(
                        ToolInfo(
                            name=func.name,
                            tool_type="function",
                            description=func.docstring,
                            parameters=func.parameters,
                            return_type=func.return_type,
                            file_path=pf.path,
                            line_number=func.start_line,
                            framework="langgraph",
                        )
                    )

        return tools

    # ─── Helpers ─────────────────────────────────────────────────────────────

    def _extract_tool_names(
        self, content: str, node_names: list[str], all_files: list[ParsedFile]
    ) -> list[str]:
        """Heuristic: find @tool-decorated functions referenced in the graph."""
        tool_names: list[str] = []
        tool_pattern = re.compile(r"""@tool\s+(?:async\s+)?def\s+(\w+)""", re.MULTILINE)
        for m in tool_pattern.finditer(content):
            tool_names.append(m.group(1))
        # Also scan imported files for tool references
        bind_pattern = re.compile(r"""\.bind_tools\s*\(\s*\[([^\]]+)\]""", re.MULTILINE)
        for m in bind_pattern.finditer(content):
            inner = m.group(1)
            names = [n.strip().strip('"').strip("'") for n in inner.split(",")]
            tool_names.extend(n for n in names if n)
        return list(dict.fromkeys(tool_names))

    def _detect_models_in_file(self, pf: ParsedFile) -> list[str]:
        """Quick scan for model strings in file content."""
        MODEL_STRINGS = [
            "gpt-4o", "gpt-4", "gpt-3.5", "claude-3", "claude-sonnet",
            "gemini", "mistral", "llama", "o1-", "o3-",
        ]
        found: list[str] = []
        for ms in MODEL_STRINGS:
            if ms in pf.content:
                found.append(ms)
        return found
