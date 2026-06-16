"""Ingestion pipeline: extract -> chunk -> embed -> store.

Runs as a background task after upload (and on reindex). Each stage updates the
document's status so the UI can reflect progress, and failures are captured on
the document row rather than crashing the worker.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.providers.factory import get_embedding_provider
from app.rag.chunker import chunk_text
from app.rag.extractors import extract_text
from app.repositories.document_repository import ChunkRepository, DocumentRepository

logger = get_logger(__name__)

# Embed in batches to bound memory and provider payload sizes.
_EMBED_BATCH = 64


class IngestionService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.documents = DocumentRepository(db)
        self.chunks = ChunkRepository(db)

    def ingest(self, document_id: uuid.UUID) -> None:
        """Run the full pipeline for a single document. Idempotent (reindex-safe)."""
        document = self.documents.get(document_id)
        if not document:
            logger.warning("Ingestion skipped; document %s not found", document_id)
            return

        document.status = DocumentStatus.PROCESSING
        document.error = None
        self.chunks.delete_for_document(document.id)  # clear prior chunks (reindex)
        self.db.flush()

        try:
            self._run_pipeline(document)
            document.status = DocumentStatus.INDEXED
            document.indexed_at = datetime.now(timezone.utc)
            logger.info(
                "Indexed document %s (%d chunks)", document.id, document.chunk_count
            )
        except Exception as exc:  # noqa: BLE001 - record and surface to UI
            document.status = DocumentStatus.FAILED
            document.error = str(exc)[:2000]
            logger.exception("Ingestion failed for document %s", document.id)

    def _run_pipeline(self, document: Document) -> None:
        with open(document.storage_path, "rb") as fh:
            raw = fh.read()

        text = extract_text(raw, document.filename)
        chunks = chunk_text(text)
        if not chunks:
            raise ValueError("Document produced no chunks")

        embedder = get_embedding_provider()
        records: list[DocumentChunk] = []
        for start in range(0, len(chunks), _EMBED_BATCH):
            batch = chunks[start : start + _EMBED_BATCH]
            vectors = embedder.embed_documents([c.content for c in batch])
            for chunk, vector in zip(batch, vectors, strict=True):
                records.append(
                    DocumentChunk(
                        document_id=document.id,
                        chunk_index=chunk.index,
                        content=chunk.content,
                        token_count=chunk.token_count,
                        embedding=vector,
                    )
                )

        self.chunks.bulk_add(records)
        document.chunk_count = len(records)


def run_ingestion(document_id: uuid.UUID) -> None:
    """Entry point for FastAPI BackgroundTasks.

    Opens its own session/unit-of-work because the request session is already
    closed by the time the background task runs.
    """
    with SessionLocal() as db:
        try:
            IngestionService(db).ingest(document_id)
            db.commit()
        except Exception:  # pragma: no cover - defensive
            db.rollback()
            logger.exception("run_ingestion failed for %s", document_id)
