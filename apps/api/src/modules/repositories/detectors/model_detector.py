from __future__ import annotations

import re
from typing import Optional

from ..parsers.base import ParsedFile
from .base import BaseDetector, ModelUsage

# ─── Model catalog ────────────────────────────────────────────────────────────

MODEL_PATTERNS: dict[str, list[str]] = {
    "openai": [
        "gpt-4o-mini", "gpt-4o", "gpt-4-turbo", "gpt-4-vision",
        "gpt-4", "gpt-3.5-turbo", "gpt-3.5",
        "o1-preview", "o1-mini", "o1", "o3-mini", "o3",
        "text-embedding-3-large", "text-embedding-3-small", "text-embedding-ada-002",
        "dall-e-3", "dall-e-2", "whisper-1", "tts-1",
    ],
    "anthropic": [
        "claude-3-5-sonnet-20241022", "claude-3-5-sonnet-20240620",
        "claude-3-5-haiku-20241022", "claude-3-opus-20240229",
        "claude-3-sonnet-20240229", "claude-3-haiku-20240307",
        "claude-sonnet-4", "claude-opus-4",
        "claude-3-5-sonnet", "claude-3-opus", "claude-3-haiku",
        "claude-2.1", "claude-2.0", "claude-instant",
    ],
    "google": [
        "gemini-2.0-flash-exp", "gemini-2.0-flash",
        "gemini-1.5-pro-002", "gemini-1.5-pro", "gemini-1.5-flash-002", "gemini-1.5-flash",
        "gemini-1.0-pro", "gemini-pro", "gemini-ultra",
        "text-embedding-004", "embedding-001",
    ],
    "mistral": [
        "mistral-large-2411", "mistral-large-2407", "mistral-large",
        "mistral-medium", "mistral-small-2409", "mistral-small",
        "mistral-7b", "mixtral-8x7b", "mixtral-8x22b",
        "codestral-2405", "codestral",
    ],
    "cohere": [
        "command-r-plus", "command-r", "command",
        "embed-english-v3.0", "embed-multilingual-v3.0",
    ],
    "meta": [
        "llama-3.1-405b", "llama-3.1-70b", "llama-3.1-8b",
        "llama-3-70b", "llama-3-8b", "llama-2-70b", "llama-2-13b", "llama-2-7b",
        "llama", "code-llama",
    ],
    "local": [
        "llama", "mixtral", "qwen-2.5", "qwen-2", "qwen",
        "phi-3.5", "phi-3", "phi-2", "phi-",
        "deepseek-coder", "deepseek-v2", "deepseek",
        "yi-", "falcon-", "mpt-", "starcoder",
        "orca-", "vicuna", "alpaca",
    ],
    "azure_openai": [
        "azure/gpt-4o", "azure/gpt-4", "azure/gpt-35-turbo",
    ],
    "together": [
        "together_ai/", "togethercomputer/",
    ],
    "groq": [
        "groq/llama", "groq/mixtral", "groq/gemma",
    ],
}

# Context windows for known models
PROVIDER_CONTEXT_WINDOW: dict[str, int] = {
    "gpt-4o": 128_000,
    "gpt-4o-mini": 128_000,
    "gpt-4-turbo": 128_000,
    "gpt-4": 8_192,
    "gpt-3.5-turbo": 16_385,
    "o1-preview": 128_000,
    "o1-mini": 128_000,
    "o1": 200_000,
    "o3": 200_000,
    "claude-3-5-sonnet-20241022": 200_000,
    "claude-3-5-sonnet-20240620": 200_000,
    "claude-3-5-haiku-20241022": 200_000,
    "claude-3-opus-20240229": 200_000,
    "claude-3-sonnet-20240229": 200_000,
    "claude-3-haiku-20240307": 200_000,
    "claude-sonnet-4": 200_000,
    "claude-opus-4": 200_000,
    "gemini-2.0-flash": 1_048_576,
    "gemini-1.5-pro": 2_097_152,
    "gemini-1.5-flash": 1_048_576,
    "gemini-1.0-pro": 32_760,
    "mistral-large": 131_072,
    "mistral-medium": 32_768,
    "mistral-small": 32_768,
    "mixtral-8x7b": 32_768,
    "mixtral-8x22b": 65_536,
    "command-r-plus": 128_000,
    "command-r": 128_000,
    "llama-3.1-405b": 128_000,
    "llama-3.1-70b": 128_000,
    "llama-3.1-8b": 128_000,
}

