# 02 — System Architecture

## Overview
The system is a three-tier application: a **Streamlit** presentation tier, a **FastAPI**
application tier, and a **PostgreSQL + pgvector** data tier. The AI capabilities (chat
generation and embeddings) are external/optional dependencies hidden behind provider
interfaces.

```mermaid
flowchart TB
    subgraph Presentation["Presentation tier — Streamlit :8501"]
        V[Views: login / chat / documents / admin]
        AC[lib/api_client.py]
    end

    subgraph Application["Application tier — FastAPI :8000"]
        direction TB
        R[API routers /api/v1]
        D[Dependencies: auth, roles, db]
        S[Services]
        RP[Repositories]
        P[Provider factory]
        LLMP{{LLMProvider}}
        EMBP{{EmbeddingProvider}}
        RG[RAG components]
    end

    subgraph Data["Data tier — dialect-aware"]
        PG[(PostgreSQL + pgvector<br/>Vector col + HNSW)]
        SQ[(SQLite — local dev<br/>JSON col + Python cosine)]
        UP[(Upload volume / object store)]
    end

    EXT[(OpenRouter — chat LLM)]

    V --> AC -->|HTTPS REST + NDJSON| R
    R --> D --> S
    S --> RP --> PG
    RP -.local dev.-> SQ
    S --> RG --> P
    P --> LLMP
    P --> EMBP
    LLMP -->|openrouter / echo| EXT
    EMBP -->|local ST / openai / hash| PG
    S -->|store files| UP
```

> The **Provider factory** selects concrete implementations from config (Strategy pattern):
> chat = `openrouter` | `echo`; embeddings = `local` (sentence-transformers) | `openai` |
> `hash` (torch-free, for local dev). Storage is **dialect-aware** — real pgvector + HNSW on
> PostgreSQL, a JSON column + in-Python cosine on SQLite for the zero-infra local mode.

## Clean Architecture layering
Dependencies point **inward**. Outer layers depend on inner abstractions, never the reverse.

```mermaid
flowchart LR
    API[API layer<br/>routers, schemas, deps] --> SVC[Service layer<br/>business logic]
    SVC --> REPO[Repository layer<br/>data access]
    SVC --> PABS[Provider interfaces<br/>LLMProvider / EmbeddingProvider]
    REPO --> ORM[(ORM models + DB)]
    PABS -. implemented by .-> IMPL[OpenRouter / local / OpenAI]
```

| Layer | Responsibility | Key modules |
|-------|----------------|-------------|
| **API** | HTTP transport, validation, auth deps, error mapping | `app/api/v1/*`, `app/api/deps.py`, `app/schemas/*` |
| **Services** | Business logic / orchestration | `app/services/*` |
| **Repositories** | Data access (CRUD + vector search) | `app/repositories/*` |
| **Providers** | Vendor-agnostic AI (LLM + embeddings) | `app/providers/*` |
| **RAG** | Extraction, chunking, retrieval | `app/rag/*` |
| **Core** | Config, security, logging, exceptions | `app/core/*` |
| **Models** | SQLAlchemy ORM | `app/models/*` |

## Design principles applied
- **SOLID** — each service has a single responsibility; the AI layer is open for extension
  (new providers) but closed for modification (interfaces in `providers/base.py`);
  the **Dependency Inversion Principle** is realized by services depending on
  `LLMProvider` / `EmbeddingProvider`, not concrete vendors.
- **Separation of concerns** — domain errors (`core/exceptions.py`) are transport-agnostic
  and translated to HTTP only at the API boundary.
- **12-factor config** — all configuration via environment variables (`core/config.py`).

## Request flow (synchronous REST)
```mermaid
sequenceDiagram
    participant FE as Streamlit
    participant API as FastAPI router
    participant DEP as Dependencies
    participant SVC as Service
    participant REPO as Repository
    participant DB as Postgres

    FE->>API: HTTP request (+ Bearer token)
    API->>DEP: resolve get_db / get_current_user / require_admin
    DEP-->>API: Session + authenticated User
    API->>SVC: call business method
    SVC->>REPO: query / persist
    REPO->>DB: SQL
    DB-->>REPO: rows
    REPO-->>SVC: ORM objects
    SVC-->>API: result
    API-->>FE: JSON (commit on success via get_db)
```

## Deployment topology
Three containers orchestrated by Docker Compose on a shared network; the frontend talks to
the backend by service name, the backend talks to the DB by service name. Persistent volumes
hold the database and uploaded files. See [09 — Deployment Guide](09-deployment-guide.md).

## Technology choices & rationale
| Choice | Rationale |
|--------|-----------|
| FastAPI | Async, typed, automatic OpenAPI docs, first-class dependency injection |
| pgvector | Vector search **inside** Postgres — one datastore, transactional consistency |
| sentence-transformers | Free, local, no per-token cost; good quality for retrieval |
| OpenRouter | Free, OpenAI-compatible chat models; easy to swap |
| Streamlit | Rapid, Python-native UI ideal for internal tools and demos |
