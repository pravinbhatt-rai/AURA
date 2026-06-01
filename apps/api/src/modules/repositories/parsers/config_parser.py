from __future__ import annotations

import json
import sys
from typing import Any

from .base import BaseParser, Language, ParsedFile

# tomllib is stdlib in Python 3.11+
if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomllib  # type: ignore[no-redef]
    except ImportError:
        try:
            import tomli as tomllib  # type: ignore[no-redef]
        except ImportError:
            tomllib = None  # type: ignore[assignment]

try:
    import yaml  # type: ignore[import]
    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False


def _empty_parsed(
    path: str, language: Language, content: str, error: str | None = None
) -> ParsedFile:
    from .base import ParsedFile as PF  # local import to avoid circular at module load
    return ParsedFile(
        path=path,
        language=language,
        content=content,
        content_hash=BaseParser()._compute_hash(content),
        line_count=len(content.splitlines()),
        size_bytes=len(content.encode()),
        functions=[],
        classes=[],
        imports=[],
        exports=[],
        error=error,
    )


class JSONParser(BaseParser):
    supported_extensions = {".json"}
    language = Language.JSON

    def parse(self, path: str, content: str) -> ParsedFile:
        error: str | None = None
        parsed_data: Any = None

        try:
            parsed_data = json.loads(content)
        except json.JSONDecodeError as e:
            error = f"JSONDecodeError: {e}"

        result = _empty_parsed(path, Language.JSON, content, error)

        # Extract top-level keys as pseudo-exports (useful for config files)
        if isinstance(parsed_data, dict):
            result.exports = list(parsed_data.keys())

        return result


class YAMLParser(BaseParser):
    supported_extensions = {".yaml", ".yml"}
    language = Language.YAML

    def parse(self, path: str, content: str) -> ParsedFile:
        if not _YAML_AVAILABLE:
            return _empty_parsed(
                path, Language.YAML, content, "PyYAML not installed; install pyyaml"
            )

        error: str | None = None
        parsed_data: Any = None

        try:
            parsed_data = yaml.safe_load(content)
        except yaml.YAMLError as e:
            error = f"YAMLError: {e}"

        result = _empty_parsed(path, Language.YAML, content, error)

        # Extract top-level keys as pseudo-exports
        if isinstance(parsed_data, dict):
            result.exports = list(parsed_data.keys())

        return result


class TOMLParser(BaseParser):
    supported_extensions = {".toml"}
    language = Language.TOML

    def parse(self, path: str, content: str) -> ParsedFile:
        if tomllib is None:
            return _empty_parsed(
                path,
                Language.TOML,
                content,
                "tomllib/tomli not available; install tomli on Python < 3.11",
            )

        error: str | None = None
        parsed_data: Any = None

        try:
            parsed_data = tomllib.loads(content)
        except Exception as e:  # noqa: BLE001
            error = f"TOMLError: {e}"

        result = _empty_parsed(path, Language.TOML, content, error)

        # Extract top-level keys as pseudo-exports
        if isinstance(parsed_data, dict):
            result.exports = list(parsed_data.keys())

        return result
