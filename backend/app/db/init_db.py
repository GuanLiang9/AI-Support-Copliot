"""Database initialization.

Run at application startup (and importable as a one-off script). Responsibilities:
  1. Enable the ``vector`` extension (pgvector).
  2. Create all tables from the ORM metadata.
  3. Create the HNSW index on chunk embeddings for fast cosine search.
  4. Seed the administrator account if it does not already exist.
"""
from __future__ import annotations

from sqlalchemy import text

from app.core.config import settings
from app.core.logging import get_logger
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import User, UserRole  # noqa: F401  (registers metadata)
import app.models  # noqa: F401  ensure every model is imported

logger = get_logger(__name__)


def _enable_pgvector() -> None:
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()
    logger.info("pgvector extension ensured")


def _create_vector_index() -> None:
    """Create an HNSW index for cosine distance on chunk embeddings.

    HNSW gives strong recall/latency without needing a populated table first
    (unlike IVFFlat, which must be built after data exists).
    """
    stmt = text(
        "CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding "
        "ON document_chunks USING hnsw (embedding vector_cosine_ops)"
    )
    with engine.connect() as conn:
        conn.execute(stmt)
        conn.commit()
    logger.info("HNSW vector index ensured")


def _seed_admin() -> None:
    with SessionLocal() as db:
        existing = db.query(User).filter(User.email == settings.seed_admin_email).first()
        if existing:
            logger.info("Seed admin already present (%s)", settings.seed_admin_email)
            return
        admin = User(
            email=settings.seed_admin_email,
            full_name=settings.seed_admin_name,
            hashed_password=hash_password(settings.seed_admin_password),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        logger.info("Seeded admin user %s", settings.seed_admin_email)


def init_db() -> None:
    """Idempotently initialize the database.

    pgvector-specific steps (extension + HNSW index) are skipped on non-Postgres
    dialects so the same code path also works in SQLite local-dev mode.
    """
    is_postgres = engine.dialect.name == "postgresql"
    if is_postgres:
        _enable_pgvector()
    Base.metadata.create_all(bind=engine)
    if is_postgres:
        _create_vector_index()
    else:
        logger.info("Non-Postgres dialect (%s): skipping pgvector setup", engine.dialect.name)
    _seed_admin()
    logger.info("Database initialization complete")


if __name__ == "__main__":  # pragma: no cover
    from app.core.logging import configure_logging

    configure_logging()
    init_db()
