from __future__ import annotations

import hashlib
import structlog
from pathlib import Path
from uuid import UUID

from ..parsers.base import ParsedFile
from ..detectors.base import AgentInfo, ToolInfo, ModelUsage
from .schema import GraphNode, GraphEdge, NodeType, EdgeType

logger = structlog.get_logger(__name__)


class RepositoryGraphBuilder:
    """
    Builds a knowledge graph from parsed repository artifacts.

    Node ID convention:
      file:<relative/path.py>
      class:<qualified_class_name>
      function:<qualified_function_name>
      agent:<agent_name>
      tool:<tool_name>
      model:<model_identifier>
      module:<python_module_name>
    """

    def __init__(self, repository_id: UUID) -> None:
        self.repository_id = repository_id
        self._nodes: dict[str, GraphNode] = {}
        self._edges: list[GraphEdge] = {}
        self._edge_set: set[str] = set()

    # ── Public API ────────────────────────────────────────────────────────────

    def build_from_parsed_files(
        self,
        parsed_files: list[ParsedFile],
        agents: list[AgentInfo] | None = None,
        tools: list[ToolInfo] | None = None,
        models: list[ModelUsage] | None = None,
    ) -> tuple[list[GraphNode], list[GraphEdge]]:
        """Full graph build from all extracted data. Returns (nodes, edges)."""
        self._add_file_nodes(parsed_files)
        self._add_import_edges(parsed_files)
        self._add_class_and_function_nodes(parsed_files)
        if agents:
            self._add_agent_nodes(agents)
        if tools:
            self._add_tool_nodes(tools)
        if models:
            self._add_model_nodes(models)
        return list(self._nodes.values()), list(self._edges)

    def get_graph_stats(self) -> dict:
        node_type_counts: dict[str, int] = {}
        for node in self._nodes.values():
            t = node.node_type.value
            node_type_counts[t] = node_type_counts.get(t, 0) + 1
        return {
            "nodes": len(self._nodes),
            "edges": len(self._edges),
            "node_types": node_type_counts,
        }

    # ── Private builders ──────────────────────────────────────────────────────

    def _add_file_nodes(self, parsed_files: list[ParsedFile]) -> None:
        for pf in parsed_files:
            node_id = self._node_id("file", pf.path)
            self._add_node(GraphNode(
                node_id=node_id,
                node_type=NodeType.FILE,
                label=Path(pf.path).name,
                properties={
                    "path": pf.path,
                    "language": pf.language.value,
                    "line_count": pf.line_count,
                    "size_bytes": pf.size_bytes,
                },
            ))

    def _add_import_edges(self, parsed_files: list[ParsedFile]) -> None:
        path_to_node: dict[str, str] = {}
        for pf in parsed_files:
            path_to_node[pf.path] = self._node_id("file", pf.path)
            # Also index by module name derived from path
            mod_name = pf.path.replace("/", ".").rstrip(".py")
            path_to_node[mod_name] = self._node_id("file", pf.path)

        for pf in parsed_files:
            source_id = self._node_id("file", pf.path)
            for imp in pf.imports:
                # Try to resolve the import to a known file
                possible_path = imp.module.replace(".", "/") + ".py"
                target_id = path_to_node.get(imp.module) or path_to_node.get(possible_path)
                if target_id and target_id != source_id:
                    self._add_edge(GraphEdge(
                        source_node_id=source_id,
                        target_node_id=target_id,
                        edge_type=EdgeType.IMPORTS,
                        properties={"names": imp.names},
                    ))
                else:
                    # External dependency
                    dep_id = self._node_id("dependency", imp.module.split(".")[0])
                    if dep_id not in self._nodes:
                        self._add_node(GraphNode(
                            node_id=dep_id,
                            node_type=NodeType.DEPENDENCY,
                            label=imp.module.split(".")[0],
                            properties={"module": imp.module},
                        ))
                    self._add_edge(GraphEdge(
                        source_node_id=source_id,
                        target_node_id=dep_id,
                        edge_type=EdgeType.DEPENDS_ON,
                    ))

    def _add_class_and_function_nodes(self, parsed_files: list[ParsedFile]) -> None:
        for pf in parsed_files:
            file_node_id = self._node_id("file", pf.path)

            for cls in pf.classes:
                cls_id = self._node_id("class", cls.qualified_name)
                self._add_node(GraphNode(
                    node_id=cls_id,
                    node_type=NodeType.CLASS,
                    label=cls.name,
                    properties={
                        "qualified_name": cls.qualified_name,
                        "file_path": pf.path,
                        "base_classes": cls.base_classes,
                        "method_count": len(cls.methods),
                        "decorators": cls.decorators,
                    },
                ))
                self._add_edge(GraphEdge(
                    source_node_id=file_node_id,
                    target_node_id=cls_id,
                    edge_type=EdgeType.DEFINES,
                ))
                for base in cls.base_classes:
                    base_id = self._node_id("class", base)
                    self._add_edge(GraphEdge(
                        source_node_id=cls_id,
                        target_node_id=base_id,
                        edge_type=EdgeType.INHERITS,
                    ))

                for method in cls.methods:
                    meth_id = self._node_id("function", method.qualified_name)
                    self._add_node(GraphNode(
                        node_id=meth_id,
                        node_type=NodeType.FUNCTION,
                        label=method.name,
                        properties={
                            "qualified_name": method.qualified_name,
                            "is_async": method.is_async,
                            "decorators": method.decorators,
                            "file_path": pf.path,
                        },
                    ))
                    self._add_edge(GraphEdge(
                        source_node_id=cls_id,
                        target_node_id=meth_id,
                        edge_type=EdgeType.CONTAINS,
                    ))

            for func in pf.functions:
                func_id = self._node_id("function", func.qualified_name)
                self._add_node(GraphNode(
                    node_id=func_id,
                    node_type=NodeType.FUNCTION,
                    label=func.name,
                    properties={
                        "qualified_name": func.qualified_name,
                        "is_async": func.is_async,
                        "decorators": func.decorators,
                        "file_path": pf.path,
                        "start_line": func.start_line,
                    },
                ))
                self._add_edge(GraphEdge(
                    source_node_id=file_node_id,
                    target_node_id=func_id,
                    edge_type=EdgeType.DEFINES,
                ))

    def _add_agent_nodes(self, agents: list[AgentInfo]) -> None:
        for agent in agents:
            agent_id = self._node_id("agent", agent.name)
            self._add_node(GraphNode(
                node_id=agent_id,
                node_type=NodeType.AGENT,
                label=agent.name,
                properties={
                    "framework": agent.framework,
                    "agent_type": agent.agent_type,
                    "file_path": agent.file_path,
                    "is_entry_point": agent.is_entry_point,
                },
            ))
            file_id = self._node_id("file", agent.file_path)
            self._add_edge(GraphEdge(
                source_node_id=file_id,
                target_node_id=agent_id,
                edge_type=EdgeType.DEFINES,
            ))
            for tool_name in agent.tools:
                tool_id = self._node_id("tool", tool_name)
                self._add_edge(GraphEdge(
                    source_node_id=agent_id,
                    target_node_id=tool_id,
                    edge_type=EdgeType.USES,
                ))
            for model_id in agent.models:
                model_node_id = self._node_id("model", model_id)
                self._add_edge(GraphEdge(
                    source_node_id=agent_id,
                    target_node_id=model_node_id,
                    edge_type=EdgeType.USES,
                ))

    def _add_tool_nodes(self, tools: list[ToolInfo]) -> None:
        for tool in tools:
            tool_id = self._node_id("tool", tool.name)
            if tool_id not in self._nodes:
                self._add_node(GraphNode(
                    node_id=tool_id,
                    node_type=NodeType.TOOL,
                    label=tool.name,
                    properties={
                        "tool_type": tool.tool_type,
                        "description": tool.description,
                        "framework": tool.framework,
                        "file_path": tool.file_path,
                    },
                ))
            if tool.file_path:
                file_id = self._node_id("file", tool.file_path)
                self._add_edge(GraphEdge(
                    source_node_id=file_id,
                    target_node_id=tool_id,
                    edge_type=EdgeType.DEFINES,
                ))

    def _add_model_nodes(self, models: list[ModelUsage]) -> None:
        for model in models:
            model_id = self._node_id("model", model.model_identifier)
            if model_id not in self._nodes:
                self._add_node(GraphNode(
                    node_id=model_id,
                    node_type=NodeType.MODEL,
                    label=model.model_identifier,
                    properties={
                        "provider": model.provider,
                        "context_window": model.context_window,
                        "usage_type": model.usage_type,
                    },
                ))

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _node_id(self, node_type: str, name: str) -> str:
        clean = name.strip("/").strip()
        return f"{node_type}:{clean}"

    def _add_node(self, node: GraphNode) -> None:
        if node.node_id not in self._nodes:
            self._nodes[node.node_id] = node

    def _add_edge(self, edge: GraphEdge) -> None:
        edge_key = f"{edge.source_node_id}|{edge.edge_type.value}|{edge.target_node_id}"
        if edge_key not in self._edge_set:
            self._edge_set.add(edge_key)
            self._edges.append(edge)
