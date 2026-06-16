"""Shared pytest fixtures.

Tests default to fully offline, zero-dependency providers (``echo`` LLM and a
fake embedding provider) so the unit/integration suites run without a network,
an API key, or model downloads. Integration tests that need a real Postgres
(pgvector) are skipped automatically when ``TEST_DATABASE_URL`` is unset.
"""
from __future__ import annotations

import os

import pytest

# Configure the environment BEFORE app modules import settings.
os.environ.setdefault("LLM_PROVIDER", "echo")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-tests-only-000000")
os.environ.setdefault("EMBEDDING_PROVIDER", "local")
os.environ.setdefault("EMBEDDING_DIM", "8")


@pytest.fixture
def fake_embedding(monkeypatch: pytest.MonkeyPatch):
    """Patch the embedding provider with a deterministic hash-based fake."""
    from app.providers import factory
    from app.providers.base import EmbeddingProvider

    class FakeEmbedding(EmbeddingProvider):
        @property
        def dimension(self) -> int:
            return 8

        def embed_documents(self, texts):
            return [self._vec(t) for t in texts]

        def embed_query(self, text):
            return self._vec(text)

        @staticmethod
        def _vec(text: str):
            # 8-dim vector from char codes; deterministic and bounded.
            base = [0.0] * 8
            for i, ch in enumerate(text):
                base[i % 8] += (ord(ch) % 17) / 100.0
            return base

    factory.get_embedding_provider.cache_clear()
    monkeypatch.setattr(factory, "get_embedding_provider", lambda: FakeEmbedding())
    return FakeEmbedding()
