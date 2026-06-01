from __future__ import annotations

import re
from typing import Optional

from ..parsers.base import Language, ParsedFile
from .base import BaseDetector, PromptInfo

# ─── Variable name heuristics ─────────────────────────────────────────────────

_PROMPT_VAR_FRAGMENTS = [
    "prompt", "system", "instruction", "system_message",
    "system_prompt", "user_message", "context", "template",
    "few_shot", "few_few", "example", "preamble", "backstory",
    "role", "persona", "task", "directive",
]

# Multi-line string threshold (likely a prompt if >= this many chars)
_MIN_PROMPT_LENGTH = 30
_MAX_PROMPT_LENGTH = 32_000

# ─── Regex patterns ───────────────────────────────────────────────────────────

# Python string assignments: SYSTEM_PROMPT = "..." or system = f"""..."""
_RE_PY_STR_ASSIGN = re.compile(
    r"""(?P<name>[\w]+)\s*=\s*(?P<value>(?:f?['"]{3}[\s\S]*?['"]{3}|f?['"][^'"]{10,}['"]))\s*$""",
    re.MULTILINE,
)

# Python multiline string (triple-quoted) — not necessarily assigned
_RE_TRIPLE_QUOTE = re.compile(
    r"""(?P<value>(?:f|r|b)?['"]{3}(?P<content>[\s\S]{30,5000}?)['"]{3})""",
    re.MULTILINE,
)

# messages=[{"role": "system", "content": "..."}, ...]
_RE_MESSAGES_LIST = re.compile(
    r"""messages\s*=\s*\[(?P<msgs>[^\]]{20,})\]""",
    re.MULTILINE | re.DOTALL,
)
_RE_MSG_ENTRY = re.compile(
    r"""\{\s*["']role["']\s*:\s*["'](?P<role>[^"']+)["']\s*,\s*["']content["']\s*:\s*(?P<content>f?['"][^'"]{5,}['"]|f?['"]{3}[\s\S]{5,50}?['"]{3})""",
    re.MULTILINE,
)

# system_prompt= in constructors (PydanticAI, CrewAI, etc.)
_RE_SYSTEM_PROMPT_KW = re.compile(
    r"""system_prompt\s*=\s*(?P<value>f?['"]{3}[\s\S]{5,1000}?['"]{3}|f?['"][^'"]{5,}['"])""",
    re.MULTILINE | re.DOTALL,
)

# instructions= in Agent constructors
_RE_INSTRUCTIONS_KW = re.compile(
    r"""instructions\s*=\s*(?P<value>f?['"]{3}[\s\S]{5,1000}?['"]{3}|f?['"][^'"]{5,}['"])""",
    re.MULTILINE | re.DOTALL,
)

# backstory= in CrewAI
_RE_BACKSTORY_KW = re.compile(
    r"""backstory\s*=\s*(?P<value>f?['"]{3}[\s\S]{5,1000}?['"]{3}|f?['"][^'"]{5,}['"])""",
    re.MULTILINE | re.DOTALL,
)

# goal= in CrewAI
_RE_GOAL_KW = re.compile(
    r"""goal\s*=\s*(?P<value>f?['"][^'"]{5,}['"]|f?['"]{3}[\s\S]{5,500}?['"]{3})""",
    re.MULTILINE | re.DOTALL,
)

# Jinja2 template variables: {{ variable }}
_RE_JINJA_VAR = re.compile(r"""\{\{[\s]*(?P<var>[\w._]+)[\s]*\}\}""")

# Python f-string variables: {variable}
_RE_FSTRING_VAR = re.compile(r"""\{(?P<var>[\w._]+)\}""")

# YAML/JSON prompt keys
_YAML_PROMPT_KEYS = {
    "system_prompt", "prompt", "instruction", "system_message",
    "template", "user_prompt", "few_shot_examples", "preamble",
}


def _strip_quotes(val: str) -> str:
    """Strip triple or single quotes from string value."""
    val = val.strip()
    for q in ('"""', "'''", '"', "'"):
        if val.startswith(q) and val.endswith(q) and len(val) > 2 * len(q):
            val = val[len(q) : -len(q)]
            break
    # Strip f prefix
    if val.startswith("f"):
        val = val[1:]
    return val.strip()


def _extract_template_variables(content: str) -> list[str]:
    """Extract template variable names from f-strings and Jinja2 templates."""
    vars_found: list[str] = []
    for m in _RE_JINJA_VAR.finditer(content):
        v = m.group("var")
        if v and v not in vars_found:
            vars_found.append(v)
    # f-string vars (only if content likely has f-string markers)
    if "{" in content:
        for m in _RE_FSTRING_VAR.finditer(content):
            v = m.group("var")
            if v and v not in vars_found and not v.isdigit():
                vars_found.append(v)
    return vars_found


