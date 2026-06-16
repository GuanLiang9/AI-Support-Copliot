"""Chat / conversation DTOs."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.conversation import MessageRole


class Citation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: uuid.UUID
    chunk_id: uuid.UUID
    document_filename: str
    chunk_index: int
    score: float
    snippet: str


class MessagePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: MessageRole
    content: str
    created_at: datetime
    citations: list[Citation] = []


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime


class ConversationDetail(ConversationSummary):
    messages: list[MessagePublic] = []


class ChatRequest(BaseModel):
    """A user question. Omit ``conversation_id`` to start a new conversation."""

    question: str = Field(min_length=1, max_length=4000)
    conversation_id: uuid.UUID | None = None
