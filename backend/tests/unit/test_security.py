"""Unit tests for password hashing and JWT tokens."""
from __future__ import annotations

import uuid

import pytest

from app.core.exceptions import AuthenticationError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip() -> None:
    hashed = hash_password("S3cret!!")
    assert hashed != "S3cret!!"
    assert verify_password("S3cret!!", hashed)
    assert not verify_password("wrong", hashed)


def test_access_token_roundtrip() -> None:
    uid = uuid.uuid4()
    token = create_access_token(subject=uid, role="admin", email="a@b.com")
    payload = decode_access_token(token)
    assert payload["sub"] == str(uid)
    assert payload["role"] == "admin"
    assert payload["email"] == "a@b.com"


def test_decode_invalid_token_raises() -> None:
    with pytest.raises(AuthenticationError):
        decode_access_token("not-a-real-token")
