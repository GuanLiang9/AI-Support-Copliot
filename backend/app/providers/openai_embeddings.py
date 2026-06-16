"""OpenAI embeddings provider (e.g. text-embedding-3-large).

Provided as a drop-in alternative to the local model. Activate with
``EMBEDDING_PROVIDER=openai`` and set ``EMBEDDING_DIM`` to match the model
(text-embedding-3-large = 3072, text-embedding-3-small = 1536).
"""
from __future__ import annotations

from openai import OpenAI, OpenAIError

from app.core.config import settings
from app.core.exceptions import ProviderError
from app.providers.base import EmbeddingProvider


class OpenAIEmbeddingProvider(EmbeddingProvider):
    def __init__(self) -> None:
        if not settings.openai_api_key:
            raise ProviderError("OPENAI_API_KEY required for the OpenAI embedding provider.")
        self._client = OpenAI(
            api_key=settings.openai_api_key, base_url=settings.openai_base_url
        )
        self._model = settings.embedding_model
        self._dim = settings.embedding_dim

    @property
    def dimension(self) -> int:
        return self._dim

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            resp = self._client.embeddings.create(model=self._model, input=texts)
        except OpenAIError as exc:
            raise ProviderError(f"OpenAI embeddings error: {exc}") from exc
        return [item.embedding for item in resp.data]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]
