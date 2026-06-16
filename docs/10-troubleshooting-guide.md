# 10 — Troubleshooting Guide

## Diagnostic first steps
```bash
docker compose ps          # are all three services up & healthy?
docker compose logs -f backend
curl http://localhost:8000/health
```

## Common issues

### Backend won't start / DB connection errors
- **Symptom:** backend exits, logs show `connection refused` / `could not connect`.
- **Cause:** DB not ready, or wrong `DATABASE_URL`.
- **Fix:** ensure `db` is healthy (`docker compose ps`); compose already gates the backend on a
  DB healthcheck. For non-Docker runs, confirm host/port and that the driver is
  `postgresql+psycopg://`.

### `type "vector" does not exist`
- **Cause:** the pgvector extension isn't installed in the database.
- **Fix:** use the `pgvector/pgvector:pg16` image (compose default). `init_db` runs
  `CREATE EXTENSION IF NOT EXISTS vector` automatically on startup.

### Embedding dimension mismatch
- **Symptom:** `EMBEDDING_DIM=384 but model produces N-dim vectors`, or insert errors on
  `document_chunks.embedding`.
- **Cause:** `EMBEDDING_DIM` doesn't match the active embedding model.
- **Fix:** set `EMBEDDING_DIM` to the model's dimension (MiniLM = 384, OpenAI
  text-embedding-3-large = 3072). Changing it requires **recreating** the vector column and
  reindexing all documents (drop the table/volume in dev).

### Document stuck in `pending` or shows `failed`
- **Pending:** the background task hasn't finished — refresh; large files take longer.
- **Failed:** open the document; the `error` field explains why (e.g. scanned PDF with no text
  layer, corrupt file, unsupported content). Fix the source and **Reindex**.
- Scanned/image-only PDFs have no extractable text → OCR is out of scope (roadmap).

### Chat returns "I don't have that information"
- Expected when no chunk clears `RETRIEVAL_MIN_SCORE`. Options:
  - Confirm a relevant document is `indexed`.
  - Lower `RETRIEVAL_MIN_SCORE` or raise `RETRIEVAL_TOP_K`.
  - Re-phrase the question with terms used in the docs.

### LLM errors / empty answers (502 provider_error)
- **Cause:** missing/invalid `OPENROUTER_API_KEY`, rate limiting, or an unavailable model.
- **Fix:** verify the key and `LLM_MODEL`; free models are rate-limited (the client retries with
  backoff). To debug the rest of the stack without the LLM, set `LLM_PROVIDER=echo`.

### 401 Unauthorized everywhere
- Token expired or `JWT_SECRET_KEY` changed (invalidates existing tokens). Log in again.

### 403 Forbidden on admin actions
- The signed-in user is a `user`, not an `admin`. Use an admin account or have an admin elevate
  the role from the dashboard.

### Frontend can't reach backend
- **Symptom:** "Connection refused" in the UI.
- **Fix:** in Docker, `BACKEND_API_URL` must be `http://backend:8000` (service name), not
  `localhost`. For local dev, point it at `http://localhost:8000`.

### Slow first request after deploy
- The embedding model loads lazily on first use. It's pre-downloaded into the image, but the
  first call still loads it into memory. Subsequent requests are fast.

## Log reference
Logs are structured JSON (`LOG_JSON=true`). Useful actions to grep in the audit log:
`login`, `document_upload`, `document_reindex`, `document_delete`, `question_asked`,
`user_create`.

## Still stuck?
1. Reproduce with `LLM_PROVIDER=echo` to isolate AI-provider issues from app issues.
2. Check `docker compose logs backend` for the JSON error with `code`/`message`.
3. In dev, reset state with `make clean` (⚠️ deletes the database and uploads).
