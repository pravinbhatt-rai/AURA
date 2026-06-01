"""
Local Model Client
------------------
OpenAI-compatible client for Ollama (local LLM).
Drop-in replacement for cloud models — just change the base_url.

Current: Ollama at localhost:11434
Future:  GPT-4, Claude, GitHub Copilot — just change OPENAI_API_KEY + base_url
"""
from __future__ import annotations

import structlog
from typing import Optional

logger = structlog.get_logger(__name__)

DEFAULT_SYSTEM_PROMPT = """You are Aura Copilot, an expert AI engineer embedded in the Aura platform.

You answer questions about AI agent repositories based on REAL data gathered from the codebase — repository structure, analysis findings, evaluation scores, and optimization results.

Rules:
- Always ground answers in the provided evidence and context
- Cite specific findings, files, or metrics when they exist
- Be concise and actionable — not generic
- If you lack specific data, say so clearly rather than guessing
- Format answers clearly with bullet points for lists
- Never fabricate code examples or metrics not present in the context"""


class LocalModelClient:
    """
    Wraps Ollama (and any OpenAI-compatible API).
    Designed to be swapped for cloud models via config.
    """

    def __init__(
        self,
        model: str = "qwen2.5:3b",
        base_url: str = "http://localhost:11434/v1",
        api_key: str = "ollama",
        timeout: float = 60.0,
    ) -> None:
        self.model = model
        self.base_url = base_url
        self.api_key = api_key
        self.timeout = timeout
        self._client = None

    @classmethod
    def from_settings(cls) -> "LocalModelClient":
        from src.core.config import get_settings
        settings = get_settings()
        return cls(
            model=getattr(settings, "OLLAMA_DEFAULT_MODEL", "qwen2.5:3b"),
            base_url=getattr(settings, "OPENAI_BASE_URL", "http://localhost:11434/v1") or "http://localhost:11434/v1",
            api_key=getattr(settings, "OPENAI_API_KEY", "ollama") or "ollama",
        )

    async def complete(
        self,
        user_message: str,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        temperature: float = 0.3,
        max_tokens: int = 1500,
    ) -> tuple[str, int]:
        """
        Call the LLM and return (response_text, tokens_used).
        Falls back to a structured non-LLM response if model unavailable.
        """
        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)
            response = await client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            text = response.choices[0].message.content or ""
            tokens = response.usage.total_tokens if response.usage else 0
            return text, tokens
        except Exception as exc:
            logger.warning("LLM call failed, using structured fallback", model=self.model, error=str(exc)[:100])
            return self._structured_fallback(user_message), 0

    def _structured_fallback(self, user_message: str) -> str:
        """Returns a structured answer when LLM is unavailable."""
        return (
            "I'm currently running in offline mode (local LLM unavailable). "
            "Here's what I found in the repository data:\n\n"
            "Please start Ollama (`ollama serve`) and pull a model "
            "(`ollama pull qwen2.5:3b`) to get intelligent answers."
        )

    async def is_available(self) -> bool:
        """Check if the LLM backend is reachable."""
        try:
            import httpx
            async with httpx.AsyncClient(timeout=3.0) as c:
                r = await c.get("http://localhost:11434/api/tags")
                return r.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[str]:
        """List available local models."""
        try:
            import httpx
            async with httpx.AsyncClient(timeout=5.0) as c:
                r = await c.get("http://localhost:11434/api/tags")
                if r.status_code == 200:
                    return [m["name"] for m in r.json().get("models", [])]
        except Exception:
            pass
        return []
