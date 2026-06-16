"""Authentication & user-management endpoints."""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import AdminUser, CurrentUser, DbSession, client_ip
from app.models.user import UserRole
from app.schemas.auth import Token, UserCreate, UserPublic
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=Token)
def login(
    db: DbSession,
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> Token:
    """OAuth2 password-flow login. ``username`` is the user's email."""
    service = AuthService(db)
    token = service.login(form.username, form.password)
    AuditService(db).record(
        action="login",
        actor_email=form.username.lower(),
        ip_address=client_ip(request),
    )
    return token


@router.get("/me", response_model=UserPublic)
def me(current_user: CurrentUser) -> UserPublic:
    return UserPublic.model_validate(current_user)


# --------------------------------------------------------------- Admin: users
@router.post(
    "/users",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=[],
)
def create_user(data: UserCreate, db: DbSession, admin: AdminUser, request: Request) -> UserPublic:
    user = AuthService(db).create_user(data)
    AuditService(db).record(
        action="user_create",
        actor_id=admin.id,
        actor_email=admin.email,
        resource_type="user",
        resource_id=user.id,
        ip_address=client_ip(request),
        details={"email": user.email, "role": user.role.value},
    )
    return UserPublic.model_validate(user)


@router.get("/users", response_model=list[UserPublic])
def list_users(db: DbSession, admin: AdminUser, limit: int = 100, offset: int = 0) -> list[UserPublic]:
    users = AuthService(db).list_users(limit=limit, offset=offset)
    return [UserPublic.model_validate(u) for u in users]


@router.patch("/users/{user_id}/role", response_model=UserPublic)
def set_role(user_id: uuid.UUID, role: UserRole, db: DbSession, admin: AdminUser) -> UserPublic:
    user = AuthService(db).set_role(user_id, role)
    return UserPublic.model_validate(user)


@router.patch("/users/{user_id}/active", response_model=UserPublic)
def set_active(user_id: uuid.UUID, is_active: bool, db: DbSession, admin: AdminUser) -> UserPublic:
    user = AuthService(db).set_active(user_id, is_active=is_active)
    return UserPublic.model_validate(user)
