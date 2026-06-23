# 05 — RAG Workflow

Retrieval-Augmented Generation (RAG) is the core of the Copilot: instead of relying on the
LLM's parametric memory, every answer is grounded in chunks retrieved from the company's
indexed documents.

## End-to-end pipeline
```mermaid
flowchart TD
    subgraph Ingestion["Ingestion (offline, per document)"]
        A[Upload PDF/DOCX/TXT] --> B[Extract Text]
        B --> C[Chunk Text<br/>RecursiveCharacterTextSplitter]
        C --> D[Generate Embeddings<br/>local ST / openai / hash]
        D --> E[(Store chunks + vectors<br/>pgvector | SQLite JSON)]
    end
    subgraph Query["Query (online, per question)"]
        Q[User question] --> F[Embed query<br/>same provider]
        F --> G{DB dialect?}
        E --> G
        G -- postgresql --> G1[pgvector cosine<br/>HNSW: embedding &lt;=&gt; q]
        G -- sqlite --> G2[in-Python cosine<br/>over all chunks]
        G1 --> H{Any chunk ≥ min_score?}
        G2 --> H
        H -- no --> I[Grounded 'I don't know' prompt]
        H -- yes --> J[Assemble numbered CONTEXT prompt]
        I --> K[LLM generates streamed answer<br/>openrouter / echo]
        J --> K
        K --> L[Answer + citations]
    end
```

## Stage detail

### 1. Extraction — `rag/extractors.py`
Dispatches by file extension: `pypdf` for PDF (page-by-page), `python-docx` for DOCX
(paragraphs **and** table cells), UTF-8 decode for TXT. Empty/garbage extractions raise a
`ValidationError` surfaced on the document row.

### 2. Chunking — `rag/chunker.py`
`RecursiveCharacterTextSplitter` splits on paragraph → line → sentence → word boundaries with
configurable `CHUNK_SIZE` (default 1000) and `CHUNK_OVERLAP` (default 150). Overlap preserves
context that would otherwise be severed at a boundary. Each chunk gets an index and an
estimated token count.

### 3. Embedding — `providers/` (selected by the factory)
Chunks are embedded in batches (default 64) by the configured `EmbeddingProvider`:
- **`local`** (default) — `all-MiniLM-L6-v2` (384-dim, L2-normalized) via sentence-transformers.
- **`openai`** — e.g. `text-embedding-3-large` (3072-dim) for higher quality.
- **`hash`** — torch-free hashing-trick vectors for zero-dependency local dev.

Normalized vectors make cosine similarity equivalent to a dot product. The local provider
validates that the model's dimension matches `EMBEDDING_DIM`.

### 4. Storage — `repositories/document_repository.py`
Chunks + vectors are bulk-inserted into `document_chunks`. On PostgreSQL the `embedding` column
is a real `pgvector` type with an **HNSW** index (`vector_cosine_ops`); on SQLite (local dev) it
is stored as a JSON array (see `models/document.py` `with_variant`).

### 5. Retrieval — `rag/retriever.py` + `ChunkRepository.search_similar`
The query is embedded with the **same** provider, then retrieval branches on the DB dialect:
- **PostgreSQL** — pgvector's indexed cosine operator:
  ```sql
  SELECT *, embedding <=> :q AS distance
  FROM document_chunks ORDER BY distance LIMIT :top_k;
  ```
- **SQLite (dev)** — loads chunks and computes cosine in Python (`_search_python`).

Either way, cosine similarity = `1 - distance`; chunks below `RETRIEVAL_MIN_SCORE` are dropped.

### 6. Generation — `services/rag_service.py`
Retrieved chunks become a numbered `CONTEXT` block injected into a strict system prompt:
> *Answer ONLY from the numbered CONTEXT… if it isn't there, say you don't have that
> information… cite passages with [1], [2].*

The LLM then streams an answer. Citations (filename, chunk index, score, snippet) are returned
alongside and persisted with the assistant message.

## Why these choices
- **Local embeddings** → zero cost, no data leaves your infra at embed time, deterministic.
- **Overlap + recursive splitting** → better recall on procedural docs.
- **Min-score threshold + restrictive prompt** → the anti-hallucination guardrail.
- **Citations** → trust and verifiability; users can confirm the source.

## Tuning guide
| Symptom | Lever |
|---------|-------|
| Answers miss relevant info | ↑ `RETRIEVAL_TOP_K`, ↑ `CHUNK_OVERLAP` |
| Answers include irrelevant context | ↑ `RETRIEVAL_MIN_SCORE` |
| Long docs lose granularity | ↓ `CHUNK_SIZE` |
| Higher answer quality | Use a stronger `LLM_MODEL`; consider OpenAI embeddings |
