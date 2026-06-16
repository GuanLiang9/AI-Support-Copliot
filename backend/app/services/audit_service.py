"""Audit logging service.

Central place to record security-relevant actions (uploads, questions, deletes,
logins, role changes). Designed to never break the calling request: a failure to
write an audit row is logged but swallowed.
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.audit_log import AuditLog
from app.repositories.audit_repository import AuditRepository

logger = get_logger(__name__)


class AuditService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AuditRepository(db)

    def record(
        self,
        *,
        action: str,
        actor_id: uuid.UUID | None = None,
        actor_email: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        ip_address: str | None = None,
        details: dict | None = None,
    ) -> None:
        """Append an audit entry. Best-effort: never raises to the caller."""
        try:
            entry = AuditLog(
                user_id=actor_id,
                actor_email=actor_email,
                action=action,
                resource_type=resource_type,
                resource_id=str(resource_id) if resource_id is not None else None,
                ip_address=ip_address,
                details=details or {},
            )
            self.repo.add(entry)
        except Exception:  # pragma: no cover - defensive
            logger.exception("Failed to write audit log for action=%s", action)

    def recent(self, *, limit: int = 100, offset: int = 0) -> list[AuditLog]:
        return self.repo.recent(limit=limit, offset=offset)
