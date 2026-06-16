"""End-to-end API integration tests.

Exercises the real stack (FastAPI + SQLAlchemy + pgvector) with offline AI
providers. Requires a running pgvector Postgres; set ``TEST_DATABASE_URL`` to
enable, otherwise the module is skipped.

Example:
    docker run -d -p 5433:5432 -e POSTGRES_PASSWORD=pg pgvector/pgvector:pg16
    TEST_DATABASE_URL=postgresql+psycopg://postgres:pg@localhost:5433/postgres \
        pytest tests/integration -q
"""
from __future__ import annotations

import io
import json
import os

import pytest

TEST_DB = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not TEST_DB, reason="Set TEST_DATABASE_URL (pgvector Postgres) to run integration tests"
)

# Point the app at the test DB and offline providers BEFORE importing it.
if TEST_DB:
    os.environ["DATABASE_URL"] = TEST_DB
    os.environ["LLM_PROVIDER"] = "echo"
    os.environ["EMBEDDING_DIM"] = "8"


@pytest.fixture(scope="module")
def client(_fake_embeddings_module):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:  # triggers lifespan -> init_db()
        yield c


@pytest.fixture(scope="module")
def _fake_embeddings_module():
    """Patch the embedding provider process-wide (used by background ingestion)."""
    from app.providers import base, factory

    class FakeEmbedding(base.EmbeddingProvider):
        @property
        def dimension(self) -> int:
            return 8

        def embed_documents(self, texts):
            return [self._vec(t) for t in texts]

        def embed_query(self, text):
            return self._vec(text)

        @staticmethod
        def _vec(text: str):
            base_vec = [0.1] * 8
            for i, ch in enumerate(text[:64]):
                base_vec[i % 8] += (ord(ch) % 13) / 50.0
            return base_vec

    factory.get_embedding_provider.cache_clear()
    fake = FakeEmbedding()
    factory.get_embedding_provider = lambda: fake  # type: ignore[assignment]
    yield fake


def _login_admin(client) -> str:
    resp = client.post(
        "/api/v1/auth/login",
        data={"username": "admin@example.com", "password": "ChangeMe123!"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_health(client) -> None:
    assert client.get("/health").json()["status"] == "ok"


def test_login_and_me(client) -> None:
    token = _login_admin(client)
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "admin"


def test_unauthenticated_is_401(client) -> None:
    assert client.get("/api/v1/documents").status_code == 401


def test_upload_index_and_chat(client) -> None:
    token = _login_admin(client)
    headers = {"Authorization": f"Bearer {token}"}

    content = (
        "To reset your password, open the self-service portal at portal.example.com, "
        "click 'Forgot password', and follow the email link. Passwords must be 12+ chars."
    ).encode()
    up = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("password_policy.txt", io.BytesIO(content), "text/plain")},
    )
    assert up.status_code == 201, up.text
    # Background ingestion runs synchronously after the response in TestClient.
    doc = client.get("/api/v1/documents", headers=headers).json()["items"][0]
    assert doc["status"] == "indexed"
    assert doc["chunk_count"] >= 1

    # Stream a question and collect NDJSON events.
    with client.stream(
        "POST",
        "/api/v1/chat/stream",
        headers=headers,
        json={"question": "How do I reset my password?", "conversation_id": None},
    ) as resp:
        assert resp.status_code == 200
        events = [json.loads(line) for line in resp.iter_lines() if line]

    types = [e["type"] for e in events]
    assert types[0] == "meta"
    assert "done" in types
    meta = events[0]
    assert meta["citations"], "expected at least one citation"
    assert meta["citations"][0]["document_filename"] == "password_policy.txt"


def test_role_enforcement(client) -> None:
    token = _login_admin(client)
    headers = {"Authorization": f"Bearer {token}"}
    # Create a regular user, log in, and confirm admin endpoints are forbidden.
    client.post(
        "/api/v1/auth/users",
        headers=headers,
        json={
            "email": "user1@example.com",
            "full_name": "User One",
            "password": "password123",
            "role": "user",
        },
    )
    user_token = client.post(
        "/api/v1/auth/login",
        data={"username": "user1@example.com", "password": "password123"},
    ).json()["access_token"]
    resp = client.get(
        "/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {user_token}"}
    )
    assert resp.status_code == 403
