"""Application configuration.

All runtime configuration is sourced from environment variables (12-factor app).
Values are validated and typed via ``pydantic-settings`` so misconfiguration fails
fast at startup rather than at request time.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings loaded from the environment / ``.env``."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------ App
    app_name: str = "AI IT Support Copilot"
    app_env: Literal["development", "staging", "production"] = "development"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    log_json: bool = True

    # --------------------------------------------------------------- Security
    # 32+ char random secret. Generate with: openssl rand -hex 32
    jwt_secret_key: str = Field(default="CHANGE_ME_IN_PRODUCTION_use_openssl_rand_hex_32")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 8  # 8 hours

    # Seed administrator created on first startup if absent.
    seed_admin_email: str = "admin@example.com"
    seed_admin_password: str = "ChangeMe123!"
    seed_admin_name: str = "Administrator"

    # --------------------------------------------------------------- Database
    database_url: str = Field(
        default="postgresql+psycopg://copilot:copilot@db:5432/copilot",
        description="SQLAlchemy database URL (use the psycopg v3 driver).",
    )
    db_pool_size: int = 5
    db_max_overflow: int = 10

    # ----------------------------------------------------------------- LLM
    # OpenRouter is OpenAI-API-compatible; we point the OpenAI SDK at its base URL.
    llm_provider: Literal["openrouter", "openai", "echo"] = "openrouter"
    openrouter_api_key: str = Field(default="")
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    # A capable free model on OpenRouter. Override per environment.
    llm_model: str = "meta-llama/llama-3.3-70b-instruct:free"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 1024
    llm_request_timeout: int = 60
    # Optional attribution headers recommended by OpenRouter.
    openrouter_referer: str = "https://github.com/your-org/ai-it-support-copilot"
    openrouter_title: str = "AI IT Support Copilot"

    # ----------------------------------------------------------- Embeddings
    # OpenRouter has no usable embeddings endpoint, so we default to a local,
    # zero-cost sentence-transformers model. Swap to "openai" + a key to use
    # text-embedding-3-large (set embedding_dim=3072 accordingly).
    embedding_provider: Literal["local", "openai", "hash"] = "local"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384
    openai_api_key: str = Field(default="")
    openai_base_url: str = "https://api.openai.com/v1"

    # ------------------------------------------------------------------ RAG
    chunk_size: int = 1000
    chunk_overlap: int = 150
    retrieval_top_k: int = 5
    # Minimum cosine similarity for a chunk to be considered relevant (0..1).
    retrieval_min_score: float = 0.25

    # -------------------------------------------------------------- Uploads
    upload_dir: str = "/data/uploads"
    max_upload_mb: int = 25
    allowed_extensions: tuple[str, ...] = (".pdf", ".docx", ".txt")

    # ------------------------------------------------------------------ CORS
    # Stored as a raw string to avoid pydantic-settings' JSON parsing of
    # list-typed env vars; exposed as a list via ``cors_origins`` below.
    cors_origins_raw: str = Field(default="*", alias="CORS_ORIGINS")

    @property
    def cors_origins(self) -> list[str]:
        """CORS origins parsed from a comma-separated string."""
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    """Return a cached singleton ``Settings`` instance."""
    return Settings()


settings = get_settings()
