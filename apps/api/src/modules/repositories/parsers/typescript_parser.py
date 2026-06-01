from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Optional

from .base import BaseParser, ClassInfo, FunctionInfo, ImportInfo, Language, ParsedFile

# ─── Regex patterns ───────────────────────────────────────────────────────────

# ES6 import: import DefaultExport from 'module'
# import { Named, Other } from 'module'
# import * as Alias from 'module'
# import 'module'  (side-effect)
_RE_IMPORT = re.compile(
    r"""^[ \t]*import\s+
    (?:
        (?P<default_star>[\w*][\w\s,{}*]*?)\s+from\s+
        |
        (?:type\s+)?(?P<braced>\{[^}]*\})\s+from\s+
    )?
    ['"](?P<module>[^'"]+)['"]
    """,
    re.MULTILINE | re.VERBOSE,
)

# CommonJS require: const x = require('y') or const { a, b } = require('y')
_RE_REQUIRE = re.compile(
    r"""(?:const|let|var)\s+(?P<binding>[\w{}\s,]+)\s*=\s*require\(['"](?P<module>[^'"]+)['"]\)""",
    re.MULTILINE,
)

# Function declarations: function foo(), async function foo()
_RE_FUNC_DECL = re.compile(
    r"""^[ \t]*(?P<export>export\s+(?:default\s+)?)?(?P<async>async\s+)?function\s*\*?\s*(?P<name>[\w$]+)\s*(?P<generics><[^>]*>)?\s*\(""",
    re.MULTILINE,
)

# Arrow and const function: const foo = async () => , const foo = function()
_RE_CONST_FUNC = re.compile(
    r"""^[ \t]*(?P<export>export\s+)?(?:const|let|var)\s+(?P<name>[\w$]+)\s*=\s*(?P<async>async\s+)?(?:function\s*\*?\s*[\w$]*)?\s*(?:\([^)]*\)|[\w$]+)\s*(?::\s*[^=]+)?\s*=>""",
    re.MULTILINE,
)

# Class declarations: class Foo extends Bar
_RE_CLASS = re.compile(
    r"""^[ \t]*(?P<export>export\s+(?:default\s+)?)?(?P<abstract>abstract\s+)?class\s+(?P<name>[\w$]+)(?:\s*<[^>]*>)?(?:\s+extends\s+(?P<base>[\w$.]+)(?:<[^>]*>)?)?(?:\s+implements\s+(?P<ifaces>[^{]+))?\s*\{""",
    re.MULTILINE,
)

# Decorators: @Component, @injectable(), @Module({...})
_RE_DECORATOR = re.compile(r"""^[ \t]*@(?P<decorator>[\w$.]+)(?:\([^)]*\))?""", re.MULTILINE)

# Export statements
_RE_EXPORT_DEFAULT = re.compile(r"""^[ \t]*export\s+default\s+(?:class|function|async\s+function)?\s*(?P<name>[\w$]*)""", re.MULTILINE)
_RE_EXPORT_NAMED = re.compile(r"""^[ \t]*export\s+\{(?P<names>[^}]+)\}""", re.MULTILINE)
_RE_EXPORT_CONST = re.compile(r"""^[ \t]*export\s+(?:const|let|var|function|class|async\s+function)\s+(?P<name>[\w$]+)""", re.MULTILINE)

# Method inside a class: methodName() {} or async methodName() {}
_RE_METHOD = re.compile(
    r"""^[ \t]*(?P<access>(?:public|private|protected|static|abstract|override|readonly|async)\s+)*(?P<async>async\s+)?(?:get\s+|set\s+)?(?P<name>[\w$#]+)\s*(?P<generics><[^>]*>)?\s*\(""",
    re.MULTILINE,
)

# TypeScript interface/type alias
_RE_INTERFACE = re.compile(
    r"""^[ \t]*(?:export\s+)?interface\s+(?P<name>[\w$]+)""", re.MULTILINE
)

# Return type annotation: ): ReturnType
_RE_RETURN_TYPE = re.compile(r"""\)\s*:\s*(?P<type>[\w<>\[\]|&., ?]+)""")

# ─── Helper: strip comments ───────────────────────────────────────────────────

def _strip_comments(content: str) -> str:
    """Remove single-line and block comments to avoid false matches."""
    # Remove block comments /* ... */
    content = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), content, flags=re.DOTALL)
    # Remove single-line comments // ...
    content = re.sub(r"//[^\n]*", "", content)
    return content


