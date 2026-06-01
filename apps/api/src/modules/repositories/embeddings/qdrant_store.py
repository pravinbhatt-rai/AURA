from __future__ import annotations

import structlog
from uuid import UUID, uuid5, NAMESPACE_DNS

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchAny,
    MatchValue,
    PointStruct,
    ScoredPoint,
    VectorParams,
)

from .base import Chunk

logger = structlog.get_logger(__name__)

COLLECTION_NAME = "repository_chunks"


class QdrantVectorStore:
    """
    Qdrant vector store for repository embeddings.

    Collection: repository_chunks
    Vector: text-embedding-3-small (1536 dims, cosine distance)

    Payload schema per point:
    {
      repository_id:   str (UUID),
      chunk_type:      str,
      source_id:       str,
      content_hash:    str,
      metadata:        dict,
      content_preview: str (first 500 chars),
    }
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6333,
        api_key: str | None = None,
    ) -> None:
        self._client: AsyncQdrantClient | None = None
        self.host = host
        self.port = port
        self.api_key = api_key or None
        self._available: bool | None = None  # None = not yet checked

    # ── Client lifecycle ──────────────────────────────────────────────────────

    async def get_client(self) -> AsyncQdrantClient | None:
        """
        Lazy-initialise the client and probe availability.
        Returns None when Qdrant is unreachable so callers can degrade gracefully.
        """
        if self._available is False:
            return None

        if self._client is None:
            kwargs: dict = {"host": self.host, "port": self.port}
            if self.api_key:
                kwargs["api_key"] = self.api_key
            self._client = AsyncQdrantClient(**kwargs)

        return self._client

    # ── Collection management ─────────────────────────────────────────────────

    async def ensure_collection(self, dimensions: int = 1536) -> None:
        """Create the collection if it does not already exist."""
        client = await self.get_client()
        if client is None:
            return
        try:
            exists = await client.collection_exists(COLLECTION_NAME)
            if not exists:
                await client.create_collection(
                    collection_name=COLLECTION_NAME,
                    vectors_config=VectorParams(
                        size=dimensions,
                        distance=Distance.COSINE,
                    ),
                )
                logger.info(
                    "Qdrant collection created",
                    collection=COLLECTION_NAME,
                    dimensions=dimensions,
                )
            self._available = True
        except Exception as exc:
            self._available = False
            logger.warning(
                "Qdrant unavailable — vector operations will be skipped",
                host=self.host,
                port=self.port,
                error=str(exc),
            )

    # ── Write operations ──────────────────────────────────────────────────────

    async def upsert_batch(
        self,
        chunks: list[Chunk],
        vectors: list[list[float]],
    ) -> None:
        """Store a batch of embeddings alongside their payload."""
        if not chunks or not vectors:
            return

        client = await self.get_client()
        if client is None:
            logger.warning("Skipping Qdrant upsert — service unavailable")
            return

        try:
            points: list[PointStruct] = []
            for chunk, vector in zip(chunks, vectors):
                # Skip zero vectors (produced when embedding failed)
                if not vector or all(v == 0.0 for v in vector):
                    continue

                point_id = self._deterministic_uuid(chunk.chunk_id)
                payload = {
                    "repository_id": chunk.repository_id,
                    "chunk_type": chunk.chunk_type.value,
                    "source_id": chunk.source_id,
                    "content_hash": chunk.content_hash,
                    "metadata": chunk.metadata,
                    "content_preview": chunk.content[:500],
                }
                points.append(
                    PointStruct(id=point_id, vector=vector, payload=payload)
                )

            if points:
                await client.upsert(
                    collection_name=COLLECTION_NAME,
                    points=points,
                    wait=True,
                )
                logger.debug(
                    "Qdrant upsert completed",
                    count=len(points),
                )
        except Exception as exc:
            logger.error(
                "Qdrant upsert failed",
                error=str(exc),
                count=len(chunks),
            )

    # ── Read operations ───────────────────────────────────────────────────────

    async def search(
        self,
        query_vector: list[float],
        repository_id: str,
        limit: int = 5,
        chunk_types: list[str] | None = None,
        score_threshold: float = 0.0,
    ) -> list[dict]:
        """
        Semantic search filtered by repository_id.
        Returns a list of payload dicts enriched with score and point_id.
        """
        client = await self.get_client()
        if client is None:
            logger.warning("Skipping Qdrant search — service unavailable")
            return []

        try:
            conditions = [
                FieldCondition(
                    key="repository_id",
                    match=MatchValue(value=repository_id),
                )
            ]
            if chunk_types:
                conditions.append(
                    FieldCondition(
                        key="chunk_type",
                        match=MatchAny(any=chunk_types),
                    )
                )

            search_filter = Filter(must=conditions)

            results: list[ScoredPoint] = await client.search(
                collection_name=COLLECTION_NAME,
                query_vector=query_vector,
                query_filter=search_filter,
                limit=limit,
                score_threshold=score_threshold if score_threshold > 0.0 else None,
                with_payload=True,
            )

            hits = []
            for point in results:
                entry = dict(point.payload or {})
                entry["score"] = point.score
                entry["point_id"] = str(point.id)
                hits.append(entry)
            return hits

        except Exception as exc:
            logger.error("Qdrant search failed", error=str(exc))
            return []

    # ── Delete operations ─────────────────────────────────────────────────────

    async def delete_by_repository(self, repository_id: str) -> None:
        """Delete all points for a repository."""
        client = await self.get_client()
        if client is None:
            logger.warning("Skipping Qdrant delete — service unavailable")
            return

        try:
            search_filter = Filter(
                must=[
                    FieldCondition(
                        key="repository_id",
                        match=MatchValue(value=repository_id),
                    )
                ]
            )
            await client.delete(
                collection_name=COLLECTION_NAME,
                points_selector=search_filter,
                wait=True,
            )
            logger.info(
                "Qdrant: deleted all points for repository",
                repository_id=repository_id,
            )
        except Exception as exc:
            logger.error(
                "Qdrant delete_by_repository failed",
                repository_id=repository_id,
                error=str(exc),
            )

    async def delete_by_source(
        self, repository_id: str, source_ids: list[str]
    ) -> None:
        """Delete specific points by source_id (for incremental updates)."""
        if not source_ids:
            return

        client = await self.get_client()
        if client is None:
            logger.warning("Skipping Qdrant delete — service unavailable")
            return

        try:
            search_filter = Filter(
                must=[
                    FieldCondition(
                        key="repository_id",
                        match=MatchValue(value=repository_id),
                    ),
                    FieldCondition(
                        key="source_id",
                        match=MatchAny(any=source_ids),
                    ),
                ]
            )
            await client.delete(
                collection_name=COLLECTION_NAME,
                points_selector=search_filter,
                wait=True,
            )
            logger.debug(
                "Qdrant: deleted points by source",
                repository_id=repository_id,
                count=len(source_ids),
            )
        except Exception as exc:
            logger.error(
                "Qdrant delete_by_source failed",
                repository_id=repository_id,
                error=str(exc),
            )

    async def get_point_ids_by_repository(self, repository_id: str) -> list[str]:
        """
        Scroll through all Qdrant points for a repository and return their IDs.
        Useful for auditing and cleanup.
        """
        client = await self.get_client()
        if client is None:
            return []

        try:
            search_filter = Filter(
                must=[
                    FieldCondition(
                        key="repository_id",
                        match=MatchValue(value=repository_id),
                    )
                ]
            )
            ids: list[str] = []
            offset = None

            while True:
                records, next_offset = await client.scroll(
                    collection_name=COLLECTION_NAME,
                    scroll_filter=search_filter,
                    limit=256,
                    offset=offset,
                    with_payload=False,
                    with_vectors=False,
                )
                ids.extend(str(r.id) for r in records)
                if next_offset is None:
                    break
                offset = next_offset

            return ids
        except Exception as exc:
            logger.error(
                "Qdrant get_point_ids_by_repository failed",
                repository_id=repository_id,
                error=str(exc),
            )
            return []

    # ── Health ────────────────────────────────────────────────────────────────

    async def health_check(self) -> bool:
        """Return True if Qdrant is reachable, False otherwise."""
        client = await self.get_client()
        if client is None:
            return False
        try:
            info = await client.get_collections()
            self._available = True
            return True
        except Exception as exc:
            self._available = False
            logger.warning("Qdrant health check failed", error=str(exc))
            return False

    # ── Private helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _deterministic_uuid(chunk_id: str) -> str:
        """
        Derive a stable UUID v5 from the chunk_id string.
        Qdrant point IDs must be unsigned integers or UUIDs.
        """
        return str(uuid5(NAMESPACE_DNS, chunk_id))
