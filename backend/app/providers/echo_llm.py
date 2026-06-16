"""Deterministic echo LLM provider for tests and offline development.

Activated with ``LLM_PROVIDER=echo``. It does not call any network service; it
simply summarizes the provided context, which makes the RAG plumbing testable
without an API key.
"""
from __future__ import annotations

from collections.abc import Iterator

from app.providers.base import ChatMessage, LLMProvider


class EchoLLMProvider(LLMProvider):
    def stream_chat(self, messages: list[ChatMessage]) -> Iterator[str]:
        question = next(
            (m.content for m in reversed(messages) if m.role == "user"), ""
        )
        has_context = any("CONTEXT" in m.content for m in messages if m.role == "system")
        if has_context:
            answer = f"[echo] Based on the provided documents, here is an answer to: {question}"
        else:
            answer = "[echo] I don't have enough information in the knowledge base to answer that."
        for word in answer.split(" "):
            yield word + " "