def _line_of(content: str, match_start: int) -> int:
    """Return 1-indexed line number for a character offset."""
    return content[: match_start].count("\n") + 1


def _find_block_end(content: str, open_brace_pos: int) -> int:
    """Find the position of the matching closing brace."""
    depth = 0
    in_str: Optional[str] = None
    i = open_brace_pos
    while i < len(content):
        ch = content[i]
        if in_str:
            if ch == "\\" and in_str != "`":
                i += 2
                continue
            if ch == in_str:
                in_str = None
        elif ch in ('"', "'", "`"):
            in_str = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return len(content) - 1


class TypeScriptParser(BaseParser):
    supported_extensions = {".ts", ".tsx", ".js", ".jsx", ".mts", ".mjs"}
    language = Language.TYPESCRIPT

    def parse(self, path: str, content: str) -> ParsedFile:
        """Parse TypeScript/JavaScript using regex patterns."""
        content_hash = self._compute_hash(content)
        line_count = len(content.splitlines())
        size_bytes = len(content.encode())

        try:
            clean = _strip_comments(content)
            stem = Path(path).stem

            imports = self._extract_imports(content, clean)
            classes = self._extract_classes(content, clean, stem)
            functions = self._extract_functions(content, clean, stem, classes)
            exports = self._extract_exports(clean)

            return ParsedFile(
                path=path,
                language=Language.TYPESCRIPT,
                content=content,
                content_hash=content_hash,
                line_count=line_count,
                size_bytes=size_bytes,
                functions=functions,
                classes=classes,
                imports=imports,
                exports=exports,
            )
        except Exception as e:  # noqa: BLE001
            return ParsedFile(
                path=path,
                language=Language.TYPESCRIPT,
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

    # ─── Import extraction ────────────────────────────────────────────────────

    def _extract_imports(self, content: str, clean: str) -> list[ImportInfo]:
        imports: list[ImportInfo] = []
        seen: set[tuple[str, str]] = set()

        # ES6 imports
        for m in _RE_IMPORT.finditer(clean):
            module = m.group("module")
            line_no = _line_of(clean, m.start())
            names: list[str] = []

            raw_imports = m.group("default_star") or ""
            braced = m.group("braced") or ""

            if braced:
                # { Named, Other as Alias }
                inner = braced.strip("{} ")
                names = [n.strip().split(" as ")[0].strip() for n in inner.split(",") if n.strip()]
            elif raw_imports:
                # Could be: DefaultName, * as Alias, DefaultName, { Named }
                # Normalise the capture
                raw = raw_imports.strip()
                # Remove any braced section already captured
                brace_m = re.search(r"\{([^}]*)\}", raw)
                if brace_m:
                    inner = brace_m.group(1)
                    names.extend(
                        n.strip().split(" as ")[0].strip()
                        for n in inner.split(",")
                        if n.strip()
                    )
                    raw = raw[: brace_m.start()].strip().strip(",").strip()
                # Remaining is default or * as alias
                for part in raw.split(","):
                    part = part.strip()
                    if part and part != "*":
                        if part.startswith("* as "):
                            names.append(part[5:])
                        elif part:
                            names.append(part)

            key = (module, ",".join(sorted(names)))
            if key not in seen:
                seen.add(key)
                imports.append(
                    ImportInfo(
                        module=module,
                        names=names,
                        alias=None,
                        is_from=True,
                        line_number=line_no,
                    )
                )

        # CommonJS require
        for m in _RE_REQUIRE.finditer(clean):
            module = m.group("module")
            binding = m.group("binding").strip()
            line_no = _line_of(clean, m.start())
            names = []
            brace_m = re.search(r"\{([^}]*)\}", binding)
            if brace_m:
                names = [
                    n.strip().split(":")[0].strip()
                    for n in brace_m.group(1).split(",")
                    if n.strip()
                ]
            else:
                names = [binding] if binding and not binding.startswith("{") else []

            key = (module, ",".join(sorted(names)))
            if key not in seen:
                seen.add(key)
                imports.append(
                    ImportInfo(
                        module=module,
                        names=names,
                        alias=None,
                        is_from=False,
                        line_number=line_no,
                    )
                )

        return imports

    # ─── Class extraction ─────────────────────────────────────────────────────

    def _extract_classes(self, content: str, clean: str, stem: str) -> list[ClassInfo]:
        classes: list[ClassInfo] = []

        for m in _RE_CLASS.finditer(clean):
            name = m.group("name")
            base_raw = m.group("base") or ""
            bases = [b.strip() for b in base_raw.split(",") if b.strip()] if base_raw else []

            # Add interfaces
            ifaces_raw = m.group("ifaces") or ""
            if ifaces_raw:
                ifaces = [i.strip() for i in re.split(r"[,\s]+", ifaces_raw) if i.strip()]
                bases.extend(ifaces)

            start_line = _line_of(clean, m.start())

            # Find the opening brace
            brace_pos = clean.find("{", m.end() - 1)
            if brace_pos == -1:
                brace_pos = m.end()

            end_pos = _find_block_end(clean, brace_pos)
            end_line = _line_of(clean, end_pos)

            # Decorators: look at lines immediately before the class declaration
            decorators = self._find_decorators_before(clean, m.start())

            # Docstring (first string literal in class body)
            docstring = self._extract_jsdoc_before(content, start_line)

            class_body = clean[brace_pos : end_pos + 1]
            methods = self._extract_methods(content, class_body, name, brace_pos, clean)

            classes.append(
                ClassInfo(
                    name=name,
                    qualified_name=f"{stem}.{name}",
                    start_line=start_line,
                    end_line=end_line,
                    docstring=docstring,
                    base_classes=bases,
                    decorators=decorators,
                    methods=methods,
                    content_hash=hashlib.sha256(class_body.encode()).hexdigest(),
                )
            )

        return classes

    def _extract_methods(
        self,
        original_content: str,
        class_body: str,
        class_name: str,
        body_start_offset: int,
        full_clean: str,
    ) -> list[FunctionInfo]:
        methods: list[FunctionInfo] = []
        # Skip constructor-like patterns and reserved keywords
        _SKIP = {
            "if", "else", "for", "while", "switch", "try", "catch", "finally",
            "return", "new", "typeof", "instanceof", "in", "of", "do",
            "case", "break", "continue", "throw", "import", "export",
            "class", "extends", "implements", "interface", "type", "enum",
            "const", "let", "var", "function", "get", "set",
        }

        for m in _RE_METHOD.finditer(class_body):
            name = m.group("name")
            if not name or name in _SKIP or name.startswith("//"):
                continue
            # Skip property declarations without parentheses (already matched)
            is_async = bool(m.group("async"))

            abs_offset = body_start_offset + m.start()
            start_line = _line_of(full_clean, abs_offset)

            # Find end of method body
            paren_pos = class_body.find("(", m.start())
            brace_search_start = class_body.find("{", paren_pos) if paren_pos != -1 else -1

            if brace_search_start != -1:
                end_pos_in_body = _find_block_end(class_body, brace_search_start)
                end_abs = body_start_offset + end_pos_in_body
                end_line = _line_of(full_clean, end_abs)
            else:
                end_line = start_line

            decorators = self._find_decorators_before(class_body, m.start())

            # Build basic signature
            paren_end = class_body.find(")", paren_pos) if paren_pos != -1 else -1
            if paren_pos != -1 and paren_end != -1:
                raw_params = class_body[paren_pos + 1 : paren_end].strip()
                signature = f"{'async ' if is_async else ''}{name}({raw_params})"
            else:
                signature = f"{'async ' if is_async else ''}{name}()"

            # Return type
            if paren_end != -1:
                after_paren = class_body[paren_end : paren_end + 60]
                rt_m = _RE_RETURN_TYPE.match(after_paren)
                return_type: Optional[str] = rt_m.group("type").strip() if rt_m else None
            else:
                return_type = None

            segment = original_content.split("\n")[start_line - 1 : end_line]
            seg_text = "\n".join(segment)

            methods.append(
                FunctionInfo(
                    name=name,
                    qualified_name=f"{class_name}.{name}",
                    start_line=start_line,
                    end_line=end_line,
                    signature=signature,
                    docstring=self._extract_jsdoc_before(original_content, start_line),
                    return_type=return_type,
                    is_async=is_async,
                    is_method=True,
                    parent_class=class_name,
                    decorators=decorators,
                    parameters=self._parse_ts_params(
                        class_body[paren_pos + 1 : paren_end] if paren_pos != -1 and paren_end != -1 else ""
                    ),
                    content_hash=hashlib.sha256(seg_text.encode()).hexdigest(),
                )
            )

        return methods

    # ─── Standalone function extraction ───────────────────────────────────────

    def _extract_functions(
        self,
        content: str,
        clean: str,
        stem: str,
        classes: list[ClassInfo],
    ) -> list[FunctionInfo]:
        functions: list[FunctionInfo] = []
        class_ranges = {(cls.start_line, cls.end_line) for cls in classes}

        def in_class(line: int) -> bool:
            return any(start <= line <= end for start, end in class_ranges)

        def process_match(
            name: str, start_line: int, is_async: bool, m: re.Match[str]
        ) -> None:
            if in_class(start_line):
                return
            # Find brace and end
            brace_pos = clean.find("{", m.end())
            if brace_pos == -1:
                end_line = start_line
            else:
                end_pos = _find_block_end(clean, brace_pos)
                end_line = _line_of(clean, end_pos)

            # Params: find the (  ) around parameters in original match
            paren_start = clean.find("(", m.start())
            paren_end = clean.find(")", paren_start) if paren_start != -1 else -1
            raw_params = (
                clean[paren_start + 1 : paren_end].strip()
                if paren_start != -1 and paren_end != -1
                else ""
            )
            params = self._parse_ts_params(raw_params)

            # Return type
            return_type = None
            if paren_end != -1:
                after_paren = clean[paren_end : paren_end + 80]
                rt_m = _RE_RETURN_TYPE.match(after_paren)
                if rt_m:
                    return_type = rt_m.group("type").strip()

            decorators = self._find_decorators_before(clean, m.start())

            seg_lines = content.split("\n")[start_line - 1 : end_line]
            seg_text = "\n".join(seg_lines)

            functions.append(
                FunctionInfo(
                    name=name,
                    qualified_name=f"{stem}.{name}",
                    start_line=start_line,
                    end_line=end_line,
                    signature=f"{'async ' if is_async else ''}function {name}({raw_params})",
                    docstring=self._extract_jsdoc_before(content, start_line),
                    return_type=return_type,
                    is_async=is_async,
                    is_method=False,
                    parent_class=None,
                    decorators=decorators,
                    parameters=params,
                    content_hash=hashlib.sha256(seg_text.encode()).hexdigest(),
                )
            )

        # Named function declarations
        for m in _RE_FUNC_DECL.finditer(clean):
            name = m.group("name")
            if not name:
                continue
            start_line = _line_of(clean, m.start())
            is_async = bool(m.group("async"))
            process_match(name, start_line, is_async, m)

        # Const arrow functions
        seen_lines: set[int] = {f.start_line for f in functions}
        for m in _RE_CONST_FUNC.finditer(clean):
            name = m.group("name")
            if not name:
                continue
            start_line = _line_of(clean, m.start())
            if start_line in seen_lines or in_class(start_line):
                continue
            is_async = bool(m.group("async"))
            seen_lines.add(start_line)

            brace_pos = clean.find("{", m.end())
            paren_start = clean.find("(", m.start())
            paren_end = clean.find(")", paren_start) if paren_start != -1 else -1
            raw_params = (
                clean[paren_start + 1 : paren_end].strip()
                if paren_start != -1 and paren_end != -1
                else ""
            )
            params = self._parse_ts_params(raw_params)
            end_line = start_line
            if brace_pos != -1:
                end_pos = _find_block_end(clean, brace_pos)
                end_line = _line_of(clean, end_pos)

            decorators = self._find_decorators_before(clean, m.start())

            return_type = None
            if paren_end != -1:
                after_paren = clean[paren_end : paren_end + 80]
                rt_m = _RE_RETURN_TYPE.match(after_paren)
                if rt_m:
                    return_type = rt_m.group("type").strip()

            seg_lines = content.split("\n")[start_line - 1 : end_line]
            seg_text = "\n".join(seg_lines)

            functions.append(
                FunctionInfo(
                    name=name,
                    qualified_name=f"{stem}.{name}",
                    start_line=start_line,
                    end_line=end_line,
                    signature=f"{'async ' if is_async else ''}const {name} = ({raw_params}) =>",
                    docstring=self._extract_jsdoc_before(content, start_line),
                    return_type=return_type,
                    is_async=is_async,
                    is_method=False,
                    parent_class=None,
                    decorators=decorators,
                    parameters=params,
                    content_hash=hashlib.sha256(seg_text.encode()).hexdigest(),
                )
            )

        return functions

    # ─── Export extraction ────────────────────────────────────────────────────

    def _extract_exports(self, clean: str) -> list[str]:
        exports: list[str] = []

        for m in _RE_EXPORT_DEFAULT.finditer(clean):
            name = m.group("name")
            if name:
                exports.append(f"default:{name}")
            else:
                exports.append("default")

        for m in _RE_EXPORT_NAMED.finditer(clean):
            names_raw = m.group("names")
            for n in names_raw.split(","):
                n = n.strip()
                if n:
                    exports.append(n.split(" as ")[-1].strip())

        for m in _RE_EXPORT_CONST.finditer(clean):
            name = m.group("name")
            if name:
                exports.append(name)

        return list(dict.fromkeys(exports))  # dedupe preserving order

    # ─── Decorator extraction ─────────────────────────────────────────────────

    def _find_decorators_before(self, text: str, pos: int) -> list[str]:
        """Find decorators on lines immediately preceding pos."""
        before = text[:pos]
        lines = before.split("\n")
        decorators: list[str] = []
        # Scan lines backwards
        for line in reversed(lines[-10:]):  # look at up to 10 preceding lines
            stripped = line.strip()
            if stripped.startswith("@"):
                dec_m = re.match(r"@([\w$.]+)(?:\([^)]*\))?", stripped)
                if dec_m:
                    decorators.insert(0, stripped[1:])
            elif stripped and not stripped.startswith("//") and not stripped.startswith("*"):
                break
        return decorators

    # ─── JSDoc extraction ─────────────────────────────────────────────────────

    def _extract_jsdoc_before(self, content: str, line_number: int) -> Optional[str]:
        """Extract JSDoc comment appearing directly above the given line."""
        lines = content.split("\n")
        # Look at lines before (line_number is 1-indexed)
        idx = line_number - 2  # 0-indexed line before
        if idx < 0:
            return None

        # Walk backwards to find end of JSDoc block
        if idx < len(lines) and lines[idx].strip().endswith("*/"):
            end_idx = idx
            start_idx = end_idx
            while start_idx >= 0 and "/**" not in lines[start_idx]:
                start_idx -= 1
            if start_idx >= 0:
                block = "\n".join(lines[start_idx : end_idx + 1])
                # Strip /** and */ and * prefixes
                cleaned = re.sub(r"^\s*/\*+", "", block)
                cleaned = re.sub(r"\*+/\s*$", "", cleaned)
                cleaned = re.sub(r"^\s*\*\s?", "", cleaned, flags=re.MULTILINE)
                return cleaned.strip() or None
        return None

    # ─── Parameter parsing ────────────────────────────────────────────────────

    def _parse_ts_params(self, raw: str) -> list[dict[str, object]]:
        """Parse TypeScript parameter list into structured dicts."""
        if not raw.strip():
            return []

        params: list[dict[str, object]] = []
        # Remove generic type params < ... > and split on commas not inside brackets
        depth = 0
        current = ""
        parts: list[str] = []
        for ch in raw:
            if ch in ("<", "{", "[", "("):
                depth += 1
                current += ch
            elif ch in (">", "}", "]", ")"):
                depth -= 1
                current += ch
            elif ch == "," and depth == 0:
                parts.append(current.strip())
                current = ""
            else:
                current += ch
        if current.strip():
            parts.append(current.strip())

        for part in parts:
            part = part.strip()
            if not part:
                continue
            # Check for default value
            eq_idx = part.find("=")
            default_val: Optional[str] = None
            required = True
            if eq_idx != -1:
                default_val = part[eq_idx + 1 :].strip()
                part = part[:eq_idx].strip()
                required = False

            # Split name: type
            colon_idx = part.find(":")
            if colon_idx != -1:
                name = part[:colon_idx].strip().lstrip("?")
                type_ann = part[colon_idx + 1 :].strip()
                # Optional marker ?
                if "?" in part[:colon_idx]:
                    required = False
            else:
                name = part.lstrip("?")
                type_ann = None  # type: ignore[assignment]
                if "?" in part:
                    required = False

            # Handle rest params ...
            if name.startswith("..."):
                name = name[3:]
                required = False

            params.append(
                {"name": name, "type": type_ann, "default": default_val, "required": required}
            )

        return params