# Patterns that indicate usage type
_EMBEDDING_INDICATORS = ["embedding", "embed", "encode", "vectorize"]
_VISION_INDICATORS = ["vision", "image", "dall-e", "gpt-4-vision"]
_COMPLETION_INDICATORS = ["completion", "complete", "generate"]

# Env var patterns that contain model names
_RE_ENV_MODEL = re.compile(
    r"""(?:MODEL|LLM|AI_MODEL|OPENAI_MODEL|ANTHROPIC_MODEL|CLAUDE_MODEL|GPT_MODEL)\s*[=:]\s*['"]?(?P<model>[\w.-]+)['"]?""",
    re.MULTILINE | re.IGNORECASE,
)

# Config file key patterns
_RE_CONFIG_MODEL = re.compile(
    r"""(?:model|llm|model_name|model_id)\s*[=:]\s*['"]?(?P<model>[\w./-]+)['"]?""",
    re.MULTILINE | re.IGNORECASE,
)

# Constructor argument: model="gpt-4o"
_RE_CONSTRUCTOR_MODEL = re.compile(
    r"""model\s*=\s*['"](?P<model>[^'"]+)['"]""", re.MULTILINE
)

# Inline string literal that looks like a model name
_RE_LITERAL_MODEL = re.compile(
    r"""['"](?P<model>(?:gpt|claude|gemini|mistral|llama|phi|qwen|mixtral|command|embed)[^'"]{2,50})['"]""",
    re.MULTILINE,
)


def _get_context_window(model: str) -> Optional[int]:
    """Look up context window size for a model identifier."""
    # Exact match first
    if model in PROVIDER_CONTEXT_WINDOW:
        return PROVIDER_CONTEXT_WINDOW[model]
    # Prefix match
    for key, size in PROVIDER_CONTEXT_WINDOW.items():
        if model.startswith(key) or key.startswith(model):
            return size
    return None


def _infer_provider(model: str) -> str:
    """Infer provider from model identifier."""
    model_lower = model.lower()
    for provider, models in MODEL_PATTERNS.items():
        for m in models:
            if m.lower() in model_lower or model_lower.startswith(m.lower()):
                return provider
    if "gpt" in model_lower or "o1" in model_lower or "o3" in model_lower:
        return "openai"
    if "claude" in model_lower:
        return "anthropic"
    if "gemini" in model_lower:
        return "google"
    if "mistral" in model_lower or "mixtral" in model_lower:
        return "mistral"
    if "llama" in model_lower:
        return "meta"
    return "unknown"


def _infer_usage_type(context: str, model: str) -> str:
    """Infer usage type from surrounding context."""
    ctx_lower = context.lower()
    model_lower = model.lower()
    if any(ind in ctx_lower for ind in _EMBEDDING_INDICATORS) or any(
        ind in model_lower for ind in _EMBEDDING_INDICATORS
    ):
        return "embedding"
    if any(ind in ctx_lower for ind in _VISION_INDICATORS) or any(
        ind in model_lower for ind in _VISION_INDICATORS
    ):
        return "vision"
    if "image" in model_lower:
        return "image_generation"
    return "chat"


