# 14 — Portfolio & Interview Kit

Everything you need to present this project: résumé bullets, profile copy, an interview Q&A
bank, and plain-language explanations of every component. Keep claims honest — every number
below maps to something real in the repo so you can defend it.

---

## Résumé bullets (STAR format)

Each bullet is structured **Situation → Task → Action → Result**. Use 3–4 on a résumé; pick the
ones that match the job description.

1. **RAG platform — end to end.**
   *Situation:* IT teams answer the same questions repeatedly from scattered SOPs and PDFs.
   *Task:* Build an assistant that answers from approved docs with citations.
   *Action:* Designed and built a production-style RAG system (FastAPI + PostgreSQL/pgvector +
   Streamlit) implementing the full pipeline — document extraction, chunking, embeddings, vector
   retrieval, and grounded generation with source citations.
   *Result:* A working app that deflects repetitive tickets, answers in seconds, and cites the
   exact source passage — verified end-to-end (login → upload → index → streaming chat).

2. **Vendor-agnostic AI layer (SOLID/DIP).**
   *Situation:* LLM/embedding vendors change fast and lock teams in.
   *Task:* Avoid coupling the app to any single provider.
   *Action:* Introduced `LLMProvider`/`EmbeddingProvider` interfaces with a factory, supporting
   OpenRouter, OpenAI, local sentence-transformers, plus offline `echo`/`hash` dev providers.
   *Result:* Swapping providers is a one-line env change; the app runs with **zero external cost
   or API keys** in local mode, and embeddings never leave the infrastructure.

3. **Streaming chat over a single HTTP response.**
   *Situation:* Users perceive slow AI when they wait for a full answer.
   *Task:* Stream tokens while still returning structured metadata (citations, ids).
   *Action:* Implemented an NDJSON streaming protocol (`meta` → `token`* → `done`) with FastAPI
   `StreamingResponse`, consumed live by the Streamlit UI.
   *Result:* First token renders almost immediately; citations and conversation history persist
   correctly without WebSockets.

4. **Clean, layered, tested codebase.**
   *Situation:* Portfolio code is often a single-file prototype.
   *Task:* Demonstrate maintainable, enterprise-style engineering.
   *Action:* Applied Clean Architecture (API → Services → Repositories → Providers), full type
   hints, structured JSON logging, domain exceptions, an 8-table schema, and unit + integration
   tests.
   *Result:* A codebase organized for change — new providers, endpoints, or storage backends slot
   in without touching unrelated layers.

5. **Runs anywhere — dual-dialect storage.**
   *Situation:* pgvector requires Postgres, which blocks quick local trials.
   *Task:* Let the same code run on a laptop with no infrastructure.
   *Action:* Made the embedding column and retrieval dialect-aware — real pgvector + HNSW on
   Postgres, JSON + in-Python cosine on SQLite — gated by the DB URL.
   *Result:* One command runs the full stack via Docker for production *or* SQLite for a
   zero-infra local demo, from one codebase.

6. **Security & governance built in.**
   *Situation:* Enterprise tools need access control and an audit trail.
   *Task:* Add authentication, roles, and traceability.
   *Action:* JWT (OAuth2 password flow) with bcrypt, role-based access (admin/user), upload
   validation, and an append-only audit log of uploads, questions, and user actions.
   *Result:* Admin-only management enforced (403 on violation), and every sensitive action is
   recorded with actor, IP, and timestamp.

---

## LinkedIn project description

> **AI IT Support Copilot — Enterprise RAG Assistant**
>
> Built a production-style AI assistant that answers employees' IT questions using a company's
> own documentation (SOPs, runbooks, policies), with inline source citations to keep answers
> trustworthy. The system implements a full Retrieval-Augmented Generation pipeline — document
> extraction, chunking, embeddings, vector search, and grounded generation — on a clean,
> layered architecture.
>
> **Stack:** Python · FastAPI · Streamlit · PostgreSQL + pgvector · SQLAlchemy · LangChain ·
> sentence-transformers · OpenRouter (OpenAI-compatible) · Docker Compose.
>
> **Highlights**
> • Vendor-agnostic AI layer (Strategy + Factory) — swap LLM/embedding providers via config
> • Token-streaming chat with source citations and conversation memory
> • Role-based auth (JWT/bcrypt), admin dashboard, and an append-only audit log
> • Dual-dialect storage: pgvector + HNSW in production, SQLite for a zero-infra local run
> • 12 design/ops docs with architecture, ER, sequence and workflow diagrams
>
> Engineered to be evaluated like real production software: SOLID principles, type hints,
> structured logging, error handling, and unit + integration tests.

