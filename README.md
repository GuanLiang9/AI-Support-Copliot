# 🛠️ AI IT Support Copilot

[![GitHub](https://img.shields.io/badge/GitHub-GuanLiang9%2FAI--Support--Copliot-blue?logo=github)](https://github.com/GuanLiang9/AI-Support-Copliot)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi)
![Streamlit](https://img.shields.io/badge/Streamlit-1.41-FF4B4B?logo=streamlit)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL%20+%20pgvector-16-4169E1?logo=postgresql)
![Docker](https://img.shields.io/badge/Docker%20Compose-ready-2496ED?logo=docker)

An enterprise-grade AI assistant that answers IT support questions grounded in your
company's own documentation (SOPs, runbooks, troubleshooting guides, policies). Upload
PDFs, Word docs and text files; employees then ask natural-language questions and receive
accurate, **cited** answers retrieved from the approved knowledge base — reducing repetitive
load on IT teams.

Built to demonstrate production engineering practice: clean architecture, SOLID design,
typed code, tests, structured logging, audit trails, and one-command Docker deployment.

---

## ✨ Features

| Area | Capabilities |
|------|--------------|
| **Auth** | JWT (OAuth2 password flow), bcrypt hashing, role-based access (`admin` / `user`) |
| **Documents** | Upload PDF / DOCX / TXT, list, delete, reindex; async indexing with status tracking |
| **RAG** | Text extraction → chunking → embeddings → pgvector storage → similarity retrieval → grounded generation |
| **Chat** | Natural-language Q&A, **streaming** responses, source citations, conversation history, follow-ups |
| **Admin** | Dashboard (documents / users / chats / top questions), user management |
| **Audit** | Append-only log of uploads, questions and user actions |
| **Deploy** | Dockerized backend + frontend + pgvector DB via Docker Compose; 12-factor config |

---

## 🧱 Tech stack

- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2.0
- **Frontend:** Streamlit
- **Database:** PostgreSQL 16 + **pgvector**
- **LLM:** OpenRouter (free models, OpenAI-compatible) — swappable to OpenAI / Anthropic
- **Embeddings:** local `sentence-transformers` (zero-cost) — swappable to OpenAI `text-embedding-3-large`
- **Doc processing:** LangChain text splitters, pypdf, python-docx

> **Why local embeddings?** OpenRouter exposes only chat completions, not a usable
> embeddings endpoint. To keep the stack free and self-contained we embed locally with
> `all-MiniLM-L6-v2`. The AI layer sits behind `LLMProvider` / `EmbeddingProvider`
> interfaces, so switching to OpenAI embeddings is an env-var change (see `.env.example`).

---

## 🏗️ Architecture

```mermaid
flowchart LR
    subgraph Client
        U[User / Admin]
    end
    subgraph Frontend["Streamlit Frontend :8501"]
        UI[Views: login / chat / documents / admin]
        AC[API client]
    end
    subgraph Backend["FastAPI Backend :8000"]
        API[API routers v1]
        SVC[Services]
        REPO[Repositories]
        PROV[Providers: LLM + Embeddings]
        RAG[RAG: extract / chunk / retrieve]
    end
    subgraph Data
        PG[(PostgreSQL + pgvector)]
        FS[(Upload volume)]
    end
    OR[(OpenRouter LLM)]

    U --> UI --> AC -->|REST / NDJSON stream| API
    API --> SVC --> REPO --> PG
    SVC --> RAG --> PROV
    PROV -->|chat| OR
    PROV -->|embeddings| PG
    SVC --> FS
```

**Layering (Clean Architecture):** `API → Services → Repositories → DB`, with the AI
vendor hidden behind provider interfaces (Dependency Inversion). See
[docs/02-system-architecture.md](docs/02-system-architecture.md).

---

## 🔄 RAG pipeline (high level)

```mermaid
flowchart TD
    A[Upload PDF/DOCX/TXT] --> B[Extract Text]
    B --> C[Chunk Text]
    C --> D[Generate Embeddings]
    D --> E[Store in pgvector]
    Q[User Question] --> F[Embed Query]
    F --> G[Cosine top-k retrieval]
    E --> G
    G --> H[Assemble grounded prompt]
    H --> I[LLM generates streamed answer + citations]
```

---

## 🗃️ Data model (ER)

```mermaid
erDiagram
    USERS ||--o{ DOCUMENTS : uploads
    USERS ||--o{ CONVERSATIONS : owns
    USERS ||--o{ AUDIT_LOGS : performs
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : split_into
    CONVERSATIONS ||--o{ MESSAGES : contains
    MESSAGES ||--o{ MESSAGE_CITATIONS : grounded_by
    DOCUMENT_CHUNKS ||--o{ MESSAGE_CITATIONS : cited_in

    USERS { uuid id PK; string email UK; string hashed_password; enum role; bool is_active }
    DOCUMENTS { uuid id PK; string filename; enum status; int chunk_count; uuid uploaded_by FK }
    DOCUMENT_CHUNKS { uuid id PK; uuid document_id FK; int chunk_index; text content; vector embedding }
    CONVERSATIONS { uuid id PK; uuid user_id FK; string title }
    MESSAGES { uuid id PK; uuid conversation_id FK; enum role; text content }
    MESSAGE_CITATIONS { uuid id PK; uuid message_id FK; uuid chunk_id FK; float score }
    AUDIT_LOGS { uuid id PK; uuid user_id FK; string action; jsonb details }
```

---

## 🚀 Quick start

```bash
# 0. Clone
git clone https://github.com/GuanLiang9/AI-Support-Copliot.git
cd AI-Support-Copliot

# 1. Configure
cp .env.example .env
# edit .env: set JWT_SECRET_KEY (openssl rand -hex 32) and OPENROUTER_API_KEY

# 2. Launch the full stack
docker compose up --build        # or: make up

# 3. Open the apps
#    Frontend : http://localhost:8501
#    API docs : http://localhost:8000/docs
#    Sign in  : admin@example.com / ChangeMe123!  (from .env, change immediately)
```

Want to try it **without any API key**? Set `LLM_PROVIDER=echo` in `.env` — the RAG
pipeline runs end-to-end with a deterministic stub responder.

See the full [Deployment Guide](docs/09-deployment-guide.md).

### 🪶 Local dev — no Docker, no Postgres, no API key

For a zero-infra run on a bare machine (handy for a quick look or on a locked-down host),
the app supports a fully self-contained dev mode: **SQLite** instead of pgvector, a
torch-free **hash** embedding provider, and the **echo** LLM. The full pipeline (auth →
upload → chunk → embed → retrieve → cite → stream) runs unchanged.

```bash
python -m venv .venv && . .venv/Scripts/activate    # Windows; use bin/activate on *nix
pip install -r backend/requirements-dev.txt -r frontend/requirements.txt

# backend/.env  (minimal)
#   JWT_SECRET_KEY=<openssl rand -hex 32>
#   DATABASE_URL=sqlite:///./dev.db
#   LLM_PROVIDER=echo
#   EMBEDDING_PROVIDER=hash
#   EMBEDDING_DIM=256
#   RETRIEVAL_MIN_SCORE=0.0

cd backend && uvicorn app.main:app --port 8000          # API  → :8000/docs
cd frontend && streamlit run app.py --server.port 8501  # UI   → :8501
```

Hash embeddings capture only lexical overlap (good enough to demo retrieval); switch
`EMBEDDING_PROVIDER=local` + a real `LLM_PROVIDER` for production-quality answers.

---

## 🧪 Tests

```bash
# Unit tests (no DB / network required)
cd backend && pytest tests/unit -q

# Integration tests (need a pgvector Postgres)
docker run -d -p 5433:5432 -e POSTGRES_PASSWORD=pg pgvector/pgvector:pg16
TEST_DATABASE_URL=postgresql+psycopg://postgres:pg@localhost:5433/postgres \
    pytest tests/integration -q
```

---

## 📚 Documentation

| # | Document |
|---|----------|
| 01 | [Executive Summary](docs/01-executive-summary.md) |
| 02 | [System Architecture](docs/02-system-architecture.md) |
| 03 | [Functional Design](docs/03-functional-design.md) |
| 04 | [Technical Design](docs/04-technical-design.md) |
| 05 | [RAG Workflow](docs/05-rag-workflow.md) |
| 06 | [Authentication Workflow](docs/06-authentication-workflow.md) |
| 07 | [Document Ingestion Workflow](docs/07-document-ingestion-workflow.md) |
| 08 | [Chat Workflow](docs/08-chat-workflow.md) |
| 09 | [Deployment Guide](docs/09-deployment-guide.md) |
| 10 | [Troubleshooting Guide](docs/10-troubleshooting-guide.md) |
| 11 | [User Guide](docs/11-user-guide.md) |
| 12 | [Admin Guide](docs/12-admin-guide.md) |
| 13 | [Project Audit](docs/13-project-audit.md) — candid architecture/security/scalability/performance/cost/portfolio review with scores |
| 14 | [Portfolio & Interview Kit](docs/14-portfolio-kit.md) — STAR résumé bullets, LinkedIn/GitHub copy, interview Q&A, plain-language component guide |

---

## 🔐 Security at a glance

- Passwords hashed with **bcrypt**; never stored or logged in plaintext.
- **JWT** access tokens (HS256) with role claims; configurable expiry.
- Role-gated endpoints (`require_admin`); least-privilege by default.
- Upload validation (type + size); files stored outside the web root.
- LLM grounded strictly on retrieved context with an explicit "I don't know" guardrail.
- Append-only **audit log** for uploads, questions and admin actions.

Full details: [docs/04-technical-design.md](docs/04-technical-design.md#security-considerations).

---

## 🗺️ Roadmap

- Hybrid search (BM25 + vector) and a re-ranking stage
- Per-document access control / tenancy
- Feedback loop (thumbs up/down) feeding retrieval evaluation
- Alembic migrations + CI pipeline
- SSO (OIDC) and refresh tokens
- Observability (OpenTelemetry traces, token-usage metrics)

---

## 📂 Project structure

```
backend/   FastAPI app (api / services / repositories / providers / rag / models)
frontend/  Streamlit app (views + API client)
docs/      12 design & operations documents (with Mermaid diagrams)
docker-compose.yml, .env.example, Makefile
```

## 🔏 Privacy note

Documents and questions are sent to the configured LLM provider (OpenRouter/OpenAI) for
answer generation. Review your provider's data-handling terms before uploading sensitive
material; embeddings are computed locally and never leave your infrastructure.
