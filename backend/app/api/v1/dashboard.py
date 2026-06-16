"""Admin dashboard & audit-log endpoints (admin only)."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import AdminUser, DbSession
from app.schemas.admin import AuditLogPublic, DashboardStats
from app.services.audit_service import AuditService
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/dashboard", response_model=DashboardStats)
def dashboard(db: DbSession, admin: AdminUser) -> DashboardStats:
    return DashboardService(db).stats()


@router.get("/audit", response_model=list[AuditLogPublic])
def audit_logs(
    db: DbSession, admin: AdminUser, limit: int = 100, offset: int = 0
) -> list[AuditLogPublic]:
    logs = AuditService(db).recent(limit=limit, offset=offset)
    return [AuditLogPublic.model_validate(log) for log in logs]
