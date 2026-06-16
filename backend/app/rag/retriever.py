"""Retrieval: embed the query and fetch the most relevant chunks via pgvector."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.providers.factory import get_embedding_provider
from app.repositories.document_repository import ChunkRepository, ScoredChunk


class Retriever:
    """Vector-similarity retriever over indexed document chunks."""

    def __init__(self, db: Session) -> None:
        self.chunks = ChunkRepository(db)
        self.embedder = get_embedding_provider()

    def retrieve(
        self, query: str, *, top_k: int | None = None, min_score: float | None = None
    ) -> list[ScoredChunk]:
        query_vector = self.embedder.embed_query(query)
        return self.chunks.search_similar(
            query_vector,
            top_k=top_k or settings.retrieval_top_k,
            min_score=min_score if min_score is not None else settings.retrieval_min_score,
        )
