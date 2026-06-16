"""Document and chunk data access (including pgvector similarity search)."""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentChunk
from app.repositories.base import BaseRepository


def _cosine(a: list[float], b: list[float]) -> float:
    """Cosine similarity in [-1, 1]; 0 for a zero/empty vector."""
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


@dataclass(slots=True)
class ScoredChunk:
    """A chunk returned from similarity search with its cosine similarity score."""

    chunk: DocumentChunk
    score: float  # 1 - cosine_distance, in [0, 1] (higher = more similar)


class DocumentRepository(BaseRepository[Document]):
    model = Document

    def list_all(self, *, limit: int = 200, offset: int = 0) -> list[Document]:
        stmt = (
            select(Document)
            .order_by(Document.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(stmt).all())


class ChunkRepository(BaseRepository[DocumentChunk]):
    model = DocumentChunk

    def delete_for_document(self, document_id: uuid.UUID) -> int:
        result = self.db.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == document_id)
        )
        self.db.flush()
        return result.rowcount or 0

    def bulk_add(self, chunks: list[DocumentChunk]) -> None:
        self.db.add_all(chunks)
        self.db.flush()

    def search_similar(
        self, query_embedding: list[float], *, top_k: int, min_score: float
    ) -> list[ScoredChunk]:
        """Return the ``top_k`` most similar chunks above ``min_score``.

        On PostgreSQL this uses pgvector's HNSW-indexed cosine distance operator
        ``<=>``. On other dialects (SQLite local-dev mode) it falls back to an
        in-Python cosine over all chunks — fine for small dev datasets.
        """
        if self.db.get_bind().dialect.name == "postgresql":
            return self._search_pgvector(query_embedding, top_k, min_score)
        return self._search_python(query_embedding, top_k, min_score)

    def _search_pgvector(
        self, query_embedding: list[float], top_k: int, min_score: float
    ) -> list[ScoredChunk]:
        distance = DocumentChunk.embedding.cosine_distance(query_embedding)
        stmt = (
            select(DocumentChunk, distance.label("distance"))
            .order_by(distance)
            .limit(top_k)
        )
        rows = self.db.execute(stmt).all()
        results: list[ScoredChunk] = []
        for chunk, dist in rows:
            score = 1.0 - float(dist)
            if score >= min_score:
                results.append(ScoredChunk(chunk=chunk, score=score))
        return results

    def _search_python(
        self, query_embedding: list[float], top_k: int, min_score: float
    ) -> list[ScoredChunk]:
        chunks = list(self.db.scalars(select(DocumentChunk)).all())
        scored = [
            ScoredChunk(chunk=chunk, score=_cosine(query_embedding, chunk.embedding))
            for chunk in chunks
        ]
        scored = [s for s in scored if s.score >= min_score]
        scored.sort(key=lambda s: s.score, reverse=True)
        return scored[:top_k]
