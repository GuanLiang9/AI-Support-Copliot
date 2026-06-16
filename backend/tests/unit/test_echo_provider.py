"""Unit tests for the echo LLM provider and grounding behaviour."""
from __future__ import annotations

from app.providers.base import ChatMessage
from app.providers.echo_llm import EchoLLMProvider


def test_echo_without_context_declines() -> None:
    provider = EchoLLMProvider()
    messages = [
        ChatMessage(role="system", content="You are a helpful assistant."),
        ChatMessage(role="user", content="How do I reset my password?"),
    ]
    answer = provider.complete(messages)
    assert "don't have enough information" in answer.lower()


def test_echo_with_context_answers() -> None:
    provider = EchoLLMProvider()
    messages = [
        ChatMessage(role="system", content="CONTEXT:\n[1] Reset via the portal."),
        ChatMessage(role="user", content="How do I reset my password?"),
    ]
    answer = provider.complete(messages)
    assert "based on the provided documents" in answer.lower()
