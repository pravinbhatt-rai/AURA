from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from uuid import UUID


class NodeType(str, Enum):
    REPOSITORY = "repository"
    FILE = "file"
    CLASS = "class"
    FUNCTION = "function"
    PROMPT = "prompt"
    MODEL = "model"
    TOOL = "tool"
    AGENT = "agent"
    DEPENDENCY = "dependency"
    CONFIG = "config"
    MODULE = "module"


class EdgeType(str, Enum):
    IMPORTS = "imports"
    CALLS = "calls"
    USES = "uses"
    DEPENDS_ON = "depends_on"
    TRIGGERS = "triggers"
    GENERATES = "generates"
    CONSUMES = "consumes"
    REGISTERS = "registers"
    INHERITS = "inherits"
    CONTAINS = "contains"
    DEFINES = "defines"


@dataclass
class GraphNode:
    node_id: str
    node_type: NodeType
    label: str
    properties: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "node_id": self.node_id,
            "node_type": self.node_type.value,
            "label": self.label,
            "properties": self.properties,
        }


@dataclass
class GraphEdge:
    source_node_id: str
    target_node_id: str
    edge_type: EdgeType
    properties: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "source_node_id": self.source_node_id,
            "target_node_id": self.target_node_id,
            "edge_type": self.edge_type.value,
            "properties": self.properties,
        }
