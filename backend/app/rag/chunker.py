"""Document chunking using LangChain's recursive character splitter."""
from __future__ import annotations

from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings


@dataclass(slots=True)
class Chunk:
    index: int
    content: str
    token_count: int


def _estimate_tokens(text: str) -> int:
    """Approximate token count (~4 chars/token) without a hard tiktoken dependency."""
    return max(1, len(text) // 4)


def chunk_text(
    text: str,
    *,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[Chunk]:
    """Split ``text`` into overlapping chunks suitable for embedding.

    Overlap preserves context across boundaries so a sentence split between two
    chunks is still retrievable. Splitting prefers paragraph/line boundaries.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size or settings.chunk_size,
        chunk_overlap=chunk_overlap or settings.chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        length_function=len,
    )
    pieces = [p.strip() for p in splitter.split_text(text) if p.strip()]
    return [
        Chunk(index=i, content=piece, token_count=_estimate_tokens(piece))
        for i, piece in enumerate(pieces)
    ]
