# 09 — Deployment Guide

## Prerequisites
- Docker + Docker Compose v2
- An **OpenRouter API key** (free tier works) — or set `LLM_PROVIDER=echo` to run with no key
- ~2 GB free disk (Python images + the embedding model layer)

## 1. Configure
```bash
cp .env.example .env
```
Edit `.env` and set at minimum:
```ini
JWT_SECRET_KEY=<output of: openssl rand -hex 32>
OPENROUTER_API_KEY=sk-or-...
SEED_ADMIN_EMAIL=you@company.com
SEED_ADMIN_PASSWORD=<a strong password>
```

## 2. Launch
```bash
docker compose up --build        # foreground
# or
make up-d                        # background
```
Compose starts three services:

```mermaid
flowchart LR
    subgraph compose["docker compose"]
        FE[frontend :8501] --> BE[backend :8000]
        BE --> DB[(db :5432<br/>pgvector/pgvector:pg16)]
    end
    BE -. volume .-> UP[(uploads)]
    DB -. volume .-> PD[(pgdata)]
```

On first start the backend runs `init_db`: enables `vector`, creates tables, builds the HNSW
index, and seeds the admin account.

## 3. Verify
| Check | URL / command |
|-------|---------------|
| Backend health | `curl http://localhost:8000/health` → `{"status":"ok"}` |
| API docs | http://localhost:8000/docs |
| Frontend | http://localhost:8501 |
| DB ready | `docker compose ps` → `db` healthy |

Log in with your seed admin credentials, upload a document, wait for status `indexed`, then ask
a question.

## Configuration reference
All variables live in `.env` (see `.env.example` for the annotated list). Highlights:

| Variable | Notes |
|----------|-------|
| `DATABASE_URL` | Overridden by compose to target the `db` service |
| `LLM_PROVIDER` / `LLM_MODEL` | `openrouter` (default) / `echo` for offline |
| `EMBEDDING_PROVIDER` / `EMBEDDING_DIM` | `local`/384 by default; OpenAI = 3072 |
| `MAX_UPLOAD_MB` | Per-file upload limit |
| `CORS_ORIGINS` | Lock down in production |

## Production hardening
```mermaid
flowchart TB
    Internet --> LB[TLS reverse proxy<br/>nginx / Traefik / cloud LB]
    LB --> FE[frontend]
    LB --> BE[backend]
    BE --> DB[(managed Postgres + pgvector)]
```
- **TLS everywhere** — terminate HTTPS at a reverse proxy; never expose 8000/8501 raw.
- **Secrets** — inject via your platform's secret manager, not a committed `.env`.
- **Managed Postgres** with backups; pin/enable the pgvector extension.
- **Restrict CORS** to the frontend origin; set `APP_ENV=production`.
- **Scale** the backend horizontally (stateless); move ingestion to a worker queue for heavy
  loads. Persist uploads on shared/object storage if running multiple backend replicas.
- **Observability** — ship JSON logs to your aggregator; add OpenTelemetry (roadmap).

## Upgrades & data
- Code upgrade: `git pull && docker compose up --build -d`.
- Data persists in the `pgdata` and `uploads` named volumes across restarts.
- **Destroy everything:** `make clean` (`docker compose down -v`) — removes volumes/data.

## Running without Docker (dev)

### Option A — local Postgres, full fidelity
```bash
# DB
docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=copilot -e POSTGRES_USER=copilot \
  -e POSTGRES_DB=copilot pgvector/pgvector:pg16
# Backend
cd backend && pip install -r requirements.txt
DATABASE_URL=postgresql+psycopg://copilot:copilot@localhost:5432/copilot \
  uvicorn app.main:app --reload
# Frontend
cd frontend && pip install -r requirements.txt
BACKEND_API_URL=http://localhost:8000 streamlit run app.py
```

### Option B — zero-infra local mode (SQLite, no Postgres, no API key)
For a quick run on a bare machine. Uses SQLite, torch-free hash embeddings and the `echo` LLM,
so the full pipeline runs with **no database server and no external dependencies**.

```bash
python -m venv .venv && . .venv/Scripts/activate     # Windows; bin/activate on *nix
pip install -r backend/requirements-dev.txt -r frontend/requirements.txt

# backend/.env :  JWT_SECRET_KEY=<openssl rand -hex 32>
#                 DATABASE_URL=sqlite:///./dev.db
#                 LLM_PROVIDER=echo   EMBEDDING_PROVIDER=hash   EMBEDDING_DIM=256
#                 RETRIEVAL_MIN_SCORE=0.0
cd backend && uvicorn app.main:app --port 8000
cd frontend && streamlit run app.py --server.port 8501
```

```mermaid
flowchart LR
    subgraph A["Option A — local Postgres"]
        uA[uvicorn :8000] --> pgA[(Postgres + pgvector)]
        stA[streamlit :8501] --> uA
    end
    subgraph B["Option B — zero-infra (SQLite)"]
        uB[uvicorn :8000] --> dbB[(SQLite dev.db<br/>JSON vectors)]
        stB[streamlit :8501] --> uB
    end
```

> Option B trades retrieval/answer **quality** (hash embeddings + echo LLM) for **zero setup** —
> it proves the plumbing. Use Docker or Option A with real providers for production-quality
> answers. See the [Local dev section in the README](../README.md#-local-dev--no-docker-no-postgres-no-api-key).