def _is_prompt_var_name(name: str) -> bool:
    name_lower = name.lower()
    return any(frag in name_lower for frag in _PROMPT_VAR_FRAGMENTS)


def _line_of(content: str, offset: int) -> int:
    return content[:offset].count("\n") + 1


class PromptDetector(BaseDetector):
    """
    Detects prompts in code across multiple patterns:
    - Variable assignments with prompt-like names
    - Multiline strings passed to LLM calls
    - system_message / instructions constructor arguments
    - messages=[{"role": "system", ...}] patterns
    - Prompt template files (.txt, .md, .jinja2)
    - YAML/JSON with prompt keys
    """

    framework_name = "prompt_detector"

    def can_detect(self, parsed_files: list[ParsedFile]) -> bool:
        return True

    def detect_agents(self, parsed_files: list[ParsedFile]) -> list:
        return []

    def detect_tools(self, parsed_files: list[ParsedFile]) -> list:
        return []

    def detect_prompts(self, parsed_files: list[ParsedFile]) -> list[PromptInfo]:
        """Main entry point: scan all files for prompts."""
        prompts: list[PromptInfo] = []
        seen_contents: set[str] = set()

        for pf in parsed_files:
            file_prompts = self._scan_file(pf)
            for p in file_prompts:
                # Deduplicate by content hash
                key = p.content[:100]
                if key not in seen_contents and len(p.content) >= _MIN_PROMPT_LENGTH:
                    seen_contents.add(key)
                    prompts.append(p)

        return prompts

    def _scan_file(self, pf: ParsedFile) -> list[PromptInfo]:
        """Scan a single file for prompts."""
        prompts: list[PromptInfo] = []
        content = pf.content
        lang = pf.language

        if lang == Language.PYTHON:
            prompts.extend(self._scan_python(pf))
        elif lang in (Language.JSON, Language.YAML, Language.TOML):
            prompts.extend(self._scan_config(pf))
        elif lang == Language.MARKDOWN:
            prompts.extend(self._scan_markdown(pf))
        elif lang in (Language.TYPESCRIPT, Language.JAVASCRIPT):
            prompts.extend(self._scan_typescript(pf))
        else:
            # .txt, .j2, .jinja2, etc.
            if self._is_prompt_file(pf.path):
                prompts.extend(self._scan_text_file(pf))

        return prompts

    # ─── Python scanning ──────────────────────────────────────────────────────

    def _scan_python(self, pf: ParsedFile) -> list[PromptInfo]:
        prompts: list[PromptInfo] = []
        content = pf.content

        # 1. Variable assignments with prompt-like names
        for m in _RE_PY_STR_ASSIGN.finditer(content):
            name = m.group("name")
            val = m.group("value")
            if not _is_prompt_var_name(name):
                continue
            clean_val = _strip_quotes(val)
            if len(clean_val) < _MIN_PROMPT_LENGTH:
                continue
            line_no = _line_of(content, m.start())
            fn_name = self._find_function_context(pf, line_no)
            cls_name = self._find_class_context(pf, line_no)
            prompt_type = self._infer_prompt_type(name, clean_val)
            prompts.append(
                PromptInfo(
                    name=name,
                    prompt_type=prompt_type,
                    content=clean_val[:_MAX_PROMPT_LENGTH],
                    file_path=pf.path,
                    line_number=line_no,
                    function_name=fn_name,
                    class_name=cls_name,
                    model_used=None,
                    template_variables=_extract_template_variables(clean_val),
                )
            )

        # 2. messages=[{"role": "system", "content": "..."}, ...]
        for m in _RE_MESSAGES_LIST.finditer(content):
            msgs_str = m.group("msgs")
            for entry_m in _RE_MSG_ENTRY.finditer(msgs_str):
                role = entry_m.group("role")
                raw_content = entry_m.group("content")
                clean_content = _strip_quotes(raw_content)
                if len(clean_content) < _MIN_PROMPT_LENGTH:
                    continue
                line_no = _line_of(content, m.start())
                fn_name = self._find_function_context(pf, line_no)
                prompts.append(
                    PromptInfo(
                        name=f"messages.{role}",
                        prompt_type="system" if role == "system" else "user",
                        content=clean_content[:_MAX_PROMPT_LENGTH],
                        file_path=pf.path,
                        line_number=line_no,
                        function_name=fn_name,
                        class_name=None,
                        model_used=None,
                        template_variables=_extract_template_variables(clean_content),
                    )
                )

        # 3. system_prompt= keyword argument
        for m in _RE_SYSTEM_PROMPT_KW.finditer(content):
            val = _strip_quotes(m.group("value"))
            if len(val) < _MIN_PROMPT_LENGTH:
                continue
            line_no = _line_of(content, m.start())
            fn_name = self._find_function_context(pf, line_no)
            prompts.append(
                PromptInfo(
                    name="system_prompt",
                    prompt_type="system",
                    content=val[:_MAX_PROMPT_LENGTH],
                    file_path=pf.path,
                    line_number=line_no,
                    function_name=fn_name,
                    class_name=None,
                    model_used=None,
                    template_variables=_extract_template_variables(val),
                )
            )

        # 4. instructions= keyword argument
        for m in _RE_INSTRUCTIONS_KW.finditer(content):
            val = _strip_quotes(m.group("value"))
            if len(val) < _MIN_PROMPT_LENGTH:
                continue
            line_no = _line_of(content, m.start())
            fn_name = self._find_function_context(pf, line_no)
            prompts.append(
                PromptInfo(
                    name="instructions",
                    prompt_type="instruction",
                    content=val[:_MAX_PROMPT_LENGTH],
                    file_path=pf.path,
                    line_number=line_no,
                    function_name=fn_name,
                    class_name=None,
                    model_used=None,
                    template_variables=_extract_template_variables(val),
                )
            )

        # 5. backstory= (CrewAI)
        for m in _RE_BACKSTORY_KW.finditer(content):
            val = _strip_quotes(m.group("value"))
            if len(val) < _MIN_PROMPT_LENGTH:
                continue
            line_no = _line_of(content, m.start())
            prompts.append(
                PromptInfo(
                    name="backstory",
                    prompt_type="system",
                    content=val[:_MAX_PROMPT_LENGTH],
                    file_path=pf.path,
                    line_number=line_no,
                    function_name=self._find_function_context(pf, line_no),
                    class_name=None,
                    model_used=None,
                    template_variables=_extract_template_variables(val),
                )
            )

        # 6. Standalone triple-quoted strings that look like prompts
        for m in _RE_TRIPLE_QUOTE.finditer(content):
            raw = m.group("content").strip()
            if len(raw) < _MIN_PROMPT_LENGTH:
                continue
            line_no = _line_of(content, m.start())
            # Only include if near an LLM call or in a prompt-named function
            fn_name = self._find_function_context(pf, line_no)
            if fn_name and not _is_prompt_var_name(fn_name):
                # Check surrounding context
                ctx_start = max(0, m.start() - 200)
                ctx = content[ctx_start : m.end() + 200]
                if not any(kw in ctx for kw in (
                    "system", "prompt", "instruction", "message",
                    "openai", "anthropic", "litellm", "completion",
                )):
                    continue
            # Avoid duplicates with previously captured vars
            already = any(p.content[:50] == raw[:50] for p in prompts)
            if already:
                continue
            prompts.append(
                PromptInfo(
                    name=None,
                    prompt_type="template",
                    content=raw[:_MAX_PROMPT_LENGTH],
                    file_path=pf.path,
                    line_number=line_no,
                    function_name=fn_name,
                    class_name=self._find_class_context(pf, line_no),
                    model_used=None,
                    template_variables=_extract_template_variables(raw),
                )
            )

        return prompts

    # ─── TypeScript/JavaScript scanning ──────────────────────────────────────

    def _scan_typescript(self, pf: ParsedFile) -> list[PromptInfo]:
        prompts: list[PromptInfo] = []
        content = pf.content

        # Template literals and string assignments with prompt-like variable names
        ts_str_assign = re.compile(
            r"""(?:const|let|var)\s+(?P<name>[\w]+)\s*=\s*(?P<value>`[^`]{30,}`|'[^']{30,}'|"[^"]{30,}")""",
            re.MULTILINE,
        )
        for m in ts_str_assign.finditer(content):
            name = m.group("name")
            if not _is_prompt_var_name(name):
                continue
            val = m.group("value").strip("`'\"")
            if len(val) < _MIN_PROMPT_LENGTH:
                continue
            line_no = _line_of(content, m.start())
            prompts.append(
                PromptInfo(
                    name=name,
                    prompt_type=self._infer_prompt_type(name, val),
                    content=val[:_MAX_PROMPT_LENGTH],
                    file_path=pf.path,
                    line_number=line_no,
                    function_name=None,
                    class_name=None,
                    model_used=None,
                    template_variables=_extract_template_variables(val),
                )
            )

        # Template literal with ${...} variables (likely prompts)
        template_literal = re.compile(r"""`(?P<content>[^`]{50,})`""", re.DOTALL)
        for m in template_literal.finditer(content):
            raw = m.group("content")
            if "${" not in raw and len(raw) < 100:
                continue
            if not any(kw in raw.lower() for kw in (
                "you are", "your task", "system", "assistant", "instruction",
                "respond", "help me", "please", "context:", "user:",
            )):
                continue
            line_no = _line_of(content, m.start())
            already = any(p.content[:50] == raw[:50] for p in prompts)
            if already:
                continue
            prompts.append(
                PromptInfo(
                    name=None,
                    prompt_type="template",
                    content=raw[:_MAX_PROMPT_LENGTH],
                    file_path=pf.path,
                    line_number=line_no,
                    function_name=None,
                    class_name=None,
                    model_used=None,
                    template_variables=_extract_template_variables(raw),
                )
            )

        return prompts

    # ─── Config file scanning ─────────────────────────────────────────────────

    def _scan_config(self, pf: ParsedFile) -> list[PromptInfo]:
        """Scan YAML/JSON/TOML for prompt keys."""
        prompts: list[PromptInfo] = []
        content = pf.content

        # Simple regex scan for known prompt keys
        for key in _YAML_PROMPT_KEYS:
            pattern = re.compile(
                rf"""(?:^|\s){re.escape(key)}\s*[=:]\s*(?P<value>[^\n]{{20,}})""",
                re.MULTILINE | re.IGNORECASE,
            )
            for m in pattern.finditer(content):
                val = m.group("value").strip().strip("'\"")
                if len(val) < _MIN_PROMPT_LENGTH:
                    continue
                line_no = _line_of(content, m.start())
                prompts.append(
                    PromptInfo(
                        name=key,
                        prompt_type=self._infer_prompt_type(key, val),
                        content=val[:_MAX_PROMPT_LENGTH],
                        file_path=pf.path,
                        line_number=line_no,
                        function_name=None,
                        class_name=None,
                        model_used=None,
                        template_variables=_extract_template_variables(val),
                    )
                )

        return prompts

    # ─── Markdown / text file scanning ───────────────────────────────────────

    def _scan_markdown(self, pf: ParsedFile) -> list[PromptInfo]:
        """Treat markdown files that look like prompt templates as prompts."""
        content = pf.content
        if not self._is_prompt_file(pf.path):
            return []

        return [
            PromptInfo(
                name=pf.path.split("/")[-1].replace(".md", ""),
                prompt_type="template",
                content=content[:_MAX_PROMPT_LENGTH],
                file_path=pf.path,
                line_number=1,
                function_name=None,
                class_name=None,
                model_used=None,
                template_variables=_extract_template_variables(content),
            )
        ]

    def _scan_text_file(self, pf: ParsedFile) -> list[PromptInfo]:
        content = pf.content
        if len(content) < _MIN_PROMPT_LENGTH:
            return []
        return [
            PromptInfo(
                name=pf.path.split("/")[-1],
                prompt_type="template",
                content=content[:_MAX_PROMPT_LENGTH],
                file_path=pf.path,
                line_number=1,
                function_name=None,
                class_name=None,
                model_used=None,
                template_variables=_extract_template_variables(content),
            )
        ]

    # ─── Helpers ─────────────────────────────────────────────────────────────

    def _is_prompt_file(self, path: str) -> bool:
        """Return True if the file path looks like it contains prompts."""
        path_lower = path.lower()
        prompt_path_fragments = [
            "prompt", "system", "instruction", "template", "few_shot",
            "examples", "persona", "context",
        ]
        return any(frag in path_lower for frag in prompt_path_fragments)

    def _infer_prompt_type(self, name: str, content: str) -> str:
        name_lower = name.lower()
        if "system" in name_lower:
            return "system"
        if "instruction" in name_lower or "directive" in name_lower:
            return "instruction"
        if "few_shot" in name_lower or "example" in name_lower:
            return "few_shot"
        if "template" in name_lower:
            return "template"
        if content.lower().startswith("you are") or "you are a" in content.lower():
            return "system"
        return "user"

    def _find_function_context(self, pf: ParsedFile, line_no: int) -> Optional[str]:
        best: Optional[str] = None
        for func in pf.all_functions:
            if func.start_line <= line_no <= func.end_line:
                best = func.name
        return best

    def _find_class_context(self, pf: ParsedFile, line_no: int) -> Optional[str]:
        for cls in pf.classes:
            if cls.start_line <= line_no <= cls.end_line:
                return cls.name
        return None
