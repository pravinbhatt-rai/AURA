from __future__ import annotations

from .base import BaseParser, ClassInfo, CodeEntity, FunctionInfo, ImportInfo, Language, ParsedFile
from .config_parser import JSONParser, TOMLParser, YAMLParser
from .python_parser import PythonParser
from .typescript_parser import TypeScriptParser

# Convenience alias for a "ConfigParser" group
ConfigParser = (JSONParser, YAMLParser, TOMLParser)

__all__ = [
    "BaseParser",
    "ParsedFile",
    "FunctionInfo",
    "ClassInfo",
    "ImportInfo",
    "CodeEntity",
    "Language",
    "PythonParser",
    "TypeScriptParser",
    "JSONParser",
    "YAMLParser",
    "TOMLParser",
    "ConfigParser",
]
