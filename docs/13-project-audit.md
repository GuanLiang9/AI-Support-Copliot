# 13 — Project Audit

A candid, evidence-based audit of the AI IT Support Copilot from three perspectives:
**Senior AI Engineer** (is the RAG/AI engineering sound?), **Principal Software Architect**
(is the system well-designed and scalable?), and **Hiring Manager** (does this demonstrate
hireable skill?). Scores are deliberately honest — a portfolio project that scores itself 10/10
everywhere signals poor judgment. Each finding cites real code so it is defensible in an
interview.

## Scorecard

| # | Category | Score | One-line verdict |
|---|----------|:-----:|------------------|
| 1 | Architecture | **7.5 / 10** | Genuinely clean layering + provider abstraction; lacks DI container, migrations, domain/ORM separation |
| 2 | Security | **6.0 / 10** | Solid fundamentals (bcrypt, JWT, RBAC, audit); missing refresh tokens, rate limiting, secret hygiene |
| 3 | Scalability | **5.5 / 10** | pgvector is sound; ingestion + uploads are single-node, no queue/worker |
| 4 | Performance | **6.5 / 10** | HNSW + batched embeds are good; N+1 lazy loads, no caching, cold-start latency |
| 5 | Cost | **8.0 / 10** | Free LLM + zero-cost local embeddings + single datastore; no token metering/caching |
| 6 | Portfolio impact | **8.0 / 10** | Broad, documented, runs end-to-end; no live demo, no CI |
| | **Overall** | **6.9 / 10** | **Strong mid/senior portfolio piece; a few targeted upgrades reach enterprise-grade** |

---

## 1. Architecture Review — 7.5 / 10

**Strengths**
- **Real Clean Architecture.** Dependencies point inward: `API → Services → Repositories → DB`,
  with the AI vendor hidden behind interfaces. See the layer split in
  [backend/app/](../backend/app/): `api/`, `services/`, `repositories/`, `providers/`, `rag/`.
- **Dependency Inversion done properly.** Services depend on the `LLMProvider` /
  `EmbeddingProvider` ABCs in [providers/base.py](../backend/app/providers/base.py), never on a
  vendor. [providers/factory.py](../backend/app/providers/factory.py) is the single composition
  point. Adding Anthropic Claude is one new file + one branch — this is the Strategy + Factory
  pattern applied correctly.
- **Transport-agnostic domain errors.** Services raise `NotFoundError` /
  `PermissionDeniedError` ([core/exceptions.py](../backend/app/core/exceptions.py)); HTTP
  mapping happens only at the boundary. The core logic doesn't import FastAPI status codes.
- **Repository pattern** with a generic base ([repositories/base.py](../backend/app/repositories/base.py))
  keeps data access out of services.

**Gaps (and the senior-level fix)**
- **No DI container.** Services instantiate their own repositories
  (`self.users = UserRepository(db)` in [services/auth_service.py](../backend/app/services/auth_service.py)).
  Fine at this size, but a `Depends`-based provider or a lightweight container would make
  services unit-testable without reaching into constructors.
- **Business logic leaks into a couple of routes.** The upload route commits and orchestrates
  the background task directly ([api/v1/documents.py](../backend/app/api/v1/documents.py)) rather
  than delegating the whole use-case to the service. The unit-of-work boundary is split between
  `get_db` and ad-hoc `db.commit()` calls.
- **ORM models double as domain entities.** [models/](../backend/app/models/) objects are passed
  around and serialized. A true hexagonal design separates persistence models from domain
  entities; here they're fused (a pragmatic trade-off, worth naming in an interview).
- **No migrations.** Schema is created via `Base.metadata.create_all`
  ([db/init_db.py](../backend/app/db/init_db.py)). Production needs **Alembic** for versioned,
  reversible schema changes.

> **To reach enterprise-grade:** add Alembic migrations; introduce a service-factory dependency;
> move the upload use-case fully into `DocumentService`; consider DTO/entity separation if the
> domain grows.

---

## 2. Security Review — 6.0 / 10

