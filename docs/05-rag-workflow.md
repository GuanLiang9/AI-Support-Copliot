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
        C --> D[Generate Embeddings<br/>sentence-transformers]
        D --> E[(Store chunks + vectors<br/>pgvector)]
    end
    subgraph Query["Query (online, per question)"]
        Q[User question] --> F[Embed query]
        F --> G[Cosine top-k search<br/>HNSW index]
        E --> G
        G --> H{Any chunk ≥ min_score?}
        H -- no --> I[Grounded 'I don't know' prompt]
        H -- yes --> J[Assemble numbered CONTEXT prompt]
        I --> K[LLM generates streamed answer]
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

### 3. Embedding — `providers/local_embeddings.py`
Chunks are embedded in batches (default 64) using `all-MiniLM-L6-v2` (384-dim, L2-normalized).
Normalized vectors make cosine similarity equivalent to a dot product. The provider validates
that the model's dimension matches `EMBEDDING_DIM`.

### 4. Storage — `repositories/document_repository.py`
Chunks + vectors are bulk-inserted into `document_chunks`. The HNSW index on `embedding`
(`vector_cosine_ops`) enables fast approximate nearest-neighbour search.

### 5. Retrieval — `rag/retriever.py`
The query is embedded with the **same** model, then `ChunkRepository.search_similar` runs:
```sql
SELECT *, embedding <=> :q AS distance
FROM document_chunks
ORDER BY distance
LIMIT :top_k;
```
Cosine similarity = `1 - distance`. Chunks below `RETRIEVAL_MIN_SCORE` are dropped.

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
