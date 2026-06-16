"""RAG orchestration: retrieve context and build a grounded prompt.

Separated from chat persistence so it is independently testable. Produces both
the ranked citations (for the UI) and the message list for the LLM.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.providers.base import ChatMessage
from app.rag.retriever import Retriever
from app.repositories.document_repository import ScoredChunk

_SYSTEM_PROMPT = (
    "You are an enterprise IT Support Copilot. Answer the user's question using "
    "ONLY the numbered CONTEXT passages below, which come from the company's "
    "approved IT documentation. Follow these rules strictly:\n"
    "1. If the context does not contain the answer, say you don't have that "
    "information in the knowledge base and suggest contacting IT support. Do not "
    "invent steps.\n"
    "2. Be concise and practical; prefer step-by-step instructions for procedures.\n"
    "3. Cite the passages you used with bracketed numbers like [1], [2].\n"
)

_SNIPPET_CHARS = 320


@dataclass(slots=True)
class RagContext:
    citations: list[ScoredChunk]
    messages: list[ChatMessage]

    @property
    def has_context(self) -> bool:
        return bool(self.citations)


class RagService:
    def __init__(self, db: Session) -> None:
        self.retriever = Retriever(db)

    def build_context(
        self, question: str, history: list[ChatMessage] | None = None
    ) -> RagContext:
        """Retrieve relevant chunks and assemble the LLM message list."""
        scored = self.retriever.retrieve(question)

        if not scored:
            messages = [
                ChatMessage(role="system", content=_SYSTEM_PROMPT),
                *(history or []),
                ChatMessage(role="user", content=question),
            ]
            return RagContext(citations=[], messages=messages)

        context_block = "\n\n".join(
            f"[{i + 1}] (source: {sc.chunk.document.filename})\n{sc.chunk.content}"
            for i, sc in enumerate(scored)
        )
        system = f"{_SYSTEM_PROMPT}\nCONTEXT:\n{context_block}"
        messages = [
            ChatMessage(role="system", content=system),
            *(history or []),
            ChatMessage(role="user", content=question),
        ]
        return RagContext(citations=scored, messages=messages)

    @staticmethod
    def snippet(text: str) -> str:
        text = text.strip().replace("\n", " ")
        return text[:_SNIPPET_CHARS] + ("…" if len(text) > _SNIPPET_CHARS else "")