**Strengths**
- **Password hygiene:** bcrypt via passlib, constant-ish auth path to blunt user enumeration
  ([services/auth_service.py](../backend/app/services/auth_service.py) `authenticate`).
- **Stateless JWT** with role claims, expiry enforced
  ([core/security.py](../backend/app/core/security.py)); role re-validated against the DB user on
  every request ([api/deps.py](../backend/app/api/deps.py) `get_current_user`).
- **RBAC** via a `require_admin` guard; admin routes reject `user` tokens with 403 (verified
  live).
- **Upload validation:** extension + size checks, files stored by UUID outside the web root
  ([services/document_service.py](../backend/app/services/document_service.py)).
- **Append-only audit log** of logins, uploads, questions, user actions
  ([services/audit_service.py](../backend/app/services/audit_service.py)).
- **Anti-hallucination guardrail** is a security-adjacent win: the system prompt restricts
  answers to retrieved context ([services/rag_service.py](../backend/app/services/rag_service.py)).

**Gaps (ranked by risk)**
- **Default secrets in code.** `jwt_secret_key` and seed admin creds have insecure defaults in
  [core/config.py](../backend/app/core/config.py). Acceptable for dev, dangerous if shipped.
  Need fail-closed behavior in production (refuse to boot with the default secret) + a secret
  manager.
- **No token refresh or revocation.** A single long-lived (8h) access token; no refresh tokens,
  no deny-list. Logout is client-side only.
- **No rate limiting / brute-force protection** on `/auth/login` or chat. An attacker can spray
  credentials freely.
- **`CORS_ORIGINS=*`** default ([core/config.py](../backend/app/core/config.py)) — must be locked
  to the frontend origin in production.
- **No per-document authorization.** Any authenticated user can query any indexed content; the
  data model has no tenancy/ACL on documents or chunks.
- **JWT stored in Streamlit `session_state`** ([frontend/views/login.py](../frontend/views/login.py))
  — server-side memory, but worth noting the token lifecycle isn't hardened.
- **TLS is out of scope** (left to a reverse proxy) — correct, but must be stated as a deployment
  requirement.

> **To reach enterprise-grade:** refuse to start on default `JWT_SECRET_KEY` in prod; add refresh
> tokens + revocation list; add rate limiting (e.g. slowapi/Redis); restrict CORS; add
> document-level ACLs; integrate a secret manager (AWS Secrets Manager / Vault).

---

## 3. Scalability Review — 5.5 / 10

**Strengths**
- **pgvector + HNSW** ([db/init_db.py](../backend/app/db/init_db.py)) gives sub-linear ANN search
  that scales to large corpora; vectors and relational data share one transactional store.
- **Stateless backend** (JWT) — the API tier itself scales horizontally.
- **Batched embedding** (`_EMBED_BATCH = 64` in
  [services/ingestion_service.py](../backend/app/services/ingestion_service.py)) bounds memory.

**Gaps (the real bottlenecks)**
- **Ingestion uses FastAPI `BackgroundTasks`** — in-process, same node, no retries, lost on
  restart ([api/v1/documents.py](../backend/app/api/v1/documents.py) →
  [services/ingestion_service.py](../backend/app/services/ingestion_service.py) `run_ingestion`).
  This is the #1 scaling limitation; the code comment already flags moving to Celery/RQ.
- **Uploads on local disk** (`UPLOAD_DIR`) — not shared across replicas. Multiple backend pods
  couldn't see each other's files. Needs object storage (S3/GCS).
- **Synchronous embedding** during ingestion blocks the worker; no parallelism across documents.
- **Streamlit doesn't scale horizontally** cleanly (session affinity, single-process model) —
  fine for internal tools, a constraint for large user bases.
- **No caching layer** (Redis) for embeddings, hot queries, or sessions.

