"""ORM models package.

Importing every model here ensures they are registered on ``Base.metadata``
before ``create_all`` / migrations run.
"""
from app.models.audit_log import AuditLog
from app.models.conversation import (
    Conversation,
    Message,
    MessageCitation,
    MessageRole,
)
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.models.user import User, UserRole

__all__ = [
    "AuditLog",
    "Conversation",
    "Message",
    "MessageCitation",
    "MessageRole",
    "Document",
    "DocumentChunk",
    "DocumentStatus",
    "User",
    "UserRole",
]
