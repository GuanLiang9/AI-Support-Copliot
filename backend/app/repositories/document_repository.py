"""Document and chunk data access (including pgvector similarity search)."""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentChunk
from app.repositories.base import BaseRepository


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

        Uses pgvector's cosine distance operator ``<=>``. Cosine similarity is
        ``1 - distance``; we filter on the similarity threshold in Python after
        fetching the ordered candidates.
        """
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