```mermaid
flowchart LR
    subgraph current["Current (single-node ingestion)"]
        A1[Upload] --> B1[FastAPI BackgroundTask]
        B1 --> C1[(Local disk)]
        B1 --> D1[(Postgres)]
    end
    subgraph target["Enterprise (decoupled)"]
        A2[Upload] --> Q[(Queue: Redis/RabbitMQ)]
        Q --> W1[Worker 1]
        Q --> W2[Worker N]
        W1 --> S[(Object storage S3)]
        W1 --> D2[(Postgres + pgvector)]
    end
    current -.evolve.-> target
```

> **To reach enterprise-grade:** move ingestion to a **queue + worker pool** (Celery/RQ/Arq);
> store uploads in **object storage**; add **Redis** caching; consider a managed/replicated
> Postgres and read replicas; replace Streamlit with a scalable SPA if user count grows.

---

## 4. Performance Review — 6.5 / 10

**Strengths**
- **HNSW index** for fast cosine ANN on the hot path.
- **Embeddings computed locally** — no network round-trip per query embed.
- **Streaming responses** (NDJSON) improve *perceived* latency dramatically — first token shows
  quickly ([services/chat_service.py](../backend/app/services/chat_service.py) `stream`).
- **`selectinload`** used for conversation history to avoid N+1 there
  ([repositories/conversation_repository.py](../backend/app/repositories/conversation_repository.py)
  `get_with_messages`).

**Gaps**
- **N+1 in retrieval citation building.** `sc.chunk.document.filename` triggers a lazy load per
  retrieved chunk ([services/chat_service.py](../backend/app/services/chat_service.py) `prepare`,
  via [services/rag_service.py](../backend/app/services/rag_service.py)). With `top_k=5` that's a
  handful of extra queries per question — fix with a `joinedload` on the search query.
- **Embedding model cold-start.** First request loads the model into memory
  ([providers/local_embeddings.py](../backend/app/providers/local_embeddings.py), `cached_property`);
  mitigated by baking the model into the image, but the first call is still slow.
- **No query/answer caching.** Identical questions re-embed and re-call the LLM every time.
- **SQLite dev path** does a full-table Python cosine
  ([repositories/document_repository.py](../backend/app/repositories/document_repository.py)
  `_search_python`) — intentionally O(n), dev-only, but worth calling out.

> **To reach enterprise-grade:** `joinedload(DocumentChunk.document)` in the vector query; add a
> semantic answer cache (embedding-keyed) with TTL; warm the model at startup; add p50/p95
> latency metrics.

---

## 5. Cost Optimization Review — 8.0 / 10

**Strengths**
- **$0 LLM inference** via OpenRouter free models
  ([providers/openrouter_llm.py](../backend/app/providers/openrouter_llm.py)).
- **$0 embedding cost** — local sentence-transformers
  ([providers/local_embeddings.py](../backend/app/providers/local_embeddings.py)); embeddings
  never leave the infra (also a privacy win).
- **One datastore for rows + vectors** (pgvector) — no separate vector-DB bill or sync pipeline.
- **Provider swappability** means you can dial cost vs quality by env var, not code changes.
- **Hash embedding + echo LLM dev mode** lets contributors run the whole app with **zero**
  external spend ([providers/hash_embeddings.py](../backend/app/providers/hash_embeddings.py),
  [providers/echo_llm.py](../backend/app/providers/echo_llm.py)).

**Gaps**
- **No token-usage metering / budget guardrails** — if you switch to a paid model, there's no
  visibility or cap.
- **No answer caching** to avoid paying for repeat questions (overlaps with Performance).
- **No autoscaling-to-zero** consideration for idle deployments.

> **To reach enterprise-grade:** track tokens per request + per user; add monthly budget alerts;
> add an answer cache; document a cost model for the paid-provider path.

---

## 6. Portfolio Impact Review — 8.0 / 10

**Strengths (what a hiring manager actually rewards)**
- **End-to-end breadth:** auth, RBAC, RAG, streaming, admin analytics, audit, Docker — one
  candidate touching the whole stack.
- **It runs.** Verified login → upload → async index → streaming chat with citations → dashboard
  → RBAC 403, both via API and a working Streamlit UI.
- **Documentation maturity:** 12 design/ops docs with Mermaid architecture, ER, sequence and
  workflow diagrams — signals communication skill, which is rare and valued.
