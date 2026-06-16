# 08 — Chat Workflow

The chat flow combines retrieval, prompt assembly, streaming generation and persistence into a
single request, returning structured **NDJSON** so the UI can render metadata and live tokens.

## Streaming question → answer
```mermaid
sequenceDiagram
    participant FE as Streamlit
    participant API as POST /chat/stream
    participant CS as ChatService
    participant RAG as RagService
    participant DB as Postgres
    participant LLM as LLMProvider

    FE->>API: { question, conversation_id? } + Bearer
    API->>CS: prepare(...)
    CS->>DB: get/create conversation (ownership check)
    CS->>DB: load history (prior turns)
    CS->>DB: persist user message
    CS->>RAG: build_context(question, history)
    RAG->>DB: retrieve top-k chunks (pgvector)
    RAG-->>CS: prompt messages + citations
    CS->>DB: audit "question_asked"; commit
    API-->>FE: 200 stream begins

    CS-->>FE: {"type":"meta", conversation_id, citations}
    loop tokens
        LLM-->>CS: delta
        CS-->>FE: {"type":"token","text":...}
    end
    CS->>DB: persist assistant message + citations
    CS-->>FE: {"type":"done","message_id":...}
```

## NDJSON stream protocol
Each line is one JSON object:

| `type` | Payload | When |
|--------|---------|------|
| `meta` | `conversation_id`, `citations[]` | First — before any text |
| `token` | `text` | Repeatedly as the answer streams |
| `error` | `message` | If the LLM call fails (stream ends) |
| `done` | `message_id` | Final — answer persisted |

The frontend (`lib/api_client.stream_chat`) parses these into `StreamEvent`s; the chat view
appends tokens live and renders citations from the `meta` event.

## Conversation & follow-ups
```mermaid
flowchart LR
    A[First question] -->|no conversation_id| B[Create conversation<br/>title = question]
    B --> C[Answer 1]
    C --> D[Follow-up question<br/>+ conversation_id]
    D --> E[History included in prompt]
    E --> F[Context-aware Answer 2]
```
- Omitting `conversation_id` starts a new conversation (titled from the question).
- Supplying it continues the thread; the last `HISTORY_TURNS` (default 10 exchanges) are
  replayed to the model so follow-ups resolve pronouns and context.
- `GET /chat/conversations` lists a user's threads; `GET /chat/conversations/{id}` returns the
  full transcript with citations. Ownership is enforced — users can't read others' chats.

## Why two DB sessions per chat
1. **`prepare`** (synchronous) does everything that can fail with an HTTP error — conversation
   resolution, ownership check, persisting the question, retrieval — and commits. Errors here
   become clean 401/403/404 responses *before* streaming starts.
2. The **streaming generator** opens a fresh session only at the end to persist the assistant
   message, because the request session is no longer valid mid-stream.

Citations are snapshotted into plain dataclasses during `prepare`, so they remain valid after
the session closes and can be both streamed and persisted.

## Grounding & safety
The system prompt constrains the model to the retrieved `CONTEXT`. When retrieval returns
nothing above the similarity threshold, the prompt instructs the model to state it lacks the
information and suggest contacting IT — preventing confident fabrication.
