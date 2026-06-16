"""Local, zero-cost embeddings via sentence-transformers.

The model is loaded lazily on first use and cached for the process lifetime,
keeping startup fast and avoiding a hard import-time dependency during tests.
"""
from __future__ import annotations

from functools import cached_property

from app.core.config import settings
from app.core.exceptions import ProviderError
from app.core.logging import get_logger
from app.providers.base import EmbeddingProvider

logger = get_logger(__name__)


class LocalEmbeddingProvider(EmbeddingProvider):
    """sentence-transformers embedding backend (CPU-friendly)."""

    def __init__(self) -> None:
        self._model_name = settings.embedding_model
        self._dim = settings.embedding_dim

    @cached_property
    def _model(self):  # noqa: ANN202 - third-party type
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:  # pragma: no cover
            raise ProviderError(
                "sentence-transformers is not installed; cannot create local embeddings."
            ) from exc
        logger.info("Loading embedding model %s", self._model_name)
        model = SentenceTransformer(self._model_name)
        actual = model.get_sentence_embedding_dimension()
        if actual != self._dim:
            raise ProviderError(
                f"EMBEDDING_DIM={self._dim} but model '{self._model_name}' "
                f"produces {actual}-dim vectors. Update EMBEDDING_DIM."
            )
        return model

    @property
    def dimension(self) -> int:
        return self._dim

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._model.encode(
            texts, normalize_embeddings=True, convert_to_numpy=True
        )
        return [v.tolist() for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]
