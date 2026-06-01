from __future__ import annotations

import hashlib
from uuid import UUID

from .base import Chunk, ChunkType


class RepositoryChunker:
    """
    Creates embedding chunks from repository artifacts.

    Strategy:
    - Files: embed first 8000 chars + structural summary
    - Functions: embed signature + docstring + body (truncated)
    - Classes: embed class signature + docstring + method list
    - Prompts: embed full content (usually short)
    - Summaries: embed full content
    """

    def __init__(self, max_chunk_chars: int = 6000) -> None:
        self.max_chunk_chars = max_chunk_chars

    # ── Public API ────────────────────────────────────────────────────────────

    def chunk_file(self, repository_id: UUID, file_record: dict) -> list[Chunk]:
        """
        Create chunk(s) for a file.

        file_record expected keys: id, path, language, content_preview,
        line_count, size_bytes, file_type, is_entry_point.
        """
        file_id = str(file_record.get("id", ""))
        path = file_record.get("path", "")
        language = file_record.get("language", "unknown")
        content_preview = file_record.get("content_preview") or ""
        line_count = file_record.get("line_count", 0)
        size_bytes = file_record.get("size_bytes", 0)
        file_type = file_record.get("file_type", "")
        is_entry_point = file_record.get("is_entry_point", False)

        # Build a structural header so the embedding captures file identity
        header_parts = [f"File: {path}"]
        if language and language != "unknown":
            header_parts.append(f"Language: {language}")
        if file_type:
            header_parts.append(f"Type: {file_type}")
        if is_entry_point:
            header_parts.append("Entry point: yes")
        header_parts.append(f"Lines: {line_count} | Size: {size_bytes} bytes")
        header = "\n".join(header_parts)

        # Truncate preview so the whole chunk stays within limits
        max_preview = self.max_chunk_chars - len(header) - 4
        if max_preview > 0 and content_preview:
            preview = content_preview[:max_preview]
        else:
            preview = ""

        content = self._build_content(header, preview)
        content_hash = file_record.get("content_hash") or self._hash(content)

        return [
            Chunk(
                chunk_id=self._chunk_id(repository_id, ChunkType.FILE, file_id),
                chunk_type=ChunkType.FILE,
                content=content,
                content_hash=content_hash,
                repository_id=str(repository_id),
                source_id=file_id,
                metadata={
                    "file_path": path,
                    "language": language,
                    "file_type": file_type,
                    "line_count": line_count,
                    "size_bytes": size_bytes,
                    "is_entry_point": is_entry_point,
                },
            )
        ]

    def chunk_function(
        self, repository_id: UUID, func_record: dict, file_path: str
    ) -> Chunk:
        """
        Create chunk for a function.

        func_record expected keys: id, name, qualified_name, signature,
        docstring, language, is_async, is_method, parent_class, decorators,
        parameters, return_type, start_line, end_line, content_hash.
        """
        func_id = str(func_record.get("id", ""))
        name = func_record.get("qualified_name") or func_record.get("name", "")
        language = func_record.get("language", "unknown")
        signature = func_record.get("signature") or ""
        docstring = func_record.get("docstring") or ""
        is_async = func_record.get("is_async", False)
        is_method = func_record.get("is_method", False)
        parent_class = func_record.get("parent_class") or ""
        decorators: list = func_record.get("decorators") or []
        parameters: list = func_record.get("parameters") or []
        return_type = func_record.get("return_type") or ""
        start_line = func_record.get("start_line", 0)
        end_line = func_record.get("end_line", 0)

        # Build rich textual representation
        kind = "async method" if (is_async and is_method) else \
               "async function" if is_async else \
               "method" if is_method else "function"

        header = f"{language} {kind}: {name}"
        if parent_class:
            header += f" (class: {parent_class})"
        header += f"\nFile: {file_path} (lines {start_line}-{end_line})"

        decorator_text = ""
        if decorators:
            decorator_text = "Decorators: " + ", ".join(
                str(d) for d in decorators
            )

        param_text = ""
        if parameters:
            param_text = "Parameters: " + ", ".join(
                p if isinstance(p, str) else str(p) for p in parameters
            )

        return_text = f"Returns: {return_type}" if return_type else ""

        signature_block = signature if signature else ""

        # Build content keeping within char limit
        parts = [header]
        if decorator_text:
            parts.append(decorator_text)
        if param_text:
            parts.append(param_text)
        if return_text:
            parts.append(return_text)
        if signature_block:
            parts.append(f"Signature:\n{signature_block}")
        if docstring:
            remaining = self.max_chunk_chars - sum(len(p) for p in parts)
            if remaining > 40:
                parts.append(f"Docstring:\n{docstring[:remaining]}")

        content = self._build_content(*parts)
        content_hash = func_record.get("content_hash") or self._hash(content)

        return Chunk(
            chunk_id=self._chunk_id(repository_id, ChunkType.FUNCTION, func_id),
            chunk_type=ChunkType.FUNCTION,
            content=content,
            content_hash=content_hash,
            repository_id=str(repository_id),
            source_id=func_id,
            metadata={
                "file_path": file_path,
                "function_name": name,
                "language": language,
                "is_async": is_async,
                "is_method": is_method,
                "parent_class": parent_class,
                "start_line": start_line,
                "end_line": end_line,
            },
        )

    def chunk_class(
        self, repository_id: UUID, class_record: dict, file_path: str
    ) -> Chunk:
        """
        Create chunk for a class.

        class_record expected keys: id, name, qualified_name, docstring,
        language, base_classes, decorators, method_count, start_line,
        end_line, content_hash.
        """
        class_id = str(class_record.get("id", ""))
        name = class_record.get("qualified_name") or class_record.get("name", "")
        language = class_record.get("language", "unknown")
        docstring = class_record.get("docstring") or ""
        base_classes: list = class_record.get("base_classes") or []
        decorators: list = class_record.get("decorators") or []
        method_count = class_record.get("method_count", 0)
        start_line = class_record.get("start_line", 0)
        end_line = class_record.get("end_line", 0)

        header = f"{language} class: {name}"
        header += f"\nFile: {file_path} (lines {start_line}-{end_line})"

        base_text = ""
        if base_classes:
            base_text = "Inherits from: " + ", ".join(
                b if isinstance(b, str) else str(b) for b in base_classes
            )

        decorator_text = ""
        if decorators:
            decorator_text = "Decorators: " + ", ".join(
                str(d) for d in decorators
            )

        method_text = f"Methods: {method_count}"

        parts = [header]
        if base_text:
            parts.append(base_text)
        if decorator_text:
            parts.append(decorator_text)
        parts.append(method_text)
        if docstring:
            remaining = self.max_chunk_chars - sum(len(p) for p in parts)
            if remaining > 40:
                parts.append(f"Docstring:\n{docstring[:remaining]}")

        content = self._build_content(*parts)
        content_hash = class_record.get("content_hash") or self._hash(content)

        return Chunk(
            chunk_id=self._chunk_id(repository_id, ChunkType.CLASS, class_id),
            chunk_type=ChunkType.CLASS,
            content=content,
            content_hash=content_hash,
            repository_id=str(repository_id),
            source_id=class_id,
            metadata={
                "file_path": file_path,
                "class_name": name,
                "language": language,
                "base_classes": base_classes,
                "method_count": method_count,
                "start_line": start_line,
                "end_line": end_line,
            },
        )

    def chunk_prompt(self, repository_id: UUID, prompt_record: dict) -> Chunk:
        """
        Create chunk for a prompt.

        prompt_record expected keys: id, name, prompt_type, content,
        content_hash, function_name, class_name, model_used,
        template_variables, line_number.
        """
        prompt_id = str(prompt_record.get("id", ""))
        name = prompt_record.get("name") or ""
        prompt_type = prompt_record.get("prompt_type", "unknown")
        raw_content = prompt_record.get("content") or ""
        function_name = prompt_record.get("function_name") or ""
        class_name = prompt_record.get("class_name") or ""
        model_used = prompt_record.get("model_used") or ""
        template_vars: list = prompt_record.get("template_variables") or []
        line_number = prompt_record.get("line_number")

        header_parts = [f"Prompt ({prompt_type})"]
        if name:
            header_parts.append(f"Name: {name}")
        if function_name:
            header_parts.append(f"Function: {function_name}")
        if class_name:
            header_parts.append(f"Class: {class_name}")
        if model_used:
            header_parts.append(f"Model: {model_used}")
        if line_number is not None:
            header_parts.append(f"Line: {line_number}")
        if template_vars:
            header_parts.append(
                "Variables: " + ", ".join(
                    v if isinstance(v, str) else str(v) for v in template_vars
                )
            )
        header = "\n".join(header_parts)

        # Prompts are usually short; truncate if oversized
        truncated = raw_content[: self.max_chunk_chars]

        content = self._build_content(header, truncated)
        content_hash = prompt_record.get("content_hash") or self._hash(content)

        return Chunk(
            chunk_id=self._chunk_id(repository_id, ChunkType.PROMPT, prompt_id),
            chunk_type=ChunkType.PROMPT,
            content=content,
            content_hash=content_hash,
            repository_id=str(repository_id),
            source_id=prompt_id,
            metadata={
                "prompt_type": prompt_type,
                "prompt_name": name,
                "function_name": function_name,
                "class_name": class_name,
                "model_used": model_used,
                "template_variables": template_vars,
            },
        )

    def chunk_summary(self, repository_id: UUID, summary_record: dict) -> Chunk:
        """
        Create chunk for an architecture summary.

        summary_record expected keys: id, summary_type, title, content,
        scope, generated_by, model_used.
        """
        summary_id = str(summary_record.get("id", ""))
        summary_type = summary_record.get("summary_type", "unknown")
        title = summary_record.get("title") or ""
        raw_content = summary_record.get("content") or ""
        scope = summary_record.get("scope") or ""
        generated_by = summary_record.get("generated_by") or ""
        model_used = summary_record.get("model_used") or ""

        header_parts = [f"Summary ({summary_type}): {title}"]
        if scope:
            header_parts.append(f"Scope: {scope}")
        if generated_by:
            header_parts.append(f"Generated by: {generated_by}")
        if model_used:
            header_parts.append(f"Model: {model_used}")
        header = "\n".join(header_parts)

        truncated = raw_content[: self.max_chunk_chars]
        content = self._build_content(header, truncated)

        return Chunk(
            chunk_id=self._chunk_id(repository_id, ChunkType.SUMMARY, summary_id),
            chunk_type=ChunkType.SUMMARY,
            content=content,
            content_hash=self._hash(content),
            repository_id=str(repository_id),
            source_id=summary_id,
            metadata={
                "summary_type": summary_type,
                "title": title,
                "scope": scope,
                "generated_by": generated_by,
            },
        )

    # ── Private helpers ───────────────────────────────────────────────────────

    def _build_content(self, *parts: str) -> str:
        """Join parts with newlines, skip empty."""
        return "\n\n".join(p for p in parts if p and p.strip())

    def _hash(self, content: str) -> str:
        return hashlib.sha256(content.encode()).hexdigest()

    def _chunk_id(
        self, repository_id: UUID, chunk_type: ChunkType, source_id: str
    ) -> str:
        return f"{repository_id}:{chunk_type.value}:{source_id}"
