"""Admin dashboard metrics."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, Message, MessageRole
from app.models.document import Document, DocumentStatus
from app.models.user import User
from app.repositories.conversation_repository import MessageRepository
from app.schemas.admin import DashboardStats, TopQuestion


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _count(self, model) -> int:  # noqa: ANN001
        return self.db.scalar(select(func.count()).select_from(model)) or 0

    def stats(self, *, top_n: int = 10) -> DashboardStats:
        indexed = (
            self.db.scalar(
                select(func.count())
                .select_from(Document)
                .where(Document.status == DocumentStatus.INDEXED)
            )
            or 0
        )
        total_questions = (
            self.db.scalar(
                select(func.count())
                .select_from(Message)
                .where(Message.role == MessageRole.USER)
            )
            or 0
        )
        top = MessageRepository(self.db).top_questions(limit=top_n)
        return DashboardStats(
            total_documents=self._count(Document),
            indexed_documents=indexed,
            total_users=self._count(User),
            total_conversations=self._count(Conversation),
            total_questions=total_questions,
            top_questions=[TopQuestion(question=q, count=n) for q, n in top],
        )
