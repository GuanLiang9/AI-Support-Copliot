# 04 — Technical Design

## Module map
```
app/
├── core/        config.py · security.py · logging.py · exceptions.py
├── db/          base.py · session.py · init_db.py
├── models/      user · document (+chunk) · conversation (+message,+citation) · audit_log
├── schemas/     auth · document · chat · admin   (Pydantic DTOs)
├── repositories/ base · user · document · conversation · audit
├── services/    auth · document · ingestion · rag · chat · dashboard · audit
├── providers/   base (ABCs) · openrouter_llm · local_embeddings · openai_embeddings · echo_llm · factory
├── rag/         extractors · chunker · retriever
└── api/         deps.py · v1/{auth,documents,chat,dashboard}
```

## Database schema
```mermaid
erDiagram
    USERS ||--o{ DOCUMENTS : uploaded_by
    USERS ||--o{ CONVERSATIONS : user_id
    USERS ||--o{ AUDIT_LOGS : user_id
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : document_id
    CONVERSATIONS ||--o{ MESSAGES : conversation_id
    MESSAGES ||--o{ MESSAGE_CITATIONS : message_id
    DOCUMENTS ||--o{ MESSAGE_CITATIONS : document_id
    DOCUMENT_CHUNKS ||--o{ MESSAGE_CITATIONS : chunk_id

    USERS {
        uuid id PK
        string email UK
        string hashed_password
        string full_name
        enum role "admin|user"
        bool is_active
        timestamptz created_at
    }
    DOCUMENTS {
        uuid id PK
        string filename
        string content_type
        int size_bytes
        string storage_path
        enum status "pending|processing|indexed|failed"
        int chunk_count
        text error
        uuid uploaded_by FK
        timestamptz created_at
        timestamptz indexed_at
    }
    DOCUMENT_CHUNKS {
        uuid id PK
        uuid document_id FK
        int chunk_index
        text content
        int token_count
        vector embedding "dim = EMBEDDING_DIM"
        timestamptz created_at
    }
    CONVERSATIONS {
        uuid id PK
        uuid user_id FK
        string title
        timestamptz created_at
    }
    MESSAGES {
        uuid id PK
        uuid conversation_id FK
        enum role "user|assistant"
        text content
        timestamptz created_at
    }
    MESSAGE_CITATIONS {
        uuid id PK
        uuid message_id FK
        uuid document_id FK
        uuid chunk_id FK
        string document_filename
        int chunk_index
        float score
        text snippet
    }
    AUDIT_LOGS {
        uuid id PK
        uuid user_id FK
        string actor_email
        string action
        string resource_type
        string resource_id
        string ip_address
        jsonb details
        timestamptz created_at
    }
```

### Indexing strategy
- Primary keys are application-generated **UUIDs** (no enumeration, merge-friendly).
- `users.email` is unique + indexed; `documents.status`, FK columns are indexed.
- `document_chunks.embedding` uses an **HNSW** index with `vector_cosine_ops` for fast
  approximate nearest-neighbour search (created in `init_db._create_vector_index`).
- Foreign keys use `ON DELETE CASCADE` (chunks, messages, citations) or `SET NULL`
  (audit logs, document owner) to preserve forensic records.

## Key design decisions

### Provider abstraction (DIP)
`providers/base.py` defines `LLMProvider` and `EmbeddingProvider` ABCs. Services depend only on
these. `providers/factory.py` is the single composition point that reads `settings` and returns
a cached concrete instance. Adding Anthropic Claude is a new file + one `if` branch.

### Streaming protocol (NDJSON)
The chat endpoint returns `application/x-ndjson`. Each line is a JSON object:
`meta` (conversation id + citations), repeated `token`, then `done` (or `error`). This lets a
single HTTP response carry structured metadata **and** incremental text without WebSockets.

### Session & unit-of-work
The `get_db` dependency yields a session and **commits on success / rolls back on error**.
Background ingestion and the streaming generator open their **own** sessions (`SessionLocal`)
because the request session is closed by the time they run.

### Error handling
Services raise semantic exceptions (`NotFoundError`, `PermissionDeniedError`, `ProviderError`…).
`register_exception_handlers` maps them to consistent JSON: `{"error": {"code", "message"}}`.
Unexpected exceptions become a logged 500 without leaking internals.

## Configuration (selected)
| Variable | Default | Purpose |
|----------|---------|---------|
| `LLM_PROVIDER` | `openrouter` | `openrouter` \| `openai` \| `echo` |
| `LLM_MODEL` | `meta-llama/llama-3.3-70b-instruct:free` | Chat model id |
| `EMBEDDING_PROVIDER` | `local` | `local` \| `openai` |
| `EMBEDDING_DIM` | `384` | Must match the embedding model & vector column |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `150` | Chunking |
| `RETRIEVAL_TOP_K` | `5` | Chunks retrieved per query |
| `RETRIEVAL_MIN_SCORE` | `0.25` | Min cosine similarity to include a chunk |

> **Changing embedding dimensions** requires rebuilding the vector column / re-indexing all
> documents, since `EMBEDDING_DIM` defines the `vector(N)` column type.

## Security considerations
| Threat | Mitigation |
|--------|------------|
| Credential theft | bcrypt hashing; passwords never logged; timing-tolerant auth check |
| Token forgery | HS256 JWT signed with a 32-byte secret; expiry enforced |
| Privilege escalation | `require_admin` guard on all admin routes; role claim validated against DB user |
| Malicious uploads | Extension + size validation; files stored by UUID outside web root; text-only extraction |
| Prompt injection / hallucination | System prompt restricts answers to retrieved context; explicit "I don't know" guardrail |
| Data exposure in logs | Structured logs avoid secrets; only truncated question text is audited |
| DoS via large files | Configurable `MAX_UPLOAD_MB`; batched embedding to bound memory |
| Repudiation | Append-only audit log with actor, IP, timestamp |

**Production hardening (recommended):** rotate `JWT_SECRET_KEY`, restrict `CORS_ORIGINS`,
terminate TLS at a reverse proxy, run the DB with least-privilege credentials, and review the
LLM provider's data-retention terms before uploading sensitive documents.

## Testing strategy
- **Unit:** security (hash/JWT), chunker, extractors, provider grounding — no DB/network.
- **Integration:** full API flow (login → upload → index → ask → cite) against a real
  pgvector Postgres with offline providers; role-enforcement and 401/403 negative checks.