---

## GitHub repository description

**Short "About" blurb (≤ 350 chars):**
> Enterprise-grade AI IT Support Copilot: a Retrieval-Augmented Generation (RAG) assistant that
> answers IT questions grounded in your uploaded docs, with citations. FastAPI + pgvector +
> Streamlit, vendor-agnostic LLM/embedding layer, JWT auth + RBAC, audit logging, streaming
> chat, and one-command Docker deployment.

**Suggested topics/tags:**
`rag` · `retrieval-augmented-generation` · `fastapi` · `pgvector` · `streamlit` ·
`openai` · `openrouter` · `llm` · `vector-database` · `sentence-transformers` ·
`clean-architecture` · `python` · `docker` · `jwt-authentication`

---

## Interview Q&A bank

**Q1. What is RAG and why use it here instead of just prompting an LLM?**
RAG = Retrieval-Augmented Generation. Instead of trusting the model's memory, we retrieve
relevant passages from the company's own documents and put them in the prompt, then ask the
model to answer *only* from those passages. It keeps answers accurate, current, and
**citable**, and avoids hallucination on internal topics the base model never saw.

**Q2. Why PostgreSQL + pgvector instead of a dedicated vector DB (Pinecone, Weaviate)?**
One datastore for both relational data and vectors means transactional consistency (a document
and its chunks commit/delete together), no extra service to run or pay for, and no sync
pipeline. pgvector's HNSW index gives production-grade approximate nearest-neighbour search. For
this scale it's simpler and cheaper; at very large scale a dedicated vector DB might win.

**Q3. Why local embeddings but a hosted LLM?**
OpenRouter (the chosen LLM gateway) exposes chat completions but no usable embeddings endpoint.
Embeddings run on every chunk of every document and every query, so doing them locally with
sentence-transformers is **zero-cost**, keeps document content on our infrastructure (privacy),
and is deterministic. The heavyweight generation step uses a free hosted model. Both sit behind
interfaces, so either can be swapped.

**Q4. Walk me through what happens when a user asks a question.**
The API validates the JWT and resolves the user. `ChatService.prepare` resolves/creates the
conversation (checking ownership), saves the question, embeds it, runs vector search for the top-k
relevant chunks, builds a numbered CONTEXT prompt, and commits — all synchronously so any error
becomes a clean HTTP status. Then a streaming generator sends a `meta` line (conversation id +
citations), streams `token` lines from the LLM, and finally persists the assistant message and
sends `done`.

**Q5. Why two database sessions per chat request?**
Validation and the question/retrieval write happen in a normal request transaction that commits
*before* streaming starts — so ownership/404/403 errors surface as proper HTTP responses. The
streamed answer is persisted in a *second* session opened inside the generator, because the
request's session is already closed by the time tokens finish streaming. Citations are
snapshotted into plain dataclasses so they stay valid after the first session closes.

**Q6. How do you prevent hallucination?**
Three layers: (1) a strict system prompt that says answer *only* from the numbered context and
otherwise say "I don't have that information"; (2) a similarity threshold (`RETRIEVAL_MIN_SCORE`)
that drops weak matches so the model isn't fed irrelevant text; (3) citations returned with every
answer so a human can verify the source.

**Q7. Explain the provider abstraction and why it matters.**
`LLMProvider` and `EmbeddingProvider` are abstract base classes. Services depend on these
interfaces, never on a vendor SDK (Dependency Inversion). A factory reads config and returns the
concrete implementation. This is the Strategy pattern: adding Claude or switching to OpenAI
embeddings is a new class + one factory branch + an env var — no changes to services, RAG, or
the API.

**Q8. How does the streaming protocol work and why NDJSON?**
The endpoint returns newline-delimited JSON: a `meta` object (conversation id + citations), then
many `token` objects, then `done` (or `error`). A single HTTP response carries both structured
metadata *and* incremental text — no WebSocket needed. The client parses line by line and renders
tokens as they arrive.

**Q9. How would you scale ingestion to thousands of documents?**
Today indexing runs in FastAPI `BackgroundTasks` — single node, no retries. I'd move it to a
queue + worker pool (Celery/RQ/Arq + Redis/RabbitMQ), store uploads in object storage (S3) so any
worker can read them, parallelize embedding across workers, and add retry/back-off and a dead-letter
queue. The `IngestionService` interface stays the same; only the trigger changes.

**Q10. What are the biggest weaknesses of this project?**
Honestly: ingestion and file storage are single-node; there's no Alembic migration story
(`create_all` instead); auth lacks refresh tokens and rate limiting; there's no per-document
access control; and there's no CI/CD or live demo yet. The audit doc ([13](13-project-audit.md))
scores these candidly and lists the top-5 upgrades.

