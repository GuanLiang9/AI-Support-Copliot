"""Admin dashboard & audit DTOs."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TopQuestion(BaseModel):
    question: str
    count: int


class DashboardStats(BaseModel):
    total_documents: int
    indexed_documents: int
    total_users: int
    total_conversations: int
    total_questions: int
    top_questions: list[TopQuestion]


class AuditLogPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID | None
    actor_email: str | None
    action: str
    resource_type: str | None
    resource_id: str | None
    ip_address: str | None
    details: dict
    created_at: datetime
