"""Provider factory.

Builds concrete provider instances from configuration and caches them as
process-level singletons (model loading / HTTP clients are expensive). This is
the single composition point where vendors are selected.
"""
from __future__ import annotations

from functools import lru_cache

from app.core.config import settings
from app.core.exceptions import ProviderError
from app.providers.base import EmbeddingProvider, LLMProvider


@lru_cache
def get_llm_provider() -> LLMProvider:
    provider = settings.llm_provider
    if provider == "openrouter":
        from app.providers.openrouter_llm import OpenRouterLLMProvider

        return OpenRouterLLMProvider()
    if provider == "openai":
        # OpenRouter client points at OpenAI when base_url/key are OpenAI's.
        from app.providers.openrouter_llm import OpenRouterLLMProvider

        return OpenRouterLLMProvider()
    if provider == "echo":
        from app.providers.echo_llm import EchoLLMProvider

        return EchoLLMProvider()
    raise ProviderError(f"Unknown LLM provider: {provider}")


@lru_cache
def get_embedding_provider() -> EmbeddingProvider:
    provider = settings.embedding_provider
    if provider == "local":
        from app.providers.local_embeddings import LocalEmbeddingProvider

        return LocalEmbeddingProvider()
    if provider == "openai":
        from app.providers.openai_embeddings import OpenAIEmbeddingProvider

        return OpenAIEmbeddingProvider()
    if provider == "hash":
        from app.providers.hash_embeddings import HashEmbeddingProvider

        return HashEmbeddingProvider()
    raise ProviderError(f"Unknown embedding provider: {provider}")
