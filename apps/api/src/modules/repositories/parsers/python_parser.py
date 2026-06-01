from __future__ import annotations

import ast
import hashlib
from pathlib import Path
from typing import Any, Optional

from .base import BaseParser, ClassInfo, FunctionInfo, ImportInfo, Language, ParsedFile


class PythonParser(BaseParser):
    supported_extensions = {".py", ".pyx"}
    language = Language.PYTHON

    def parse(self, path: str, content: str) -> ParsedFile:
        """Parse Python file using the ast module."""
        content_hash = self._compute_hash(content)
        line_count = len(content.splitlines())
        size_bytes = len(content.encode())

        try:
            tree = ast.parse(content, filename=path)
        except SyntaxError as e:
            return ParsedFile(
                path=path,
                language=Language.PYTHON,
                content=content,
                content_hash=content_hash,
                line_count=line_count,
                size_bytes=size_bytes,
                functions=[],
                classes=[],
                imports=[],
                exports=[],
                error=f"SyntaxError at line {e.lineno}: {e.msg}",
            )
        except Exception as e:  # noqa: BLE001
            return ParsedFile(
                path=path,
                language=Language.PYTHON,
                content=content,
                content_hash=content_hash,
                line_count=line_count,
                size_bytes=size_bytes,
                functions=[],
                classes=[],
                imports=[],
                exports=[],
                error=f"ParseError: {e}",
            )

        visitor = _PythonASTVisitor(content, path)
        visitor.visit(tree)

        return ParsedFile(
            path=path,
            language=Language.PYTHON,
            content=content,
            content_hash=content_hash,
            line_count=line_count,
            size_bytes=size_bytes,
            functions=visitor.functions,
            classes=visitor.classes,
            imports=visitor.imports,
            exports=visitor.exports,
        )


