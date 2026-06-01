from __future__ import annotations

import asyncio
import structlog
from openai import AsyncOpenAI, RateLimitError, APIConnectionError, APIStatusError

from .base import EmbeddingProvider

logger = structlog.get_logger(__name__)


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """
    OpenAI text-embedding-3-small (1536 dims, 8191 token limit).
    Supports batching with rate limit handling.
    """

    model = "text-embedding-3-small"
    dimensions = 1536
    max_batch_size = 100
    max_tokens_per_chunk = 8191

    def __init__(self, api_key: str, model: str | None = None) -> None:
        if not api_key:
            logger.warning(
                "OpenAI API key is empty — embedding generation will be skipped"
            )
            self._client: AsyncOpenAI | None = None
        else:
            self._client = AsyncOpenAI(api_key=api_key)
        if model:
            self.model = model

    # ── Public interface ──────────────────────────────────────────────────────

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """
        Embed a batch of texts.
        Handles rate limits with exponential backoff.
        Returns empty list if the client is not configured.
        """
        if not texts:
            return []

        if self._client is None:
            logger.warning(
                "Skipping embedding — OpenAI client not initialised (no API key)"
            )
            return [[] for _ in texts]

        # Truncate all texts to the model limit
        truncated = [self.truncate_to_fit(t) for t in texts]

        results: list[list[float]] = []
        for i in range(0, len(truncated), self.max_batch_size):
            batch = truncated[i : i + self.max_batch_size]
            batch_vectors = await self._embed_with_retry(batch)
            results.extend(batch_vectors)

        return results

    async def get_embedding_dimensions(self) -> int:
        """Verify model dimensions by embedding a test string."""
        if self._client is None:
            return self.dimensions
        try:
            vectors = await self.embed_batch(["dimension check"])
            if vectors and vectors[0]:
                self.dimensions = len(vectors[0])
        except Exception as exc:
            logger.warning(
                "Could not verify embedding dimensions",
                error=str(exc),
            )
        return self.dimensions

    # ── Private helpers ───────────────────────────────────────────────────────

    async def _embed_with_retry(
        self,
        texts: list[str],
        max_retries: int = 3,
    ) -> list[list[float]]:
        """
        Embed with exponential backoff on rate limit and transient errors.
        Returns zero vectors on persistent failure so the pipeline can continue.
        """
        last_exc: Exception | None = None
        for attempt in range(max_retries):
            try:
                assert self._client is not None
                response = await self._client.embeddings.create(
                    model=self.model,
                    input=texts,
                )
                # Sort by index to ensure order matches input
                data_sorted = sorted(response.data, key=lambda d: d.index)
                return [item.embedding for item in data_sorted]

            except RateLimitError as exc:
                wait = 2 ** attempt * 5  # 5s, 10s, 20s
                logger.warning(
                    "OpenAI rate limit hit — retrying",
                    attempt=attempt + 1,
                    wait_seconds=wait,
                )
                last_exc = exc
                await asyncio.sleep(wait)

            except APIConnectionError as exc:
                wait = 2 ** attempt * 2  # 2s, 4s, 8s
                logger.warning(
                    "OpenAI connection error — retrying",
                    attempt=attempt + 1,
                    wait_seconds=wait,
                    error=str(exc),
                )
                last_exc = exc
                await asyncio.sleep(wait)

            except APIStatusError as exc:
                if exc.status_code in (500, 502, 503, 529):
                    wait = 2 ** attempt * 3  # transient server errors
                    logger.warning(
                        "OpenAI transient server error — retrying",
                        attempt=attempt + 1,
                        status_code=exc.status_code,
                        wait_seconds=wait,
                    )
                    last_exc = exc
                    await asyncio.sleep(wait)
                else:
                    logger.error(
                        "OpenAI API error — not retrying",
                        status_code=exc.status_code,
                        error=str(exc),
                    )
                    raise

            except Exception as exc:
                logger.error(
                    "Unexpected error during embedding",
                    error=str(exc),
                )
                raise

        logger.error(
            "Max retries exceeded for embedding batch",
            batch_size=len(texts),
            last_error=str(last_exc),
        )
        # Return zero vectors so the caller can decide how to handle
        return [[0.0] * self.dimensions for _ in texts]
