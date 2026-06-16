"""OpenRouter-backed LLM provider (OpenAI-compatible API).

OpenRouter exposes the OpenAI Chat Completions schema, so we reuse the official
``openai`` SDK and simply repoint ``base_url``. Supports free models such as
``meta-llama/llama-3.3-70b-instruct:free``.
"""
from __future__ import annotations

from collections.abc import Iterator

from openai import OpenAI, OpenAIError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import settings
from app.core.exceptions import ProviderError
from app.core.logging import get_logger
from app.providers.base import ChatMessage, LLMProvider

logger = get_logger(__name__)


class OpenRouterLLMProvider(LLMProvider):
    """Chat completions via OpenRouter (or any OpenAI-compatible endpoint)."""

    def __init__(self) -> None:
        if not settings.openrouter_api_key:
            logger.warning(
                "OPENROUTER_API_KEY is empty; chat requests will fail until configured."
            )
        self._client = OpenAI(
            api_key=settings.openrouter_api_key or "missing",
            base_url=settings.openrouter_base_url,
            timeout=settings.llm_request_timeout,
            default_headers={
                # Optional attribution headers recommended by OpenRouter.
                "HTTP-Referer": settings.openrouter_referer,
                "X-Title": settings.openrouter_title,
            },
        )
        self._model = settings.llm_model

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(OpenAIError),
    )
    def stream_chat(self, messages: list[ChatMessage]) -> Iterator[str]:
        payload = [{"role": m.role, "content": m.content} for m in messages]
        try:
            stream = self._client.chat.completions.create(
                model=self._model,
                messages=payload,  # type: ignore[arg-type]
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
                stream=True,
            )
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    yield delta.content
        except OpenAIError as exc:
            logger.error("OpenRouter request failed: %s", exc)
            raise ProviderError(f"LLM provider error: {exc}") from exc