class _PythonASTVisitor(ast.NodeVisitor):
    def __init__(self, source: str, file_path: str) -> None:
        self.source = source
        self.source_lines = source.splitlines()
        self.file_path = file_path
        self.functions: list[FunctionInfo] = []
        self.classes: list[ClassInfo] = []
        self.imports: list[ImportInfo] = []
        self.exports: list[str] = []
        self._module_name = Path(file_path).stem
        self._current_class: Optional[str] = None

    # ─── Import visitors ──────────────────────────────────────────────────────

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.imports.append(
                ImportInfo(
                    module=alias.name,
                    names=[],
                    alias=alias.asname,
                    is_from=False,
                    line_number=node.lineno,
                )
            )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = node.module or ""
        names = [alias.name for alias in node.names]
        # Handle relative imports: level > 0 means relative
        if node.level and node.level > 0:
            dots = "." * node.level
            module = dots + module
        self.imports.append(
            ImportInfo(
                module=module,
                names=names,
                alias=None,
                is_from=True,
                line_number=node.lineno,
            )
        )
        self.generic_visit(node)

    # ─── Function visitors ────────────────────────────────────────────────────

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._process_function(node, is_async=False)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._process_function(node, is_async=True)

    def _process_function(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef, is_async: bool
    ) -> None:
        parent_class = self._current_class
        qualified_name = (
            f"{parent_class}.{node.name}" if parent_class else f"{self._module_name}.{node.name}"
        )
        docstring = self._extract_docstring(node)
        decorators = self._extract_decorators(node)
        parameters = self._extract_parameters(node)
        return_type = self._extract_return_type(node)
        segment = self._get_source_segment(node.lineno, node.end_lineno or node.lineno)

        func_info = FunctionInfo(
            name=node.name,
            qualified_name=qualified_name,
            start_line=node.lineno,
            end_line=node.end_lineno or node.lineno,
            signature=self._build_signature(node, parameters, return_type),
            docstring=docstring,
            return_type=return_type,
            is_async=is_async,
            is_method=parent_class is not None,
            parent_class=parent_class,
            decorators=decorators,
            parameters=parameters,
            content_hash=self._hash(segment),
        )

        if parent_class is None:
            self.functions.append(func_info)
        else:
            # Attach to the most recent matching class
            for cls in reversed(self.classes):
                if cls.name == parent_class:
                    cls.methods.append(func_info)
                    break

        # Visit children (nested functions/classes) without changing class context
        # We deliberately do NOT recurse into function bodies for class detection
        self.generic_visit(node)

    # ─── Class visitor ────────────────────────────────────────────────────────

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        qualified_name = f"{self._module_name}.{node.name}"
        docstring = self._extract_docstring(node)
        decorators = self._extract_decorators(node)
        base_classes = self._extract_base_classes(node)
        segment = self._get_source_segment(node.lineno, node.end_lineno or node.lineno)

        cls_info = ClassInfo(
            name=node.name,
            qualified_name=qualified_name,
            start_line=node.lineno,
            end_line=node.end_lineno or node.lineno,
            docstring=docstring,
            base_classes=base_classes,
            decorators=decorators,
            methods=[],
            content_hash=self._hash(segment),
        )
        self.classes.append(cls_info)

        # Visit class body with class context set
        prev_class = self._current_class
        self._current_class = node.name
        for child in ast.iter_child_nodes(node):
            self.visit(child)
        self._current_class = prev_class

    # ─── Assignment visitor (detect __all__) ─────────────────────────────────

    def visit_Assign(self, node: ast.Assign) -> None:
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id == "__all__":
                if isinstance(node.value, (ast.List, ast.Tuple)):
                    for elt in node.value.elts:
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                            self.exports.append(elt.value)
        self.generic_visit(node)

    # ─── Helper methods ───────────────────────────────────────────────────────

    def _extract_docstring(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
    ) -> Optional[str]:
        """Extract docstring from the first statement if it is a string constant."""
        try:
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                val = first.value.value
                if isinstance(val, str):
                    return val.strip()
        except (IndexError, AttributeError):
            pass
        return None

    def _extract_decorators(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
    ) -> list[str]:
        """Extract decorator names as strings."""
        decorators: list[str] = []
        for dec in node.decorator_list:
            try:
                decorators.append(ast.unparse(dec))
            except Exception:  # noqa: BLE001
                decorators.append("<decorator>")
        return decorators

    def _extract_base_classes(self, node: ast.ClassDef) -> list[str]:
        """Extract base class names."""
        bases: list[str] = []
        for base in node.bases:
            try:
                bases.append(ast.unparse(base))
            except Exception:  # noqa: BLE001
                bases.append("<base>")
        return bases

    def _extract_parameters(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> list[dict[str, Any]]:
        """Extract parameter info as a list of dicts."""
        params: list[dict[str, Any]] = []
        args = node.args

        # Compute defaults mapping (right-aligned)
        defaults = args.defaults
        non_default_count = len(args.args) - len(defaults)

        for i, arg in enumerate(args.args):
            default_idx = i - non_default_count
            has_default = default_idx >= 0
            default_val: Optional[str] = None
            if has_default:
                try:
                    default_val = ast.unparse(defaults[default_idx])
                except Exception:  # noqa: BLE001
                    default_val = "<default>"

            annotation: Optional[str] = None
            if arg.annotation is not None:
                try:
                    annotation = ast.unparse(arg.annotation)
                except Exception:  # noqa: BLE001
                    annotation = "<type>"

            params.append(
                {
                    "name": arg.arg,
                    "type": annotation,
                    "default": default_val,
                    "required": not has_default,
                }
            )

        # *args
        if args.vararg:
            ann: Optional[str] = None
            if args.vararg.annotation:
                try:
                    ann = ast.unparse(args.vararg.annotation)
                except Exception:  # noqa: BLE001
                    ann = "<type>"
            params.append(
                {"name": f"*{args.vararg.arg}", "type": ann, "default": None, "required": False}
            )

        # keyword-only args
        kw_defaults = args.kw_defaults
        for i, kwarg in enumerate(args.kwonlyargs):
            kw_def = kw_defaults[i] if i < len(kw_defaults) else None
            kw_def_val: Optional[str] = None
            if kw_def is not None:
                try:
                    kw_def_val = ast.unparse(kw_def)
                except Exception:  # noqa: BLE001
                    kw_def_val = "<default>"

            ann = None
            if kwarg.annotation:
                try:
                    ann = ast.unparse(kwarg.annotation)
                except Exception:  # noqa: BLE001
                    ann = "<type>"

            params.append(
                {
                    "name": kwarg.arg,
                    "type": ann,
                    "default": kw_def_val,
                    "required": kw_def is None,
                }
            )

        # **kwargs
        if args.kwarg:
            ann = None
            if args.kwarg.annotation:
                try:
                    ann = ast.unparse(args.kwarg.annotation)
                except Exception:  # noqa: BLE001
                    ann = "<type>"
            params.append(
                {
                    "name": f"**{args.kwarg.arg}",
                    "type": ann,
                    "default": None,
                    "required": False,
                }
            )

        return params

    def _extract_return_type(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> Optional[str]:
        """Extract return type annotation."""
        if node.returns is None:
            return None
        try:
            return ast.unparse(node.returns)
        except Exception:  # noqa: BLE001
            return "<return_type>"

    def _build_signature(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        parameters: list[dict[str, Any]],
        return_type: Optional[str],
    ) -> str:
        """Build a human-readable function signature."""
        param_parts: list[str] = []
        for p in parameters:
            part = p["name"]
            if p["type"]:
                part += f": {p['type']}"
            if p["default"] is not None:
                part += f" = {p['default']}"
            param_parts.append(part)

        prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
        sig = f"{prefix} {node.name}({', '.join(param_parts)})"
        if return_type:
            sig += f" -> {return_type}"
        return sig

    def _get_source_segment(self, start_line: int, end_line: Optional[int]) -> str:
        """Extract source lines between start and end (1-indexed, inclusive)."""
        end = end_line or start_line
        lines = self.source_lines[start_line - 1 : end]
        return "\n".join(lines)

    def _hash(self, content: str) -> str:
        return hashlib.sha256(content.encode()).hexdigest()