- **Engineering judgment on display:** the OpenRouter-has-no-embeddings → local-embeddings
  decision, and the dual-dialect pgvector/SQLite design, are exactly the kind of trade-off
  reasoning interviewers probe for.
- **Clean Git history** with descriptive commits.

**Gaps**
- **No live demo URL** — a one-click hosted demo (Render/Fly/Railway) dramatically increases
  recruiter conversion.
- **No CI/CD** — add GitHub Actions running `pytest` + `ruff` on PRs, with a green badge.
- **No coverage / quality badges** in the README.
- **Minor polish:** README had an encoding glitch (fixed); add screenshots/GIF of the UI.

> **To reach enterprise-grade portfolio:** deploy a live demo; add CI with badges; add a short
> demo GIF and a 60-second Loom walkthrough; pin the repo on your GitHub profile.

---

## Overall: 6.9 / 10 — Top 5 upgrades (highest ROI first)

1. **Decouple ingestion** → Celery/RQ worker + Redis queue + S3 object storage (fixes the
   biggest scalability gap and demonstrates distributed-systems thinking).
2. **Production secret hygiene & auth hardening** → fail-closed on default `JWT_SECRET_KEY`,
   refresh tokens + revocation, rate limiting, locked CORS.
3. **CI/CD + live demo** → GitHub Actions (pytest/ruff/badges) and a hosted demo URL — the
   single biggest portfolio-conversion boost.
4. **Alembic migrations** → versioned, reversible schema; removes the `create_all` smell.
5. **RAG quality + eval harness** → hybrid (BM25 + vector) retrieval, a re-ranker, and a small
   evaluation set measuring retrieval precision/recall and answer faithfulness.

---

## Refreshed system diagrams (current code)

### Architecture with provider Strategy + dual-dialect storage
```mermaid
flowchart TB
    subgraph FE["Streamlit :8501"]
        V[Views] --> AC[api_client]
    end
    subgraph BE["FastAPI :8000"]
        API[Routers v1] --> SVC[Services]
        SVC --> REPO[Repositories]
        SVC --> RAG[RAG: extract/chunk/retrieve]
        SVC --> PF[Provider factory]
        PF --> LLM{{LLMProvider}}
        PF --> EMB{{EmbeddingProvider}}
        LLM --- L1[openrouter]
        LLM --- L2[echo]
        EMB --- E1[local ST]
        EMB --- E2[openai]
        EMB --- E3[hash]
    end
    REPO --> DB{{Storage}}
    DB --- PG[(Postgres + pgvector<br/>Vector column + HNSW)]
    DB --- SQ[(SQLite<br/>JSON column + Python cosine)]
    AC -->|REST + NDJSON| API
    L1 -->|chat| OR[(OpenRouter)]
```

### Deployment — three modes
```mermaid
flowchart LR
    subgraph local["Local dev (no Docker)"]
        U1[uvicorn :8000] --> S1[(SQLite dev.db)]
        ST1[streamlit :8501] --> U1
    end
    subgraph compose["Docker Compose"]
        F2[frontend] --> B2[backend] --> D2[(pgvector pg16)]
    end
    subgraph prod["Production"]
        LB[TLS proxy] --> F3[frontend] & B3[backend]
        B3 --> D3[(managed Postgres + pgvector)]
        B3 --> OBJ[(object storage)]
        B3 --> Q3[(queue + workers)]
    end
```

### RAG retrieval — dual path
```mermaid
flowchart TD
    Q[Question] --> E[Embed query<br/>local / openai / hash]
    E --> DIA{DB dialect?}
    DIA -- postgresql --> PG[pgvector cosine_distance<br/>HNSW ORDER BY embedding &lt;=&gt; q]
    DIA -- sqlite --> PY[load chunks +<br/>in-Python cosine]
    PG --> F[filter &ge; min_score, take top_k]
    PY --> F
    F --> CTX[numbered CONTEXT prompt] --> GEN[LLM streams answer + citations]
```
