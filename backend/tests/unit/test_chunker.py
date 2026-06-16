"""Unit tests for the document chunker."""
from __future__ import annotations

from app.rag.chunker import chunk_text


def test_chunk_text_produces_indexed_chunks() -> None:
    text = "Paragraph one.\n\n" + ("word " * 500)
    chunks = chunk_text(text, chunk_size=200, chunk_overlap=20)
    assert len(chunks) > 1
    # Indices are contiguous starting at 0.
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert all(c.token_count > 0 for c in chunks)
    assert all(c.content.strip() for c in chunks)


def test_chunk_text_empty_returns_empty() -> None:
    assert chunk_text("   ") == []
