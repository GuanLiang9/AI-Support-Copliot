"""Conversation and message data access."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.conversation import Conversation, Message, MessageRole
from app.repositories.base import BaseRepository


class ConversationRepository(BaseRepository[Conversation]):
    model = Conversation

    def list_for_user(self, user_id: uuid.UUID, *, limit: int = 50) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.created_at.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def get_with_messages(self, conversation_id: uuid.UUID) -> Conversation | None:
        stmt = (
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .options(selectinload(Conversation.messages).selectinload(Message.citations))
        )
        return self.db.scalars(stmt).first()


class MessageRepository(BaseRepository[Message]):
    model = Message

    def history(self, conversation_id: uuid.UUID, *, limit: int = 20) -> list[Message]:
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def top_questions(self, *, limit: int = 10) -> list[tuple[str, int]]:
        """Most frequently asked questions (case-insensitive exact match)."""
        normalized = func.lower(func.trim(Message.content))
        stmt = (
            select(normalized.label("q"), func.count().label("n"))
            .where(Message.role == MessageRole.USER)
            .group_by(normalized)
            .order_by(func.count().desc())
            .limit(limit)
        )
        return [(row.q, row.n) for row in self.db.execute(stmt).all()]
