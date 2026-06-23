# 07 — Document Ingestion Workflow

Ingestion turns an uploaded file into searchable, embedded chunks. It runs **asynchronously**
so the upload request returns immediately while indexing proceeds in the background.

## Upload → background indexing
```mermaid
sequenceDiagram
    participant FE as Streamlit (admin)
    participant API as POST /documents
    participant DS as DocumentService
    participant FS as Upload volume
    participant DB as Postgres
    participant BG as BackgroundTask: run_ingestion
    participant ING as IngestionService
    participant EMB as EmbeddingProvider<br/>(local | openai | hash)

    FE->>API: multipart file
    API->>DS: validate (type, size)
    DS->>FS: write file as <uuid>.<ext>
    DS->>DB: insert Document(status=pending)
    API->>DB: commit
    API->>API: AuditService.record(document_upload)
    API-->>FE: 201 { document, status: pending }
    API->>BG: schedule run_ingestion(document_id)

    BG->>ING: ingest(document_id)
    ING->>DB: status=processing; delete old chunks
    ING->>FS: read file bytes
    ING->>ING: extract_text → chunk_text
    loop batches of 64
        ING->>EMB: embed_documents(batch)
        EMB-->>ING: vectors
    end
    ING->>DB: bulk insert chunks (pgvector | JSON);<br/>status=indexed; indexed_at
    Note over ING,DB: on error → status=failed, error captured
```

> The embedding backend is chosen by `EMBEDDING_PROVIDER` via the provider factory, and vectors
> are persisted to a `pgvector` column on PostgreSQL or a JSON column on SQLite (local dev) — the
> ingestion code is identical either way.

## Status lifecycle
```mermaid
stateDiagram-v2
    [*] --> pending: upload accepted
    pending --> processing: worker starts
    processing --> indexed: chunks stored
    processing --> failed: extraction/embedding error
    indexed --> pending: reindex requested
    failed --> pending: reindex requested
```

| Status | Meaning |
|--------|---------|
| `pending` | Uploaded, queued for indexing |
| `processing` | Pipeline running (extract/chunk/embed) |
| `indexed` | Searchable; `chunk_count` populated |
| `failed` | Pipeline error; `error` field explains why |

## Reindexing & deletion
- **Reindex** (`POST /documents/{id}/reindex`) sets status back to `pending`, then a background
  task deletes existing chunks and re-runs the pipeline — use after changing chunking settings,
  switching embedding models, or fixing a failed document.
- **Delete** (`DELETE /documents/{id}`) removes the document row (chunks cascade via FK) and
  deletes the stored file from the volume.

## Design rationale
- **Async indexing** keeps uploads snappy and isolates slow embedding work.
- **Per-document failure capture** means one bad file never breaks the service or other docs.
- **Separate session for the worker** (`SessionLocal`) — the request's session is already
  closed when the background task runs; the worker owns its own unit of work.
- **Idempotent ingest** (deletes prior chunks first) makes reindex safe to repeat.

## Operational notes
- The default embedding model is **baked into the backend image** at build time, so the first
  upload doesn't pay a model-download penalty and works offline.
- Embedding batch size (`_EMBED_BATCH = 64`) bounds memory and provider payload sizes.
- For very large corpora, replace FastAPI `BackgroundTasks` with a dedicated worker/queue
  (e.g. Celery/RQ) — the `IngestionService` interface stays the same.
