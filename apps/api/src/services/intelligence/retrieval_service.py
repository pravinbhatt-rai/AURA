from __future__ import annotations

import structlog
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.repositories.repository_repository import RepositoryRepository

logger = structlog.get_logger(__name__)
_settings = get_settings()


class RetrievalService:
    """
    Semantic retrieval using Qdrant vector search.
    Degrades gracefully when Qdrant or OpenAI is unavailable.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo_repo = RepositoryRepository(session)
        self._provider = None
        self._store = None

    async def query(
        self,
        repository_id: UUID,
        query: str,
        max_results: int = 5,
        include_types: list[str] | None = None,
    ) -> list[dict]:
        provider = await self._get_provider()
        store = await self._get_store()

        if provider is None or store is None:
            return await self._fallback_search(repository_id, query, max_results)

        try:
            vector = await provider.embed_single(query)
            raw = await store.search(
                query_vector=vector,
                repository_id=str(repository_id),
                limit=max_results,
                chunk_types=include_types,
            )
            return [
                {
                    "chunk_type": r.get("chunk_type"),
                    "source_id": r.get("source_id"),
                    "content": r.get("content_preview", ""),
                    "similarity_score": r.get("score", 0.0),
                    "metadata": r.get("metadata", {}),
                }
                for r in raw
            ]
        except Exception as exc:
            logger.warning("Semantic search failed, using fallback", error=str(exc))
            return await self._fallback_search(repository_id, query, max_results)

    async def _fallback_search(
        self, repository_id: UUID, query: str, max_results: int
    ) -> list[dict]:
        """Keyword-based fallback when embeddings aren't available."""
        terms = query.lower().split()
        results = []

        prompts = await self.repo_repo.get_prompts(repository_id, skip=0, limit=50)
        for prompt in prompts:
            text = (prompt.content or "").lower()
            if any(t in text for t in terms):
                results.append({
                    "chunk_type": "prompt",
                    "source_id": str(prompt.id),
                    "content": prompt.content[:500],
                    "similarity_score": 0.5,
                    "metadata": {"prompt_type": prompt.prompt_type},
                })
                if len(results) >= max_results:
                    break

        return results[:max_results]

    async def _get_provider(self):
        if self._provider is None:
            api_key = getattr(_settings, "OPENAI_API_KEY", "")
            if not api_key:
                return None
            try:
                from src.modules.repositories.embeddings.openai_provider import OpenAIEmbeddingProvider
                self._provider = OpenAIEmbeddingProvider(api_key=api_key)
            except Exception:
                return None
        return self._provider

    async def _get_store(self):
        if self._store is None:
            try:
                from src.modules.repositories.embeddings.qdrant_store import QdrantVectorStore
                self._store = QdrantVectorStore(
                    host=getattr(_settings, "QDRANT_HOST", "localhost"),
                    port=getattr(_settings, "QDRANT_PORT", 6333),
                )
                ok = await self._store.health_check()
                if not ok:
                    self._store = None
            except Exception:
                self._store = None
        return self._store