**Q11. How is the chunking done and why overlap?**
LangChain's `RecursiveCharacterTextSplitter` splits on paragraph → line → sentence → word
boundaries at ~1000 chars with ~150 overlap. Overlap means a sentence cut across a boundary still
appears whole in one chunk, so retrieval doesn't lose context at the seams.

**Q12. How do you test something that depends on an LLM and a vector DB?**
Determinism and substitution. Unit tests cover pure logic (chunker, security, extractors) with no
network. The `echo` LLM and `hash`/fake embedding providers make the whole pipeline deterministic
and offline, so integration tests can run login → upload → index → ask → assert citations against
a real Postgres (or SQLite) without any API key.

**Q13. How does role-based access control work?**
The JWT carries a `role` claim, but it's re-validated against the DB user on every request (so a
demoted/disabled user loses access immediately). A `require_admin` FastAPI dependency guards admin
routes and raises 403 for regular users — verified live.

**Q14. Why Streamlit for the frontend, and what's the trade-off?**
Streamlit gives a fast, Python-native UI ideal for an internal tool and a portfolio demo. The
trade-off is horizontal scalability and fine-grained UI control; for a large external user base
I'd move to a React/Next.js SPA against the same REST API (the backend is already decoupled).

---

## Every component in plain language (interview prep)

Think of the app as a **smart librarian** for IT documents.

| Component | In plain language | Where |
|-----------|-------------------|-------|
| **FastAPI backend** | The "brain/waiter" that takes requests, checks who you are, and coordinates everything. | [backend/app/main.py](../backend/app/main.py) |
| **Streamlit frontend** | The screen you actually click — login, chat, upload, dashboard. | [frontend/app.py](../frontend/app.py) |
| **PostgreSQL** | The filing cabinet that stores users, documents, chats, and the audit log. | [db/session.py](../backend/app/db/session.py) |
| **pgvector** | A special drawer in that cabinet that stores "meaning fingerprints" (vectors) and finds similar ones fast. | [models/document.py](../backend/app/models/document.py) |
| **Embeddings** | Turning text into a list of numbers that captures its meaning, so similar text has similar numbers. | [providers/local_embeddings.py](../backend/app/providers/local_embeddings.py) |
| **Chunking** | Cutting big documents into bite-size, overlapping pieces the model can handle. | [rag/chunker.py](../backend/app/rag/chunker.py) |
| **Extraction** | Reading the actual words out of PDFs, Word docs, and text files. | [rag/extractors.py](../backend/app/rag/extractors.py) |
| **Retrieval** | Given a question, finding the most relevant document pieces. | [rag/retriever.py](../backend/app/rag/retriever.py) |
| **RAG service** | Building the final instructions for the AI: "answer using only these passages." | [services/rag_service.py](../backend/app/services/rag_service.py) |
| **LLM provider** | The AI writer that turns the passages + question into an answer. | [providers/openrouter_llm.py](../backend/app/providers/openrouter_llm.py) |
| **Provider factory** | The switchboard that picks which AI/embedding vendor to use based on settings. | [providers/factory.py](../backend/app/providers/factory.py) |
| **JWT auth** | A tamper-proof "wristband" you get at login that proves who you are on every request. | [core/security.py](../backend/app/core/security.py) |
| **RBAC** | The rule that admins can manage docs/users and regular users can only ask questions. | [api/deps.py](../backend/app/api/deps.py) |
| **Repositories** | The only code allowed to talk to the database — keeps data access in one place. | [repositories/](../backend/app/repositories/) |
| **Services** | The business rules — what should happen, independent of HTTP or the database engine. | [services/](../backend/app/services/) |
| **Audit log** | A permanent diary of who did what and when. | [services/audit_service.py](../backend/app/services/audit_service.py) |
| **Streaming (NDJSON)** | Sending the answer word-by-word so it appears instantly, like live typing. | [services/chat_service.py](../backend/app/services/chat_service.py) |
| **Docker Compose** | A recipe that starts the database, backend, and frontend together with one command. | [docker-compose.yml](../docker-compose.yml) |

**The 30-second pitch:** "You upload your IT docs. The system reads them, chops them into pieces,
and stores a 'meaning fingerprint' for each piece. When someone asks a question, it fingerprints
the question, finds the closest matching pieces, and asks an AI to answer using only those pieces
— showing its sources. It has logins, roles, an admin dashboard, and an audit trail, and it runs
with one Docker command."
