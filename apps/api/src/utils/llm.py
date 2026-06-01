"""
LLM utility — thin wrapper that works with both Ollama (local) and OpenAI (cloud).

Usage:
    from src.utils.llm import call_llm
    response = await call_llm("Summarize this code: ...", model="qwen2.5:3b")

Config via .env:
    # Ollama (local, free):
    OPENAI_API_KEY=ollama
    OPENAI_BASE_URL=http://localhost:11434/v1
    OLLAMA_DEFAULT_MODEL=qwen2.5:3b

    # OpenAI (cloud):
    OPENAI_API_KEY=sk-...
    OPENAI_BASE_URL=   (empty = use official OpenAI)
"""
from __future__ import annotations

import structlog
from typing import Optional

logger = structlog.get_logger(__name__)


async def call_llm(
    prompt: str,
    model: Optional[str] = None,
    system_prompt: Optional[str] = None,
    max_tokens: int = 1024,
    temperature: float = 0.3,
) -> str:
    """
    Call an LLM (Ollama or OpenAI) and return the text response.
    Returns empty string on failure — callers fall back to template-based output.
    """
    from src.core.config import get_settings
    settings = get_settings()

    if not settings.ENABLE_LLM_SUMMARIES:
        return ""

    api_key = settings.OPENAI_API_KEY
    if not api_key or api_key == "":
        logger.debug("LLM call skipped — OPENAI_API_KEY not set")
        return ""

    resolved_model = model or settings.OLLAMA_DEFAULT_MODEL
    base_url = settings.OPENAI_BASE_URL or None  # None = use OpenAI default

    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
        )

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = await client.chat.completions.create(
            model=resolved_model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return response.choices[0].message.content or ""

    except Exception as exc:
        logger.warning("LLM call failed, using fallback", model=resolved_model, error=str(exc))
        return ""


def _ollama_host(base_url: Optional[str] = None) -> str:
    """Derive the Ollama host URL from a base_url override or env settings."""
    if base_url:
        # Strip /v1 suffix if present to get the root host
        return base_url.rstrip("/").removesuffix("/v1")
    from src.core.config import get_settings
    settings = get_settings()
    env_url = (settings.OPENAI_BASE_URL or "http://localhost:11434/v1").rstrip("/")
    return env_url.removesuffix("/v1")


async def is_ollama_running(base_url: Optional[str] = None) -> bool:
    """Check if Ollama is reachable."""
    import httpx
    host = _ollama_host(base_url)
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{host}/api/tags")
            return r.status_code == 200
    except Exception:
        return False


async def list_ollama_models(base_url: Optional[str] = None) -> list[str]:
    """Return list of locally available Ollama models."""
    import httpx
    host = _ollama_host(base_url)
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{host}/api/tags")
            if r.status_code == 200:
                data = r.json()
                return [m["name"] for m in data.get("models", [])]
    except Exception:
        pass
    return []
