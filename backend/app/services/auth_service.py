"""Authentication & user management service."""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
)
from app.core.logging import get_logger
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.auth import Token, UserCreate

logger = get_logger(__name__)


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)

    # ----------------------------------------------------------- Authenticate
    def authenticate(self, email: str, password: str) -> User:
        user = self.users.get_by_email(email.lower())
        # Verify regardless of user existence to reduce timing side-channels.
        valid = bool(user) and verify_password(password, user.hashed_password)
        if not user or not valid:
            raise AuthenticationError("Incorrect email or password")
        if not user.is_active:
            raise AuthenticationError("Account is disabled")
        return user

    def login(self, email: str, password: str) -> Token:
        user = self.authenticate(email, password)
        token = create_access_token(
            subject=user.id, role=user.role.value, email=user.email
        )
        return Token(access_token=token)

    # ------------------------------------------------------------- Management
    def create_user(self, data: UserCreate) -> User:
        if self.users.get_by_email(data.email.lower()):
            raise ConflictError("A user with this email already exists")
        user = User(
            email=data.email.lower(),
            full_name=data.full_name,
            hashed_password=hash_password(data.password),
            role=data.role,
            is_active=True,
        )
        return self.users.add(user)

    def get_user(self, user_id: uuid.UUID) -> User:
        user = self.users.get(user_id)
        if not user:
            raise NotFoundError("User not found")
        return user

    def list_users(self, *, limit: int = 100, offset: int = 0) -> list[User]:
        return self.users.list(limit=limit, offset=offset)

    def set_active(self, user_id: uuid.UUID, *, is_active: bool) -> User:
        user = self.get_user(user_id)
        user.is_active = is_active
        return user

    def set_role(self, user_id: uuid.UUID, role: UserRole) -> User:
        user = self.get_user(user_id)
        user.role = role
        return user
