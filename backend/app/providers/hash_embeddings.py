"""Deterministic, dependency-free embedding provider for local development.

Activated with ``EMBEDDING_PROVIDER=hash``. It maps text to a fixed-dimension
vector using hashed token features (the "hashing trick"), so the full RAG
pipeline (chunk → embed → store → retrieve → cite) runs end-to-end **without**
downloading PyTorch / sentence-transformers.

It captures lexical overlap (shared words → higher cosine similarity), which is
enough to demonstrate retrieval locally. For production-quality semantic search,
use ``EMBEDDING_PROVIDER=local`` (sentence-transformers) or ``openai``.
"""
from __future__ import annotations

import hashlib
import math
import re

from app.core.config import settings
from app.providers.base import EmbeddingProvider

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class HashEmbeddingProvider(EmbeddingProvider):
    def __init__(self) -> None:
        self._dim = settings.embedding_dim

    @property
    def dimension(self) -> int:
        return self._dim

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self._dim
        for token in _TOKEN_RE.findall(text.lower()):
            digest = hashlib.md5(token.encode()).digest()  # noqa: S324 - non-crypto use
            bucket = int.from_bytes(digest[:4], "big") % self._dim
            sign = 1.0 if digest[4] & 1 else -1.0
            vec[bucket] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)
