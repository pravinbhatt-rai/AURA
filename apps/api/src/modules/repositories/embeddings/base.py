from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from uuid import UUID


class ChunkType(str, Enum):
    FILE = "file"
    FUNCTION = "function"
    CLASS = "class"
    PROMPT = "prompt"
    SUMMARY = "summary"
    DOCUMENTATION = "documentation"


@dataclass
class Chunk:
    """A unit of text to be embedded."""

    chunk_id: str          # unique identifier for this chunk
    chunk_type: ChunkType
    content: str           # the text to embed
    content_hash: str      # SHA-256 of content
    repository_id: str     # UUID as string
    source_id: str         # UUID of the source record (file, function, etc.)
    metadata: dict = field(default_factory=dict)
    # metadata may include: file_path, function_name, class_name, language, etc.

    @property
    def is_empty(self) -> bool:
        return len(self.content.strip()) < 10


@dataclass
class EmbeddingResult:
    chunk_id: str
    vector: list[float]
    model: str
    token_count: int


class EmbeddingProvider:
    """Abstract base for embedding providers."""

    model: str = "unknown"
    dimensions: int = 1536
    max_batch_size: int = 100
    max_tokens_per_chunk: int = 8191

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    async def embed_single(self, text: str) -> list[float]:
        results = await self.embed_batch([text])
        return results[0]

    def estimate_tokens(self, text: str) -> int:
        """Rough token estimate: ~4 chars per token."""
        return len(text) // 4

    def truncate_to_fit(self, text: str) -> str:
        """Truncate text to fit within token limit."""
        max_chars = self.max_tokens_per_chunk * 4
        if len(text) <= max_chars:
            return text
        return text[:max_chars] + "\n... [truncated]"