class ModelDetector(BaseDetector):
    """
    Scans all files for model identifier strings and usage patterns.
    """

    framework_name = "model_detector"

    def can_detect(self, parsed_files: list[ParsedFile]) -> bool:
        return True  # Always run

    def detect_agents(self, parsed_files: list[ParsedFile]) -> list:
        return []  # Not applicable

    def detect_tools(self, parsed_files: list[ParsedFile]) -> list:
        return []  # Not applicable

    def detect_models(self, parsed_files: list[ParsedFile]) -> list[ModelUsage]:
        """Main entry point: scan all files for model usage."""
        usages: list[ModelUsage] = []
        seen: set[tuple[str, str, int | None]] = set()

        for pf in parsed_files:
            file_usages = self._scan_file(pf)
            for u in file_usages:
                key = (u.model_identifier, u.file_path, u.line_number)
                if key not in seen:
                    seen.add(key)
                    usages.append(u)

        return usages

    def _scan_file(self, pf: ParsedFile) -> list[ModelUsage]:
        usages: list[ModelUsage] = []
        content = pf.content
        lines = content.splitlines()

        # 1. Constructor argument: model="..."
        for m in _RE_CONSTRUCTOR_MODEL.finditer(content):
            model_id = m.group("model")
            if not self._is_valid_model(model_id):
                continue
            line_no = content[: m.start()].count("\n") + 1
            context = self._get_context(lines, line_no)
            fn_name = self._find_function_context(pf, line_no)
            usages.append(
                ModelUsage(
                    model_identifier=model_id,
                    provider=_infer_provider(model_id),
                    context_window=_get_context_window(model_id),
                    usage_type=_infer_usage_type(context, model_id),
                    file_path=pf.path,
                    line_number=line_no,
                    function_name=fn_name,
                )
            )

        # 2. Literal string matches for known model names
        for m in _RE_LITERAL_MODEL.finditer(content):
            model_id = m.group("model")
            if not self._is_valid_model(model_id):
                continue
            line_no = content[: m.start()].count("\n") + 1
            # Skip if already captured by constructor scan
            if any(u.line_number == line_no and u.model_identifier == model_id for u in usages):
                continue
            context = self._get_context(lines, line_no)
            fn_name = self._find_function_context(pf, line_no)
            usages.append(
                ModelUsage(
                    model_identifier=model_id,
                    provider=_infer_provider(model_id),
                    context_window=_get_context_window(model_id),
                    usage_type=_infer_usage_type(context, model_id),
                    file_path=pf.path,
                    line_number=line_no,
                    function_name=fn_name,
                )
            )

        # 3. Environment variable patterns
        for m in _RE_ENV_MODEL.finditer(content):
            model_id = m.group("model")
            if self._is_valid_model(model_id):
                line_no = content[: m.start()].count("\n") + 1
                usages.append(
                    ModelUsage(
                        model_identifier=model_id,
                        provider=_infer_provider(model_id),
                        context_window=_get_context_window(model_id),
                        usage_type="chat",
                        file_path=pf.path,
                        line_number=line_no,
                        function_name=None,
                    )
                )

        return usages

    def _is_valid_model(self, model_id: str) -> bool:
        """Filter out non-model strings."""
        if len(model_id) < 3 or len(model_id) > 80:
            return False
        # Must contain at least one known model fragment
        model_lower = model_id.lower()
        KNOWN_FRAGMENTS = [
            "gpt", "claude", "gemini", "mistral", "llama", "mixtral",
            "command", "embed", "phi-", "qwen", "deepseek", "o1", "o3",
            "whisper", "dall-e", "codestral", "yi-",
        ]
        return any(frag in model_lower for frag in KNOWN_FRAGMENTS)

    def _get_context(self, lines: list[str], line_no: int, radius: int = 2) -> str:
        """Get a few lines of context around the given line."""
        start = max(0, line_no - radius - 1)
        end = min(len(lines), line_no + radius)
        return " ".join(lines[start:end])

    def _find_function_context(self, pf: ParsedFile, line_no: int) -> Optional[str]:
        """Find the containing function name for a given line."""
        best: Optional[str] = None
        for func in pf.all_functions:
            if func.start_line <= line_no <= func.end_line:
                best = func.qualified_name
        return best
