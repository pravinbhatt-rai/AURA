"""I/O Extractor — discovers required inputs and expected outputs."""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

from .base import BaseExtractor, DetectedItem, Evidence, RepoAnalysis, SIGNAL_WEIGHTS


@dataclass
class IOItem:
    name: str
    io_type: str    # input | output
    data_type: str  # string | json | file | etc.
    source_file: str
    source_symbol: str
    is_required: bool = True
    schema: dict = field(default_factory=dict)
    description: str = ""


class IOExtractor(BaseExtractor):

    def extract(self, analysis: RepoAnalysis) -> list[DetectedItem]:
        items: list[DetectedItem] = []
        for f in analysis.files:
            items.extend(self._extract_from_file(f))
        return items

    def _extract_from_file(self, f) -> list[DetectedItem]:
        items: list[DetectedItem] = []

        try:
            tree = ast.parse(f.raw_text)
        except SyntaxError:
            return []

        for node in ast.walk(tree):
            # ── FastAPI route inputs ──────────────────────────────────────────
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # Check for FastAPI route decorators
                is_route = any(
                    (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                     and d.func.attr in ("get", "post", "put", "delete", "patch"))
                    for d in node.decorator_list
                )
                if is_route:
                    for param in node.args.args:
                        if param.arg in ("self", "cls", "request", "response"):
                            continue
                        ann = ""
                        if param.annotation and hasattr(ast, "unparse"):
                            ann = ast.unparse(param.annotation)
                        items.append(DetectedItem(
                            name=param.arg,
                            confidence=0.90,
                            evidence=[Evidence(
                                signal_type="function",
                                signal_value=node.name,
                                source_file=f.path,
                                weight=SIGNAL_WEIGHTS["function"],
                            )],
                            extra={
                                "io_direction": "input",
                                "data_type": self._map_type(ann),
                                "source_symbol": node.name,
                                "is_required": True,
                                "schema": {"annotation": ann} if ann else {},
                            },
                        ))
                    # Return type = output
                    if node.returns and hasattr(ast, "unparse"):
                        return_ann = ast.unparse(node.returns)
                        if return_ann and return_ann != "None":
                            items.append(DetectedItem(
                                name=f"{node.name}_output",
                                confidence=0.85,
                                evidence=[Evidence(
                                    signal_type="function",
                                    signal_value=node.name,
                                    source_file=f.path,
                                    weight=SIGNAL_WEIGHTS["function"],
                                )],
                                extra={
                                    "io_direction": "output",
                                    "data_type": self._map_type(return_ann),
                                    "source_symbol": node.name,
                                    "schema": {"return_type": return_ann},
                                },
                            ))

            # ── Pydantic model fields = structured I/O ────────────────────────
            if isinstance(node, ast.ClassDef):
                is_pydantic = any(
                    (isinstance(b, ast.Name) and b.id in ("BaseModel", "TypedDict"))
                    or (isinstance(b, ast.Attribute) and b.attr in ("BaseModel",))
                    for b in node.bases
                )
                if is_pydantic:
                    for item in ast.walk(node):
                        if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                            field_name = item.target.id
                            ann = ast.unparse(item.annotation) if hasattr(ast, "unparse") else ""
                            required = item.value is None
                            items.append(DetectedItem(
                                name=f"{node.name}.{field_name}",
                                confidence=0.88,
                                evidence=[Evidence(
                                    signal_type="class",
                                    signal_value=node.name,
                                    source_file=f.path,
                                    weight=SIGNAL_WEIGHTS["class"],
                                )],
                                extra={
                                    "io_direction": "input",
                                    "data_type": self._map_type(ann),
                                    "source_symbol": node.name,
                                    "is_required": required,
                                    "schema": {"annotation": ann, "model": node.name},
                                },
                            ))

        # ── Detect agent entry-point inputs via common patterns ───────────────
        entry_patterns = [
            r'def\s+run\s*\(\s*self\s*,\s*(\w+)\s*:\s*(\w+)',
            r'def\s+execute\s*\(\s*self\s*,\s*(\w+)\s*:\s*(\w+)',
            r'def\s+invoke\s*\(\s*self\s*,\s*(\w+)\s*:\s*(\w+)',
        ]
        for pattern in entry_patterns:
            for m in re.finditer(pattern, f.raw_text):
                items.append(DetectedItem(
                    name=m.group(1),
                    confidence=0.75,
                    evidence=[Evidence(
                        signal_type="function",
                        signal_value=m.group(0)[:60],
                        source_file=f.path,
                        weight=SIGNAL_WEIGHTS["function"],
                    )],
                    extra={
                        "io_direction": "input",
                        "data_type": self._map_type(m.group(2)),
                        "source_symbol": "",
                        "is_required": True,
                    },
                ))

        return items

    def _map_type(self, annotation: str) -> str:
        if not annotation:
            return "unknown"
        ann_lower = annotation.lower()
        if "str" in ann_lower:
            return "string"
        if "dict" in ann_lower or "json" in ann_lower or "mapping" in ann_lower:
            return "json"
        if "list" in ann_lower or "sequence" in ann_lower:
            return "list"
        if "bytes" in ann_lower or "file" in ann_lower:
            return "file"
        if "image" in ann_lower:
            return "image"
        if "audio" in ann_lower:
            return "audio"
        if "dataframe" in ann_lower or "df" in ann_lower:
            return "dataframe"
        if "basemodel" in ann_lower or "model" in ann_lower:
            return "pydantic_model"
        return "unknown"
