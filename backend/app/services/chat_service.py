"""Chat orchestration: conversations, history, streaming answers, persistence.

Streaming uses NDJSON (one JSON object per line) so the client can distinguish
metadata, incremental tokens, completion and errors over a single HTTP response:

    {"type": "meta",  "conversation_id": "...", "citations": [...]}
    {"type": "token", "text": "..."}            # repeated
    {"type": "done",  "message_id": "..."}
    {"type": "error", "message": "..."}
"""
from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from dataclasses import asdict, dataclass

from app.core.exceptions import NotFoundError, PermissionDeniedError
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.conversation import (
    Conversation,
    Message,
    MessageCitation,
    MessageRole,
)
from app.providers.base import ChatMessage
from app.providers.factory import get_llm_provider
from app.repositories.conversation_repository import (
    ConversationRepository,
    MessageRepository,
)
from app.services.audit_service import AuditService
from app.services.rag_service import RagService

logger = get_logger(__name__)

_HISTORY_TURNS = 10


@dataclass(slots=True)
class CitationData:
    """Session-independent snapshot of a citation (safe after session close)."""

    document_id: str
    chunk_id: str
    document_filename: str
    chunk_index: int
    score: float
    snippet: str


@dataclass(slots=True)
class PreparedChat:
    conversation_id: uuid.UUID
    prompt_messages: list[ChatMessage]
    citations: list[CitationData]


class ChatService:
    """Manages its own DB sessions so it works inside a streaming response."""

    # ---------------------------------------------------------- Conversations
    def list_conversations(self, user_id: uuid.UUID) -> list[Conversation]:
        with SessionLocal() as db:
            return ConversationRepository(db).list_for_user(user_id)

    def get_conversation(self, user_id: uuid.UUID, conversation_id: uuid.UUID) -> Conversation:
        with SessionLocal() as db:
            conv = ConversationRepository(db).get_with_messages(conversation_id)
            if not conv:
                raise NotFoundError("Conversation not found")
            if conv.user_id != user_id:
                raise PermissionDeniedError("You do not have access to this conversation")
            db.expunge_all()
            return conv

    # --------------------------------------------------------------- Prepare
    def prepare(
        self,
        *,
        user_id: uuid.UUID,
        actor_email: str,
        question: str,
        conversation_id: uuid.UUID | None,
        ip_address: str | None = None,
    ) -> PreparedChat:
        """Resolve/create the conversation, persist the question, retrieve context.

        All validation that can raise HTTP errors happens here, before streaming.
        """
        with SessionLocal() as db:
            conv_repo = ConversationRepository(db)
            msg_repo = MessageRepository(db)

            if conversation_id is None:
                conversation = Conversation(
                    user_id=user_id, title=self._title_from(question)
                )
                conv_repo.add(conversation)
            else:
                conversation = conv_repo.get(conversation_id)
                if not conversation:
                    raise NotFoundError("Conversation not found")
                if conversation.user_id != user_id:
                    raise PermissionDeniedError("You do not have access to this conversation")

            # Build history (prior turns) before adding the new question.
            history = [
                ChatMessage(role=m.role.value, content=m.content)
                for m in msg_repo.history(conversation.id, limit=_HISTORY_TURNS * 2)
            ]

            msg_repo.add(
                Message(
                    conversation_id=conversation.id,
                    role=MessageRole.USER,
                    content=question,
                )
            )

            rag = RagService(db)
            context = rag.build_context(question, history)
            citations = [
                CitationData(
                    document_id=str(sc.chunk.document_id),
                    chunk_id=str(sc.chunk.id),
                    document_filename=sc.chunk.document.filename,
                    chunk_index=sc.chunk.chunk_index,
                    score=round(sc.score, 4),
                    snippet=RagService.snippet(sc.chunk.content),
                )
                for sc in context.citations
            ]

            AuditService(db).record(
                action="question_asked",
                actor_id=user_id,
                actor_email=actor_email,
                resource_type="conversation",
                resource_id=conversation.id,
                ip_address=ip_address,
                details={"question": question[:500], "retrieved": len(citations)},
            )

            conversation_id_resolved = conversation.id
            prompt_messages = context.messages
            db.commit()

        return PreparedChat(
            conversation_id=conversation_id_resolved,
            prompt_messages=prompt_messages,
            citations=citations,
        )

    # ---------------------------------------------------------------- Stream
    def stream(self, prepared: PreparedChat) -> Iterator[str]:
        """Yield NDJSON lines: meta, tokens, then done (or error)."""
        yield self._ndjson(
            {
                "type": "meta",
                "conversation_id": str(prepared.conversation_id),
                "citations": [asdict(c) for c in prepared.citations],
            }
        )

        llm = get_llm_provider()
        parts: list[str] = []
        try:
            for token in llm.stream_chat(prepared.prompt_messages):
                parts.append(token)
                yield self._ndjson({"type": "token", "text": token})
        except Exception as exc:  # noqa: BLE001 - surface to client gracefully
            logger.exception("LLM streaming failed")
            yield self._ndjson({"type": "error", "message": str(exc)})
            return

        answer = "".join(parts).strip() or "(no response)"
        message_id = self._persist_answer(prepared, answer)
        yield self._ndjson({"type": "done", "message_id": str(message_id)})

    # --------------------------------------------------------------- Helpers
    def _persist_answer(self, prepared: PreparedChat, answer: str) -> uuid.UUID:
        with SessionLocal() as db:
            msg = Message(
                conversation_id=prepared.conversation_id,
                role=MessageRole.ASSISTANT,
                content=answer,
            )
            db.add(msg)
            db.flush()
            for c in prepared.citations:
                db.add(
                    MessageCitation(
                        message_id=msg.id,
                        document_id=uuid.UUID(c.document_id),
                        chunk_id=uuid.UUID(c.chunk_id),
                        document_filename=c.document_filename,
                        chunk_index=c.chunk_index,
                        score=c.score,
                        snippet=c.snippet,
                    )
                )
            db.commit()
            return msg.id

    @staticmethod
    def _title_from(question: str) -> str:
        title = question.strip().splitlines()[0][:60]
        return title or "New conversation"

    @staticmethod
    def _ndjson(obj: dict) -> str:
        return json.dumps(obj) + "\n"
