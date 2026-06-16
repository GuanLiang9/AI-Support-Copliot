"""Provider abstractions (interfaces) for the AI layer.

These ABCs are the seam that keeps the rest of the application independent of any
specific vendor (Dependency Inversion Principle). Services depend on
``LLMProvider`` / ``EmbeddingProvider`` — never on OpenAI/OpenRouter directly.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass


@dataclass(slots=True)
class ChatMessage:
    """A single chat turn passed to the LLM."""

    role: str  # "system" | "user" | "assistant"
    content: str


class LLMProvider(ABC):
    """A text-generation backend (chat completions)."""

    @abstractmethod
    def stream_chat(self, messages: list[ChatMessage]) -> Iterator[str]:
        """Yield answer text incrementally (token/delta chunks)."""
        raise NotImplementedError

    def complete(self, messages: list[ChatMessage]) -> str:
        """Return the full answer. Default implementation drains the stream."""
        return "".join(self.stream_chat(messages))


class EmbeddingProvider(ABC):
    """A text-embedding backend."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Vector dimensionality produced by this provider."""
        raise NotImplementedError

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of documents/chunks."""
        raise NotImplementedError

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        """Embed a single query string."""
        raise NotImplementedError
