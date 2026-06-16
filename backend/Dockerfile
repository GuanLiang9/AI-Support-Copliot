# syntax=docker/dockerfile:1
# ---- Backend image: FastAPI + RAG ----
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    # Cache the sentence-transformers model inside the image layer.
    HF_HOME=/opt/models \
    SENTENCE_TRANSFORMERS_HOME=/opt/models

WORKDIR /app

# System deps: build tools for psycopg/bcrypt wheels are bundled, but libgomp is
# needed by torch/sentence-transformers at runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Pre-download the default embedding model so first request is fast and the
# container works offline. Override EMBEDDING_MODEL at build arg if desired.
ARG EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
RUN python -c "from sentence_transformers import SentenceTransformer; \
SentenceTransformer('${EMBEDDING_MODEL}')"

COPY . .

# Run as a non-root user.
RUN useradd --create-home appuser \
    && mkdir -p /data/uploads /opt/models \
    && chown -R appuser:appuser /app /data /opt/models
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
